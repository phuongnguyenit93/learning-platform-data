# Configuring group, artifactId, version, and POM Metadata When Publishing Artifacts with Gradle

## 1. Problem: a JAR file alone is not enough for others to use a library

When writing a Java library and running `./gradlew jar`, Gradle can produce `build/libs/my-library-1.2.3.jar`. However, for another project to declare the library via:

~~~groovy
dependencies {
    implementation 'org.example.academy:greeting-api:1.2.3'
}
~~~

you must **publish the artifact** to a repository in a format that Maven/Gradle understand. The repository needs to know **which module**, **which version**, **which artifact files**, and **what dependency information** belong together. For Maven-compatible repositories, the standard identifying triple is:

~~~text
groupId : artifactId : version
org.example.academy : greeting-api : 1.2.3
~~~

Alongside the JAR, a publication typically includes a **POM (Project Object Model)**: an XML file containing module identity, packaging type, dependencies, description, project URL, licenses, developers, and SCM details. When using Gradle, the **`maven-publish`** plugin allows generating and publishing these components.

This lesson belongs to the **Artifact Publishing** group of **Build Tool Gradle**, focusing specifically on **configuring `group`, `artifactId`, `version`, and POM metadata** in a Java/Groovy DSL project. The examples use Java 17 and the Gradle Wrapper, and include a hands-on section that **publishes to a local directory-based Maven repository**, requiring no Maven Central account or secrets.

After this lesson, you will be able to:

1. Distinguish `project.group`, `project.name`, and `project.version` from `MavenPublication.groupId`, `artifactId`, and `version`.
2. Predict the JAR filename, dependency coordinates, and Maven repository path after changing `artifactId`.
3. Configure `plugins { id 'java-library'; id 'maven-publish' }` and `from components.java`.
4. Write POM metadata including `name`, `description`, `url`, `licenses`, `developers`, and `scm`; know when additional metadata is needed.
5. Generate and inspect `pom-default.xml` before publishing; distinguish `publish`, `publishToMavenLocal`, and publishing to a named repository.
6. Understand how dependencies from `api`/`implementation`/`testImplementation` map to published metadata; understand the effect of `versionMapping`.
7. Manage release/SNAPSHOT versions, avoid overwriting releases, and protect credentials when publishing via CI.
8. Debug errors caused by wrong coordinates, missing POM dependencies, differing filenames, or consumers failing to resolve an artifact.

**Scope:** Gradle Maven Publish Plugin, not the legacy `maven` plugin and not uploading JARs manually over HTTP. Uses a modern Gradle version compatible with Java 17; task names and reports are taken from the Gradle Maven Publish Plugin.

## 2. Three Maven coordinates: groupId, artifactId, version

| Property | Example | Role | Notes |
| --- | --- | --- | --- |
| `groupId` | `org.example.academy` | Namespace to distinguish publisher/module family | Often resembles reverse domain, but not required to match Java package |
| `artifactId` | `greeting-api` | Module/artifact name within that namespace | May differ from project name and Java package name |
| `version` | `1.2.3` | Identifies a specific release or snapshot | Needs a release policy; avoid overwriting immutable versions |

A dependency coordinate:

~~~text
org.example.academy:greeting-api:1.2.3
          groupId       artifactId version
~~~

When published to a Maven repository, the Maven layout typically looks like:

~~~text
org/example/academy/greeting-api/1.2.3/
    greeting-api-1.2.3.pom
    greeting-api-1.2.3.jar
    greeting-api-1.2.3-sources.jar
    greeting-api-1.2.3-javadoc.jar
~~~

The `sources` and `javadoc` files appear only when the publication is configured to publish them. A modern Gradle publication can also generate **Gradle Module Metadata `.module`** and checksum files, depending on repository/metadata/settings. The layout above is the **logical Maven path**, not the `build/libs` output before publishing.

### 2.1. groupId is not the Java package name

You can set:

~~~text
groupId: org.example.academy
artifactId: greeting-api
Java package: org.example.academy.greeting
Main source: src/main/java/org/example/academy/greeting/Greeting.java
~~~

These names are related by team convention, but **Gradle does not require `groupId` to match the Java package**. Maven coordinates enable dependency resolution to locate the artifact; `package` determines class namespaces during Java compilation and runtime.

If `groupId` changes from `org.example.academy` to `org.example.tools`, the class `org.example.academy.greeting.Greeting` can still keep its old package. However, changing coordinates affects consumers and may require publication migration/relocation, so it should not be treated as a harmless rename.

### 2.2. artifactId is not the filename of the Gradle `jar` task

If `settings.gradle` has:

~~~groovy
rootProject.name = 'greeting-core'
~~~

and `build.gradle` has:

~~~groovy
group = 'org.example.academy'
version = '1.2.3'
~~~

then by convention the `jar` task typically creates:

~~~text
build/libs/greeting-core-1.2.3.jar
~~~

However, if `MavenPublication` configures:

~~~groovy
artifactId = 'greeting-api'
~~~

the artifact is **published** in the Maven repository under the name:

~~~text
greeting-api-1.2.3.jar
~~~

and the POM has `<artifactId>greeting-api</artifactId>`. Do not change `jar.archiveBaseName` just to change the published `artifactId`, unless you actually want to rename the **build output**. The two can legitimately differ.

### 2.3. version is part of the identity, not merely a marketing label

Versions `1.2.3` and `1.2.4` are two different module versions. Gradle users can request a specific one:

~~~groovy
dependencies {
    implementation 'org.example.academy:greeting-api:1.2.3'
}
~~~

A good release process has these properties:

- **The same release coordinate is never republished with different bytes.**
- The version increments whenever a new artifact is released, following SemVer or a published policy.
- The code tag/commit, changelog, JAR, POM, and published metadata all point to the same release decision.
- Versions like `1.2.4-SNAPSHOT` are for experimental builds; do not treat snapshots as immutable releases.
- Do not use `unspecified` or a random developer-machine version as a public release version.

## 3. Where does Gradle get the default identity?

According to the Maven Publish Plugin documentation, the defaults are:

| POM/publication | Default source |
| --- | --- |
| `groupId` | `project.group` |
| `artifactId` | `project.name` |
| `version` | `project.version` |

You can configure at the project level:

~~~groovy
group = 'org.example.academy'
version = '1.2.3'
~~~

and the project name typically comes from `settings.gradle`:

~~~groovy
rootProject.name = 'greeting-core'
~~~

If the publication uses:

~~~groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
}
~~~

without overriding identity, the publication defaults to:

~~~text
org.example.academy:greeting-core:1.2.3
~~~

If you want to publish as `greeting-api` without renaming the Gradle project:

~~~groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java

            groupId = 'org.example.academy'
            artifactId = 'greeting-api'
            version = '1.2.3'
        }
    }
}
~~~

**The snippet above is an isolated excerpt:** a real project needs `java` or `java-library` together with `maven-publish` applied to provide `components.java` and the `publishing` extension. A complete runnable `build.gradle` is shown in section 7.

### 3.1. Project name vs. publication name

In:

~~~groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            artifactId = 'greeting-api'
            from components.java
        }
    }
}
~~~

- `mavenJava` is the **publication name in Gradle**. It appears in task names like `generatePomFileForMavenJavaPublication`.
- `greeting-api` is the **published `artifactId`**. It appears in the POM, Maven repository path, and dependency coordinates.
- `greeting-core` can be the **Gradle project name**, used for task paths, default output artifact names, and various build models.

Do not write a dependency `implementation 'org.example.academy:mavenJava:1.2.3'` just because the publication is named `mavenJava`.

### 3.2. Use project values or override in the publication?

Both strategies are valid:

**Strategy A — default identity:** set `group` and `version` on the project, set `rootProject.name` to the desired `artifactId`; the publication only calls `from components.java`. Suitable for small, single-module, single-publication projects.

**Strategy B — override publication identity:** keep the project name reflecting the directory/build model, and set a separate `artifactId` for Maven consumers. Suitable when internal module names differ from published artifact names, or when a build has multiple publications.

Do not overuse overrides when the values are actually identical: keeping a single source of truth reduces the risk of version drift. If you do override, document the reason and test the POM's identity.

## 4. What is a POM and what information does it contain?

A POM is an XML file following the Apache Maven model. It describes a published module, helping Maven/Gradle consumers discover its identity, dependencies, and project-related information.

An **illustrative minimal POM**, not verbatim for every file Gradle generates:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.academy</groupId>
    <artifactId>greeting-api</artifactId>
    <version>1.2.3</version>
    <packaging>jar</packaging>
    <name>Greeting API</name>
    <description>Java 17 greetings library for the Gradle lesson.</description>
    <url>https://example.org/projects/greeting-api</url>
</project>
~~~

`example.org` is a **domain reserved for technical examples**; it does not represent a live repository or a verified external project. When actually publishing a library, the publisher must supply real website/SCM/owners/licenses and verify the POM's contents.

### 4.1. Identity vs. descriptive metadata

| POM element | Purpose |
| --- | --- |
| `modelVersion` | POM model version, usually `4.0.0` |
| `groupId`/`artifactId`/`version` | Coordinates for Maven/Gradle to locate the exact module |
| `packaging` | Primary artifact type such as `jar` or `pom` |
| `name` | Human-readable display name |
| `description` | Description of the library's purpose and scope |
| `url` | Official project/documentation homepage |
| `licenses` | Published license information |
| `developers` | People/teams responsible for development |
| `scm` | Source control URLs and connections |
| `dependencies` | Other modules that consumers may need |
| `dependencyManagement` | Manages versions of certain dependencies under the Maven model |
| `properties` | Metadata and variables used in the Maven ecosystem |

`pom.name` is **not** `artifactId`. Changing the display name "Greeting API" to "Greetings SDK" does not change the coordinates. Conversely, changing `artifactId` forces consumers to change their dependency declaration, regardless of whether `pom.name` stays the same.

### 4.2. What makes a good description?

A useful `description` concisely states:

- What problem the library solves.
- Who the target consumer is.
- Any key characteristic if applicable (e.g., Java 17 support).
- No unsubstantiated marketing claims.

For example, `'Small Java 17 library for normalized greeting messages.'` is clearer than `'Best ever Java library'`. Never put secrets or tokens into a POM: the POM is published to consumers and readable by anyone with read access to the repository.

### 4.3. License metadata must be honest

A POM may declare:

~~~groovy
pom {
    licenses {
        license {
            name = 'Apache License, Version 2.0'
            url = 'https://www.apache.org/licenses/LICENSE-2.0.txt'
            distribution = 'repo'
        }
    }
}
~~~

This is **valid Gradle syntax** for representing license metadata. However, **writing "Apache-2.0" in the POM does not grant legal rights by itself** and does not replace an actual license. Only declare metadata that matches the project's true owners and license files. When taking a demo library public, verify authorship rights and enter approved metadata; the example URLs used in this lesson are strictly for learning purposes.

## 5. Maven Publish Plugin and software components

Enable the plugins:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}
~~~

`java-library` adds `api`/`implementation` capabilities suited for libraries, along with `components.java` — a **software component** describing artifacts and dependency variants.

`maven-publish` creates the `publishing` extension:

~~~groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }

    repositories {
        maven {
            name = 'preview'
            url = layout.buildDirectory.dir('staging-repo')
        }
    }
}
~~~

There are two independent parts:

1. `publications`: **what to publish and how to identify it** (component, artifacts, POM).
2. `repositories`: **where to publish** (file Maven repo, private Nexus/Artifactory, Maven Central via an appropriate workflow).

`from components.java` tells Gradle which artifacts and dependency metadata belong to the Java component. If you omit that line and add no custom artifacts, the publication may end up containing only metadata/POM without the JAR you intended; this is a common configuration mistake.

### 5.1. `from components.java` vs. `artifact tasks.jar`

You can add a JAR via the `artifact` API, but using the standard software component lets Gradle publish dependency variants/scopes and supplementary artifacts such as sources/Javadoc as well. Thus, for a typical Java library, prefer:

~~~groovy
from components.java
~~~

over just:

~~~groovy
artifact tasks.jar
~~~

**The second snippet is for comparison**, not a full substitute for component metadata. A custom artifact publication may require configuring dependencies/variants according to its own goals.

### 5.2. Sources and Javadoc JARs

The Java plugin allows:

~~~groovy
java {
    withSourcesJar()
    withJavadocJar()
}
~~~

When publishing `components.java` with those variants, Gradle can create and publish:

~~~text
greeting-api-1.2.3.jar
greeting-api-1.2.3-sources.jar
greeting-api-1.2.3-javadoc.jar
greeting-api-1.2.3.pom
~~~

The names above are **artifact names in the Maven repository** when `artifactId` is `greeting-api`. In `build/libs`, files created by Java tasks may still carry the Gradle project's base name `greeting-core`.

`sourcesJar` helps IDEs display source code; `javadocJar` provides API documentation. They do not make the program run faster and do not bundle all transitive runtime dependencies.

## 6. Full POM metadata configuration in Groovy DSL

A publication can set metadata:

~~~groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java

            groupId = 'org.example.academy'
            artifactId = 'greeting-api'
            version = project.version.toString()

            pom {
                name = 'Greeting API'
                description = 'Small Java 17 greeting library for Gradle publishing.'
                url = 'https://example.org/projects/greeting-api'

                licenses {
                    license {
                        name = 'Apache License, Version 2.0'
                        url = 'https://www.apache.org/licenses/LICENSE-2.0.txt'
                        distribution = 'repo'
                    }
                }

                developers {
                    developer {
                        id = 'training-team'
                        name = 'Training Team'
                        email = 'training@example.org'
                    }
                }

                scm {
                    connection = 'scm:git:https://example.org/scm/greeting-api.git'
                    developerConnection = 'scm:git:ssh://git@example.org/scm/greeting-api.git'
                    url = 'https://example.org/scm/greeting-api'
                }
            }
        }
    }
}
~~~

This is a **publication snippet**, requiring `java-library`/`maven-publish` already applied. The URLs and email addresses in the `example.org` domain only illustrate formatting; they do not represent real repositories or teams. When publishing a real artifact, replace them with verified metadata and confirm the appropriate license.

### 6.1. Reading each metadata group

**`pom.name`** is the display name, not the `jar` task or Gradle project name.

**`pom.description`** is a descriptive summary for consumers and repository browsers; do not insert secrets or confidential internal details.

**`pom.url`** should point to the official project/documentation page accessible to the repository's audience.

**`licenses.license`** includes name/URL, and optionally distribution/comments; public repositories typically require license metadata consistent with the actual `LICENSE` file.

**`developers.developer`** holds ID/name/email, though you should not expose personal addresses when policy or consent does not permit it. A generic/team email may be appropriate if organization-approved.

**`scm.connection`** expresses a read-only source-control URL prefixed with `scm:git:...`. **`developerConnection`** is for developer access per SCM convention; **`scm.url`** is the browsable source page. If the project is private, URLs/metadata must match the private repository scope.

### 6.2. Other POM fields you may need

Gradle's `MavenPom` API also provides fields such as `inceptionYear`, `organization`, `issueManagement`, `properties`, `ciManagement`, and mailing list details when applicable. Do not force every small project to fill all of these; read the requirements of the target repository system.

An **example snippet added inside `pom { }`**:

~~~groovy
inceptionYear = '2026'

organization {
    name = 'Example Academy'
    url = 'https://example.org'
}

issueManagement {
    system = 'Issue Tracker'
    url = 'https://example.org/projects/greeting-api/issues'
}

properties = [
    'java.release': '17',
    'project.family': 'training'
]
~~~

These are educational values using an example domain. Do not fabricate placeholder metadata just to "fill the form" during a real publish; the publisher must provide accurate information.

### 6.3. When to use `pom.withXml`?

Gradle supports `pom.withXml { }` for low-level XML manipulation when you need an element not exposed by the standard DSL. However, this is an **advanced option**: it is easy to produce invalid POM schemas, duplicate tags, or metadata that diverges from Gradle Module Metadata.

If your goal is simply `name`, `description`, `licenses`, `developers`, `scm`, or `url`, use the typed DSL first. After any complex customization, run `generatePomFileForMavenJavaPublication`, inspect the XML, and test with an actual consumer.

## 7. Runnable demo: publishing a Java 17 library to a local Maven repository

The main hands-on exercise is **a complete Gradle project** requiring no remote publisher account. We intentionally use:

- Gradle project name: `greeting-core`.
- Project group: `org.example.academy`.
- Project version: `1.2.3`.
- Publication name: `mavenJava`.
- Publication artifactId: `greeting-api`.

This makes the difference between **project name**, **task/publication name**, and **published artifactId** unmistakable.

### 7.1. Directory structure

~~~text
greeting-core/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── main/
    │   └── java/
    │       └── org/example/academy/greeting/Greeting.java
    └── test/
        └── java/
            └── org/example/academy/greeting/GreetingTest.java
~~~

The four Wrapper files must be generated by Gradle, not empty files; they determine the project's Gradle distribution. JDK 17 must be detected by Gradle to run the Java toolchain. Maven Central is used to resolve JUnit if not already cached.

### 7.2. `settings.gradle`

~~~groovy
rootProject.name = 'greeting-core'
~~~

### 7.3. Complete `build.gradle`

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'org.example.academy'
version = '1.2.3'

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }

    withSourcesJar()
    withJavadocJar()
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

tasks.named('javadoc', Javadoc) {
    options.encoding = 'UTF-8'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java

            groupId = 'org.example.academy'
            artifactId = 'greeting-api'
            version = project.version.toString()

            pom {
                name = 'Greeting API'
                description = 'Simple Java 17 greetings library.'
                url = 'https://example.org/projects/greeting-api'

                licenses {
                    license {
                        name = 'Apache License, Version 2.0'
                        url = 'https://www.apache.org/licenses/LICENSE-2.0.txt'
                        distribution = 'repo'
                    }
                }

                developers {
                    developer {
                        id = 'training-team'
                        name = 'Training Team'
                        email = 'training@example.org'
                    }
                }

                scm {
                    connection = 'scm:git:https://example.org/scm/greeting-api.git'
                    developerConnection = 'scm:git:ssh://git@example.org/scm/greeting-api.git'
                    url = 'https://example.org/scm/greeting-api'
                }
            }
        }
    }

    repositories {
        maven {
            name = 'preview'
            url = layout.buildDirectory.dir('staging-repo')
        }
    }
}
~~~

This is the complete Groovy DSL file for the single-project example. `example.org` and the email there are values **reserved for illustrative examples**, not approved metadata for uploading to Maven Central. For production, update ownership, URLs, license, developers, and SCM accurately; never publish a real release under example identities.

Key points to observe:

1. **`java-library`** creates the Java component and the API/implementation model.
2. **`maven-publish`** creates the `publishing` extension and publish tasks.
3. **`group = ...`** and **`version = ...`** are project properties; the publication sets an explicit `groupId` and reads `version` from the project.
4. **`artifactId = 'greeting-api'`** intentionally differs from `rootProject.name`.
5. **`from components.java`** pulls artifact/dependency metadata from the Java component.
6. **`withSourcesJar()`/`withJavadocJar()`** add publication variants for sources/Javadoc.
7. **`pom { ... }`** declares semantic metadata for the Maven ecosystem.
8. **`repositories { maven { name = 'preview'; url = ... } }`** points to a file repository inside `build/staging-repo`, so the test publish sends no data to external servers.
9. JUnit test dependencies are test-scoped and do not become runtime dependencies of the public library.
10. There are no secrets, tokens, or usernames/passwords in the demo file.

### 7.4. `src/main/java/org/example/academy/greeting/Greeting.java`

~~~java
package org.example.academy.greeting;

/**
 * Produces small greeting messages.
 *
 * @since 1.2.3
 */
public final class Greeting {
    private Greeting() {
    }

    /**
     * Greets a name after trimming surrounding Unicode whitespace.
     *
     * @param rawName name to normalize, or null
     * @return a greeting line
     */
    public static String message(String rawName) {
        String name = rawName == null ? "" : rawName.strip();
        if (name.isEmpty()) {
            name = "bạn";
        }
        return "Xin chào, " + name + "!";
    }
}
~~~

This is Java 17 source compiling on JDK 17, using only the standard library. `String.strip()` has been available since Java 11. Because no Maven dependencies are used in the production library, the demo's POM will not list JUnit or Commons Lang inside the published `<dependencies>`.

### 7.5. `src/test/java/org/example/academy/greeting/GreetingTest.java`

~~~java
package org.example.academy.greeting;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void normalizesName() {
        assertEquals("Xin chào, Gradle!", Greeting.message(" Gradle "));
    }

    @Test
    void usesFallback() {
        assertEquals("Xin chào, bạn!", Greeting.message("   "));
    }

    @Test
    void acceptsNull() {
        assertEquals("Xin chào, bạn!", Greeting.message(null));
    }
}
~~~

This test uses JUnit Jupiter; `testImplementation` supplies the JUnit API and `testRuntimeOnly` supplies the Platform Launcher for the test runtime. `test` runs three `@Test` methods, but the published Java component's POM does not automatically push JUnit test dependencies to consumers.

### 7.6. Running tests and checking artifact output

From `greeting-core`:

~~~bash
./gradlew clean build
./gradlew test
./gradlew jar
~~~

PowerShell:

~~~powershell
.\gradlew.bat clean build
~~~

With the right Wrapper/JDK/repository, three tests pass and the primary files are created:

~~~text
build/libs/
    greeting-core-1.2.3.jar
    greeting-core-1.2.3-sources.jar
    greeting-core-1.2.3-javadoc.jar
~~~

`withSourcesJar()`/`withJavadocJar()` and Gradle running their corresponding tasks explain why there are three artifacts. The output name `greeting-core` follows the project/archive base name, **not yet the `greeting-api` coordinate name in the Maven repository**.

### 7.7. Generating the POM before publishing

Run:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

Gradle writes a POM file by convention at:

~~~text
build/publications/mavenJava/pom-default.xml
~~~

Open this file and look for:

~~~xml
<groupId>org.example.academy</groupId>
<artifactId>greeting-api</artifactId>
<version>1.2.3</version>
<name>Greeting API</name>
<description>Simple Java 17 greetings library.</description>
<url>https://example.org/projects/greeting-api</url>
~~~

This XML block is **an excerpt of the elements to inspect**, not a complete XML document to save in place of the Gradle-generated POM. The actual file also contains XML namespaces, `modelVersion`, `packaging`, `licenses`, `developers`, `scm`, and possibly metadata markers/structures depending on the Gradle version.

Important: the task name **`generatePomFileForMavenJavaPublication`** takes `mavenJava` from the **publication name**. It does not use `greeting-api` to form the task name.

### 7.8. Publishing to the local file Maven repository

After testing:

~~~bash
./gradlew publishMavenJavaPublicationToPreviewRepository
~~~

The task name follows the formula:

~~~text
publish + <PublicationName> + PublicationTo + <RepositoryName> + Repository
~~~

That is, `mavenJava` + `preview` yields `publishMavenJavaPublicationToPreviewRepository`. If you change the publication or repository name, the task name changes too; use `./gradlew tasks --all` to check the exact name.

Expected publish directory:

~~~text
build/staging-repo/
└── org/
    └── example/
        └── academy/
            └── greeting-api/
                └── 1.2.3/
                    ├── greeting-api-1.2.3.pom
                    ├── greeting-api-1.2.3.jar
                    ├── greeting-api-1.2.3-sources.jar
                    └── greeting-api-1.2.3-javadoc.jar
~~~

**This is the tree of primary artifact files**, without listing every checksum, `.module`, `maven-metadata.xml`, or other metadata that may be generated. The repo path is determined by converting dots in `groupId` to directory separators, followed by `artifactId` and `version`.

Having the JAR in `build/libs` named `greeting-core-1.2.3.jar` while the JAR in the Maven repository is named `greeting-api-1.2.3.jar` is **correct**: Gradle maps the published artifact to its Maven coordinate.

### 7.9. `publish` vs. `publishToMavenLocal`

With the configuration above:

~~~bash
./gradlew publish
~~~

publishes publications to **the declared `publishing.repositories`**, here only `preview`. When a build has multiple targets, `publish` can affect **every configured repository**; do not run it carelessly in CI with real credentials when you only want to test locally.

Meanwhile:

~~~bash
./gradlew publishToMavenLocal
~~~

publishes to the Maven local repository, typically:

~~~text
~/.m2/repository/org/example/academy/greeting-api/1.2.3/
~~~

`publishToMavenLocal` **does not require** adding `mavenLocal()` to `publishing.repositories`; it is a separate lifecycle task provided by the Maven Publish Plugin. Maven local is a developer-machine environment that can become stale or miss files; do not use it as an authoritative release repository for CI/production.

A consuming project using `repositories { mavenLocal() }` can resolve artifacts installed via `publishToMavenLocal`, but it should be used deliberately while understanding repository precedence when the same coordinates exist remotely. For better test isolation, publish to `build/staging-repo` and point the consumer directly at that folder.

## 8. Testing a consumer to verify exact coordinates

Having a POM is not enough: a smoke-test consumer should prove that dependencies resolve and code can use the JAR at its exact coordinates.

### 8.1. Gradle consumer example in a sibling directory

Suppose:

~~~text
workspace/
├── greeting-core/
│   └── build/staging-repo/
└── greeting-consumer/
    ├── settings.gradle
    ├── build.gradle
    └── src/main/java/demo/Consumer.java
~~~

`greeting-consumer/settings.gradle`:

~~~groovy
rootProject.name = 'greeting-consumer'
~~~

`greeting-consumer/build.gradle`:

~~~groovy
plugins {
    id 'application'
}

repositories {
    maven {
        url = uri('../greeting-core/build/staging-repo')
    }
}

dependencies {
    implementation 'org.example.academy:greeting-api:1.2.3'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Consumer'
}
~~~

`greeting-consumer/src/main/java/demo/Consumer.java`:

~~~java
package demo;

import org.example.academy.greeting.Greeting;

public final class Consumer {
    private Consumer() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message(" Gradle "));
    }
}
~~~

First publish the library in `greeting-core`, then from `greeting-consumer` run the **consumer's** Wrapper:

~~~bash
./gradlew run
~~~

Stdout printed by Java main:

~~~text
Xin chào, Gradle!
~~~

This is a **separate consumer demo**, runnable when the consumer also has a real Gradle Wrapper and the exact directory layout shown. The path `../greeting-core/build/staging-repo` is relative to the consumer project, not a remote URL. The `application` plugin in the consumer provides `run`; the publisher only uses `java-library` so it has no `run` task by default.

### 8.2. Testing with `javac`/`java` without a Gradle consumer

If `build/libs/greeting-core-1.2.3.jar` already exists in the publisher, create `demo-client/Main.java`:

~~~java
import org.example.academy.greeting.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message(" Java 17 "));
    }
}
~~~

From `greeting-core`, after `./gradlew jar`, Linux/macOS:

~~~bash
javac -encoding UTF-8 \
    -cp build/libs/greeting-core-1.2.3.jar \
    -d demo-client/out demo-client/Main.java

java -cp "demo-client/out:build/libs/greeting-core-1.2.3.jar" Main
~~~

Exact stdout:

~~~text
Xin chào, Java 17!
~~~

On Windows PowerShell, only the path separators and classpath separator differ:

~~~powershell
javac -encoding UTF-8 -cp build\libs\greeting-core-1.2.3.jar -d demo-client\out demo-client\Main.java
java -cp "demo-client\out;build\libs\greeting-core-1.2.3.jar" Main
~~~

`javac`/`java` do not check the POM because they read the JAR file directly; testing with the Gradle consumer in section 8.1 is what verifies **Maven coordinate + repository + metadata resolution**. The two approaches complement each other.

## 9. Reading POM dependencies: API, implementation, and test scope

A publication contains more than names and artifacts; with `from components.java`, Gradle also maps the Java component's dependency metadata. In particular, `java-library` distinguishes `api` from `implementation`:

| Gradle declaration | Role | Typical Maven POM mapping |
| --- | --- | --- |
| `api 'g:a:v'` | Public API dependency consumers need at compile time | `compile` scope |
| `implementation 'g:b:v'` | Internal dependency still needed at runtime | `runtime` scope |
| `compileOnly 'g:c:v'` | Needed to compile the publisher, not included at runtime by default | Not published as a runtime dependency by default |
| `runtimeOnly 'g:d:v'` | Needed only when running the library | `runtime` scope |
| `testImplementation 'g:e:v'` | Dependency for tests only | Not included in main Java publication |
| `testRuntimeOnly 'g:f:v'` | Dependency for test runtime only | Not included in main Java publication |

This is the **typical mapping of the Java Library component** when published as a Maven POM. Specific Gradle variants, platform constraints, and custom configurations may require inspecting actual output; a POM cannot represent every aspect of Gradle's variant-aware dependency model.

### 9.1. API vs. implementation example

An **excerpt** for a different library:

~~~groovy
dependencies {
    api 'org.apache.commons:commons-lang3:3.17.0'
    implementation 'org.slf4j:slf4j-api:2.0.17'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
}
~~~

If published with `from components.java`, the POM typically lists Commons Lang in `compile` scope and SLF4J in `runtime` scope. The JUnit test dependency does not become a runtime dependency for consumers.

These are **not dependencies of the `Greeting` demo**: the demo uses only the JDK standard library for its production API. Do not add libraries to the demo just to "have POM dependencies" if the code does not need them.

### 9.2. Published POM vs. Gradle Module Metadata

When publishing, Gradle can output both:

~~~text
greeting-api-1.2.3.pom
greeting-api-1.2.3.module
~~~

The POM is the format widely understood by Maven. **Gradle Module Metadata (GMM)** describes rich variants, attributes, capabilities, and version constraints in greater detail; Gradle consumers can prefer GMM when available.

Do not hand-edit the POM after publishing and expect `.module` to update automatically. If metadata and JAR contradict each other, consumers may resolve differently depending on the tool. Mapping Gradle rich versions/variants to a Maven POM can be **lossy**; Gradle may emit warnings when a feature cannot be fully represented in Maven.

### 9.3. Declared versions vs. resolved versions

By default, when publishing POM dependency versions, Gradle typically uses the **declared versions** from build declarations. For example:

~~~groovy
dependencies {
    api 'org.example:api:1.+'
}
~~~

This is a **conceptual excerpt**, not a real dependency in the demo; the `1.+` selector is dynamic and unsuitable for a stable public release POM without strict controls.

A publication can choose **resolved versions** via `versionMapping`:

~~~groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java

            versionMapping {
                usage('java-api') {
                    fromResolutionOf('runtimeClasspath')
                }
                usage('java-runtime') {
                    fromResolutionResult()
                }
            }
        }
    }
}
~~~

Meaning:

- `fromResolutionOf('runtimeClasspath')` uses resolved versions from that configuration to map API dependencies.
- `fromResolutionResult()` uses the resolution result of the corresponding default variant/usage.
- For a Java Library project, API dependencies typically map to Maven `compile`; implementation dependencies map to Maven `runtime`.

Combined with dependency locking and release reproducibility, resolved versions can be useful. However, do not apply `versionMapping` as a cure-all for POM issues: you must understand the resolved configurations, scopes, and consumer compatibility, and review the generated POM.

## 10. Version strategy: releases, snapshots, and stable identities

### 10.1. Semantic Versioning is a convention, not automatically checked by Gradle

Example:

~~~text
1.2.3   stable release
1.2.4   new patch
1.3.0   new minor
2.0.0   new major
1.2.4-SNAPSHOT   experimental build
~~~

Gradle does not automatically analyze Java APIs to verify you bumped the right major/minor/patch number. That is the team's release policy and should be verified with tests/ABI compatibility tools if desired.

**`version` is also a project property**; if modules use `group`/`version` at the root and multiple subprojects share a version, you must define which modules release together. Do not bump the root version casually if artifacts are released independently.

### 10.2. Separating snapshots and releases

A repository server typically enforces different policies for snapshots and releases. Illustratively, configuring the target repository based on version can look like:

~~~groovy
publishing {
    repositories {
        maven {
            name = 'preview'

            def releaseRepo =
                layout.buildDirectory.dir('staging-repo/releases')
            def snapshotRepo =
                layout.buildDirectory.dir('staging-repo/snapshots')

            url = version.toString().endsWith('-SNAPSHOT')
                ? snapshotRepo
                : releaseRepo
        }
    }
}
~~~

**This is an alternative repository configuration**—do not paste it alongside the demo's `publishing.repositories` block without deciding where to store outputs. It uses **local file repositories**, not real remote endpoints, to illustrate release/SNAPSHOT routing. In practice, snapshot/release URLs must come from a trusted provider and follow server policy.

### 10.3. Where should the version come from?

Valid strategies include:

- `version = '1.2.3'` in `build.gradle`, explicit and easy to review.
- `version=1.2.3` in `gradle.properties`, convenient when multiple modules follow a convention.
- A release plugin or CI versioning policy deriving the version from a tag/commit, while preventing unintended divergence between local and CI.
- Specifying a publication version different from the project version **only with a clear reason** and verifying the exact JAR/POM output.

Do not embed hostnames, local timestamps, or secrets into the version without a policy. For releases with fixed coordinates, prioritize reproducible builds and immutable artifacts.

### 10.4. Never republish a release with the same coordinates

Suppose a consumer has:

~~~groovy
implementation 'org.example.academy:greeting-api:1.2.3'
~~~

If you republish a different JAR under the same `1.2.3` coordinates, caches, metadata, and checksums/signatures on clients can become inconsistent. Release repositories should forbid overwrites. When fixing a bug, **bump the version** and publish a new release; for publicly released artifacts, never silently change bytes or POM.

## 11. Remote publishing: credentials and security

The demo above only publishes to **build/staging-repo**, needing no credentials. With Nexus/Artifactory or other services, a token or username/password is typically required.

Principles:

1. **Never commit secrets** in `build.gradle`, Git-tracked `gradle.properties`, or POM metadata.
2. CI uses a secret store; developers use environment variables or an external Gradle properties file with proper file permissions.
3. Grant tokens minimal publish scope, separating snapshot vs. release permissions.
4. Use HTTPS and verify repository ownership/namespace before uploading artifacts.
5. Do not print credentials into logs or stack traces; verify report/log settings.
6. Run remote publish only after tests, POM inspection, and signing/verification requirements pass.

A **separate remote publishing snippet** for reference, not part of the local demo:

~~~groovy
publishing {
    repositories {
        maven {
            name = 'internalReleases'
            url = uri(
                providers.gradleProperty('releaseRepositoryUrl').get()
            )

            credentials(PasswordCredentials) {
                username = providers.gradleProperty('releaseUser').orNull
                password = providers.gradleProperty('releasePassword').orNull
            }
        }
    }
}
~~~

It requires `releaseRepositoryUrl`, `releaseUser`, and `releasePassword` project properties to be provided **via a secure environment**. If absent, it fails; **this is an integration pattern**, not a runnable command for the local demo. Do not use `example.org` URLs as real remote targets.

Some Gradle repositories support automatic credentials resolution based on the repository name, such as `internalReleasesUsername`/`internalReleasesPassword` via Gradle properties when using the corresponding credential type. Pick one consistent mechanism and never hard-code secrets.

### 11.1. Maven Central requires more than just a POM

A public release may require namespace/ownership verification, license/SCM/developer metadata, signatures, artifact integrity checks, and the provider's staging/validation workflow. **`maven-publish` provides the core publishing capability, without automatically guaranteeing every Maven Central requirement is satisfied.** Review the current guidelines of the target service/portal before designing a production pipeline.

`signing` is a separate Gradle plugin if artifacts must be signed; do not confuse a signature with a checksum, and never store private signing keys in source control.

## 12. Multi-project build: shared group, distinct artifactId, planned versions

Suppose a repository looks like:

~~~text
platform/
├── settings.gradle
├── gradle.properties
├── build-logic/
├── greeting-api/
│   └── build.gradle
└── greeting-tools/
    └── build.gradle
~~~

`settings.gradle`:

~~~groovy
rootProject.name = 'platform'
include 'greeting-api', 'greeting-tools'
~~~

Two modules can share `groupId=org.example.academy` while having different artifactIds:

~~~text
org.example.academy:greeting-api:1.2.3
org.example.academy:greeting-tools:1.2.3
~~~

One way to manage configuration is a shared convention plugin: it applies `java-library`/`maven-publish`, standardizes POM metadata, and sets `artifactId` from the project name or a validated project-specific property.

**Do not blindly apply `maven-publish` to every project including the root aggregator or application/distribution-only modules.** Only publish modules that produce proper artifacts and metadata. If you change a module's `artifactId`, test consumers of that module.

### 12.1. Shared group and version without forcing a single release cycle

If modules always release together, `group`/`version` in shared config can work well. If modules release independently, each project needs its own version source, changelog, and tag; do not blindly apply the root version to every publication.

**Per-module snippet** example:

~~~groovy
group = 'org.example.academy'
version = '2.1.0'

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'greeting-tools'
        }
    }
}
~~~

This snippet requires the right plugins and component. Do not assume `project(':greeting-tools')` is equivalent to a Maven dependency: project dependencies operate on local project variants, whereas published dependencies require coordinates and a repository.

### 12.2. Changing artifactId requires a migration strategy

When changing from `org.example.academy:greeting-old:1.2.3` to `org.example.academy:greeting-api:2.0.0`, consumers must update coordinates. Maven has a **relocation POM** mechanism to announce old/new coordinates when a module moves. However:

- Relocation is only useful if the module remains semantically equivalent.
- It is unsuitable for explaining cases where an old artifact was split into two non-interchangeable artifacts.
- Repositories may still contain both old and new artifacts, causing duplicate classes if consumers keep both dependencies.
- You must review the relocation POM and test with a consumer, not merely rename the file in `build/libs`.

**Relocation is an advanced topic**; for the core goal of this lesson, remember that **`groupId`/`artifactId` are public coordinates**, and changing them is a compatibility-breaking change for the build ecosystem.

## 13. Pre-publication verification checklist

A practical checklist in order:

1. `./gradlew test` or `./gradlew check` — do source and test code pass?
2. `./gradlew jar` — does the artifact contain expected classes/resources?
3. `./gradlew generatePomFileForMavenJavaPublication` — does the POM have the right `groupId`/`artifactId`/`version`/`name`?
4. Open `build/publications/mavenJava/pom-default.xml` — are licenses, developers, SCM, URLs, and dependencies correct?
5. `./gradlew publishMavenJavaPublicationToPreviewRepository` — test publishing to a file repository.
6. Check the Maven repository path and filenames—do they match the coordinates?
7. Build a real consumer resolving `org.example.academy:greeting-api:1.2.3` from the preview repo.
8. Run consumer tests/compilation and inspect classes/packages/API.
9. For public releases: review checksums/signatures, metadata, Javadoc/sources, and license files.
10. Only after sufficient approvals, run the remote publish with write permissions.

### 13.1. Do not use `publish --dry-run` as proof of successful publishing

~~~bash
./gradlew publish --dry-run
~~~

`--dry-run` helps **inspect the planned task graph**, but does not send artifacts to the repository and does not verify repository credentials or server validation. To verify actual publishing behavior without touching a remote server, use an isolated **file Maven repository** as in the demo.

### 13.2. Do not commit generated artifacts as source code without a policy

`build/publications`, `build/libs`, and `build/staging-repo` are usually **generated build outputs** and should not be committed. What should be committed:

- `settings.gradle` and `build.gradle`/convention plugins.
- Gradle Wrapper files.
- Java source/test source and resource files.
- License file and intentionally managed release metadata.
- CI workflows and release documentation.

If an organization's repository has a specific policy for storing binary artifacts, follow that policy, but never copy a generated POM into source and hand-edit it into a second source of truth.

## 14. Common errors and diagnostics

| Symptom | Possible cause | Troubleshooting |
| --- | --- | --- |
| POM has artifactId `greeting-core` | `artifactId` not overridden; defaults to `project.name` | Set `artifactId = 'greeting-api'` in `MavenPublication` |
| `gradlew jar` succeeds but no POM | `jar` is not a publish task; `maven-publish` not applied | Apply plugin, define `MavenPublication`, run `generatePom` |
| `components.java` missing | `java`/`java-library` not applied to that project | Apply plugin to the published module |
| `MavenPublication` unrecognized | Missing `maven-publish` or wrong scope | Check `plugins { id 'maven-publish' }` |
| POM `groupId`/`version` is `unspecified` or wrong | Project `group`/`version` not configured/overridden | Set identity deliberately and inspect output |
| Build JAR name differs from published artifact filename | `artifactId` differs from project/archive base name | This can be valid; check Maven repo path |
| `generatePomFileForMavenJavaPublication` not found | Publication not named `mavenJava` or not created | Use `./gradlew tasks --all` to find actual task |
| `publishMavenJavaPublicationToPreviewRepository` not found | Different repo name/publication name | Check `publishing.repositories` and `publications` |
| `publish` puts no files in `~/.m2` | `publish` is not `publishToMavenLocal` | Use the right task or preview repo |
| Consumer cannot find module | Repo URL, `groupId`/`artifactId`/`version` mismatch | Check POM and directory layout |
| Consumer compile cannot find class | Java package/API differs from expected or JAR lacks class | Use `jar tf` and check imports |
| Consumer lacks runtime library | POM dependency metadata wrong/missing | Use `from components.java` and check scopes |
| JUnit appears as production dependency | Test scope/configuration modeled wrongly | Use `testImplementation`, check POM |
| POM contains placeholder links/example email | Demo metadata not replaced before public release | Fill real metadata, review ownership |
| POM license does not match `LICENSE` file | Copy-pasted metadata | Synchronize license and publishing rights |
| GitHub/SCM URL wrong | `pom.scm` does not match repository | Reviewer checks URL; never put credentials in URL |
| Gradle Module Metadata and POM differ | Rich variants/constraints map lossily | Check warnings, test Gradle and Maven consumers |
| Repo rejects overwrite | Release coordinates already exist, immutable policy | Bump version and release properly |
| `401`/`403` when publishing | Missing permissions/credentials or namespace ownership | Check secret store, IAM/publishing token |
| `--dry-run` succeeds but remote publish fails | Dry-run does not contact the server | Use a dedicated staging test/repo with proper permissions |
| Snapshot version sent to release repo | Repo URL/version routing wrong | Check `endsWith('-SNAPSHOT')` and server policy |
| Toolchain cannot find JDK 17 | JDK missing and resolver unconfigured | Install/configure JDK 17, check `./gradlew --version` |
| HTML/Javadoc JAR missing | `withJavadocJar()` not enabled or task failed | Check Java plugin/task setup |
| Publish succeeds but consumer sees stale artifact | Maven local/Gradle cache or repo precedence | Check coordinates, caches, and release immutability |

### 14.1. Question-driven debugging flow

~~~text
1. Which exact Gradle project am I publishing?
                     |
                     v
2. Are java-library/java and maven-publish applied?
                     |
                     v
3. Does MavenPublication have from components.java?
                     |
                     v
4. What are the final groupId / artifactId / version?
                     |
                     v
5. Does generatePomFile... produce the right POM?
                     |
                     v
6. Does the publish task target the right repository name?
                     |
                     v
7. Does the repo path contain artifact/POM/module at the right coordinates?
                     |
                     v
8. Does the consumer resolve from the right repository and version?
                     |
                     v
9. Verify API, dependencies, license/SCM, CI/signing policy
~~~

## 15. Practice exercises with answers

### Exercise A — inferring the default coordinates

`settings.gradle`:

~~~groovy
rootProject.name = 'core-strings'
~~~

`build.gradle`:

~~~groovy
group = 'org.example.academy'
version = '2.0.0'
~~~

If the publication only uses `from components.java` with no identity overrides, the default coordinate is **`org.example.academy:core-strings:2.0.0`**.

### Exercise B — is the publication name the artifactId?

Publication:

~~~groovy
mavenJava(MavenPublication) {
    from components.java
    artifactId = 'greeting-api'
}
~~~

`mavenJava` is the Gradle publication name and appears in the task `generatePomFileForMavenJavaPublication`. `greeting-api` is the published coordinate's `artifactId`. **They are not the same.**

### Exercise C — project JAR name vs. published JAR name

Project name `greeting-core`, version `1.2.3`, artifactId `greeting-api`. The file in `build/libs` is typically named `greeting-core-1.2.3.jar`, while the Maven repository stores `greeting-api-1.2.3.jar`. **This is a valid state.**

### Exercise D — does changing `pom.name` affect the dependency string?

No. If `pom.name` changes to "Greeting Java Library" while `groupId`/`artifactId`/`version` remain unchanged, consumers still declare `org.example.academy:greeting-api:1.2.3`.

### Exercise E — how to inspect the POM before publishing?

Run:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

Open `build/publications/mavenJava/pom-default.xml`. Verify identity, license, developer, SCM, and dependencies.

### Exercise F — does the POM include JUnit test dependencies?

In the demo, JUnit is declared via `testImplementation` and `testRuntimeOnly`. When publishing `components.java`, those dependencies **do not belong to the Java library's runtime API**, so they should not be published as production dependencies.

### Exercise G — does `publish` automatically push to Maven Local?

No. `publish` targets repositories defined in `publishing.repositories`. To publish to Maven Local, run `./gradlew publishToMavenLocal`. In the demo, `publish` writes to `build/staging-repo`.

### Exercise H — how should a release version change for a bug fix?

If `1.2.3` was published immutably and you fix a bug, publish a **new version** (for example `1.2.4`) instead of overwriting `1.2.3`. Update release tag, changelog, and validations per policy.

### Exercise I — when is `versionMapping` needed?

When you want to publish **resolved versions** instead of declared versions, such as with dependency locking or intentionally selected dynamic versions. You must inspect the generated POM and check compatibility rather than applying it unconditionally.

### Exercise J — how to verify the JAR's API without a Maven consumer?

Use `jar tf` to check `Greeting.class`, or compile a Java consumer with `javac -cp` and run with `java -cp` as in section 8.2. However, this **does not verify Maven metadata/repository resolution**; a Gradle consumer smoke test is still required.

### Exercise K — are POM licenses enough to prove publishing rights?

No. Metadata is only a declaration of the license. When publishing publicly, verify authorship, actual license text, third-party sources, and repository requirements.

### Exercise L — does changing `groupId` require refactoring Java packages?

Not necessarily. `groupId` is a publication coordinate; `package` is a Java class namespace. However, changing coordinates affects consumers and may require a relocation POM.

## 16. Checklist before merging publishing configuration

1. Are `group` and `version` set from the right source of truth?
2. Is the relationship between project name and Maven `artifactId` clear and free of confusion?
3. Does `MavenPublication` have `from components.java` for the Java library?
4. Are `groupId`, `artifactId`, and `version` in the generated POM accurate for the release?
5. Do `pom.name`, `description`, and `url` describe the library accurately?
6. Does `licenses` match the actual license and `LICENSE` file?
7. Are `developers`/`scm` approved real details, not illustrative URLs/emails when going public?
8. Do `api`/`implementation`/`testImplementation` map properly for consumers?
9. If `versionMapping` is used, have resolved versions in the POM been reviewed?
10. Are sources/Javadoc artifacts present as required by the repository?
11. Was `generatePomFileForMavenJavaPublication` run and the actual POM file inspected?
12. Was `publishMavenJavaPublicationToPreviewRepository` tested against a safe file repository?
13. Does a consumer resolve the exact coordinates and run the API?
14. Does the release repository enforce immutability and separate snapshots/releases if needed?
15. Are remote credentials/signing keys stored in a secret store, never committed or logged?
16. Does CI publish remotely only after tests, metadata checks, and approvals complete?

## 17. Official references

- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `MavenPublication`, identity defaults/overrides, POM DSL, publish tasks, Maven Local, `versionMapping`.
- [Gradle — Publishing a Project as Module](https://docs.gradle.org/current/userguide/publishing_setup.html): defining what/where/how to publish.
- [Gradle — MavenPublication API](https://docs.gradle.org/current/javadoc/org/gradle/api/publish/maven/MavenPublication.html): `groupId`/`artifactId`/`version`, `from` component, artifacts, and POM.
- [Gradle — MavenPom API](https://docs.gradle.org/current/dsl/org.gradle.api.publish.maven.MavenPom.html): descriptive metadata and POM customization.
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): `.module` and limitations of mapping to Maven POM.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation` and consumer dependency semantics.
- [Gradle — Publishing Customization](https://docs.gradle.org/current/userguide/publishing_customization.html): adding/removing artifacts and variants when publishing.
- [Gradle — Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): signing artifacts per release policy.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `project` structure, metadata, and dependency scopes.
- [Semantic Versioning 2.0.0](https://semver.org/): major/minor/patch conventions when a team adopts SemVer.
