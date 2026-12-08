# Verifying Application Behavior and Metadata After Bundling or Packaging with Maven Shade and Assembly

## 1. Why Is a Successful `mvn package` Still Not Enough?

A Java project can compile and pass every unit test yet still produce an unrunnable **release artifact**. This happens especially easily when using **Maven Shade Plugin** to build an uber/fat JAR or **Maven Assembly Plugin** to build a ZIP/TAR distribution containing the application and dependencies.

Failures that often surface only **after packaging**:

- The shaded JAR has the required classes yet **lacks `Main-Class`**, leading to `no main manifest attribute`.
- The JAR has a manifest yet **misses dependencies or resources**; real runs throw `ClassNotFoundException`, `NoClassDefFoundError`, or `MissingResourceException`.
- `META-INF/services/...` across multiple libraries were overwritten or left unadjusted after relocation, leaving **`ServiceLoader` unable to find providers**.
- **Legacy JAR signatures** remain inside the uber JAR even though bytes were merged/altered; runtime throws verification errors.
- Shade relocation renamed a package, yet a config file, service name, or reflection string still points to the old class.
- `minimizeJar` stripped classes loaded only via reflection, JNI, or `ServiceLoader`.
- The Assembly ZIP contains `bin/run.sh` yet misses **`lib/*.jar`**, or the script builds the wrong classpath when invoked from another directory.
- Files in Assembly shifted paths, lost Unix execute permissions, or a distribution bundled **mismatched JAR versions**.
- Licenses/`NOTICE`, version metadata, service descriptors, resources, or SBOMs went missing, duplicated, or failed to describe the new product.
- Unit tests run only against `target/classes` and the Maven test classpath; **they never inspect the actual `.jar`/`.zip` file being released**.

Therefore, packaging quality must answer **three independent questions**:

1. **Structure:** does the artifact hold the exact classes, resources, metadata, dependencies, scripts, and paths?
2. **Behavior:** does the application run with the actual artifact, classpath, and deployment environment; are stdout, exit code, and critical functions correct?
3. **Release:** does the artifact have appropriate version, classifier, licenses, checksums, security policy compliance, and reproducibility?

**Principle:** *building does not equal running; running in an IDE does not equal running from the final artifact; a runnable JAR does not equal a complete release ZIP/TAR.*

## 2. Distinguishing the Two Output Types to Verify

| Characteristic | Shade / Uber JAR | Assembly / Distribution Bundle |
| --- | --- | --- |
| Concept | **Merges** classes/resources from app and dependencies into one JAR. | **Assembles** a set of files: JARs, libraries, scripts, configs, docs, licenses… |
| Common form | `app-1.0.0-all.jar`. | `app-1.0.0-dist.zip`, `.tar.gz`, or a JAR built from a special descriptor. |
| Execution | `java -jar ...` if manifest is valid. | `java -cp "lib/*" ...` or scripts inside `bin/`. |
| Dependencies | Usually **unpacked** into the same JAR. | Can keep each dependency as a **separate JAR** in `lib/`. |
| Metadata to inspect | `MANIFEST.MF`, `META-INF/services`, signatures, licenses, module metadata. | Directory tree, scripts, file modes, dependency filenames/versions, each JAR's manifest. |
| Common bugs | Unmerged service metadata, relocation, duplicate resources, invalid signatures. | Missing libs, wrong classpath, missing scripts, missing executable bit, broken relative paths. |
| Smoke test needed? | **Yes**: run the standalone JAR. | **Yes**: extract and run from the distribution. |

**Assembly `jar-with-dependencies` is not equivalent to Shade's full feature set.** Assembly's built-in descriptor can unpack dependencies into one JAR, yet does not offer the same control over relocation, resource transformers, and `ServiceLoader`. When resource collision management or package renaming is needed, choose Shade. When a full bundle with `bin/`, `lib/`, `conf/`, and docs is needed, Assembly is the right tool.

A single project **can produce both** for two usage scenarios, provided **names/classifiers are distinct** so the main JAR, dependency-bundled JAR, and ZIP are never confused.

## 3. Verification Mindset: Test the Artifact, Not Assumptions

Look at the pipeline by milestone:

~~~text
Java code + resources + POM + dependencies
             |
             v
mvn test -> tests against classes and test classpath
             |
             v
mvn package
    |
    +-- maven-jar-plugin  -> thin JAR
    +-- maven-shade-plugin -> shaded JAR with dependencies
    +-- maven-assembly-plugin -> ZIP containing thin JAR + lib/ + bin/
             |
             v
mvn verify
    |
    +-- Failsafe: open actual shaded JAR, inspect manifest, resources, SPI
    +-- Failsafe: run `java -jar shaded.jar` like a user
    +-- Failsafe: open ZIP, inspect entries, extract to isolated temp dir
    +-- Failsafe: run Java with classpath from extracted ZIP
             |
             v
Publish only when both structural and behavioral checks PASS
~~~

**Do not test only `target/classes`.** At that stage Maven has not run Shade/Assembly yet. The main class and all dependencies may work fine on the Maven-built test classpath, while the shaded JAR misses `META-INF/services` or the distribution lacks a runtime dependency.

A trustworthy artifact test should:

- Read the **exact filename** from build configuration.
- Assert the process **exit code**, not merely that something was printed.
- Assert reproducible **stdout or concrete behavior**.
- Inspect **manifest and metadata** inside the artifact, not just file existence.
- Run against a **temporary extracted directory**, without relying on files in the project workspace.
- Have a **bounded timeout** and clean up child processes/resources on failure.
- Bind to the **`verify` phase** or a post-`package` CI stage so the build fails before publishing.

## 4. Essential Metadata in JARs and ZIPs

| Component | Meaning | How to Verify |
| --- | --- | --- |
| `META-INF/MANIFEST.MF` | `Main-Class`, version, and other manifest attributes. | `jar xf`/`unzip -p` or `java.util.jar.JarFile#getManifest`. |
| `META-INF/services/<interface>` | Provider names for Java `ServiceLoader`. | `jar tf`, read file, and run real SPI behavior. |
| `app/build.properties` or custom metadata | Version, build markers, and properties read by app. | Open resource inside JAR, verify against release version. |
| Class files | Must include main class and required dependencies. | `jar tf`, `javap`, smoke test. |
| `META-INF/*.SF`, `*.RSA`, `*.DSA` | Legacy JAR signatures if dependencies were signed. | Check post-shade signature policy; legacy signatures become invalid. |
| `META-INF/LICENSE`, `NOTICE` and legal notices | Dependency/product copyright obligations. | Inspect actual content, verify against license policy. |
| `META-INF/maven/...` | Original artifact POM/properties; may reflect pre-shade metadata. | Read in context; never treat as sole proof of shaded contents. |
| Assembly `lib/*.jar` | Distribution runtime classpath. | Open ZIP, list JARs, and run with real classpath. |
| Assembly `bin/run.sh` / `run.cmd` | User entry points. | Check paths, file modes, line endings, and run on target OS. |
| Checksum/SBOM/provenance | Supports traceability of released artifacts. | Hash final file and generate/check SBOM per org tooling/policy. |

**Not every file inside `META-INF` should be deleted.** That directory holds essential metadata: service descriptors, manifest, legal notices, and possibly framework configs. A broad filter just to "clean the JAR" can break the application.

## 5. Complete Example: One App, Two Packaging Forms, One Verification Suite

This lab uses:

- **JDK 17+** and Maven 3.x compatible with pinned plugin versions.
- **Apache Commons Lang 3.14.0** as a real runtime dependency.
- A `MessageSource` interface and provider registered via **`ServiceLoader`**.
- `app/build.properties` populated with version by **Maven resource filtering**.
- **Shade Plugin 3.6.1** producing an **attached shaded JAR with classifier `all`**, adding `Main-Class` and `ServicesResourceTransformer`.
- **Assembly Plugin 3.7.1** creating a ZIP containing the **thin JAR**, Commons Lang JAR, `bin/run.sh`, and `bin/run.cmd`.
- **Failsafe 3.2.5 + JUnit Jupiter 5.10.2** in the `verify` phase verifying structure and execution of **both artifacts**.

Versions are pinned to illustrate a concrete setup, **not claiming these are the latest releases** and not replacing security/compatibility checks in real projects.

Directory structure:

~~~text
shade-assembly-verify/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── vn/example/packageqa/
│   │   │       ├── PackagedApp.java
│   │   │       └── spi/
│   │   │           ├── MessageSource.java
│   │   │           └── DefaultMessageSource.java
│   │   └── resources/
│   │       ├── app/build.properties
│   │       └── META-INF/services/
│   │           └── vn.example.packageqa.spi.MessageSource
│   ├── test/java/vn/example/packageqa/
│   │   ├── PackagedAppTest.java
│   │   └── PackagedArtifactIT.java
│   ├── dist/bin/
│   │   ├── run.sh
│   │   └── run.cmd
│   └── assembly/distribution.xml
~~~

**No Docker or database needed**. Tests inspect generated artifacts using JDK 17 APIs (`JarFile`, `ZipFile`), spawn Java child processes, and use JUnit `@TempDir`. This tests **real distribution packages**, not mocked Shade/Assembly outputs.

## 6. Complete pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>shade-assembly-verify</artifactId>
    <version>1.0.0</version>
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
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
                <includes>
                    <include>app/build.properties</include>
                </includes>
            </resource>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>false</filtering>
                <includes>
                    <include>META-INF/services/**</include>
                </includes>
            </resource>
        </resources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
                <configuration>
                    <encoding>UTF-8</encoding>
                    <delimiters>
                        <delimiter>@</delimiter>
                    </delimiters>
                    <useDefaultDelimiters>false</useDefaultDelimiters>
                </configuration>
            </plugin>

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

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.6.1</version>
                <executions>
                    <execution>
                        <id>make-shaded-jar</id>
                        <phase>package</phase>
                        <goals>
                            <goal>shade</goal>
                        </goals>
                        <configuration>
                            <shadedArtifactAttached>true</shadedArtifactAttached>
                            <shadedClassifierName>all</shadedClassifierName>
                            <createDependencyReducedPom>false</createDependencyReducedPom>
                            <minimizeJar>false</minimizeJar>
                            <filters>
                                <filter>
                                    <artifact>*:*</artifact>
                                    <excludes>
                                        <exclude>META-INF/*.SF</exclude>
                                        <exclude>META-INF/*.DSA</exclude>
                                        <exclude>META-INF/*.RSA</exclude>
                                    </excludes>
                                </filter>
                            </filters>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>vn.example.packageqa.PackagedApp</mainClass>
                                </transformer>
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-assembly-plugin</artifactId>
                <version>3.7.1</version>
                <executions>
                    <execution>
                        <id>make-distribution</id>
                        <phase>package</phase>
                        <goals>
                            <goal>single</goal>
                        </goals>
                        <configuration>
                            <descriptors>
                                <descriptor>src/assembly/distribution.xml</descriptor>
                            </descriptors>
                            <appendAssemblyId>true</appendAssemblyId>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.2.5</version>
                <executions>
                    <execution>
                        <id>verify-packaged-artifacts</id>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <artifact.target>${project.build.directory}</artifact.target>
                    </systemPropertyVariables>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

### Explaining Intentional Choices

1. **`shadedArtifactAttached=true`** keeps the **thin JAR** as the project's main artifact and attaches the shaded JAR under classifier **`all`**. Thus both files have distinct roles.
2. **`createDependencyReducedPom=false`** is set for the exercise to keep the POM simple. In real products, enabling/disabling the dependency-reduced POM affects dependency metadata when publishing shaded artifacts; decide based on how the artifact will be consumed.
3. **`minimizeJar=false`** prevents complicating the example with class pruning in a `ServiceLoader` environment. Never turn on minimization just for a smaller JAR before integration tests cover reflection/SPI code.
4. **`ServicesResourceTransformer`** is Shade's mechanism to **merge `META-INF/services` entries** and update names when relocation applies. This example has **one project-declared provider**: the test proves the descriptor is preserved and works, **not proving merging two providers sharing a path**; testing real merging requires multiple providers across dependencies.
5. **`ManifestResourceTransformer`** sets `Main-Class`. The main class uses its full package name, not a filename or Maven `artifactId`.
6. The three patterns `META-INF/*.SF`, `*.DSA`, `*.RSA` strip **legacy signature metadata** invalidated after unpacking/merging signed JARs. Do not treat this as re-signing the JAR.
7. Assembly Plugin binds the descriptor to build the ZIP in `package` **after the thin JAR is built**. ZIP contents are defined in the descriptor in section 10.
8. Failsafe runs **after `package`**, allowing it to inspect the final artifact files. `mvn test` runs only Surefire and **does not execute artifact verification**.
9. Resources Plugin filters only `app/build.properties`, leaving SPI data unfiltered. Using delimiter `@` avoids accidentally replacing framework placeholders.

Do not change versions and classifiers arbitrarily while keeping hardcoded filenames in tests. When changing product versions, pass artifact identity via Maven properties or build metadata APIs so tests inspect the right new file.

## 7. Source and Resource Files

### 7.1. src/main/java/vn/example/packageqa/spi/MessageSource.java

~~~java
package vn.example.packageqa.spi;

public interface MessageSource {
    String message();
}
~~~

This is a simple SPI: the application does not instantiate providers via `new`, instead using `ServiceLoader` to read class names from `META-INF/services`.

### 7.2. src/main/java/vn/example/packageqa/spi/DefaultMessageSource.java

~~~java
package vn.example.packageqa.spi;

public final class DefaultMessageSource implements MessageSource {
    @Override
    public String message() {
        return "maven";
    }
}
~~~

The provider has a default no-arg constructor and implements the interface properly. `ServiceLoader` will discover it when the service descriptor is right.

### 7.3. src/main/resources/META-INF/services/vn.example.packageqa.spi.MessageSource

~~~text
vn.example.packageqa.spi.DefaultMessageSource
~~~

**The filename must be the service interface's full class name**. Contents must be the **provider's full class name**. A single typo, wrong path, or Shade overwrite/exclusion can prevent `ServiceLoader` from finding the implementation.

### 7.4. src/main/resources/app/build.properties

~~~properties
app.version=@project.version@
app.kind=packaged-application
~~~

This is **public metadata**. Resource filtering fills in the Maven project version at build time. **Do not put passwords, tokens, private keys, or personal data into packaged resources**; anyone receiving the JAR can read them easily.

With `project.version=1.0.0`, the file inside the **built JAR** is expected to be:

~~~properties
app.version=1.0.0
app.kind=packaged-application
~~~

Seeing `@project.version@` when inspecting the source file is normal. Inspect the **copy inside the artifact**, not the pre-filtered original.

### 7.5. src/main/java/vn/example/packageqa/PackagedApp.java

~~~java
package vn.example.packageqa;

import org.apache.commons.lang3.StringUtils;
import vn.example.packageqa.spi.MessageSource;

import java.io.IOException;
import java.io.InputStream;
import java.util.Iterator;
import java.util.Properties;
import java.util.ServiceLoader;

public final class PackagedApp {
    private PackagedApp() {
    }

    public static String describe() throws IOException {
        Properties metadata = new Properties();

        try (InputStream in = PackagedApp.class.getResourceAsStream(
                "/app/build.properties")) {
            if (in == null) {
                throw new IOException("Missing resource app/build.properties");
            }
            metadata.load(in);
        }

        Iterator<MessageSource> providers =
                ServiceLoader.load(MessageSource.class).iterator();

        if (!providers.hasNext()) {
            throw new IllegalStateException("No MessageSource provider");
        }

        String word = providers.next().message();
        return "PACKAGED OK | " + StringUtils.capitalize(word)
                + " | version=" + metadata.getProperty("app.version");
    }

    public static void main(String[] args) throws IOException {
        System.out.println(describe());
    }
}
~~~

**Three failure modes intentionally exposed:**

- Missing Commons Lang at runtime: `StringUtils` absent from classpath.
- Missing `app/build.properties`: program throws a clear `IOException`.
- Missing service descriptor/provider: `ServiceLoader` fails to yield an implementation.

Hence the smoke test exercises **application code, a third-party library, and service metadata**, instead of merely printing a hardcoded string from `main`.

### 7.6. src/test/java/vn/example/packageqa/PackagedAppTest.java

~~~java
package vn.example.packageqa;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PackagedAppTest {
    @Test
    void worksOnMavenTestClasspath() throws Exception {
        assertEquals(
                "PACKAGED OK | Maven | version=1.0.0",
                PackagedApp.describe());
    }
}
~~~

This is the **unit-level baseline**. It tests code using the classpath provided by Surefire/Maven from `target/classes` and dependencies; **it does not substitute for checking the shaded JAR or Assembly ZIP**.

`mvn test` passing only proves code and resources are right on the **test classpath**. Failsafe in section 12 is what tests the final artifacts.

## 8. Why Verify ServiceLoader After Shade?

Java `ServiceLoader` searches for a resource named:

~~~text
META-INF/services/<fully-qualified-service-interface-name>
~~~

That file normally contains lines of provider class names. If two dependency JARs both carry `META-INF/services/javax.example.Factory`, a naive JAR merge that does not merge contents may **keep only one file**, causing providers to vanish.

Shade's **`ServicesResourceTransformer`** is designed to:

- Aggregate service descriptors sharing a path into **one merged descriptor**.
- Adjust class/service names when **Shade relocation** applies.
- Let `ServiceLoader` see all providers from the dependency graph after packaging.

**However:** configuring the transformer **does not automatically prove the result is right**. Check `jar tf`, read the resource, and most importantly **run `ServiceLoader` inside the real shaded JAR**. With multiple providers, assert that **every expected provider** is found, not just `iterator().hasNext()`.

A library may store plugin registries under `META-INF/spring`, `META-INF/native-image`, `META-INF/services`, `META-INF/plexus`, or other JSON/XML files. **No single default transformer handles all metadata.** If a framework has its own registry, look up its corresponding plugin transformer and write integration tests exercising framework behavior post-shade.

## 9. Manifest: `Main-Class`, `Class-Path`, and Real Runtime

Inside the shaded JAR, the manifest has:

~~~text
Manifest-Version: 1.0
Main-Class: vn.example.packageqa.PackagedApp
~~~

These are **two illustrative key lines**, not the full manifest, and order or extra headers may vary. `ManifestResourceTransformer` configures the entry point; the Java launcher reads `Main-Class` when invoking:

~~~bash
java -jar target/shade-assembly-verify-1.0.0-all.jar
~~~

**Exact stdout of that command**, when running the proper build:

~~~text
PACKAGED OK | Maven | version=1.0.0
~~~

**Do not confuse it with the thin JAR** `target/shade-assembly-verify-1.0.0.jar`. This lesson intentionally omits `Main-Class` from the thin JAR because Assembly launches it via a **multi-JAR classpath**. Thus running `java -jar` directly on the thin JAR is not a supported command in this example.

When using `java -jar`, the Java launcher **does not use `-cp` to arbitrarily add libraries the way direct class execution does**; the launcher relies on the JAR and its manifest. If the shaded JAR misses a dependency, never "work around" it by running with the **test classpath** and calling the artifact good.

For Assembly, use:

~~~bash
java -cp "lib/*" vn.example.packageqa.PackagedApp
~~~

The `*` in the classpath tells the Java launcher to expand JARs inside the **`lib` directory**, not normal shell globbing when quoted. The command must run from a directory containing `lib`; scripts in section 11 compute paths automatically so they do not depend on the current working directory.

## 10. Assembly Descriptor Creating a Separate ZIP

Create **src/assembly/distribution.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<assembly xmlns="http://maven.apache.org/ASSEMBLY/2.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/ASSEMBLY/2.2.0 https://maven.apache.org/xsd/assembly-2.2.0.xsd">
    <id>dist</id>
    <formats>
        <format>zip</format>
    </formats>
    <includeBaseDirectory>true</includeBaseDirectory>
    <baseDirectory>${project.build.finalName}</baseDirectory>

    <fileSets>
        <fileSet>
            <directory>${project.basedir}/src/dist/bin</directory>
            <outputDirectory>bin</outputDirectory>
            <fileMode>0755</fileMode>
            <includes>
                <include>run.sh</include>
                <include>run.cmd</include>
            </includes>
        </fileSet>
        <fileSet>
            <directory>${project.build.directory}</directory>
            <outputDirectory>lib</outputDirectory>
            <includes>
                <include>${project.build.finalName}.jar</include>
            </includes>
        </fileSet>
    </fileSets>

    <dependencySets>
        <dependencySet>
            <useProjectArtifact>false</useProjectArtifact>
            <useProjectAttachments>false</useProjectAttachments>
            <unpack>false</unpack>
            <scope>runtime</scope>
            <outputDirectory>lib</outputDirectory>
        </dependencySet>
    </dependencySets>
</assembly>
~~~

### Why Doesn't the Descriptor Pick All `target/*.jar`?

In this example, two JARs exist:

~~~text
shade-assembly-verify-1.0.0.jar       thin, dependencies not bundled
shade-assembly-verify-1.0.0-all.jar   shaded, dependencies bundled
~~~

If Assembly copied **every JAR in `target/`**, the ZIP would hold **both the thin and shaded JARs**, causing duplicate classes/dependencies on the `lib/*` runtime classpath and leaving users unsure which file to run.

The descriptor above intentionally:

1. Copies **exactly the thin JAR** named `${project.build.finalName}.jar`.
2. Places unpacked=false `runtime` dependencies into **`lib/`**.
3. **Omits the attached shaded JAR** from `dependencySet` via `useProjectAttachments=false`.
4. Places scripts into `bin/`.
5. Sets `id=dist`, so Assembly Plugin with `appendAssemblyId=true` creates a ZIP with classifier/name `dist`.
6. Creates **a single root folder** named after `finalName`, preventing extraction from scattering files into the working directory.

**In complex projects**, inspect which dependencies are actually resolved for runtime scope, special classifiers, and artifact attachments. These rules fit a single-runtime-dependency demo; never copy them without checking the actual archive.

### Expected Resulting ZIP

After `mvn package`, file:

~~~text
target/shade-assembly-verify-1.0.0-dist.zip
~~~

contains these main entries:

~~~text
shade-assembly-verify-1.0.0/
├── bin/
│   ├── run.sh
│   └── run.cmd
└── lib/
    ├── shade-assembly-verify-1.0.0.jar
    └── commons-lang3-3.14.0.jar
~~~

This is an **abbreviated tree**; the ZIP also contains directory entries. Because Commons Lang is a `compile` dependency, it belongs to the runtime dependency set and goes into `lib`. JUnit Jupiter has scope `test` and **does not belong in the runtime distribution**.

**Do not use `jar-with-dependencies` to verify this ZIP scenario**: that is a built-in descriptor producing a different JAR, not a `bin` + `lib` directory per custom descriptor.

## 11. Two Launchers Independent of Current Working Directory

### 11.1. src/dist/bin/run.sh (Linux/macOS)

~~~sh
#!/usr/bin/env sh
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
exec java -cp "$HERE/../lib/*" vn.example.packageqa.PackagedApp "$@"
~~~

The script resolves its own path, locates the `bin` directory, and loads JARs from `../lib`. Users can therefore launch from any directory without `cd`-ing into the extraction root.

`fileMode=0755` in the assembly descriptor requests execute permissions in archive metadata for scripts. When verifying on Unix, confirm **the ZIP extractor preserves mode bits**; not every extraction tool retains file permissions. If permissions are lost, run `sh bin/run.sh` (which needs no execute bit) or restore permissions per your installation workflow.

**`set -eu` and `exec`** make the script fail fast on errors and replace the shell with the Java process. This helps exit code and signal propagation where supported by the runtime.

### 11.2. src/dist/bin/run.cmd (Windows)

~~~bat
@echo off
set "HERE=%~dp0"
java -cp "%HERE%..\lib\*" vn.example.packageqa.PackagedApp %*
exit /b %ERRORLEVEL%
~~~

`%~dp0` is the directory of the `.cmd` file itself. Class syntax `vn.example.packageqa.PackagedApp` and path `lib\*` are recognized by the Java launcher on Windows. Run via `cmd.exe` or invoke the `.cmd` file in an appropriate Windows environment.

**Windows/Unix differences:** you cannot fully validate both launchers with only a Linux job. CI can use an OS matrix or at least smoke-test the Java classpath independently of scripts, paired with checks for script existence, permissions, and line endings.

### 11.3. Running After Extraction

**Linux/macOS** (if `unzip` is installed):

~~~bash
unzip -q target/shade-assembly-verify-1.0.0-dist.zip -d target/unpacked
sh target/unpacked/shade-assembly-verify-1.0.0/bin/run.sh
~~~

**Windows PowerShell:**

~~~powershell
Expand-Archive -LiteralPath target/shade-assembly-verify-1.0.0-dist.zip -DestinationPath target/unpacked
& target\unpacked\shade-assembly-verify-1.0.0\bin\run.cmd
~~~

**Exact stdout of the app through both launchers when the environment is right:**

~~~text
PACKAGED OK | Maven | version=1.0.0
~~~

`Expand-Archive` and `unzip` are OS operations; if the output directory already exists with stale files, use a fresh empty folder for each test run. Never treat leftover files in `target/unpacked` as proof of a new ZIP.

## 12. Automating Verification of Both Artifacts with Failsafe and Java 17

Create **src/test/java/vn/example/packageqa/PackagedArtifactIT.java**.

This test runs **after the `package` phase**, verifying the manifest and entries inside the shaded JAR, invoking `java -jar`, opening the ZIP, safely extracting into `@TempDir`, and **running Java with `lib/*` taken directly from that extracted ZIP**.

~~~java
package vn.example.packageqa;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Enumeration;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.TimeUnit;
import java.util.jar.Attributes;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

class PackagedArtifactIT {
    private static final String NAME = "shade-assembly-verify-1.0.0";
    private static final String MAIN =
            "vn.example.packageqa.PackagedApp";
    private static final String EXPECTED =
            "PACKAGED OK | Maven | version=1.0.0";

    private static Path artifact(String suffix) {
        String target = System.getProperty("artifact.target");
        if (target == null || target.isBlank()) {
            throw new IllegalStateException("Missing artifact.target");
        }
        return Path.of(target).resolve(NAME + suffix);
    }

    private static String launch(String... args) throws Exception {
        String executable = System.getProperty("os.name")
                .toLowerCase(java.util.Locale.ROOT)
                .contains("win") ? "java.exe" : "java";

        Path java = Path.of(System.getProperty("java.home"),
                "bin", executable);

        List<String> command = new ArrayList<>();
        command.add(java.toString());
        command.addAll(List.of(args));

        Process process = new ProcessBuilder(command)
                .redirectErrorStream(true)
                .start();

        if (!process.waitFor(20, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor(5, TimeUnit.SECONDS);
            fail("Java child process timed out");
        }

        String output = new String(
                process.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8).strip();

        assertEquals(0, process.exitValue(), "Java output: " + output);
        return output;
    }

    @Test
    void shadedJarHasMetadataAndRuns() throws Exception {
        Path shaded = artifact("-all.jar");
        assertTrue(Files.isRegularFile(shaded));

        try (JarFile jar = new JarFile(shaded.toFile())) {
            assertNotNull(jar.getManifest());
            assertEquals(MAIN, jar.getManifest()
                    .getMainAttributes().getValue(
                            Attributes.Name.MAIN_CLASS));

            assertNotNull(jar.getJarEntry(
                    "org/apache/commons/lang3/StringUtils.class"));

            assertNotNull(jar.getJarEntry(
                    "META-INF/services/"
                    + "vn.example.packageqa.spi.MessageSource"));

            JarEntry metadata = jar.getJarEntry("app/build.properties");
            assertNotNull(metadata);

            Properties props = new Properties();
            try (InputStream in = jar.getInputStream(metadata)) {
                props.load(in);
            }

            assertEquals("1.0.0", props.getProperty("app.version"));
            assertEquals("packaged-application",
                    props.getProperty("app.kind"));

            assertFalse(jar.stream().map(JarEntry::getName).anyMatch(
                    n -> n.startsWith("META-INF/")
                            && (n.endsWith(".SF")
                            || n.endsWith(".DSA")
                            || n.endsWith(".RSA"))));
        }

        assertEquals(EXPECTED, launch("-jar", shaded.toString()));
    }

    @Test
    void distributionZipContainsLibsAndRuns(
            @TempDir Path temp) throws Exception {
        Path zipPath = artifact("-dist.zip");
        assertTrue(Files.isRegularFile(zipPath));

        String rootName = NAME + "/";
        Path root = temp.toAbsolutePath().normalize();

        try (ZipFile zip = new ZipFile(zipPath.toFile())) {
            assertNotNull(zip.getEntry(rootName + "bin/run.sh"));
            assertNotNull(zip.getEntry(rootName + "bin/run.cmd"));
            assertNotNull(zip.getEntry(rootName + "lib/" + NAME + ".jar"));
            assertNotNull(zip.getEntry(
                    rootName + "lib/commons-lang3-3.14.0.jar"));

            assertFalse(zip.stream().map(ZipEntry::getName).anyMatch(
                    n -> n.equals(rootName + "lib/" + NAME + "-all.jar")));

            Enumeration<? extends ZipEntry> entries = zip.entries();
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                Path output = root.resolve(entry.getName()).normalize();

                // Prevent entries from escaping the test extraction directory.
                assertTrue(output.startsWith(root),
                        "Unsafe zip entry: " + entry.getName());

                if (entry.isDirectory()) {
                    Files.createDirectories(output);
                } else {
                    Files.createDirectories(output.getParent());
                    try (InputStream in = zip.getInputStream(entry)) {
                        Files.copy(in, output,
                                StandardCopyOption.REPLACE_EXISTING);
                    }
                }
            }
        }

        Path lib = root.resolve(NAME).resolve("lib");
        assertTrue(Files.isRegularFile(lib.resolve(NAME + ".jar")));
        assertEquals(EXPECTED,
                launch("-cp", lib.resolve("*").toString(), MAIN));
    }
}
~~~

### What the Tests Actually Prove

**`shadedJarHasMetadataAndRuns`:**

1. Shaded JAR file exists.
2. Manifest has the right `Main-Class`.
3. Third-party class `StringUtils` is inside the JAR.
4. Service descriptor is present.
5. `app/build.properties` metadata was filtered and holds the right version.
6. No `.SF`, `.DSA`, `.RSA` signature files remain at root `META-INF` per the sample audit rule.
7. An **independent Java process** runs the shaded JAR and exits 0.
8. Actual program stdout matches the expected string.

**`distributionZipContainsLibsAndRuns`:**

1. Assembly-created ZIP contains `bin/run.sh` and `bin/run.cmd`.
2. Contains the **thin JAR** and the right version of the Commons Lang runtime JAR.
3. Does not accidentally bundle the **attached shaded JAR** inside `lib/`.
4. Every ZIP entry is extracted into JUnit `@TempDir`; normalized paths are checked to prevent **Zip Slip**.
5. The Java child process uses **only the classpath from the extracted directory**, not the Maven test classpath.
6. Output and exit code match the shaded JAR.

**Test limitations:** it does not yet execute the **`.sh`/`.cmd` script files directly**, nor check Unix execute bits, container startup, TLS, complex resource configs, or licenses of all dependencies. Those steps require dedicated verification per OS and actual delivery channel.

**Do not confuse `@TempDir` with full CI cleanup.** It cleans temp files under normal test runs; if an agent is force-killed, files may remain. Use CI workspace cleanup/retention mechanisms alongside it.

### Why Does the Java Process Have a Timeout?

A program can hang while looking up providers, waiting on network, or hitting startup errors. `waitFor(20, TimeUnit.SECONDS)` prevents tests from hanging indefinitely, though **20 seconds is an illustrative value** for this small app, not optimal for every service. On timeout, the test forcibly terminates the process. In real products, collect logs safely, bound output size, and terminate child processes cleanly per policy to avoid zombie processes.

Because the sample app prints **one very short line**, reading output after `waitFor` is acceptable. For apps producing **large stdout/stderr**, drain output **concurrently** or redirect to a size-bounded log file; if the output buffer fills before the process exits, waiting for exit before reading can deadlock.

## 13. Build Command and Expected Output

From the directory containing the POM:

~~~bash
mvn --version
mvn -B -ntp clean verify
~~~

In the lifecycle:

- **Surefire** runs `PackagedAppTest` (baseline on test classpath).
- `package` builds the **thin JAR**, **attached shaded JAR**, and **Assembly ZIP**.
- **Failsafe** at `integration-test` runs **both methods of `PackagedArtifactIT`** against the final artifacts.
- Goal **`failsafe:verify`** feeds test results into `BUILD SUCCESS` or `BUILD FAILURE`.

If all pass, the three key output files are:

~~~text
target/shade-assembly-verify-1.0.0.jar
target/shade-assembly-verify-1.0.0-all.jar
target/shade-assembly-verify-1.0.0-dist.zip
~~~

Run the shaded JAR the way a user would:

~~~bash
java -jar target/shade-assembly-verify-1.0.0-all.jar
~~~

**Exact stdout of that `java -jar` command:**

~~~text
PACKAGED OK | Maven | version=1.0.0
~~~

Maven/Surefire/Failsafe log lines and their ordering **are not fixed** across environments, plugin logs, and caches. Never compare full `mvn verify` stdout against a rigid template.

### Inspecting Reports

**Linux/macOS:**

~~~bash
ls target/surefire-reports
ls target/failsafe-reports
~~~

**Windows PowerShell:**

~~~powershell
Get-ChildItem target\surefire-reports
Get-ChildItem target\failsafe-reports
~~~

Maven Surefire/Failsafe produce standard test reports. If you delete or rename `PackagedArtifactIT`, `failIfNoTests=true` helps catch that the IT suite did not run rather than letting the pipeline turn green misleadingly.

### Why Use `verify`, Not Just `package`?

`mvn package` builds the JAR/ZIP yet **does not run Failsafe ITs**, because they bind to phases after `package`. If CI publishes right after `mvn package`, you skip final artifact verification. Always run:

~~~bash
mvn -B -ntp clean verify
~~~

and publish only when `verify` succeeds and policy-mandated secret/license/SBOM checks pass.

## 14. Manual Verification with `jar`, `javap`, and ZIP Tools

Automated JUnit checks cannot catch every bug. When debugging, know how to inspect the right artifact manually.

### 14.1. Listing JAR Entries

~~~bash
jar tf target/shade-assembly-verify-1.0.0-all.jar
~~~

Look for:

~~~text
vn/example/packageqa/PackagedApp.class
vn/example/packageqa/spi/DefaultMessageSource.class
org/apache/commons/lang3/StringUtils.class
META-INF/services/vn.example.packageqa.spi.MessageSource
app/build.properties
META-INF/MANIFEST.MF
~~~

These are **expected entries**, not the full `jar tf` output. If `StringUtils.class` is missing, dependency merging likely failed, and `java -jar` will fail even though `mvn test` passed.

### 14.2. Reading the Manifest

**Linux/macOS with unzip:**

~~~bash
unzip -p target/shade-assembly-verify-1.0.0-all.jar META-INF/MANIFEST.MF
~~~

**Using pure JDK:** `java.util.jar.JarFile` as in `PackagedArtifactIT`. `jar xf` can also extract, though run it inside a **temp directory** to avoid creating or modifying unintended files in the source tree.

Inspect `Main-Class` and confirm the exact class exists with a valid `public static void main(String[] args)` method. A manifest having `Main-Class` while the class went missing after relocation is also a broken artifact.

### 14.3. Inspecting ServiceLoader

~~~bash
unzip -p target/shade-assembly-verify-1.0.0-all.jar META-INF/services/vn.example.packageqa.spi.MessageSource
~~~

In the example, expect the line:

~~~text
vn.example.packageqa.spi.DefaultMessageSource
~~~

A stronger check is **running the program** so Java `ServiceLoader` actually instantiates the provider. Merely checking that the file exists while the provider class was mis-relocated or lacks a valid constructor can still make `ServiceLoader` throw `ServiceConfigurationError`.

### 14.4. Inspecting the Assembly ZIP

~~~bash
jar tf target/shade-assembly-verify-1.0.0-dist.zip
~~~

JDK `jar` can list ZIP entries per ZIP/JAR format; usable on both Windows and Linux wherever a JDK is present. Verify `bin/`, `lib/`, filenames, and versions. Do not expect different OSes to handle permission bits identically.

### 14.5. Checking Class-File Version

~~~bash
javap -verbose -classpath target/shade-assembly-verify-1.0.0-all.jar vn.example.packageqa.PackagedApp
~~~

With `maven.compiler.release=17`, application classes are compiled for Java 17 with **major version 61**. Note that **not every class in a shaded JAR automatically becomes major 61**: dependency classes retain their original bytecode unless transformed by another tool.

A JAR with a Java 17 entry point launched on Java 11 throws `UnsupportedClassVersionError`, even if manifest/`Main-Class` are completely valid. Therefore **metadata checks must pair with testing on the lowest supported JVM**.

## 15. Verifying Dependencies and Runtime Classpath After Assembly

A `lib/`-style distribution has two sources of classes:

1. **Application thin JAR:** `PackagedApp`, SPI classes, and resources.
2. **Dependency JARs:** `commons-lang3-3.14.0.jar` and any other runtime dependencies in real projects.

When invoking:

~~~bash
java -cp "lib/*" vn.example.packageqa.PackagedApp
~~~

the Java launcher looks up classes across JARs inside `lib`; no need to join entries manually with `:` on Unix or `;` on Windows in this example.

**However:** wildcard expansion order of `lib/*` **must not be relied upon as a stable precedence rule when multiple JARs contain the same class**. If a ZIP holds both the shaded JAR and thin JAR/dependencies, the classpath contains duplicate classes and behavior can depend on unpredictable order. That is why the test asserts **no `-all.jar` in `lib/`**.

If an app involves multiple versions of a library, inspect:

~~~bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
~~~

This reveals the **resolved Maven graph**, yet **does not prove the ZIP contains the exact selected JARs**. Verify both the ZIP and execution from the ZIP.

**`dependency:tree` + `jar tf`/ZIP inspection + smoke test** are three complementary perspectives.

## 16. Shaded JARs and Signature Issues

A JAR from a repository may carry signature metadata under `META-INF`:

~~~text
META-INF/SOMELIB.SF
META-INF/SOMELIB.RSA
~~~

After Shade, class/resource bytes and JAR layout changed, so **original signatures no longer attest to the new JAR's contents**. Keeping signature files inappropriately can cause `SecurityException` or signature verification errors in the JVM.

Filter in the example POM:

~~~xml
<filters>
    <filter>
        <artifact>*:*</artifact>
        <excludes>
            <exclude>META-INF/*.SF</exclude>
            <exclude>META-INF/*.DSA</exclude>
            <exclude>META-INF/*.RSA</exclude>
        </excludes>
    </filter>
</filters>
~~~

This is a **Shade configuration snippet**, not a standalone POM. It **strips old signature files** when producing the new JAR. **It does not mean the shaded JAR is validly signed**, nor is it permission to skip verifying dependency provenance.

If your environment requires artifact signing, the workflow is **verify source dependencies → shade/package → sign final artifact per policy → verify new signature before release**. Never copy original JAR signatures and treat them as valid on a merged JAR.

## 17. Relocation: Verify Both Class Names and Resource References

**Relocation** is Shade's feature for renaming a dependency's package namespace to avoid classpath conflicts. **Illustrative example, not applied in the runnable POM in section 6:**

~~~xml
<relocations>
    <relocation>
        <pattern>com.vendor.internal</pattern>
        <shadedPattern>vn.example.hidden.vendor</shadedPattern>
    </relocation>
</relocations>
~~~

When relocation is actually used:

- Class files and certain references are rewritten in the shaded artifact.
- `ServicesResourceTransformer` can update service names and providers in `META-INF/services`.
- Reflection using class names **as strings**, serialization type IDs, resource paths, framework scan configs, or JNI may not be transformed automatically in all cases.
- Public APIs/stack traces may display the new package; binary compatibility and debuggability must be considered.

**Tests must verify** that the old package is gone where relocation was intended, the new package holds valid classes, and **`ServiceLoader`/reflection behavior** still works. Never simply spot a renamed class file and assume frameworks will find the service.

In multi-module environments, relocating one module without aligning consumers can cause class identity mismatches. Inspect module boundaries and artifact publication instead of just tweaking a `shadedPattern`.

## 18. Minimizing JARs and Dynamic Entry Points

Shade provides `<minimizeJar>true</minimizeJar>` and the `entryPoints` option in supported versions. This analyzes the class-level dependency graph to drop classes considered unneeded.

**Risk:** classes loaded only via:

- Java `ServiceLoader`.
- Reflection `Class.forName(...)`.
- Annotation/type-name-based JSON serialization/deserialization.
- Framework DI or plugin discovery.
- JNI/native libraries.
- Resource configs or string-form class names.

may **not appear as direct class calls** in static analysis.

**Only enable minimize when tests execute the actual shaded artifact** across branches using dynamic loading. If minimizing causes `ClassNotFoundException` on an infrequent code path, locate the pruned class and adjust `entryPoints`/filters or disable minimize.

The demo deliberately sets **`minimizeJar=false`** so manifest/service/resource tests are not confounded by pruning.

## 19. Colliding Resources, Licenses, and NOTICE

When Shade merges multiple JARs, it can encounter colliding paths:

~~~text
META-INF/services/...
META-INF/LICENSE
META-INF/NOTICE
reference.conf
application.properties
log4j2.xml
META-INF/spring/...
~~~

**Do not silence every overlap warning by excluding all colliding paths.** Depending on the resource:

- **Service descriptors** usually need **merging**, not overwriting.
- **License/`NOTICE`** must preserve required legal notices; Shade has transformers aiding specific cases yet does not replace legal review.
- **Framework registries** may need dedicated transformers or appending rules.
- **Config files** may need policy-based precedence or exclusion from shared artifacts.
- **Old signatures** are normally invalid after merging and must be handled differently from licenses.

Duplicate classes are harder: a JAR containing two versions of the same class can build a shaded JAR with erratic behavior. Fix the root cause via **dependency graph, exclusions, `dependencyManagement`, and relocation if needed**, rather than ignoring warnings.

In Assembly, even with separate JARs under `lib/`, **two JARs containing the same class** can coexist even if the ZIP looks complete. Smoke tests covering critical features remain essential; add dependency convergence/duplicate-class checks with approved tooling if the project carries conflict risk.

## 20. `dependency-reduced-pom.xml` and Release Coordinates

Shade can generate a **dependency-reduced POM** reflecting that some dependencies are already embedded inside the shaded JAR. The plugin's default enables this; in our demo it is **disabled** so keeping both the main artifact and the attached shaded artifact in one project stays easy to explain.

Distinctions to keep straight:

- **`artifactId`/`groupId`/`version`** identify the project and primary artifact.
- **Classifier** distinguishes variants, e.g., `all` for shaded JAR, `dist` for ZIP.
- **Thin JAR** can be consumed as a library alongside the Maven dependency graph.
- **Attached shaded JAR** is a self-contained variant bundling libraries, requiring dependency metadata matching how it is consumed.
- **Dependency-reduced POM**, when generated and applied, changes how dependencies appear on `install`/`deploy`/consumption.

**Do not assume setting `createDependencyReducedPom=true` yields the right POM for every publishing strategy.** If the project uses the shaded JAR as the main artifact, a reduced POM makes sense; if Shade is only an attached classifier while the main JAR stays thin, trace consequences for classifier users, compile/runtime scopes, transitive deps, and repository publication.

Before publishing, test in an **independent consumer project** or isolated local Maven repository:

1. Install/stage artifacts per policy.
2. Declare exact GAV/classifier/type of the consumed artifact.
3. Inspect the effective dependency graph.
4. Run the real consumer without relying on the producer project's classpath.

**Do not deploy the lab exercise to an organizational repository.** This section only explains metadata verification principles for real releases.

## 21. Distinguishing Manifest, Classpath, SPI, and Version Metadata Errors

| Symptom | Common Cause | Right Check |
| --- | --- | --- |
| `no main manifest attribute` | JAR lacks `Main-Class` or ran thin JAR by mistake. | `JarFile#getManifest`, filename/classifier, and `ManifestResourceTransformer` config. |
| `Could not find or load main class` | `Main-Class` wrong package, missing class, or wrong classpath. | `jar tf`, manifest, `java -jar` or `java -cp` per artifact. |
| `NoClassDefFoundError` for dependency | Shade missed dependency or Assembly missed JAR in `lib`. | Check artifact entries, dependency tree, runtime smoke test. |
| `ServiceConfigurationError` | Wrong descriptor, provider missing in JAR, wrong relocation. | Read `META-INF/services`, check class, and run real `ServiceLoader`. |
| Driver/framework plugin not found | Registry resource overwritten/dropped or provider minimized. | Transformers, `minimizeJar`, runtime integration test. |
| `Invalid signature file digest` | Dependency signature files invalid post-Shade. | Check `.SF/.RSA/.DSA`, signing policy, re-sign final artifact if needed. |
| Wrong version inside app | `build.properties` unfiltered or stale JAR used. | Read metadata inside JAR, compare Maven project version and filename. |
| Thin JAR fails with `java -jar` | Thin JAR lacks manifest/dependencies; designed for classpath only. | Run Assembly's script/`java -cp lib/*` instead of wrong artifact. |
| ZIP missing libraries | Assembly `dependencySet` scope/excludes wrong. | `jar tf` on ZIP and Failsafe smoke test on clean extracted dir. |
| ZIP has both thin and fat JAR in `lib` | Overly broad `fileSet` copy, wrong classifier picked. | Narrow includes, `useProjectAttachments=false`, inspect final archive. |
| Script only works from root folder | Relative paths depend on current directory. | Resolve from script directory, test from another working directory. |
| Script fails on Linux | File mode/shebang/line endings or extractor lost permissions. | Check ZIP metadata and run script on Linux runner. |
| `UnsupportedClassVersionError` | Java runtime older than class major version. | `mvn --version`, `javap -verbose`, run on supported JVM. |
| Works in IDE yet crashes when shaded | IDE has broader dependency/test classpath than real artifact. | Run child process with only shaded JAR or ZIP `lib`. |
| Green CI yet published file fails | CI ran only `package`, skipping post-package ITs; published wrong classifier. | Require `verify`, verify uploaded file has right hash. |

**Never fix runtime errors by injecting `target/classes` or `.m2/repository` onto a smoke test classpath.** That hides missing files inside the distribution.

## 22. Controlling Checksums and Reproducibility

A release step needs to confirm the **exact bytes** going to the repository/download page. Compute SHA-256 for final files:

**Linux/macOS:**

~~~bash
shasum -a 256 target/shade-assembly-verify-1.0.0-all.jar
shasum -a 256 target/shade-assembly-verify-1.0.0-dist.zip
~~~

**Windows PowerShell:**

~~~powershell
Get-FileHash target\shade-assembly-verify-1.0.0-all.jar -Algorithm SHA256
Get-FileHash target\shade-assembly-verify-1.0.0-dist.zip -Algorithm SHA256
~~~

Hashes compare **two specific file copies**, catching wrong uploads or modified bytes during distribution. There is no fabricated "standard" SHA-256 for this lesson: real hashes depend on inputs/plugins/metadata/timestamps and must be computed from built artifacts.

### Reproducible Builds

If an organization requires reproducible builds:

- Pin dependencies/plugin versions and JDK/OS inputs where needed.
- Use `project.build.outputTimestamp` and reproducible archive support in corresponding plugins.
- Avoid embedding current timestamps, random IDs, or personal machine paths in manifests/resources.
- Verify archive entry order, file modes, line endings, and metadata inside ZIP/TAR.
- Build twice in **equivalent environments** and compare SHA-256 hashes.

**Do not conclude reproducibility just because two `mvn verify` runs both PASSED.** A JAR can run identically while having different bytes due to timestamps; conversely, identical hashes do not prove functionality across every future runtime.

## 23. Security, Privacy, Licenses, and SBOM After Merging

Shading turns multiple dependency JARs into a **single artifact**, yet does not remove stewardship duties:

- Dependency vulnerabilities can still exist in merged code.
- Artifact scanners cannot always infer exact GAVs from relocated classes; maintain **SBOM/metadata matching the final artifact**.
- `LICENSE` and `NOTICE` legal obligations do not vanish just because classes changed packages.
- Never embed `.env`, keystores, private keys, tokens, or secret configs into shaded resources or ZIP `fileSet`s.
- Signed libraries may require verification **before** merging; signing the final artifact is a separate step.
- Generated POM, SBOM, and provenance must accurately reflect the published **variant** (thin, shaded, or dist).

Filename blacklists as quick checks are one defense layer, **not a substitute for content-based secret scanning**. A secret could sit in `app/build.properties` or an innocently named resource. Auditing data sources and CI environments remains mandatory.

If a secret is accidentally published inside an artifact, **rotate/revoke the secret and handle the exposed release** per incident response, rather than merely deleting it from source and rebuilding.

## 24. Assembly Details Easily Overlooked Outside the JAR

### 24.1. File Mode and Line Endings

ZIP/TAR store permission metadata, yet extractors handle them differently. A Unix shell script with **CRLF** can fail on the shebang or at runtime; a `.cmd` needs Windows syntax. In cross-OS repos, configure `.gitattributes`/build rules for proper line endings instead of relying on individual developer editors.

`<fileMode>0755</fileMode>` does not guarantee a script stays executable after every ZIP tool extracts it on every OS. Testing **on the target OS** is the best proof.

### 24.2. Base Directory and Paths

`includeBaseDirectory=true` gives the ZIP a clean root directory; installers should have a stable layout. Never accidentally let a release extract directly into the current directory and overwrite user files.

### 24.3. File/Metadata Order and Leftover Files

If an Assembly descriptor broadly copies `target`, it can drag in **JARs from a prior build**, test reports, dumps/logs, or unneeded configs. **Run `mvn clean verify`** and prefer explicit `includes` for release-approved files.

### 24.4. Script Runtime

If a script depends on `JAVA_HOME`, `PATH`, config directories, or environment variables, document the contract clearly. Calling `java` from `PATH` suits the demo, whereas real products should verify minimum JDK and emit clear errors if Java is missing.

### 24.5. TAR and the Execute Bit

When releasing `.tar.gz`, similarly verify file modes, symlinks, and owner metadata. ZIP and TAR do not share identical permission/symlink semantics. Never test only a ZIP file and assume a TAR behaves identically if TAR has different packaging rules.

## 25. Multi-Module: Checking the Right Module, Classifier, and Dependent Artifacts

In a multi-module reactor, you may have:

~~~text
parent/
├── api/            thin library
├── engine/         app dependency
├── cli/            where Shade runs and builds executable JAR
└── distribution/   where Assembly builds the full product ZIP
~~~

This is an **architecture diagram**, not the runnable project structure from section 5. When Shade lives in `cli` and Assembly in `distribution`, reactor build order must guarantee artifacts needed by Assembly are already built and resolved properly.

### What to Do

1. Ensure modules declare valid dependency relationships so the reactor orders builds accurately.
2. **Do not assume a `pom`-packaged parent** has the same Shade/Assembly outputs as the CLI module.
3. Pin plugin versions in parent `pluginManagement`, while binding goals only in modules that produce the artifacts.
4. Inspect `effective-pom` of the failing module to check executions, profiles, and skip flags.
5. Run Failsafe ITs in the module owning the final artifact, or in a dedicated QA module depending on the exact output.
6. Verify **classifiers** `all`/`dist` during `install`, `deploy`, or consumer resolution.
7. If multi-module builds produce shaded dependencies and assemble them again, audit for duplicate classes/versions inside the ZIP.
8. After refactoring module names, update test artifact identities and scripts; prevent tests from reading stale files still sitting in `target`.

In CI, `mvn -T` lets independent modules run concurrently, yet plugins writing to shared folders or the same `dependency-reduced-pom.xml` path can collide if poorly designed. Use clean output paths and module isolation; avoid sharing `target/` across runners.

## 26. CI Pipeline: Verification Order Before Publish

A recommended pipeline:

~~~text
1. Checkout exact commit/tag
2. Select right JDK and Maven Wrapper/version
3. Check dependency/security policy
4. mvn -B -ntp clean verify
   - test against classes
   - package thin, shaded, assembly
   - Failsafe IT against final artifacts
5. Test ZIP scripts on target OS runners if needed
6. License/NOTICE/SBOM/secret scanning on real outputs
7. Compute SHA-256, record release metadata
8. Upload approved shaded JAR + dist ZIP
9. Re-verify checksums of uploaded/downloaded files
~~~

**Primary CI command:**

~~~bash
mvn -B -ntp clean verify
~~~

Do not invoke only `mvn test`, as it stops before packaging; nor only `mvn package`, which creates files without running Failsafe ITs.

### Catching Skipped Verification

A pipeline can turn green falsely if:

- `-DskipTests` or a profile disables ITs.
- Test class names do not match `*IT`/`IT*` conventions.
- Surefire/Failsafe are disabled or lack bound goals.
- The publish job has faulty conditions running before `verify`.
- CI pulls an artifact from an old cache instead of the newly built file.
- Artifact upload rules pick `*.jar` and grab the **thin JAR** by mistake.
- A script tests with the Maven classpath instead of opening the packaged ZIP.

Setting **`failIfNoTests=true`** on Failsafe in modules requiring ITs helps catch missing tests, though it does not replace checking **expected test counts and artifact lists**. Monitor Failsafe reports and publish rules.

### Do Not Let Caches Mask Bugs

`mvn clean` wipes normal outputs under `target/`, while the `.m2` dependency cache remains. Smoke tests on shaded JARs and ZIPs **must not pull runtime classes from `.m2`**, proving the artifact itself carries all dependencies. CI may cache Maven dependencies for speed without changing this rule.

## 27. Workflow for Diagnosing a Packaging Failure

**Scenario A — Works in IDE, shaded JAR fails:**

1. Confirm the exact `-all.jar` file being executed.
2. Open the manifest and inspect `Main-Class`.
3. Run `jar tf` to inspect classes/resources/dependencies.
4. Read Failsafe reports and child process stderr (scrubbing sensitive data).
5. If `ServiceLoader` failed, inspect service descriptors and provider classes.
6. If classes are missing, inspect Shade filters, `artifactSet`/minimize, and dependency tree.
7. If broken only after relocation, inspect registries/reflection and transformers.
8. Run a clean build and re-test `java -jar` without adding the test classpath.

**Scenario B — Shaded JAR runs, Assembly ZIP fails:**

1. Open the ZIP, verify root path and `bin/`, `lib/`.
2. Confirm thin JAR and all runtime JARs exist.
3. Check for accidental `-all.jar` inside `lib/` causing duplicate classes.
4. Extract into an empty directory.
5. Run `java -cp "lib/*" ...` from the extracted root to separate classpath bugs from script bugs.
6. Run `run.sh`/`run.cmd` on the appropriate OS.
7. Inspect script permissions/line endings and environment variables.
8. Inspect the assembly descriptor's `fileSets`/`dependencySets`, `scope`, `unpack`, `outputDirectory`.

**Scenario C — Artifact runs yet metadata is wrong:**

1. Read **metadata inside the final JAR**, not source properties.
2. Check token filtering, delimiters, and build version.
3. Inspect manifest attributes, resource collisions, and classifiers.
4. Inspect signing/legal/SBOM metadata of the final artifact.
5. Compare checksums between the newly built file and uploaded file.
6. If metadata drifts unexpectedly, review timestamps, reproducibility, and packaging plugin versions.

## 28. Complete Post-Shade/Assembly Evaluation Checklist

1. **Output identity**: project GAV, version, classifiers `all`/`dist`, and final filenames are clear.
2. **Clean build** with pinned Maven/JDK/plugin versions.
3. **Read manifest** of executable JAR, checking `Main-Class` and required attributes.
4. **Inspect classes**: main class and critical dependencies present in shaded JAR.
5. **Read service descriptors** and actually run `ServiceLoader`.
6. **Inspect filtered metadata** such as app/version inside the final JAR.
7. **Strip invalid signature metadata** while applying final signing policy when required.
8. **Audit colliding resources/classes** and relocation/minimization risks.
9. **Run `java -jar` on shaded JAR** with target JVM; assert exit code and stdout/behavior.
10. **Open Assembly ZIP/TAR** to confirm `bin`, `lib`, `conf`, docs layout matches contract.
11. **Bundle only valid runtime JARs**; avoid two versions or thin + shaded together on the same classpath.
12. **Extract to a clean directory** and run with classpath/scripts from that output.
13. **Check file modes, shebangs, and line endings** on supported OSes.
14. **Control `dependency-reduced-pom.xml` and classifiers** on `install`/`deploy`.
15. **Check Java class major version** and test on the lowest committed JDK.
16. **Scan secrets, licenses, `NOTICE`, and SBOM** against final artifact contents.
17. **Compute SHA-256 checksums** and compare after upload/download.
18. **Use Failsafe in `verify`**, never publishing before artifact ITs.
19. **Verify test discovery**, IT execution counts, and failures/skips.
20. **Keep error logs diagnostic** without leaking tokens/internal credentials.
21. **Audit multi-module/CI caches** so stale outputs or wrong-module files are never picked.
22. **Test special paths**: plugin discovery, config loading, reflection, native dependencies if used.
23. **Plan plugin/dependency updates** and re-test upon version bumps.
24. **Document the distribution contract**: launch commands, layout, minimum JDK, and environment variables.

## 29. Hands-On Exercises

**Exercise 1 — Building both artifacts.** Create the POM and all sources from sections 5–12. Run `mvn -B -ntp clean verify`. Explain why Surefire has **1 unit test**, whereas Failsafe has **2 integration test methods**.

**Exercise 2 — Inspecting the manifest.** Open `target/shade-assembly-verify-1.0.0-all.jar`, read `Main-Class`, run `java -jar`, and match exact stdout against **PACKAGED OK | Maven | version=1.0.0**.

**Exercise 3 — Comparing thin/shaded.** Compare entries of `shade-assembly-verify-1.0.0.jar` and `-all.jar`. Locate `org/apache/commons/lang3/StringUtils.class` and explain why the thin JAR needs external runtime dependencies.

**Exercise 4 — ServiceLoader.** Read the descriptor in the shaded JAR. On an experimental copy, omit that resource from the build and run Failsafe to see the test catch the missing provider. Restore the descriptor and explain the transformer's role.

**Exercise 5 — Truly self-contained runtime classpath in ZIP.** Extract `-dist.zip` into a new directory; do not use `.m2` or `target/classes`. Run `java -cp "lib/*" ...` from the extracted root directory. Then test the OS-appropriate script.

**Exercise 6 — Missing dependency.** On a copy of the test ZIP, delete `commons-lang3-3.14.0.jar` from `lib` and try running. Distinguish a missing runtime JAR error from a `Main-Class` error.

**Exercise 7 — Classifiers and metadata.** Explain why three names exist (`plain.jar`, `-all.jar`, `-dist.zip`); when publishing, document clearly which artifact is supported for each user group.

**Exercise 8 — Dependency-reduced POM.** In an isolated test environment, change `createDependencyReducedPom`, inspect the generated POM, and test an independent consumer. Do not push experiments to shared release repositories.

**Exercise 9 — Licenses/signatures.** List signature-related entries in a JAR, discuss why dependency signatures no longer validate shaded bytes. Verify legal notices against real dependency licenses.

**Exercise 10 — CI release gate.** Design a pipeline that uploads only after `mvn clean verify`, verifying exact filenames/classifiers, secret scanning, SBOM, and checksums. Explain how a pipeline could still turn green falsely if Failsafe finds zero tests or a script skips `verify`.

### Summary

**Shade and Assembly alter what users actually run or download.** Testing against `target/classes` only proves code and dependencies in the **build environment**; post-package verification is what proves the artifact has valid manifests, service descriptors, metadata, dependencies, and entry points.

For **Shade**, test **`java -jar`**, `Main-Class`, `ServiceLoader`, signature metadata, relocation, and the risk of `minimizeJar` dropping dynamic classes. For **Assembly**, inspect the **actual ZIP/TAR**, thin JAR and runtime JARs, script paths, file modes, and post-extraction behavior. **Maven Failsafe in the `verify` phase** is the right place to automate these checks prior to publishing; checksums, SBOMs, licenses, and secret scanning complete release controls.

### Official Documentation

- [Apache Maven Shade Plugin — Introduction](https://maven.apache.org/plugins/maven-shade-plugin/)
- [Apache Maven Shade Plugin — Executable JAR](https://maven.apache.org/plugins/maven-shade-plugin/examples/executable-jar.html)
- [Apache Maven Shade Plugin — Usage and Resource Transformers](https://maven.apache.org/plugins/maven-shade-plugin/usage.html)
- [Apache Maven Shade Plugin — Selecting Contents for Uber JAR](https://maven.apache.org/plugins/maven-shade-plugin/examples/includes-excludes.html)
- [Apache Maven Shade Plugin — shade:shade Parameters](https://maven.apache.org/plugins/maven-shade-plugin/shade-mojo.html)
- [Apache Maven Assembly Plugin — Predefined Descriptors](https://maven.apache.org/plugins/maven-assembly-plugin/descriptor-refs.html)
- [Apache Maven Assembly Plugin — Descriptor Reference](https://maven.apache.org/plugins/maven-assembly-plugin/assembly.html)
- [Apache Maven Assembly Plugin — assembly:single Parameters](https://maven.apache.org/plugins/maven-assembly-plugin/single-mojo.html)
- [Apache Maven Failsafe Plugin 3.2.5 — Introduction](https://maven.apache.org/surefire-archives/surefire-3.2.5/maven-failsafe-plugin/)
- [Apache Maven Failsafe Plugin 3.2.5 — Usage](https://maven.apache.org/surefire-archives/surefire-3.2.5/maven-failsafe-plugin/usage.html)
- [Oracle Java SE 17 — JarFile](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/jar/JarFile.html)
- [Oracle Java SE 17 — ZipFile](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/ZipFile.html)
