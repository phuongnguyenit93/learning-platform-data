# Convention Plugins for Java, Testing, Quality, and Publishing in Gradle

## 1. Problem: build logic copied across multiple modules

A Java system typically has multiple subprojects: shared libraries, APIs, CLIs, applications, and internal tools. If every module duplicates configurations for **Java toolchain**, **JUnit 5**, **Checkstyle**, **JaCoCo**, and **maven-publish**, subtle discrepancies appear:

- Module A compiles with Java 17 while module B still uses an old `sourceCompatibility`.
- One module runs JUnit Jupiter while another forgets **useJUnitPlatform()**.
- One module generates JUnit XML for CI to read while another only prints console logs.
- Module A checks coverage while module B does not wire the verification task into **check**.
- Some projects use Checkstyle 10.x while others use different configurations or versions.
- Every module accidentally applies **maven-publish**, including applications that do not need to publish libraries.
- When changing JDK/quality gate policy, the team must edit dozens of `build.gradle` files.
- Root **allprojects {} / subprojects {}** blocks can cross-configure projects, making the build hard to understand and hurting scalability.

The solution is packaging **Gradle conventions** into named, well-scoped **convention plugins**. Each module declares the set of conventions it wants to use, rather than waiting for the root build script to mutate the module's behavior from the outside.

This lesson belongs to the **Shared Build Logic** group, with the topic **"Convention Plugins for Java, Testing, Quality, and Publishing"**.

After this lesson, you will be able to:

1. Distinguish script plugins, precompiled script plugins, binary plugins, and convention plugins.
2. Organize build logic in **build-logic** as an included build instead of duplicating `build.gradle`.
3. Register **Groovy DSL precompiled script plugins** using **groovy-gradle-plugin** and apply them by plugin IDs.
4. Design a layer for Java 17 conventions, one for JUnit 5, one for Checkstyle/JaCoCo, and one for Maven publication.
5. Compose convention plugins **together** without applying publishing to every project.
6. Properly manage boundaries between main-build repositories and included-build repositories.
7. Use **tasks.named** and **configureEach** to keep configuration lazy and avoid eager task realization.
8. Wire **test → JaCoCo report → verification** and distinguish HTML/XML reports from quality gates.
9. Set up **publication solely on Java libraries**, producing the JAR, sources JAR, Javadoc JAR, and POM.
10. Run a Java 17 lab with **:core** and **:app**, verifying via Gradle Wrapper and `javac`/`java` with exact stdout.
11. Understand why version catalogs/root configurations are not automatically inherited into `build-logic`.
12. Evolve the architecture to binary plugins, plugin tests, CI, and release signing when needed.

## 2. What is a convention plugin?

A convention plugin is a Gradle plugin holding **default settings/build rules** for a type of project. It can:

- Apply core plugins such as **java**, **java-library**, **checkstyle**, **jacoco**, and **maven-publish**.
- Configure the Java toolchain and compiler options.
- Add dependencies in the right scopes, such as **testImplementation**.
- Configure **Test** tasks and JUnit XML/HTML reports.
- Set up Checkstyle and JaCoCo verification rules.
- Create publications, attach sources/Javadoc artifacts, and configure publishing destinations.
- Register new tasks or apply other convention plugins.
- Expose an extension for modules to override configuration values when needed.

The word "convention" emphasizes **a shared policy applied intentionally**. Such a plugin does not have to be a class implementing `Plugin<Project>`; a precompiled script plugin is already a valid plugin.

For example, instead of repeating across five modules:

~~~groovy
plugins {
    id 'java-library'
    id 'checkstyle'
    id 'jacoco'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
~~~

each module only needs:

~~~groovy
plugins {
    id 'team.java-quality'
}
~~~

**Prerequisite:** Plugin ID **team.java-quality** must be provided by **build-logic** or a plugin repository. It is not a built-in core Gradle plugin that works just by writing its name.

### 2.1. Conventions are not `apply-from` scripts

An older approach is:

~~~groovy
apply from: rootProject.file('gradle/common-java.gradle')
~~~

An **apply from** script plugin can reuse a small snippet of configuration, but does not offer the full model of plugin IDs, plugin resolution/classpath, testing/publishing, and structured encapsulation of precompiled/binary plugins. Once policies become important and widely used, convention plugins provide a clearer model.

### 2.2. Conventions vs core plugins

**java-library** is a built-in Gradle plugin that adds Java API/runtime variants and tasks. **team.java-publish** is a plugin **written by the project team**, applying/configuring core plugins to achieve organization-standard behavior.

Do not replace the Java plugin by manually registering dozens of tasks. **Compose existing plugins** so Gradle continues to understand task inputs/outputs, variants, lifecycles, and dependency graphs.

## 3. Three ways to write custom plugins

| Type | Where written | How used | Best suited for |
| --- | --- | --- | --- |
| **Script plugin** | A Gradle script file | **apply from:** | Experiments/small local scripts |
| **Precompiled script plugin** | **src/main/groovy/*.gradle** or **src/main/kotlin/*.gradle.kts** | **plugins { id '...' }** | Concise conventions repeated across modules |
| **Binary plugin** | Java/Groovy/Kotlin class implementing **Plugin<Project>** | Plugin ID registered via **java-gradle-plugin** | Complex logic, typed APIs/extensions, wide testing/distribution |
| **Convention plugin** | A precompiled or binary plugin | Plugin ID describing policy | Java/test/quality/publish conventions |

This classification is by role: a convention plugin **is not a fourth mutually exclusive category from binary plugins**. A binary plugin can also be a convention plugin if its job is configuring other plugins.

### 3.1. Groovy DSL and Kotlin DSL

If the codebase uses **build.gradle**, you can create Groovy precompiled scripts:

~~~text
build-logic/src/main/groovy/team.java-base.gradle
build-logic/src/main/groovy/team.java-tests.gradle
~~~

If using **build.gradle.kts**, the common pattern is:

~~~text
build-logic/src/main/kotlin/team.java-base.gradle.kts
build-logic/src/main/kotlin/team.java-tests.gradle.kts
~~~

Groovy source builds use **groovy-gradle-plugin**; Kotlin DSL source builds use **kotlin-dsl**. The runnable examples in this article standardize on **Groovy DSL** to avoid mixing syntax between both DSLs. Later sections cover conversion notes when needed.

### 3.2. Plugin ID from filename

File:

~~~text
build-logic/src/main/groovy/team.java-tests.gradle
~~~

produces plugin ID:

~~~groovy
plugins {
    id 'team.java-tests'
}
~~~

If you add a package declaration or change the plugin directory/package, ID derivation changes per Gradle plugin source conventions. In this lab, we **do not declare a package in precompiled scripts**, so the plugin ID is simply the filename without the **.gradle** suffix.

## 4. Why have a `build-logic` included build?

Gradle supports two common locations for shared build logic:

1. **buildSrc/**: a special directory auto-detected by Gradle, compiled, and placed on build-script classpaths automatically.
2. **build-logic/**: an independent Gradle build added in root settings via **includeBuild**.

For projects with many modules and conventions that may evolve independently, current Gradle Best Practices favor a **build-logic included build**. It has its own settings/build, is easy to test, and establishes clearer boundaries than `buildSrc`. That does not mean `buildSrc` is "wrong": `buildSrc` remains simple and reasonable for small experiments.

### 4.1. Visualizing the relationship

~~~text
convention-lab/                main Gradle build
├── settings.gradle
├── core/                      subproject :core
│   └── build.gradle
├── app/                       subproject :app
│   └── build.gradle
└── build-logic/               included Gradle build
    ├── settings.gradle
    ├── build.gradle
    └── src/main/groovy/
        ├── team.java-base.gradle
        ├── team.java-tests.gradle
        ├── team.java-quality.gradle
        └── team.java-publish.gradle
~~~

**:core** and **:app** are subprojects of the main build. **build-logic** is an **independent included build**, not a **:build-logic** project dependency of production code.

Do not use:

~~~groovy
dependencies {
    implementation project(':build-logic')
}
~~~

to put convention plugins on the application classpath. Build logic executes when **Gradle configures the build**, not when the JVM runs the Java application. Those are two different classpaths.

### 4.2. Including in settings

A standard pattern:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}
~~~

makes `build-logic`'s plugins available to **plugins {}**. An included build providing project plugins can also be included via top-level **includeBuild('build-logic')** in settings. This lab uses **pluginManagement.includeBuild** to emphasize early plugin resolution; plugins applied in settings itself must follow the `pluginManagement` lifecycle.

### 4.3. `build-logic` has its own settings

File:

~~~groovy
// build-logic/settings.gradle
rootProject.name = 'build-logic'
~~~

identifies the root project of the included build. It **does not automatically inherit** dependency repositories, version catalogs, plugins, or build script configuration from the main build's settings. Any shared pieces must be explicitly designed/declared.

## 5. Designing convention plugins in layers

Never build a single "mega-conventions" plugin that applies everything. A CLI app may need Java, JUnit, Checkstyle, and JaCoCo, yet **not Maven publication**; a library additionally needs **java-library** and **maven-publish**.

The lab defines four plugins:

| Plugin ID | Applies/configures | Who uses it? |
| --- | --- | --- |
| **team.java-base** | `java`, Java 17 toolchain, UTF-8, `--release 17` | Every Java module |
| **team.java-tests** | `team.java-base`, JUnit Jupiter, test tasks/reports | Every Java module with tests |
| **team.java-quality** | `team.java-tests`, Checkstyle, JaCoCo, coverage verification | Modules requiring quality gates |
| **team.java-publish** | `team.java-quality`, `java-library`, `maven-publish`, sources/Javadoc, local staging | Only libraries that need publishing |

This forms a graph:

~~~text
team.java-publish
  ├── team.java-quality
  │    ├── team.java-tests
  │    │    └── team.java-base
  │    │         └── java
  │    ├── checkstyle
  │    └── jacoco
  ├── java-library
  └── maven-publish

:core
  └── team.java-publish

:app
  ├── application
  └── team.java-quality
~~~

From this:

- **:core** is a Java library with JUnit, Checkstyle, JaCoCo, and publication.
- **:app** is a Java application with JUnit, Checkstyle, JaCoCo, and **no publication**.
- **Each project declares its own plugin policy** in `build.gradle`; root does not need **subprojects {}** silently applying plugins.
- Core/Java plugins may be applied indirectly multiple times; Gradle handles plugin application idempotently without creating two separate Java plugin instances.

### 5.1. Conventions are defaults; modules can specialize

A module can add:

~~~groovy
dependencies {
    implementation project(':core')
}
~~~

without editing the convention plugin. Conventions should hold **shared policies**, while business dependencies and entry points belong in each module.

### 5.2. Do not force every plugin onto every module

A Java library does not need the **application** plugin just to build. A CLI app does not need **maven-publish** when it only runs/packages a distribution. An integration-test-only module can use a different plugin and separate quality gates. Splitting plugins by responsibility keeps the system extensible and lowers task counts.

## 6. Complete lab: two Java 17 modules with `build-logic`

We build the **convention-lab** project with:

- **:core** — a Java library providing a greeting and published to a test Maven repository in the module's own **build/staging-repo**.
- **:app** — a Java application using **project(':core')**.
- **build-logic** — four Groovy DSL precompiled convention plugins.
- **JUnit 5** — two test methods in `core`, two test methods in `app`.
- **Checkstyle** — checks import rules via an XML config at the root and generates reports.
- **JaCoCo** — creates HTML/XML coverage reports and enforces a simple, adjustable coverage gate.
- **maven-publish** — `:core`'s publication includes the JAR, sources JAR, Javadoc JAR, POM, and Gradle metadata (per Gradle publish behavior).
- **Java 17** — with standalone `javac`/`java` commands verifying product code.

### 6.1. Full directory structure

~~~text
convention-lab/
├── settings.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── config/
│   └── checkstyle/
│       └── checkstyle.xml
├── build-logic/
│   ├── settings.gradle
│   ├── build.gradle
│   └── src/main/groovy/
│       ├── team.java-base.gradle
│       ├── team.java-tests.gradle
│       ├── team.java-quality.gradle
│       └── team.java-publish.gradle
├── core/
│   ├── build.gradle
│   ├── src/main/java/org/example/core/Messages.java
│   └── src/test/java/org/example/core/MessagesTest.java
└── app/
    ├── build.gradle
    ├── src/main/java/org/example/app/Main.java
    └── src/test/java/org/example/app/MainTest.java
~~~

The **Wrapper** is generated once with a compatible Gradle CLI and committed to the repository. Running the lab requires JDK 17, a compatible Gradle Wrapper, and access to Maven Central/a mirror hosting JUnit, Checkstyle, and JaCoCo dependencies. A modern Gradle 9.x suits the APIs shown; when upgrading versions, check release notes and plugin compatibility.

### 6.2. Root `settings.gradle`

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral()
    }
}

rootProject.name = 'convention-lab'
include 'core', 'app'
~~~

Explanation:

1. **pluginManagement.includeBuild('build-logic')** makes plugin IDs in `build-logic` available to subprojects.
2. **dependencyResolutionManagement** manages where JUnit/Checkstyle/JaCoCo libraries are resolved for the main build.
3. **FAIL_ON_PROJECT_REPOS** prevents individual projects from arbitrarily adding repositories, supporting dependency provenance governance.
4. **include 'core', 'app'** creates two subprojects in the **main build**, not included builds for business code.
5. No **subprojects {}** or **allprojects {}** needed to apply conventions.

If your organization uses an internal Maven mirror, replace **mavenCentral()** with the approved repository and authentication/trust policy. Never disable TLS verification to work around proxy errors.

### 6.3. `build-logic/settings.gradle`

~~~groovy
rootProject.name = 'build-logic'
~~~

This is a separate Gradle settings file. It does not automatically inherit the main build's root **dependencyResolutionManagement**.

### 6.4. `build-logic/build.gradle`

~~~groovy
plugins {
    id 'groovy-gradle-plugin'
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}
~~~

**groovy-gradle-plugin** turns **src/main/groovy/*.gradle** files into precompiled script plugins.

- For **core plugins** such as `java`, `jacoco`, `checkstyle`, and `maven-publish`, the lab does not need to declare a third-party plugin implementation dependency.
- If a precompiled plugin wants to apply an **external community plugin**, you must declare the plugin implementation artifact on **`build-logic`**'s classpath, rather than only referencing an unavailable plugin ID.
- **repositories** here serves `build-logic`; it does not become the main application's repositories.
- Do not use the app's **application dependencies** to supply `build-logic`'s classpath.

### 6.5. Plugin 1: `team.java-base.gradle`

Create **build-logic/src/main/groovy/team.java-base.gradle**:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release.set(17)
}
~~~

This plugin is **standalone** once `build-logic` is included. It:

- Applies the core **java** plugin.
- Selects Java toolchain version **17**.
- Sets UTF-8 encoding so Java code with Unicode stays consistent across dev machines/CI.
- Uses **options.release.set(17)** on the Java compiler to constrain API/classfile compatibility to Java 17.
- Uses **configureEach** instead of **tasks.withType(...).all** or eager **getByName**.

**Toolchain** selects the compiler/JDK when Gradle provisioning permits. **--release** constrains Java API/classfile target; a runtime dependency JAR built with newer bytecode can still fail when executed on Java 17. Control dependency versions and test on the target JDK.

### 6.6. Plugin 2: `team.java-tests.gradle`

Create **build-logic/src/main/groovy/team.java-tests.gradle**:

~~~groovy
plugins {
    id 'team.java-base'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()

    reports {
        html.required = true
        junitXml.required = true
    }

    testLogging {
        events 'failed', 'skipped'
    }
}
~~~

This plugin **composes** Java conventions with JUnit 5. Every consumer applying **team.java-tests** receives:

- JUnit Jupiter test API/engine on **testImplementation**.
- JUnit Platform Launcher on **testRuntimeOnly**.
- **useJUnitPlatform()** on every **Test** task, including Test tasks registered later.
- HTML and JUnit XML reports enabled.
- Only `failed`/`skipped` events logged so console output is not flooded.

**Do not put JUnit in `implementation`** since production apps normally do not need JUnit test libraries. **testRuntimeOnly** also stays out of the production JAR under the Java source sets model.

### 6.7. Plugin 3: `team.java-quality.gradle`

Create **build-logic/src/main/groovy/team.java-quality.gradle**:

~~~groovy
plugins {
    id 'team.java-tests'
    id 'checkstyle'
    id 'jacoco'
}

checkstyle {
    toolVersion = '10.24.0'
    configFile = file("$rootDir/config/checkstyle/checkstyle.xml")
    maxWarnings = 0
}

jacoco {
    toolVersion = '0.8.13'
}

tasks.named('test') {
    finalizedBy(tasks.named('jacocoTestReport'))
}

tasks.named('jacocoTestReport') {
    dependsOn(tasks.named('test'))

    reports {
        xml.required = true
        html.required = true
    }
}

tasks.named('jacocoTestCoverageVerification') {
    dependsOn(tasks.named('test'))

    violationRules {
        rule {
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.20
            }
        }
    }
}

tasks.named('check') {
    dependsOn(tasks.named('jacocoTestCoverageVerification'))
}
~~~

**Detailed explanation:**

1. Applies **team.java-tests**, thereby inheriting the Java 17 + JUnit setup.
2. **checkstyle** creates **checkstyleMain** and **checkstyleTest**, enforcing code quality via XML rules.
3. **jacoco** instruments the Test JVM to record coverage execution data and creates **jacocoTestReport**/**jacocoTestCoverageVerification**.
4. **configFile** points to the XML file at **rootDir/config/checkstyle/**. This is an **intentional convention**: modules in the main build share one policy file. If taking the plugin to another build, bundle/configure the corresponding policy resource.
5. **maxWarnings = 0** ensures warnings can also fail `check` (the Checkstyle plugin's default error count is enforced too).
6. **test.finalizedBy(jacocoTestReport)** schedules report generation after the test task whenever possible.
7. **jacocoTestReport.dependsOn(test)** ensures `test` runs before the report; the JaCoCo plugin does not enforce this dependency by default.
8. **jacocoTestCoverageVerification.dependsOn(test)** ensures execution data exists before checking coverage.
9. **check.dependsOn(jacocoTestCoverageVerification)** adds coverage verification to the quality lifecycle. By default, Gradle does **not** attach coverage verification to **check**.
10. The **0.20** threshold is intentionally low so the lab runs reliably while `Main` and private constructors remain untested — **not a recommended quality threshold for production**. In real projects, set sensible limits per module/metric and track trends.

**About finalizers:** **finalizedBy** schedules the report after `test` even if tests fail in many situations, but a report cannot produce missing data if compilation/configuration failed before `Test` ran. CI should still archive existing reports using an `always` condition where appropriate.

### 6.8. Checkstyle XML at root

Create **config/checkstyle/checkstyle.xml**:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <property name="charset" value="UTF-8"/>

    <module name="TreeWalker">
        <module name="AvoidStarImport"/>
    </module>
</module>
~~~

This ruleset is **illustrative and executable**: it forbids wildcard imports. Checkstyle can use the standard packaged/resolved DTD per tool behavior without creating exceptions that disable security to read an HTTP file. This XML file does not represent a full organizational code style policy.

The lab's Java files use explicit imports; there is no **import org.example.*;**, so the expected Checkstyle result is zero **AvoidStarImport** violations. To test the quality gate, temporarily add a wildcard import on an experimental branch, observe the failure, and revert it.

### 6.9. Plugin 4: `team.java-publish.gradle`

Create **build-logic/src/main/groovy/team.java-publish.gradle**:

~~~groovy
plugins {
    id 'team.java-quality'
    id 'java-library'
    id 'maven-publish'
}

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java

            pom {
                name = project.name
                description = 'Java library from convention-lab'
            }
        }
    }

    repositories {
        maven {
            name = 'localStaging'
            url = uri(
                layout.buildDirectory.dir('staging-repo')
                    .get().asFile)
        }
    }
}
~~~

This is a **library publication convention**, not applied to **:app**.

- **java-library** provides API/runtime outgoing variants and **components.java**.
- **withSourcesJar** produces the sources archive.
- **withJavadocJar** produces the Javadoc archive.
- **maven-publish** provides the **publishing** extension and `MavenPublication`.
- **mavenJava** is the publication name defined in the plugin; every library applying the plugin gets that publication.
- **from components.java** pulls the Java component/variants instead of manually gathering **build/classes** via a `Copy` task.
- **localStaging** points to each consumer project's own **build/staging-repo**, **not publishing to Maven Central**.
- **pom.name** comes from the module name, while `description` is a lab value; in real projects, provide an extension/configuration so each module sets accurate license, developers, and SCM URL metadata.

**Publication does not automatically constitute an official release.** Pushing to Maven Central or a corporate repo requires credentials, legal metadata, artifact signing, repository policies, and release governance.

### 6.10. `core/build.gradle`

Create **core/build.gradle**:

~~~groovy
plugins {
    id 'team.java-publish'
}

group = 'org.example'
version = '1.0.0'
~~~

This file is very short, yet **:core** receives full Java 17, test, quality, and Maven publishing conventions through the plugin graph. **group/version** are module-identifying data and should not be hard-coded for all modules inside a convention if libraries have independent release versions.

The main Java artifact of `:core` will have Maven coordinate:

~~~text
org.example:core:1.0.0
~~~

because the root module directory/project name is **core**. If you customize `artifactId` or `groupId` in the publication, update examples to match the actual publication.

### 6.11. `app/build.gradle`

Create **app/build.gradle**:

~~~groovy
plugins {
    id 'application'
    id 'team.java-quality'
}

dependencies {
    implementation project(':core')
}

application {
    mainClass = 'org.example.app.Main'
}
~~~

Note:

- **application** provides **run**, **installDist**, **distZip**, **distTar**, and Java app conventions.
- **team.java-quality** brings Java 17, JUnit 5, Checkstyle, and JaCoCo.
- **implementation project(':core')** is an intra-multi-project-build dependency.
- **app does not apply `team.java-publish`**, so it does not receive the lab's `MavenPublication`.
- `app` gets the **java** plugin via both `application` and the convention; Gradle handles plugin application idempotently.
- No need to redeclare JUnit version, Checkstyle, or JaCoCo in `:app`.

### 6.12. `core/src/main/java/org/example/core/Messages.java`

~~~java
package org.example.core;

/**
 * Shared greetings used in the Gradle lab.
 */
public final class Messages {
    private Messages() {
    }

    public static String hello(String rawName) {
        if (rawName == null || rawName.isBlank()) {
            throw new IllegalArgumentException(
                    "name must not be blank");
        }
        return "Xin chào, " + rawName.strip() + "!";
    }
}
~~~

The method uses **String.isBlank()** and **String.strip()**, fitting Java 17. No Apache Commons or external runtime dependency is needed. Javadoc here helps **javadocJar** produce proper HTML docs.

### 6.13. `core/src/test/java/org/example/core/MessagesTest.java`

~~~java
package org.example.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class MessagesTest {
    @Test
    void trimsName() {
        assertEquals(
                "Xin chào, Gradle!",
                Messages.hello("  Gradle  "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
                IllegalArgumentException.class,
                () -> Messages.hello("   "));
    }
}
~~~

**Two JUnit Jupiter test methods** are expected to pass. No wildcard imports; the XML Checkstyle rule for this project is expected to pass.

### 6.14. `app/src/main/java/org/example/app/Main.java`

~~~java
package org.example.app;

import org.example.core.Messages;

/**
 * Java CLI demonstrating usage of the core library.
 */
public final class Main {
    private Main() {
    }

    public static String render(String name) {
        return "APP=" + Messages.hello(name);
    }

    public static void main(String[] args) {
        System.out.println(render("  Gradle  "));
    }
}
~~~

**Exact stdout from Java Main:**

~~~text
APP=Xin chào, Gradle!
~~~

### 6.15. `app/src/test/java/org/example/app/MainTest.java`

~~~java
package org.example.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class MainTest {
    @Test
    void rendersMessage() {
        assertEquals(
                "APP=Xin chào, Gradle!",
                Main.render("Gradle"));
    }

    @Test
    void rejectsInvalidInput() {
        assertThrows(
                IllegalArgumentException.class,
                () -> Main.render(" "));
    }
}
~~~

**Two test methods** are expected to pass. Across both subprojects there are **four JUnit test methods** in a normal run.

### 6.16. Why is this lab considered runnable?

- All file paths match Java packages.
- Root settings includes **core** and **app** as two subprojects.
- **build-logic** has settings, a build script, and valid **src/main/groovy** precompiled script sources.
- Plugin IDs are derived from filenames and applied via **plugins {}**.
- Core Gradle plugins are configured through the precompiled scripts.
- The main build has a repository for JUnit/Checkstyle/JaCoCo dependencies; `build-logic` has its own repository for plugin build logic.
- Java 17 source code uses only the JDK standard library.
- JUnit 5 API/engine + Launcher are declared in the proper scopes.
- A real Checkstyle config exists under root **config/checkstyle**.
- **:core** has a Maven publication; **:app** is not forced to publish.
- Every code fence for each file in the lab contains real file contents to create; there are no dummy classes or non-existent "example" Maven dependencies.

## 7. Running the lab with the Gradle Wrapper

### 7.1. Linux/macOS

From the **convention-lab/** root:

~~~bash
./gradlew --version
./gradlew projects
./gradlew tasks --all

./gradlew :core:compileJava
./gradlew :app:compileJava
./gradlew :core:test :app:test
./gradlew :core:check :app:check

./gradlew :core:jacocoTestReport
./gradlew :app:jacocoTestReport
./gradlew :core:checkstyleMain :app:checkstyleMain

./gradlew :app:run
~~~

Stdout from **:app:run**:

~~~text
APP=Xin chào, Gradle!
~~~

Gradle may print task status, deprecation warnings, and daemon messages; the block above is only **the exact stdout of Java Main**, not the entire console log.

### 7.2. Windows PowerShell

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat tasks --all
.\gradlew.bat :core:test :app:test
.\gradlew.bat :core:check :app:check
.\gradlew.bat :app:run
~~~

**Unicode stdout:** Windows consoles may render Vietnamese characters differently depending on code page/terminal/JDK encoding. Java string literals and test assertions remain valid Unicode text when files are saved as UTF-8 and compiler encoding is UTF-8. When comparing stdout directly in scripts, use a UTF-8 console or appropriate decoding.

### 7.3. Maven publication local staging

For `:core` only:

~~~bash
./gradlew :core:publishMavenJavaPublicationToLocalStagingRepository
~~~

Files can appear under:

~~~text
core/build/staging-repo/
└── org/example/core/1.0.0/
    ├── core-1.0.0.jar
    ├── core-1.0.0-sources.jar
    ├── core-1.0.0-javadoc.jar
    ├── core-1.0.0.pom
    └── core-1.0.0.module
~~~

This is the **expected layout**. Gradle/repositories may generate additional checksum/metadata files. **`:core`'s publication is not OpenPGP-signed**, because the lab does not apply the Signing plugin; that is an extension step in section 16.

There is no **app/build/staging-repo** from `team.java-publish` because `:app` does not apply the publishing convention. If `:app` has publication tasks from another plugin or outside configuration, that is a separate scope to investigate.

### 7.4. Distinguishing key commands

| Command | Meaning |
| --- | --- |
| **:core:compileJava** | Compiles the library's Java 17 classes |
| **:app:compileJava** | Compiles the app, pulling `:core` output via project dependency |
| **:core:test** | Runs `core`'s two test methods |
| **:app:test** | Runs `app`'s two test methods |
| **:core:check** | Runs Test, Checkstyle, and coverage verification per conventions |
| **:app:check** | Same quality lifecycle, without publishing |
| **:app:run** | Runs the Java app with `runtimeClasspath` |
| **:core:jar** | Builds `:core`'s thin JAR |
| **:core:sourcesJar** | Builds the sources archive |
| **:core:javadocJar** | Builds the documentation archive |
| **:core:publish...LocalStagingRepository** | Publishes `:core`'s Maven publication to local staging |
| **:app:installDist** | Builds the Java app's distribution |
| **:app:distZip** | Builds the app's ZIP distribution |
| **:core:dependencies** | Views `:core`'s dependency graph |
| **:app:dependencies** | Views `:app`'s dependency graph |

Do not treat **check** as synonymous with **publish**. Quality checks verify code; publishing releases artifacts to a repository. In CI, publish only after quality gates succeed.

## 8. Using `javac`/`java` to verify Java 17 sources independently

The lab's production code needs neither JUnit nor Gradle to compile. On Linux/macOS, from the root:

~~~bash
mkdir -p out

javac --release 17 -encoding UTF-8 -d out \
  core/src/main/java/org/example/core/Messages.java \
  app/src/main/java/org/example/app/Main.java

java -cp out org.example.app.Main
~~~

**Exact stdout:**

~~~text
APP=Xin chào, Gradle!
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null

javac --release 17 -encoding UTF-8 -d out core\src\main\java\org\example\core\Messages.java app\src\main\java\org\example\app\Main.java

java -cp out org.example.app.Main
~~~

This **javac** command compiles the library and app Java classes together into an `out` directory. It verifies source code and Java 17 API compatibility.

**It does not verify the convention plugins**, JUnit 5 test execution, Checkstyle, JaCoCo, `MavenPublication`, or Gradle plugin resolution. To verify those, run the real Gradle Wrapper and inspect reports/artifacts.

## 9. Inspecting test and quality outputs

### 9.1. JUnit HTML/XML

After running:

~~~bash
./gradlew :core:test :app:test
~~~

by convention, you will typically find:

~~~text
core/build/reports/tests/test/index.html
core/build/test-results/test/TEST-org.example.core.MessagesTest.xml

app/build/reports/tests/test/index.html
app/build/test-results/test/TEST-org.example.app.MainTest.xml
~~~

**These paths follow Java plugin conventions**; if `outputLocation` was customized in the project, inspect the actual path. The XML contains actual generated test/failure/skip counts; do not claim measured counts from a run solely by counting the four `@Test` methods written in the lab.

### 9.2. Checkstyle

After **:core:checkstyleMain**, the Checkstyle plugin places reports under the corresponding module's **build/reports/checkstyle/**; filenames are normally **main.html** and **main.xml** depending on version/config.

Checkstyle validates sources using the **AvoidStarImport** rule. If you temporarily put:

~~~java
import static org.junit.jupiter.api.Assertions.*;
~~~

into a test class on an experimental branch, **checkstyleTest** can report a violation. This is an **intentional violation snippet**, not part of the runnable lab. Revert it after observing the gate.

### 9.3. JaCoCo

After **:core:jacocoTestReport** or **:app:jacocoTestReport**, by convention:

~~~text
core/build/reports/jacoco/test/html/index.html
core/build/reports/jacoco/test/jacocoTestReport.xml

app/build/reports/jacoco/test/html/index.html
app/build/reports/jacoco/test/jacocoTestReport.xml
~~~

The XML filename can vary by Gradle/reporting output conventions; check **jacocoTestReport** task outputs on the actual Wrapper. **jacocoTestCoverageVerification** checks the threshold; it is not the HTML report itself.

**Coverage is not test pass rate.** Passing tests can still miss the `main` method, error branches, or edge cases. Four passing JUnit tests in the lab do not imply 100% coverage.

### 9.4. Archiving artifacts and metrics

A CI job should archive:

- JUnit XML per Test task.
- HTML per Test task.
- Checkstyle XML/HTML.
- JaCoCo XML/HTML.
- Task failures and the Gradle version.
- Maven staging artifacts when they are deliverables of the job.

Do not upload **the entire Gradle user home or workspace** just to "be sure you have evidence," as it may contain tokens, large caches, or sensitive data.

## 10. Why should convention plugins be composable?

### 10.1. One plugin, clear responsibility

If **team.java-quality** also included **publishing {...}**, every application applying the quality policy would receive publish tasks and might be prompted for publishing credentials.

Conversely, if you only wrote **team.java-publish** without including Java/test/quality conventions, libraries would have to apply multiple plugins manually in an error-prone order.

A balanced design:

- **Base:** Java toolchain/compiler.
- **Tests:** JUnit/test reports.
- **Quality:** Checkstyle/JaCoCo.
- **Publish:** Maven publication for libraries.
- **Application:** application plugin + quality, optionally adding **team.java-app** when multiple similar apps exist.

### 10.2. Opt-in policy instead of root configuration

Looking at:

~~~groovy
plugins {
    id 'team.java-publish'
}
~~~

a reviewer knows `:core` will have a publication. Looking at:

~~~groovy
plugins {
    id 'application'
    id 'team.java-quality'
}
~~~

they know `:app` has an executable application and quality checks, without a Maven publication in this lab.

Compared to root:

~~~groovy
subprojects {
    apply plugin: 'maven-publish'
}
~~~

module-level opt-in configuration is clearer and reduces cross-dependencies. The **subprojects** snippet above is an **illustrative anti-pattern**, not lab code.

### 10.3. Do not abuse inheritance

When convention plugin A depends on B, decide whether it should actually **apply B** or merely configure B if the module has already applied it. For instance, a testing plugin can apply **java** because every `Test` task needs the Java plugin model. However, a publishing plugin should not force itself onto a module that only wants Java utilities.

For optional policies, a binary/script plugin can use:

~~~groovy
pluginManager.withPlugin('java') {
    // Configure specifically when the Java plugin has been applied.
}
~~~

**This is a Groovy snippet in project plugin scope**; fill in actual logic when used. **pluginManager.withPlugin** is useful to react when another plugin is present without forcing every module to apply it.

## 11. Task configuration avoidance and the Provider API

Convention plugins run during the **configuration phase**. If every plugin calls **tasks.getByName**, **tasks.all**, or reads unavailable outputs, Gradle can realize tasks eagerly, slowing down large builds and hurting the configuration cache.

### 11.1. Prefer `named` and `configureEach`

Do:

~~~groovy
tasks.named('test') {
    useJUnitPlatform()
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

Less suitable in large builds:

~~~groovy
tasks.getByName('test').useJUnitPlatform()

tasks.withType(JavaCompile).all {
    options.encoding = 'UTF-8'
}
~~~

The latter two can trigger eager realization/configuration. With large module sets, choose lazy APIs so Gradle only configures tasks when needed.

### 11.2. Tasks created later

**tasks.withType(Test).configureEach** shines when the JVM Test Suite plugin or another convention registers **integrationTest** later: JUnit/report configuration still applies to that `Test`-typed task.

However, **team.java-quality** in the lab wires **jacocoTestReport** and coverage verification specifically to the default **test** task. It **does not automatically merge coverage from every `integrationTest` task**. For aggregated coverage, create a new `JacocoReport`/verification task and feed `executionData` from the relevant `Test` tasks.

### 11.3. Do not resolve dependencies during plugin configuration

Wrong:

~~~groovy
def jars = configurations.runtimeClasspath.files
~~~

if executed directly during the configuration phase. That can force Gradle to resolve dependencies eagerly, slowing down builds and breaking configuration cache compatibility.

Instead, if a task needs files, wire a **ConfigurableFileCollection** or `Provider` to task inputs and let Gradle resolve at task execution time. Never copy cache files manually or force all modules to resolve `runtimeClasspath` just to register a convention plugin.

### 11.4. Do not arbitrarily capture `Project` references in task actions

For custom tasks, avoid **doLast { println project.someMutableValue }** or reading the `Project` model during execution if you want configuration cache and isolated projects to work. Create a task type with **@Input**/**@Output...** annotations and `Property`/`Provider` inputs, using values wired during configuration.

A convention plugin can register **tasks.register(...)** lazily; the plugin should not perform file I/O during configuration just to produce a report.

## 12. Version catalogs, plugin dependencies, and build isolation

### 12.1. The main build catalog is not automatically visible in `build-logic`

If the root main build has:

~~~text
gradle/libs.versions.toml
~~~

and module code uses **libs.junit.jupiter**, **build-logic** is a separate included build, so it **does not automatically share the same catalog**.

You can define a separate catalog in **build-logic/settings.gradle**, or import the shared TOML via the `versionCatalogs` API with the right path; either way, that must be declared explicitly in `build-logic`'s settings, as it does not happen automatically.

### 12.2. Simple approach for the lab

The lab pins JUnit Jupiter/Platform versions directly inside **team.java-tests.gradle**:

~~~groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}
~~~

This keeps the example runnable without a separate catalog. In production, manage versions via a catalog/platform/convention extension or proper release process to prevent version drift across root/main/`build-logic`.

### 12.3. External plugins must be on `build-logic`'s classpath

Suppose a team wants to add a community plugin like SpotBugs or Spotless to a precompiled script plugin. You cannot simply write:

~~~groovy
plugins {
    id 'some.community.plugin'
}
~~~

without ensuring the plugin implementation resolves in **build-logic**. In a precompiled script plugin, external plugins normally must be an **implementation dependency of the plugin build**; the version goes in the artifact coordinates there, while the plugin ID goes in the script applying the plugin.

This is an **illustrative snippet**, not a real plugin ID for the lab. When adding a real community plugin, read that plugin's documentation to find the artifact/plugin ID/version compatibility with Gradle and the JDK. Avoid hard-coding fake versions or duplicating plugin versions across places.

### 12.4. Plugin repositories vs library repositories

- **pluginManagement.repositories** resolves plugin markers and plugin dependencies during settings/plugins evaluation.
- **dependencyResolutionManagement.repositories** resolves application/test/quality libraries for the main build.
- **build-logic.repositories** resolves dependencies needed to compile and run the plugin code itself.
- **publishing.repositories** is where publication outputs are uploaded, not where JUnit libraries come from.

Do not try to fix a **Plugin not found** error by adding Maven Central to **app.repositories**, because plugin resolution happens in a different scope.

## 13. How should the Checkstyle policy be maintained?

A convention plugin can enforce Checkstyle across every Java module, yet the **ruleset** still needs to reflect the real product:

- Rules for imports, naming, whitespace, or maintainability.
- Exclusions for generated sources.
- Policies for test sources if different from production sources.
- Compatible Java language level and Checkstyle tool version.
- Reviewed suppression files, without disabling all rules.
- How violations are reported on CI and steps to remediate them.
- Rules on whether errors/warnings should fail the build.

### 13.1. Current lab configuration

The lab enables only **AvoidStarImport** so learners see the flow:

~~~text
Java source
   |
   v
checkstyleMain / checkstyleTest
   |
   v
config/checkstyle/checkstyle.xml
   |
   v
XML + HTML report / build failure on violation
~~~

With the policy file at the root, every module using **team.java-quality** reads the same config. This is a valid choice for a multi-project build. If you want to carry the plugin across multiple **independent builds**, you can:

1. Package the ruleset XML inside `build-logic` resources/JAR.
2. Give the plugin a **checkstyleConfigFile** extension so consumers choose it.
3. Use a versioned shared policy artifact.
4. Provide separate convention plugins for test/generated sources.
5. Never hard-code a developer's local filesystem path.

### 13.2. Generated code

If Gradle generates Java sources from OpenAPI/Protobuf/annotation processing, applying strict style rules to generated files can cause failures developers cannot directly fix. Place generated sources in proper source sets/task outputs and configure clear **Checkstyle exclusions/suppressions**.

Do not disable Checkstyle project-wide just because of one generated Java directory; configure scopes/filters properly.

## 14. Understanding the JaCoCo quality gate properly

### 14.1. Report and verification are two distinct tasks

- **jacocoTestReport** generates HTML/XML/CSV depending on enabled reports.
- **jacocoTestCoverageVerification** compares execution data against rules and can fail the build.
- **test** produces execution data via the JaCoCo agent when configured for the `Test` task.
- **check** does not depend on coverage verification by default; the lab explicitly added that dependency.

The lines:

~~~groovy
tasks.named('check') {
    dependsOn(tasks.named('jacocoTestCoverageVerification'))
}
~~~

are what ensure **./gradlew :core:check** runs the convention plugin's coverage rule.

### 14.2. Passing tests do not guarantee sufficient coverage

For example, if there is only one test for the greeting method, the `main` method is never called. Tests can still pass while certain instructions/lines remain uncovered.

Conversely, one can write low-quality tests that execute many lines to boost coverage without meaningful assertions. Coverage is only **one supporting metric**, not a substitute for test scenario quality, mutation testing, or risk-based testing.

### 14.3. Per-module thresholds

The **minimum=0.20** level in the lab keeps the example stable; in practice you can set:

- Higher line coverage for library business logic than app bootstrap code.
- Branch coverage for validation code.
- Sensible exclusions for generated code and entry points.
- Different thresholds by migration phase.
- Separate reporting for integration/end-to-end suites vs unit tests.
- Quality gates that ratchet up gradually from historical baselines.

Do not pick an arbitrary percentage and claim it proves quality for every module.

### 14.4. When there are multiple Test tasks

If a project has **integrationTest** in addition to **test**, **jacocoTestReport** alone usually attaches to the default `test` task and does not automatically include all suites. An advanced plugin can create an aggregated **JacocoReport** with **executionData** from the various `Test` tasks and corresponding Java source sets, taking care to:

- **dependsOn** the `Test` tasks to produce data before reporting.
- Use `Provider`/`FileCollection` properly instead of resolving too early.
- Avoid counting stale execution data after source edits.
- Not confuse multi-project aggregate reports with multi-suite reports within a single project.

## 15. What decisions does a Maven publishing convention need?

### 15.1. Only libraries have publications

In the lab, **:core** has:

~~~groovy
plugins {
    id 'team.java-publish'
}
~~~

so it creates a `MavenPublication`. **:app** does not apply this plugin, so running app/test does not create a JAR publication per policy.

This design works well when modules have distinct roles: `api-client`, `data-model` libraries, `test-fixtures`, CLI, demo app.

### 15.2. Maven component and dependency metadata

**from components.java** guarantees the publication is built from the Java component with accurate metadata/variants, unlike manually copying a JAR via a task and publishing an anonymous file.

When **java-library** is applied, Gradle Java consumers can benefit from **api** and **implementation** scopes publishing clean API/runtime dependency graphs. A publication is not merely "one JAR file," because **POM** and **Gradle Module Metadata** affect how consumers resolve dependencies.

### 15.3. Sources/Javadoc artifacts

**withSourcesJar()/withJavadocJar()** produce additional artifacts useful for IDEs and documentation. If Java code has Javadoc doclint errors, **javadocJar** may fail even when production JAR compilation passes. That is a quality issue to fix, not a reason to delete the docs convention when release policies require documentation.

### 15.4. Local staging vs Maven Local

In the lab:

~~~groovy
repositories {
    maven {
        name = 'localStaging'
        url = uri(
            layout.buildDirectory.dir('staging-repo')
                .get().asFile)
    }
}
~~~

places artifacts into **core/build/staging-repo** following Maven directory layout when the corresponding publish task runs.

**publishToMavenLocal** writes to the user's **~/.m2/repository** and does not use the declared `localStaging` repository; those are two different targets.

**publish** can create multiple repository upload tasks if you declare multiple destinations. Do not confuse **build** with **publish**.

### 15.5. Where do release signing and credentials live?

The lab provides no secrets and does not publish publicly. When upgrading to a release pipeline:

- Repository credentials come from a CI secret manager/Gradle credentials `Provider`, never hard-coded.
- Signing keys/passphrases live outside source; you can use Gradle's **signing** plugin.
- Signing conventions apply only to publication/release modules requiring signatures.
- Release jobs run after `test`/`check` and verify publication/signature outputs.
- CI tag/branch protection and approvals play an essential role.
- Never grant repository write tokens or signing private keys to untrusted PR builds.

A publish convention **should not automatically publish** artifacts merely by being applied. Tasks must be invoked deliberately, and release permissions managed outside Gradle code.

## 16. Extension example: optional signing convention

This is a **supplementary example, not part of the four runnable plugins in the lab**. In a real project you can create a separate plugin **team.java-signing**:

~~~groovy
plugins {
    id 'team.java-publish'
    id 'signing'
}

def isRelease =
        !version.toString().endsWith('-SNAPSHOT')

signing {
    required = isRelease

    def key = providers.gradleProperty('signingKey').orNull
    def passphrase =
            providers.gradleProperty('signingPassword').orNull

    if (key != null && !key.isBlank()) {
        useInMemoryPgpKeys(key, passphrase)
    }

    sign publishing.publications.mavenJava
}
~~~

**Use only after** the project establishes a release version policy and provisions an OpenPGP private key via a secret manager. Gradle can read **ORG_GRADLE_PROJECT_signingKey** and **ORG_GRADLE_PROJECT_signingPassword**, but never print keys to Gradle logs.

**Important note:** The example plugin evaluates **isRelease** from **project.version** when the plugin is applied. In the lab, a module might set **version = '1.0.0'** after **plugins {}**; if you put the snippet above verbatim into a plugin without designing configuration timing, **isRelease** could see the default **unspecified** version, leading to the wrong policy. In production, pass the version via settings/`gradle.properties` before the plugin runs, or use a `Provider`/extension and configure signing at the proper lifecycle point. Do not copy this snippet into the lab and claim a release gate is guaranteed.

A safer release approach is having CI **require** signature artifacts and use trusted release parameters, rather than relying solely on an `if` evaluated too early.

## 17. CI for conventions: run checks first, then publish

A pipeline may include these stages:

~~~text
Checkout + Gradle Wrapper + JDK 17
             |
             v
      Build build-logic
             |
             v
     Configure :core + :app
             |
             v
         compileJava
             |
             v
         JUnit Tests
             |
             v
       Checkstyle checks
             |
             v
       JaCoCo verification
             |
             v
           check PASS
             |
             v
    Stage :core publication
             |
             v
     Verify artifact / release
~~~

Gradle automatically compiles included build plugin logic before applying plugin IDs in main projects during plugin resolution. You do not need a separate shell command for `build-logic` every time if the main build includes it properly.

### 17.1. Minimal CI commands

~~~bash
./gradlew --no-daemon \
  :core:check \
  :app:check \
  :app:run

./gradlew --no-daemon \
  :core:publishMavenJavaPublicationToLocalStagingRepository
~~~

In a real pipeline, **the publish command only runs if the preceding check command succeeds**; if using a Bash script with multiple commands, use **set -e** or step separation so failures are not ignored. Never append **|| true** to quality gates.

### 17.2. Illustrative GitHub Actions workflow

Create **.github/workflows/verify.yml** if running CI:

~~~yaml
name: Convention build verification

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: JDK 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Gradle environment
        uses: gradle/actions/setup-gradle@v6

      - name: Verify Java, tests and quality
        run: ./gradlew --no-daemon :core:check :app:check

      - name: Check application output
        shell: bash
        run: |
          actual="$(./gradlew --no-daemon -q :app:run)"
          test "$actual" = 'APP=Xin chào, Gradle!'

      - name: Stage Maven library
        run: ./gradlew --no-daemon :core:publishMavenJavaPublicationToLocalStagingRepository

      - name: Upload reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: convention-verification
          path: |
            core/build/reports/**
            app/build/reports/**
            core/build/test-results/test/TEST-*.xml
            app/build/test-results/test/TEST-*.xml
          if-no-files-found: warn
          retention-days: 14

      - name: Upload staging artifacts
        if: success()
        uses: actions/upload-artifact@v4
        with:
          name: core-local-staging
          path: core/build/staging-repo/**
          if-no-files-found: error
          retention-days: 14
~~~

**Distinction:** This is experimental CI using **localStaging**, not publishing to Maven Central or signing releases. Action and Gradle Wrapper versions must comply with org security policy; many organizations pin audited action commit SHAs.

- **Upload reports** uses **if: always()** so evidence is preserved even when code quality fails.
- **Upload staging artifacts** uses **if: success()** so outputs are treated as deliverables only when previous steps pass.
- When a Gradle task fails, the CI job stays red. Never set **continue-on-error: true** on quality verification.
- If the build fails before reports exist, the upload step may find no files; handle that explicitly rather than faking a passing report.
- Never upload **~/.gradle**, secret files, environment dumps, or the entire workspace.

### 17.3. Runtime output in CI

Command:

~~~bash
./gradlew -q :app:run
~~~

is expected to print:

~~~text
APP=Xin chào, Gradle!
~~~

However, on a fresh setup Gradle might emit logs/warnings to stderr or console depending on version; the Bash assertion in the workflow compares stdout. If Java console encoding or CLI banners alter stdout, investigate the environment rather than unconditionally deleting the smoke check.

## 18. Writing plugin tests for `build-logic`

Conventions are also code and can regress. When changing:

- JDK toolchain version.
- JUnit library version.
- Report output paths.
- Checkstyle XML rules.
- Coverage threshold.
- Maven publication metadata.
- Plugin application dependencies.

you must test the convention plugin itself, not merely rely on one real application that consumes it.

### 18.1. Testing levels

1. **Smoke test:** a small test project applies the plugin ID and runs **help/tasks**.
2. **Functional TestKit:** create a Gradle test fixture/temp project with **GradleRunner**, run tasks, and assert outcomes.
3. **Integration test:** apply the plugin to a Java project with test sources and verify JUnit/JaCoCo/Checkstyle/Maven outputs.
4. **Compatibility matrix:** test across the Gradle/Java versions supported by the organization.
5. **Consumer verification:** publish the plugin to a repository and have another build apply it by its real plugin marker/coordinates.

### 18.2. TestKit is more than Java unit tests

Gradle TestKit provides **GradleRunner** to run a test build inside a Gradle process, verifying whether a plugin works inside the Gradle lifecycle. TestKit is especially useful when plugins register tasks, extensions, or publications.

Illustrative Java code showing the API:

~~~java
import java.io.File;
import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.GradleRunner;

public final class PluginSmokeCheck {
    private PluginSmokeCheck() {
    }

    public static BuildResult run(File projectDir) {
        return GradleRunner.create()
                .withProjectDir(projectDir)
                .withArguments("help", "--stacktrace")
                .withPluginClasspath()
                .build();
    }
}
~~~

**This is an illustrative snippet**, not a standalone program: it needs Gradle TestKit on the test classpath and a real fixture Gradle project with `settings`/`build.gradle`. If plugin tests live in `build-logic`, configure appropriate test dependencies/fixtures and a test framework. Never put this snippet into `app`'s main Java sources or a production Maven publication.

### 18.3. What to assert

- A project applying **team.java-base** gets Java toolchain 17.
- **team.java-tests** configures `Test` tasks to use JUnit Platform.
- **team.java-quality** creates `checkstyleMain` and `jacocoTestCoverageVerification`.
- **check** actually `dependsOn` coverage verification.
- A failing test causes the Gradle build to fail.
- `:core` has the **mavenJava** publication and sources/Javadoc artifacts.
- `:app` does not get a Maven publication just from `team.java-quality`.
- The plugin does not read unauthorized files/secrets.
- Configuration cache can be reused if the plugin supports it.

You can store golden test fixtures in **build-logic/src/test/** and run **./gradlew :build-logic:test** via build-tree path if the included build root project has Java test tasks, or run **./gradlew test** directly inside **build-logic/**. Do not assume a precompiled script plugin build automatically has a JUnit-configured `test` task if you have not declared test dependencies/framework.

## 19. Binary plugins when convention logic grows

When Groovy precompiled scripts become overly complex, you can migrate to typed binary plugins written in Java/Groovy/Kotlin.

Example Java `Plugin<Project>`:

~~~java
package org.example.buildlogic;

import org.gradle.api.Plugin;
import org.gradle.api.Project;
import org.gradle.api.plugins.JavaPlugin;

public final class JavaBaseConventionPlugin
        implements Plugin<Project> {
    @Override
    public void apply(Project project) {
        project.getPluginManager()
                .apply(JavaPlugin.class);
    }
}
~~~

**This is an illustrative plugin class excerpt**, without Gradle plugin metadata registering an ID. A runnable binary plugin needs **java-gradle-plugin** and:

~~~groovy
gradlePlugin {
    plugins {
        javaBaseConventions {
            id = 'team.java-base'
            implementationClass =
                'org.example.buildlogic.JavaBaseConventionPlugin'
        }
    }
}
~~~

This configuration belongs in the **build script of the plugin-producing project**, with the Java class in the corresponding source set; never place it directly inside **app/build.gradle**.

### 19.1. When to convert?

- Need a custom Gradle extension with **Property<T>** and validation.
- Need custom task classes with typed inputs/outputs, Worker API, Build Services.
- Need tight control over lifecycle and configuration cache.
- Want to publish the plugin for multiple repositories/teams.
- Have many provider properties, variations, and a large testing surface.
- Code quality rules must be selected via a type-safe extension/module attributes.

If a plugin simply applies **java** and configures JUnit/Checkstyle/JaCoCo and publication as in this lab, precompiled script plugins are usually clear enough.

### 19.2. Distinguishing versioned plugins from versioned dependencies

A published binary plugin has its own **plugin version**. It may apply external plugins/dependencies with different versions. When upgrading the plugin, do not assume JUnit/Checkstyle/JaCoCo versions remain unchanged; those versions may be embedded in the plugin logic or policies.

Release documentation should explicitly list compatibility: Gradle version, JVM running Gradle, Java toolchain targets, third-party plugins, and CI environment.

## 20. Common errors

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| **Plugin [id: 'team.java-quality'] was not found** | Forgot to include `build-logic`, or wrong plugin filename/location | Check `settings.pluginManagement.includeBuild` and `src/main/groovy/team.java-quality.gradle` |
| **build-logic fails to build** | Missing `groovy-gradle-plugin` or included build repositories | Check `build-logic/build.gradle` and dependencies |
| **Unknown plugin ID in precompiled script** | Missing external plugin implementation dependency | Add the right dependency in `build-logic` and verify the plugin ID |
| **No matching configuration/extension `java`** | Java plugin not applied before configuring | Have `team.java-base` apply `java`; check the plugin graph |
| **No tests found** | Wrong JUnit engine/launcher, missing test sources, or forgot `useJUnitPlatform()` | Check JUnit scopes and `Test` tasks |
| **Checkstyle config file does not exist** | Missing `config/checkstyle/checkstyle.xml` or `rootDir` mismatch | Add the right file/rules or configure an extension |
| **Checkstyle violation** | Source violates `AvoidStarImport` or other rules | Fix source or add a reviewed suppression |
| **JaCoCo XML missing** | `jacocoTestReport` did not run or `xml.required=false` | Run `test` → report, inspect outputs |
| **Coverage gate does not run with `check`** | `check` does not depend on `jacocoTestCoverageVerification` | Wire `check.dependsOn(verification)` |
| **Coverage verification has no data** | Tests did not run or task ordering is missing | Add `dependsOn(test)`, check execution data |
| **Check fails due to too-high threshold** | Threshold mismatches test suite/baseline | Improve tests and adjust policy with rationale; do not disable the gate |
| **`:core` lacks `mavenJava`** | Team publish plugin not applied | Check `:core` plugins and publishing DSL |
| **`:app` unexpectedly has publish tasks** | Root `allprojects`/`subprojects` or another plugin applies `maven-publish` | Inspect plugin graph; remove implicit publication policies |
| **POM missing dependencies** | Publishing raw files manually instead of `components.java` | Use the Java component and check POM/metadata |
| **Missing `sourcesJar`** | Forgot `withSourcesJar` or task has not run | Apply Java convention and publish plugin |
| **Javadoc errors** | Invalid Java source/Javadoc | Fix Javadoc source; do not blindly remove release requirements |
| **`:core` staging path wrong** | Looking under root `build` instead of `core/build` | Check publication repository path in the consumer project |
| **Unresolved JUnit from Maven** | Root `dependencyResolutionManagement` missing repo/mirror | Check settings/repository/TLS/credentials |
| **Cannot resolve community plugin** | Only declared in app repo, not on `build-logic` plugin classpath | Update `build-logic` dependencies/repositories |
| **Build logic cannot see `libs` catalog** | Included build does not inherit root catalog | Define/import catalog in `build-logic` settings |
| **Gradle project path `:build-logic` does not exist** | `build-logic` is an included build, not a subproject | Use included build task path or run inside `build-logic` |
| **Conventions changed, yet app build uses old behavior** | Using another cache/working copy or wrong plugin ID applied | Check included build path, task outcomes, and plugin JARs |
| **Configuration cache not reused** | Plugin accesses `Project`/IO/sources improperly during execution | Use Provider API, typed tasks, and Gradle cache report |
| **Java 17 toolchain unavailable** | Runner lacks JDK 17/toolchain provisioning | Configure JDK + Gradle compatibility |
| **Gradle CLI updated, build fails** | Plugin/Checkstyle/JaCoCo API compatibility changed | Pin/upgrade versions per release notes; run TestKit/CI matrix |
| **CI loses reports when tests fail** | Artifact upload only runs on success | Use `if: always()` for report uploads |
| **Private credentials leaked on CI** | Printed properties/env or embedded keys in source/build artifacts | Revoke/rotate secrets, fix logging and permissions |

### 20.1. Debugging sequence

~~~text
Convention plugin not working?
             |
             v
1. Does root settings have includeBuild('build-logic')?
             |
             v
2. Does build-logic have its own settings/build.gradle?
             |
             v
3. Is groovy-gradle-plugin applied?
             |
             v
4. Is plugin file in src/main/groovy with the right ID name?
             |
             v
5. Which core/other plugins does the precompiled script apply?
             |
             v
6. Does module build.gradle apply the intended plugin ID?
             |
             v
7. Do Java/Test/Checkstyle/JaCoCo/publish tasks appear in tasks --all?
             |
             v
8. Are Checkstyle XML, JUnit dependencies, and repositories right?
             |
             v
9. Do Gradle check and publication tasks produce real outputs?
             |
             v
10. Do CI reports and published artifacts match policy?
~~~

### 20.2. Diagnostic commands

~~~bash
./gradlew projects
./gradlew :core:tasks --all
./gradlew :app:tasks --all

./gradlew :core:dependencies \
  --configuration testRuntimeClasspath

./gradlew :app:dependencies \
  --configuration runtimeClasspath

./gradlew :core:check --info
./gradlew :app:check --info

./gradlew :core:publishMavenJavaPublicationToLocalStagingRepository \
  --dry-run
~~~

**--dry-run** only inspects the graph; it does not verify actual publication. To verify the real POM/JAR, run the publish task and inspect **core/build/staging-repo**.

## 21. Before and after using convention plugins

### 21.1. Before — each project duplicates logic

~~~text
core/build.gradle:
    java-library + JDK + JUnit + Checkstyle + JaCoCo
    + maven-publish + duplicated versions

app/build.gradle:
    application + JDK + JUnit + Checkstyle + JaCoCo
    + duplicated versions

service/build.gradle:
    application + JDK + JUnit + Checkstyle + JaCoCo
    + duplicated versions
~~~

Changing Java version, JUnit, or Checkstyle policy requires editing multiple files. Changes easily fall out of sync.

### 21.2. After — modules opt in explicitly

~~~text
build-logic:
    team.java-base
    team.java-tests
    team.java-quality
    team.java-publish

core/build.gradle:
    plugins { id 'team.java-publish' }

app/build.gradle:
    plugins { id 'application'; id 'team.java-quality' }

service/build.gradle:
    plugins { id 'application'; id 'team.java-quality' }
~~~

Shared standards have one home. When a rule needs an exception, modules configure an override through an approved API/extension instead of copy-pasting the whole convention plugin again.

### 21.3. Do not build a "god plugin"

Another anti-pattern is **team.all-conventions** simultaneously applying `java`, `application`, `java-library`, `maven-publish`, `signing`, `jacoco`, `checkstyle`, `docker`, and `native image` to every module. That creates excessive tasks, unnecessary dependencies/credentials, and coupling across release workflows.

Group plugins by **responsibility**, and separate application/library/publish plugins when workflows differ.

## 22. Advanced requirements in large organizations

### 22.1. Multi-repository / multi-build policies

If an organization has multiple independent Gradle builds, each build can include a versioned **build-logic** plugin build or consume published binary plugins. You cannot assume **root `allprojects{}`** in build A will configure build B through `includeBuild`.

If the organization mandates policies for repositories/TLS/secret managers, use settings/init plugins or enterprise build policies in the right scope; a project convention plugin does not automatically have authority to override all global settings.

### 22.2. Multi-project vs included build boundary

In the lab:

- `:core`/`:app` are **subprojects** inside one multi-project build.
- `build-logic` is an **included build** providing only Gradle plugins.
- **implementation project(':core')** is a Java dependency between subprojects.
- **plugins { id 'team.java-quality' }** is Gradle plugin resolution from the included build.
- Never use **implementation project(':build-logic')** for the Java app.
- Never put test/quality plugins onto production `runtimeClasspath`.
- Never write **subprojects{}** in the main root to modify included-build internals.

### 22.3. Versioned policy artifacts

When convention plugins are consumed by multiple teams/repositories:

1. Publish plugins with proper semantic versioning.
2. Document Gradle/Java compatibility ranges.
3. Provide migration guides when task names/report paths change.
4. Pin plugin versions in `pluginManagement`/version catalogs per policy.
5. Run TestKit and representative consumer builds before release.
6. Separate stable APIs/extensions from internal implementation.
7. Maintain a rollback strategy if a plugin release breaks multiple builds.
8. Do not force every team to upgrade JDK/JaCoCo versions simultaneously if systems are not ready.

### 22.4. Configuration cache and isolated projects

Conventions should avoid:

- Configuring sibling projects via **project(':x')**.
- Reading `rootProject` build extensions to guess configuration for all modules.
- Mutable static/global state shared across plugins.
- Eager task realization during configuration.
- Reading the filesystem without declaring it as a task input.
- Capturing the `Project` model inside task actions without a `Provider`.
- Using **afterEvaluate** as the default fix for every plugin ordering issue.

Instead, use **pluginManager.withPlugin**, providers, extensions, configurations, task types, and **tasks.register/named/configureEach**. Verify configuration cache and isolated project compatibility whenever they are real requirements, rather than blindly trusting the "convention plugin" label.

## 23. Practice exercises

### Exercise 1 — Creating `build-logic`

Create the exact **build-logic/src/main/groovy** structure and four plugin files. Why are they not placed in **core/src/main/java**? Run **./gradlew :core:tasks --all** and identify Test/Checkstyle/JaCoCo/publish tasks.

### Exercise 2 — Removing a plugin

Remove **team.java-quality** from **app/build.gradle**, keeping `application`. What happens to JUnit dependencies, Checkstyle, and JaCoCo? Restore the plugin afterward so the app regains its quality policy.

### Exercise 3 — Adding a new module

Add module **:util** with Java source and two tests, apply **team.java-quality**, and do not apply publishing. Verify the module inherits JDK 17, JUnit 5, Checkstyle, and JaCoCo without copying convention code.

### Exercise 4 — Java toolchain

Temporarily change **JavaLanguageVersion.of(17)** in **team.java-base.gradle** to another version available on CI. Run Java tasks for both `core` and `app`. Why does one edit in the plugin affect multiple modules?

### Exercise 5 — Checkstyle violation

Add a wildcard import in a Java test class and run **:core:checkstyleTest**. Inspect the report and revert the code. Why does the Checkstyle config live at root yet get applied through each project plugin?

### Exercise 6 — Configuring the coverage gate

Raise the coverage threshold from `0.20` to `0.80` on an experimental branch, run **:app:check**, and inspect the violation if actual coverage is insufficient. Add tests or discuss a reasonable threshold. Never edit the XML report to fake a passing gate.

### Exercise 7 — Report XML

Run **:core:jacocoTestReport** and open the XML/HTML, comparing it with JUnit XML. Which report contains test case pass/fail results, and which contains line/branch coverage?

### Exercise 8 — Not publishing the app

Run **:app:tasks --all** and **:core:tasks --all**. Explain why only `core` has a Maven publication from `team.java-publish`. If `app` has a publication from another plugin, trace its actual source instead of concluding the convention is broken.

### Exercise 9 — Local staging

Run:

~~~bash
./gradlew :core:publishMavenJavaPublicationToLocalStagingRepository
~~~

Inspect the JAR, sources JAR, Javadoc JAR, and POM in **core/build/staging-repo**. Compare with **publishToMavenLocal**.

### Exercise 10 — Splitting publish policy

Suppose some libraries only want Java/test/quality while others need publishing. Design a **team.java-library** plugin and a **team.java-publish** plugin that applies it, avoiding adding Maven publish tasks to unpublished modules.

### Exercise 11 — Included build catalog

Add a version catalog to the main build. Try using the same **libs** from `build-logic` without declaring the catalog in `build-logic` settings. Explain the build boundary difference and how to share TOML in a controlled way.

### Exercise 12 — External plugin dependency

Pick a real organization-approved community Gradle plugin and try applying it in a precompiled script plugin. Why must the plugin artifact be placed on the **`build-logic` implementation classpath**, rather than only declaring the plugin ID in a module?

### Exercise 13 — Task lazy APIs

Find a **tasks.getByName** or **tasks.all** snippet in an experimental convention plugin, convert it to **tasks.named**/**configureEach**, and compare task graphs/configuration times with Gradle diagnostics.

### Exercise 14 — TestKit

Create a fixture build that only applies **team.java-tests**, use `GradleRunner` to run **test**, and verify JUnit Platform/report outputs. Why are plain Java class unit tests insufficient to verify Gradle plugin wiring?

### Exercise 15 — CI quality gate

Configure GitHub Actions to run **:core:check :app:check**, upload reports with **always**, and stage/publish artifacts only after tests/quality pass. Explain how to protect signing/repository credentials if releases are added later.

### Exercise 16 — Project boundary

Create a second separate included build containing another plugin. Why does root `dependencyResolutionManagement` not apply automatically to that included build, and why should `app` still not pull `build-logic` dependencies via `project(':build-logic')`?

## 24. Self-check questions

1. What is a convention plugin?
2. Why use one instead of copy/pasting `build.gradle`?
3. Must a convention plugin be a binary `Plugin<Project>` class?
4. Which directory holds precompiled Groovy script plugins?
5. How is the plugin ID derived from the filename?
6. Why is `build-logic` an included build rather than an app subproject?
7. How does `buildSrc` differ from `build-logic`?
8. Why is **groovy-gradle-plugin** needed in `build-logic`?
9. Which settings statement makes main-project plugin IDs resolve?
10. Why are main repositories not automatically applied to `build-logic`?
11. Which module in the lab has a Maven publication?
12. What is **team.java-base** responsible for?
13. Why must **team.java-tests** use **useJUnitPlatform()**?
14. How does **testImplementation** differ from **implementation**?
15. Which checks does **team.java-quality** provide?
16. Why does Checkstyle need a real config file?
17. How do **jacocoTestReport** and **jacocoTestCoverageVerification** differ?
18. Why must coverage verification be wired to `check`?
19. Does **finalizedBy(jacocoTestReport)** guarantee the report always exists when `compileJava` fails?
20. Which plugins and component does **team.java-publish** use?
21. Which artifact does **withSourcesJar()** create?
22. Is the `localStaging` Maven repository Maven Central?
23. Why doesn't `app` apply `team.java-publish`?
24. How does **tasks.named** differ from **tasks.getByName**?
25. Why shouldn't `runtimeClasspath` be resolved during the configuration phase?
26. Is the main build's version catalog automatically available in `build-logic`?
27. When applying an external plugin inside a precompiled script plugin, what does the classpath need?
28. When is a binary convention plugin suitable?
29. What does TestKit test beyond the app's unit tests?
30. Does Gradle's **check** task automatically publish artifacts?
31. Why shouldn't build logic be added to production `runtimeClasspath`?
32. When signing Maven publications, what security policies are needed?
33. Why have CI published-artifact verification in addition to local project tests?
34. If root uses `subprojects{}` to apply every plugin, what are the architectural risks?
35. Does Java 17 compilation with `javac` prove the Gradle convention plugin worked?

**Suggested answers:** (1) reusable build policy as plugin; (2) consistency/maintainability; (3) no, precompiled scripts work too; (4) `build-logic/src/main/groovy`; (5) filename without `.gradle`; (6) separate Gradle plugin build boundary; (7) `buildSrc` is auto-detected/injected, `build-logic` is an explicit included build; (8) compiles Groovy precompiled scripts; (9) `pluginManagement.includeBuild`; (10) separate settings/build; (11) `core`; (12) Java 17/UTF-8/`release 17`; (13) JUnit 5 test engine; (14) test scope vs production scope; (15) Checkstyle/JaCoCo; (16) policy must have rules; (17) reporting vs enforcing rules; (18) `check` does not depend on verify by default; (19) no; (20) `java-library` + `maven-publish` + `components.java`; (21) source JAR; (22) no, just a build directory; (23) app does not need to publish a library; (24) lazy vs eager; (25) performance/config cache; (26) no; (27) plugin implementation dependency in `build-logic`; (28) complex typed logic/shared across many builds; (29) plugin wiring/task outcomes; (30) no; (31) build classpath differs from app runtime; (32) secret store, trusted release jobs, signing; (33) metadata/variants contract; (34) coupling/hidden logic/performance; (35) no.

## 25. Checklist for applying convention plugins in real projects

- [ ] Clearly split responsibilities: Java, tests, quality, publishing, optional signing.
- [ ] Place plugin logic in a `build-logic` included build or an approved mechanism.
- [ ] Plugin IDs are namespaced and stable; no collisions with core/external plugin IDs.
- [ ] `build-logic` has its own settings and repositories.
- [ ] Root settings includes `build-logic` at the right plugin resolution stage.
- [ ] Never use `project(':build-logic')` as a production Java dependency.
- [ ] Modules opt in to the right plugin IDs; do not apply publishing to every app.
- [ ] Java toolchain/source compiler target and encoding are explicit.
- [ ] JUnit dependencies are in the right `testImplementation`/`testRuntimeOnly` scopes.
- [ ] Every `Test` task requiring verification is configured for JUnit Platform and HTML/XML reports.
- [ ] Checkstyle config exists; rules/suppressions are reviewed and versioned.
- [ ] Checkstyle/JaCoCo tool versions are compatible with Gradle/JDK.
- [ ] JaCoCo report and verification have real dependencies on the `Test` task.
- [ ] Coverage thresholds fit each module type and test suite.
- [ ] Coverage verification is wired to `check` if used as a quality gate.
- [ ] Generated sources and integration tests have separate policies/reporting if needed.
- [ ] Never resolve dependencies or read other projects prematurely during plugin configuration.
- [ ] Use `tasks.register`/`named`/`configureEach` and the Provider API.
- [ ] Avoid `allprojects`/`subprojects` broad cross-project mutation when conventions suffice.
- [ ] External plugin implementations are declared on `build-logic`'s classpath.
- [ ] Version catalogs between main and included builds are shared intentionally.
- [ ] Maven publications use `components.java` with proper metadata/POM.
- [ ] Sources/Javadoc artifacts and release info are complete.
- [ ] No uploads to unintended repos or credential leaks from build logic.
- [ ] Signing is restricted to trusted release builds with keys outside source.
- [ ] TestKit/consumer fixtures verify plugin task wiring and regressions.
- [ ] CI preserves reports on failure without masking quality failure status.
- [ ] Publishing occurs only after successful tests/quality checks and approvals.
- [ ] `build-logic` changes are reviewed and tested on representative projects.
- [ ] Gradle Wrapper/JDK/plugin versions are pinned/upgraded in a controlled manner.
- [ ] Configuration cache and performance are measured rather than assumed.
- [ ] Plugin API/extensions and migration notes are documented.

## 26. Official documentation

- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html)
- [Gradle — Sharing Build Logic using buildSrc and build-logic](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html)
- [Gradle — Convention Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html)
- [Gradle — Pre-compiled Script Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html)
- [Gradle — Implementation Options for Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html)
- [Gradle — The Groovy Gradle Plugin](https://docs.gradle.org/current/userguide/groovy_gradle_plugin.html)
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html)
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle — The Checkstyle Plugin](https://docs.gradle.org/current/userguide/checkstyle_plugin.html)
- [Gradle — The JaCoCo Plugin](https://docs.gradle.org/current/userguide/jacoco_plugin.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html)
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html)
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle — Gradle TestKit](https://docs.gradle.org/current/userguide/test_kit.html)
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html)
- [Gradle — Understanding Gradle's Plugin System](https://docs.gradle.org/current/userguide/plugins.html)

**Conclusion:** Convention plugins turn Java, testing, quality, and publishing rules into **named, accountable, and reusable build logic**. Set up **build-logic** with **groovy-gradle-plugin**, split plugins into **team.java-base → team.java-tests → team.java-quality → team.java-publish**, and let each module opt in as needed. Combining JDK 17, JUnit 5, Checkstyle, JaCoCo, and `MavenPublication` via Gradle's task/dependency APIs yields a clear multi-project build with quality gates ready to scale. CI and release policies must still verify real artifacts, protect secrets, and test convention plugins like software that can have bugs.