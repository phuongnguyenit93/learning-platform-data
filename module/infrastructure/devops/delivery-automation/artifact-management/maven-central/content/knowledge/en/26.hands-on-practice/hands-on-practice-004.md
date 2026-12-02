# Packaging Exercise: Creating the Main JAR, Sources, Javadoc, and POM of a Java Library

In this hands-on exercise, you will create a small Java library named **slugifier**, configure Maven to package the four required components for a JVM library: the main JAR, Sources JAR, Javadoc JAR, and POM. Then, you will install the artifact set into a separate local Maven repository, inspect the contents of each file, and verify against the Maven Repository Layout structure.

This is the publication preparation step. The exercise stops at the local repository, does not upload to Maven Central, and does not require a Central Portal token or signing key. Once the artifact set is valid, it can serve as the input for signing, checksum generation, and publishing in subsequent lessons.

## 1. Objectives and Expected Outcomes

After completing this exercise, you will be able to:

- Create a Java library with a defined GAV.
- Configure Maven Compiler Plugin to compile targeting Java 17.
- Create the main JAR from bytecode and resources.
- Attach a Sources JAR and Javadoc JAR to the same publication.
- Declare the POM metadata required for a public component.
- Run tests before packaging.
- Install the artifacts and POM into a clean local Maven repository.
- Inspect the file list, classifiers, and archive contents.

Expected results:

| Component | Filename |
| --- | --- |
| Main JAR | slugifier-1.0.0.jar |
| Sources JAR | slugifier-1.0.0-sources.jar |
| Javadoc JAR | slugifier-1.0.0-javadoc.jar |
| POM | slugifier-1.0.0.pom |

The three JARs are created in the target directory. The POM is the project's pom.xml file; Maven installs it alongside the JARs into the local repository when running install. Therefore, do not look for the POM inside target after the package command and conclude that Maven failed to generate the POM.

## 2. Environment Setup

You need:

- JDK 17 or compatible.
- Maven 3.9.x or the project's Maven Wrapper.
- A terminal with java, mvn, or mvnw commands.
- An optional Java IDE.

Check:

~~~bash
java -version
mvn -version
~~~

If the project already has a Maven Wrapper, prefer using the wrapper so all team members run the same Maven version:

~~~bash
./mvnw -version
~~~

On Windows PowerShell:

~~~powershell
.\mvnw.cmd -version
~~~

In subsequent examples, use ./mvnw on Linux/macOS and .\mvnw.cmd on Windows. If there is no wrapper yet, you can substitute mvn.

## 3. Creating the Project Structure

Create the slugifier-lab directory with the structure:

~~~text
slugifier-lab/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/
    │           └── example/
    │               └── training/
    │                   └── slugifier/
    │                       └── Slugifier.java
    └── test/
        └── java/
            └── com/
                └── example/
                    └── training/
                        └── slugifier/
                            └── SlugifierTest.java
~~~

The example uses groupId com.example.training. This is an illustrative namespace for the exercise, not for real publishing. When publishing for real, replace groupId with a verified namespace that your organization has the right to use.

Sample coordinate:

~~~text
groupId:    com.example.training
artifactId: slugifier
version:    1.0.0
packaging:  jar
~~~

Full GAV:

~~~text
com.example.training:slugifier:1.0.0
~~~

Version 1.0.0 is a release version. Do not add the -SNAPSHOT suffix in this exercise because the goal is to simulate a release artifact set.

## 4. Writing the Java Class to Package

Create the file src/main/java/com/example/training/slugifier/Slugifier.java:

~~~java
package com.example.training.slugifier;

import java.text.Normalizer;
import java.util.Locale;

/**
 * Converts human-readable text into lowercase URL-friendly slugs.
 *
 * <p>Accented Latin characters are normalized, groups of non-alphanumeric
 * characters become a single hyphen, and leading or trailing hyphens
 * are removed.</p>
 */
public final class Slugifier {

    private Slugifier() {
        // Utility class.
    }

    /**
     * Converts the supplied text into a URL-friendly slug.
     *
     * @param text text to normalize; must not be null
     * @return a lowercase slug containing ASCII letters, digits and hyphens
     * @throws IllegalArgumentException if text is null
     */
    public static String toSlug(String text) {
        if (text == null) {
            throw new IllegalArgumentException("text must not be null");
        }

        String normalized = Normalizer.normalize(text, Normalizer.Form.NFD)
                .replaceAll("\\p{M}+", "")
                .toLowerCase(Locale.ROOT)
                .replaceAll("[^a-z0-9]+", "-");

        if (normalized.startsWith("-")) {
            normalized = normalized.substring(1);
        }
        if (normalized.endsWith("-")) {
            normalized = normalized.substring(0, normalized.length() - 1);
        }

        return normalized;
    }
}
~~~

This class has one public API, toSlug. The Javadoc describes the class, parameter, return value, and exception. This is a good condition for practicing Javadoc JAR creation: consumers can read how to use the API instead of receiving an empty documentation archive.

## 5. Writing Unit Tests to Verify Behavior

Create the file src/test/java/com/example/training/slugifier/SlugifierTest.java:

~~~java
package com.example.training.slugifier;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class SlugifierTest {

    @Test
    void normalizesAccentsAndSeparators() {
        assertEquals("cafe-tea", Slugifier.toSlug("  Café & Tea  "));
    }

    @Test
    void removesLeadingAndTrailingSeparators() {
        assertEquals("release-notes-2", Slugifier.toSlug("--Release Notes 2--"));
    }

    @Test
    void returnsEmptyStringWhenNoLettersOrDigitsRemain() {
        assertEquals("", Slugifier.toSlug(" --- "));
    }

    @Test
    void rejectsNullInput() {
        assertThrows(IllegalArgumentException.class, () -> Slugifier.toSlug(null));
    }
}
~~~

Tests do not produce a separate JAR. Tests prove the source code works before packaging; Maven Surefire runs tests in the test lifecycle and reports results in target/surefire-reports.

## 6. Declaring the POM for the Library

Create pom.xml in the root directory:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.training</groupId>
    <artifactId>slugifier</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Slugifier</name>
    <description>A small Java library that converts text into URL-friendly slugs.</description>
    <url>https://github.com/example-training/slugifier</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
            <distribution>repo</distribution>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>example-training</id>
            <name>Example Training Team</name>
            <organization>Example Training</organization>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/example-training/slugifier.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/example-training/slugifier.git</developerConnection>
        <url>https://github.com/example-training/slugifier</url>
    </scm>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
                <version>3.4.0</version>
                <executions>
                    <execution>
                        <id>attach-sources</id>
                        <phase>package</phase>
                        <goals>
                            <goal>jar-no-fork</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.12.0</version>
                <executions>
                    <execution>
                        <id>attach-javadocs</id>
                        <phase>package</phase>
                        <goals>
                            <goal>jar</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The domains, team names, and metadata in the POM are illustrative data. Before publishing for real, replace them with your project's accurate information and a namespace you own.

### Role of Each Configuration

| Configuration | Effect |
| --- | --- |
| groupId, artifactId, version | Identifies the component by GAV |
| packaging jar | Selects the main artifact type as JAR |
| name, description, url | Helps users identify the project |
| licenses | Declares the usage license |
| developers | Records development team information |
| scm | Links the source code repository |
| maven.compiler.release | Selects the target Java release |
| maven-jar-plugin | Packages classes and resources into the main JAR |
| maven-source-plugin | Creates and attaches the Sources JAR |
| maven-javadoc-plugin | Creates and attaches the Javadoc JAR |
| maven-surefire-plugin | Runs unit tests |

With packaging jar, Maven already binds the JAR Plugin to the package lifecycle. Explicitly declaring versions keeps the build from depending on implicit plugin versions from the Maven environment.

The Source Plugin uses goal jar-no-fork to package source code and attach the sources classifier. The Javadoc Plugin uses goal jar to generate API documentation and attach the javadoc classifier. Both goals are bound to the package phase to run in the same packaging pass.

## 7. Building and Installing into a Dedicated Local Repository

In the directory containing pom.xml, run:

~~~bash
rm -rf .m2-lab
./mvnw -B -ntp -Dmaven.repo.local=.m2-lab clean install
~~~

On Windows PowerShell:

~~~powershell
Remove-Item -LiteralPath .m2-lab -Recurse -Force -ErrorAction SilentlyContinue
.\mvnw.cmd -B -ntp -Dmaven.repo.local=.m2-lab clean install
~~~

This command:

1. Deletes old build outputs in target.
2. Compiles main source code and test source code.
3. Runs unit tests with Surefire.
4. Packages the main JAR.
5. Creates the Sources JAR and Javadoc JAR.
6. Installs the POM and artifacts into the .m2-lab local repository.

The first run may take time to download plugins and dependencies. If the build fails at the Javadoc step, check the common errors section below before skipping the documentation goal.

### Results in target

After BUILD SUCCESS, inspect:

~~~text
target/
├── classes/
├── generated-sources/
├── surefire-reports/
├── apidocs/
├── slugifier-1.0.0.jar
├── slugifier-1.0.0-sources.jar
└── slugifier-1.0.0-javadoc.jar
~~~

Some directories depend on plugin versions and configuration. The three JARs named as above are the results to confirm.

### Results in the Local Maven Repository

The POM and three JARs are installed following Maven Repository Layout:

~~~text
.m2-lab/
└── com/
    └── example/
        └── training/
            └── slugifier/
                └── 1.0.0/
                    ├── slugifier-1.0.0.pom
                    ├── slugifier-1.0.0.jar
                    ├── slugifier-1.0.0-sources.jar
                    └── slugifier-1.0.0-javadoc.jar
~~~

Maven converts the groupId into subdirectories, followed by artifactId and version. The POM is stored alongside the JARs because it is the component's metadata.

## 8. Inspecting Each JAR

Use the jar tf command to view archive contents:

~~~bash
jar tf target/slugifier-1.0.0.jar
jar tf target/slugifier-1.0.0-sources.jar
jar tf target/slugifier-1.0.0-javadoc.jar
~~~

Expected contents:

| Archive | Expected Content |
| --- | --- |
| Main JAR | com/example/training/slugifier/Slugifier.class and archive metadata |
| Sources JAR | com/example/training/slugifier/Slugifier.java |
| Javadoc JAR | index.html, package summary, and API docs for Slugifier |

You can inspect the files directly in the local repository:

~~~bash
jar tf .m2-lab/com/example/training/slugifier/1.0.0/slugifier-1.0.0-sources.jar
jar tf .m2-lab/com/example/training/slugifier/1.0.0/slugifier-1.0.0-javadoc.jar
~~~

If you want to read the Javadoc content, open target/apidocs/index.html in a browser. The Javadoc JAR must contain documentation pages generated from source; simply having the JAR filename without the required HTML content is not a passing result.

## 9. Inspecting the Installed POM

Open:

~~~text
.m2-lab/com/example/training/slugifier/1.0.0/slugifier-1.0.0.pom
~~~

Verify the fields:

- groupId is com.example.training.
- artifactId is slugifier.
- version is 1.0.0.
- packaging is jar.
- Has name, description, and url.
- Has licenses, developers, and scm.
- JUnit dependency has scope test.
- No SNAPSHOT version or unintended placeholders.

You can view the effective POM with:

~~~bash
./mvnw -B help:effective-pom -Doutput=target/effective-pom.xml
~~~

The effective POM is the result of merging the current POM with parents, properties, profiles, and plugin configurations. It is useful for diagnosing build configuration; the file published as an artifact is still the project POM installed in the local repository, not the effective-pom.xml file.

## 10. Verifying Tests and Artifact Coordinates

Check test results:

~~~text
target/surefire-reports/
~~~

The expected result is four tests passing with no failures or errors. If tests do not run, check test class names, JUnit dependency, and Maven Surefire Plugin.

Verify artifact filenames against the GAV:

~~~text
groupId    = com.example.training
artifactId = slugifier
version    = 1.0.0
classifier = sources or javadoc (for the two supplementary JARs)
type       = jar
~~~

Classifiers distinguish variants of the same artifact:

- slugifier-1.0.0.jar is the main artifact.
- slugifier-1.0.0-sources.jar is the artifact with classifier sources.
- slugifier-1.0.0-javadoc.jar is the artifact with classifier javadoc.

All three files belong to one GAV. Do not bump the version or change the artifactId just to produce sources/Javadoc filenames.

## 11. Checking Against Maven Central Requirements

For components with packaging other than pom, Sonatype requires the main JAR to have corresponding JARs containing sources and Javadoc. The POM must have accurate coordinates and project metadata. Deployed files also need valid checksums under current requirements.

For this hands-on exercise, verify:

| Requirement | Evidence in Exercise |
| --- | --- |
| Valid GAV | POM and local repository path |
| POM metadata | name, description, url, license, developers, scm |
| Main artifact | slugifier-1.0.0.jar |
| Sources | slugifier-1.0.0-sources.jar |
| Javadoc | slugifier-1.0.0-javadoc.jar |
| Valid contents | jar tf and target/apidocs pages |
| Dependency metadata | JUnit dependency has only test scope |

This exercise does not yet generate OpenPGP signatures or checksum sidecars and does not upload to the Portal. Those are the next steps in the release process. Do not run deploy to test with a sample GAV or unverified namespace.

## 12. Extension: Creating the Same Publication with Gradle

If a project uses Gradle, the Java plugin can generate Sources JAR and Javadoc JAR via java.withSourcesJar() and java.withJavadocJar(). The Maven Publish Plugin outputs those components as a Maven publication.

Kotlin DSL example:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example.training"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "slugifier"
        }
    }

    repositories {
        maven {
            name = "staging"
            url = uri(layout.buildDirectory.dir("staging-repository").get().asFile)
        }
    }
}
~~~

Run:

~~~bash
./gradlew clean check publishAllPublicationsToStagingRepository
~~~

Check the task generated by Gradle matching the project's staging repository name. In the build/staging-repository directory, confirm there are a POM, main JAR, Sources JAR, and Javadoc JAR with the same GAV. The project's Gradle version catalog or plugin versions should be pinned according to build policy.

This extension only creates the publication in a local staging repository. Do not point to Maven Central in this exercise.

## 13. Common Errors and How to Fix Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| No main JAR | Packaging is not jar or compile/package failed | Check packaging, compiler output, and build errors before package |
| Main JAR exists but Sources JAR missing | Source Plugin not declared or execution did not run | Check maven-source-plugin and goal jar-no-fork in phase package |
| Missing Javadoc JAR | Javadoc Plugin not bound to lifecycle or Javadoc generation failed | Check javadoc:jar log, fix Javadoc errors, and re-run package |
| Javadoc reports character/encoding error | Source encoding not declared or file is not UTF-8 | Set project.build.sourceEncoding to UTF-8 and save sources in the right encoding |
| Javadoc has no API description | Missing Javadoc comments on public class/members | Add descriptions for class, method, param, return, and throws |
| Tests do not run | Wrong package/name, missing JUnit, or Surefire did not pick up tests | Check src/test/java, dependencies, and target/surefire-reports |
| POM does not appear in target | Confusing POM artifact with package output directory | Run install and check the POM in the local repository |
| POM missing metadata | license/developer/SCM/name/description/url not declared | Add POM metadata and rebuild/reinstall |
| Local repository still contains old version | Looking at ~/.m2 by mistake or build did not reinstall | Use a dedicated .m2-lab, delete the test local repo, and run install |
| JAR has wrong package path | Declared package does not match directory or source package | Compare package declaration with src/main/java |
| Version has SNAPSHOT suffix | POM uses a development version | Change to a release version only when preparing a release |

Do not handle Javadoc errors by removing the plugin from the build just to produce the main JAR. For library publications, Sources and Javadoc are components that must be verified separately.

## 14. Deliverables and Evaluation Rubric

Submit:

1. Complete pom.xml.
2. Slugifier.java and SlugifierTest.java.
3. File list in target.
4. File list in the .m2-lab local repository.
5. Results of the four unit tests.
6. jar tf output of the three JARs.
7. The POM installed in the local repository.

Suggested grading rubric:

| Criterion | Points |
| --- | ---: |
| Valid GAV and POM metadata | 20 |
| Main JAR contains valid classes/resources | 20 |
| Sources JAR has corresponding source code | 15 |
| Javadoc JAR has useful API documentation | 15 |
| Unit tests run and pass | 10 |
| POM installed following Maven Repository Layout | 10 |
| Accurately explains classifier roles and next steps before Central | 10 |
| **Total** | **100** |

Passing condition: POM, main JAR, Sources JAR, and Javadoc JAR are all present; tests pass; GAV of all four files is consistent.

## 15. Self-Check Questions

### Question 1

Why is having only slugifier-1.0.0.jar insufficient for a Java library preparing to publish to Maven Central?

**Answer:** A component with packaging jar must also provide corresponding Sources JAR and Javadoc JAR files so consumers can view source code and API documentation. The POM also needs proper metadata.

### Question 2

Why is the POM not located in target after the package command?

**Answer:** pom.xml is the project's POM artifact, not a JAR packaged into target. When running install or deploy, Maven installs/uploads the POM alongside the artifacts into the repository by GAV.

### Question 3

Do the sources and javadoc classifiers change the GAV?

**Answer:** No. They are variants attached to the same GAV, distinguished by classifier and filename.

### Question 4

If a Javadoc JAR is created but has no documentation pages for Slugifier, what should you check?

**Answer:** Check whether the source/Javadoc plugin picks up the right sources, whether the public API has Javadoc comments, and inspect the contents of target/apidocs before packaging.

### Question 5

Can you use groupId com.example.training to publish a real library?

**Answer:** You should not. This is an illustrative namespace. When publishing, groupId must belong to a registered/verified namespace that the organization has the right to use.

### Question 6

After creating all four components, can you conclude the release is PUBLISHED?

**Answer:** Not yet. This exercise only created and installed artifacts in a local repository. The Central process also requires checking POM/GAV, generating checksums, signing artifacts, uploading a bundle, validation, and publishing.

### Question 7

When changing source code after generating Sources JAR and Javadoc JAR, should you only replace the main JAR?

**Answer:** No. Re-run the build so all three JARs reflect the same source revision, recheck the POM, and regenerate the synchronized artifact set.

## Official References

- [Apache Maven JAR Plugin — Usage](https://maven.apache.org/plugins/maven-jar-plugin/usage) — how Maven creates the main JAR in the package phase.
- [Apache Maven Source Plugin — Usage](https://maven.apache.org/plugins/maven-source-plugin/usage.html) — creating Sources JAR and binding goal jar-no-fork to the lifecycle.
- [Apache Maven Javadoc Plugin — javadoc:jar](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html) — creating Javadoc JAR from Java source code.
- [Apache Maven Surefire Plugin — Usage](https://maven.apache.org/surefire/maven-surefire-plugin/usage.html) — running unit tests in the test phase.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/) — POM metadata, sources/Javadoc, and checksum requirements for components.

Plugin versions in the POM are examples pinned according to Apache Maven documentation at the time of writing. Before applying to a real project, check Maven/JDK compatibility and update versions through a reviewed change.
