# Distinguishing Build Extensions, Core Extensions, and Ordinary Plugins in Apache Maven

## 1. Problem Statement: Three Mechanisms All Extend Maven, Yet Do Not Replace Each Other

Apache Maven organizes project models, build lifecycles, and executes **plugin goals**. Most Java build tasks—compiling, unit testing, packaging JARs, generating Javadoc, running code generators, or deploying—need only an **ordinary Maven plugin**. When you need to add a `packaging` type, register a Maven component/transport, or alter Maven behavior from session startup, you may need an **extension**.

Three mechanisms must be distinguished:

1. **Ordinary Maven plugin**: A JAR containing one or more **Mojo goals**; Maven invokes goals directly from the CLI or via a lifecycle phase. Examples: `maven-compiler-plugin:compile`, `maven-surefire-plugin:test`, `maven-jar-plugin:jar`.
2. **Build extension**: A JAR loaded by Maven when processing the project/build context, later than a core extension. It can register components, transports, or lifecycle mappings when the artifact actually implements extension points. Two POM forms: `<build><extensions><extension>` and `<build><plugins><plugin><extensions>true</extensions>`.
3. **Core extension**: A JAR loaded by Maven **early during bootstrap**, before building the full project model/execution plan. Commonly declared in `.mvn/extensions.xml`. Used for features that must intercept Maven core/session early enough; it is not merely a "plugin that runs earlier."

**Core principle:** do not enable `<extensions>true</extensions>` on every plugin; likewise, do not use a core extension to solve a task that only needs a `@Mojo` running at `verify`. Extensions change when and how broadly code loads, bringing higher classloading, compatibility, and security risk than ordinary plugins.

### What You Will Learn

- Compare functionality, loading time, POM descriptors, classloaders, impact scope, and deployability.
- Distinguish plugin goals/Mojos from lifecycle phases and custom packagings.
- Build a Java 17 plugin with `maven-plugin-plugin:3.16.0`, `@Mojo`, and descriptor `META-INF/maven/plugin.xml`.
- Invoke a custom goal directly and bind it to `validate` in a consumer POM.
- Understand how Apache Felix Maven Bundle Plugin uses `extensions=true` to provide `bundle` packaging.
- Compare the **same Apache Maven Build Cache Extension 1.3.0** declared in POM `build/extensions` vs. `.mvn/extensions.xml`.
- Understand differences across Maven 3.9+, Maven 3.10+, and Maven 4 in extension descriptors, APIs, and global locations.
- Diagnose `Unknown packaging`, missing plugin descriptors, classloading conflicts, extension resolution, goals not running, and bootstrap errors.
- Pick the narrowest-impact mechanism; protect CI secrets, pinned versions, and reproducibility.

## 2. Core Comparison Table

| Criterion | Ordinary Plugin | Build Extension | Core Extension |
| --- | --- | --- | --- |
| Purpose | Execute a task/goal | Extend Maven for a project/build | Hook core/session at startup |
| When loaded | When executing goals / building execution plan | Late, when processing POM/project | Early, before most project evaluation |
| Location | `build/plugins/plugin` | `build/extensions/extension` or plugin `extensions=true` | `.mvn/extensions.xml` or core mechanisms |
| Has Mojo goals? | Usually yes | May or may not | May not |
| Nature | Executable goal/plugin descriptor | Maven components/SPIs/lifecycle mappings | Core components/SPIs, early hooks |
| Examples | Compiler, Surefire, custom `greet` | Felix Bundle Plugin, build cache in POM | Build cache in `.mvn/extensions.xml` |
| Classloading | Dedicated plugin realm | Build extension realm, related project realm | Core extension classloader/container |
| Scope | Goal when invoked | Project/build context | Earlier Maven runtime/session |
| When to use | By default | Custom packaging or build extension points | Early lifecycle, EventSpy/core behavior |
| Risk | Must pin plugin/deps | Adds DI/lifecycle interactions | Can affect bootstrap and entire build |

The word `extension` also refers to **artifact file extensions** (`.jar`, `.pom`). Do not confuse artifact file extensions with Maven build/core extensions. Likewise, adding a JAR to `<dependencies>` only supplies application compile/runtime classes; it never registers that JAR as a Maven plugin or extension.

### 2.1. Loading Flow Diagram

~~~text
mvn command + user/global settings + .mvn/
                     |
                     v
            Maven bootstrap/session
            CORE EXTENSIONS loaded early
                     |
                     v
          POM/project model processing
           BUILD EXTENSIONS loaded late
                     |
                     v
       Packaging lifecycle mappings, goals
                     |
                     v
       Ordinary PLUGIN MOJOS execute
       validate -> compile -> test -> package ...
                     |
                     v
               Output artifacts
~~~

This diagram is **conceptual**, not every internal Maven classloading step. The key point is that a callback at session start may already have fired before Maven reads `build/extensions` from the POM, whereas `.mvn/extensions.xml` registers the extension in time.

## 3. Mojo, Plugin, Goal, Phase, Packaging: Five Distinct Concepts

A **Mojo** is a class implementing a Maven plugin action, typically `extends AbstractMojo` with `execute()`. A **Goal** is an operation name published by the Maven plugin descriptor. A plugin contains one or more goals. A **Phase** (`validate`, `compile`, `package`, `verify`, `install`, `deploy`) belongs to a Maven lifecycle. **Execution/binding** determines which goal runs at which phase. **Packaging** (`jar`, `war`, `pom`, `bundle`, ...) determines the default set of goals Maven binds.

For example, Maven's `jar` lifecycle normally binds resources, compiler, surefire, and jar goals to appropriate phases. Thus `mvn package` can compile/test/package even when the POM declares no manual execution for each goal.

For custom plugins:

- `@Mojo(name="greet")` defines the `greet` goal.
- `@Mojo(defaultPhase=VALIDATE)` specifies a default phase for the goal **when bound in a supported way**; it does not make every `mvn validate` automatically run the goal.
- `<executions><execution><phase>validate</phase><goals><goal>greet</goal>` in the consumer POM is an explicit way to register an execution.
- `pluginManagement` manages versions/config for plugins when used; it does not create new custom executions merely from having a managed entry.
- `reporting/plugins` generates reports for Maven Site; a reporting plugin is not automatically a build/core extension.

### 3.1. Ordinary Plugin Example

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.0</version>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

This is a **POM fragment**, not a complete project. Compiler Plugin provides `compile` and `testCompile` goals and does not need `extensions=true` for routine builds.

### 3.2. Plugin Class Realm Is Not the Application Classpath

Maven manages a dedicated plugin realm to load Mojos and plugin dependencies. A dependency in `project.dependencies` does not automatically appear in the plugin realm, and `plugin.dependencies` are not bundled into the application's runtime JAR by default. Do not flip `extensions=true` arbitrarily to "fix" a `ClassNotFoundException` caused by misdeclared dependencies.

## 4. Lab 1: Creating a Java 17 Maven Plugin with Goal `greet`

This lab runs cleanly with Java 17/Maven 3.9.x once Maven Plugin Tools and APIs can be downloaded. **No core/build extension is needed**.

### 4.1. Layout

~~~text
maven-greeting-plugin/
├── pom.xml
└── src/main/java/dev/example/mojo/GreetMojo.java

greeting-consumer/
└── pom.xml
~~~

First build `maven-greeting-plugin` and install it into the local repo; then the consumer uses `dev.example:maven-greeting-plugin:1.0.0`. The lab uses released `maven-plugin-tools:3.16.0`, `maven-plugin-api:3.9.16` (`provided` scope), and JDK 17; these versions demonstrate the Maven 3 API and do not claim compatibility with every Maven 4 prerelease.

### 4.2. Complete Plugin Project POM

Create `maven-greeting-plugin/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>maven-greeting-plugin</artifactId>
    <version>1.0.0</version>
    <packaging>maven-plugin</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <maven-plugin-tools.version>3.16.0</maven-plugin-tools.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-plugin-api</artifactId>
            <version>3.9.16</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.apache.maven.plugin-tools</groupId>
            <artifactId>maven-plugin-annotations</artifactId>
            <version>${maven-plugin-tools.version}</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-plugin-plugin</artifactId>
                <version>${maven-plugin-tools.version}</version>
                <configuration>
                    <goalPrefix>greeting</goalPrefix>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`packaging=maven-plugin` activates the lifecycle mapping for **building a Maven plugin** and generating its descriptor. It **does not turn this JAR into a build extension**. `maven-plugin-api` and `maven-plugin-annotations` use `provided` because the Maven runtime supplies those APIs.

### 4.3. Complete `GreetMojo.java` Code

Create `src/main/java/dev/example/mojo/GreetMojo.java`:

~~~java
package dev.example.mojo;

import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugins.annotations.LifecyclePhase;
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.Parameter;

@Mojo(
        name = "greet",
        defaultPhase = LifecyclePhase.VALIDATE,
        threadSafe = true
)
public final class GreetMojo extends AbstractMojo {

    @Parameter(
            property = "greeting.name",
            defaultValue = "Maven"
    )
    private String name;

    @Override
    public void execute() throws MojoExecutionException {
        String normalized = name == null || name.isBlank()
                ? "Maven"
                : name.trim();
        getLog().info(
                "Hello from Maven plugin, " + normalized + "!");
    }
}
~~~

Meaning:

- `@Mojo(name="greet")` generates the descriptor for goal `greet`.
- `@Parameter` permits configuration via `-Dgreeting.name=Java` or `<configuration>`.
- `execute()` runs the code and logs through Maven.
- `threadSafe=true` is appropriate only if the Mojo is genuinely safe under parallel Maven builds.
- `defaultPhase` does not automatically add the goal to every lifecycle lacking an execution.

### 4.4. Building and Inspecting the Descriptor

Inside `maven-greeting-plugin`:

~~~bash
java -version
mvn -version
mvn -B -ntp clean install
jar tf target/maven-greeting-plugin-1.0.0.jar
~~~

When successful, the JAR must contain `dev/example/mojo/GreetMojo.class` and `META-INF/maven/plugin.xml`. That is the **descriptor** Maven uses to discover goals/parameters. `jar tf` will list other entries as well. If the descriptor is missing, inspect `maven-plugin` packaging and `maven-plugin-plugin`.

### 4.5. Invoking the Goal Directly

After the plugin is `install`ed:

~~~bash
mvn -B -ntp dev.example:maven-greeting-plugin:1.0.0:greet -Dgreeting.name=Java
~~~

The message line logged by the Mojo in Maven logs:

~~~text
Hello from Maven plugin, Java!
~~~

That is the **expected line from the code**, not the entire Maven stdout. Neither `.mvn/extensions.xml` nor `extensions=true` is needed.

### 4.6. Complete Consumer POM Binding the Goal to `validate`

Create `greeting-consumer/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example</groupId>
    <artifactId>greeting-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <build>
        <plugins>
            <plugin>
                <groupId>dev.example</groupId>
                <artifactId>maven-greeting-plugin</artifactId>
                <version>1.0.0</version>
                <configuration>
                    <name>Team</name>
                </configuration>
                <executions>
                    <execution>
                        <id>say-hello</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>greet</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Run from `greeting-consumer`:

~~~bash
mvn -B -ntp validate
~~~

Expected message line:

~~~text
Hello from Maven plugin, Team!
~~~

Maven executes the goal because `<execution>` bound `greet` to `validate`. If you delete the execution, leaving only the plugin declaration and `@Mojo(defaultPhase)`, `mvn validate` **does not automatically run** the custom goal.

### 4.7. Inspecting a Plugin Without Running the Goal

~~~bash
mvn -B -ntp help:describe -Dplugin=dev.example:maven-greeting-plugin:1.0.0 -Dgoal=greet -Ddetail
~~~

Help Plugin reads the plugin descriptor and displays goals/parameters; **it does not run `GreetMojo.execute()`**. If CLI prefix `greeting:greet` fails to resolve because custom `groupId` is not in `pluginGroups` metadata, invoke the full GAV goal as shown above.

## 5. Build Extensions: Two Registration Mechanisms in the POM

### 5.1. Declaring `<build><extensions>`

Example artifact dedicated to supplying components:

~~~xml
<build>
    <extensions>
        <extension>
            <groupId>org.apache.maven.extensions</groupId>
            <artifactId>maven-build-cache-extension</artifactId>
            <version>1.3.0</version>
        </extension>
    </extensions>
</build>
~~~

This is a POM fragment, not `<dependencies>`. Maven downloads the extension JAR to register components in the project/build context. Apache Maven Build Cache Extension **1.3.0** supports this form, though docs **prefer core extension** registration via `.mvn/extensions.xml` for deeper integration with the Maven runtime.

### 5.2. Declaring a Plugin with `<extensions>true</extensions>`

Example plugin providing both goals and build extension components:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.felix</groupId>
            <artifactId>maven-bundle-plugin</artifactId>
            <version>6.2.0</version>
            <extensions>true</extensions>
            <configuration>
                <instructions>
                    <Bundle-SymbolicName>dev.example.osgi.demo</Bundle-SymbolicName>
                    <Export-Package>dev.example.osgi</Export-Package>
                </instructions>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Apache Felix Maven Bundle Plugin provides the `bundle` goal and supports `packaging=bundle` via its extension/lifecycle mapping. Version `6.2.0` appears in the Apache release catalog dated 2026-09-18; projects should verify compatibility with their actual Maven/JDK versions.

**XML differences:**
- `build/extensions/extension` declares an artifact using singular `<extension>`.
- `build/plugins/plugin/extensions` is a boolean flag `<extensions>true</extensions>` on a plugin.
- Do not add `extensions=true` to every compiler or test plugin. Enable it only when the artifact's documentation requires it.

### 5.3. Load Timing

Per the Maven Using Extensions Guide, build extensions load **late** relative to core extensions. They affect the project realm and eligible Maven components, yet cannot turn back the clock to receive callbacks that already fired when Maven initialized the session. Any extension truly needing `afterSessionStart` or an early `EventSpy` must use core loading.

## 6. Lab 2: Build Extension Providing Custom Packaging `bundle`

### 6.1. Directory and Environment

~~~text
osgi-demo/
├── pom.xml
└── src/main/java/dev/example/osgi/GreetingService.java
~~~

Requires JDK 17+ and Maven 3.9.x able to resolve Felix Maven Bundle Plugin. The code below only illustrates OSGi packaging and requires no OSGi container/runtime.

### 6.2. Full POM

Create `osgi-demo/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example.osgi</groupId>
    <artifactId>osgi-demo</artifactId>
    <version>1.0.0</version>
    <packaging>bundle</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.felix</groupId>
                <artifactId>maven-bundle-plugin</artifactId>
                <version>6.2.0</version>
                <extensions>true</extensions>
                <configuration>
                    <instructions>
                        <Bundle-SymbolicName>dev.example.osgi.demo</Bundle-SymbolicName>
                        <Export-Package>dev.example.osgi</Export-Package>
                    </instructions>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`bundle` is not a built-in Maven core packaging like `jar` or `war`. The Felix build extension teaches Maven the lifecycle mapping for `bundle`. Switching `packaging=jar` to `bundle` without enabling the extension causes `Unknown packaging: bundle`.

### 6.3. Java 17 Source

Create `src/main/java/dev/example/osgi/GreetingService.java`:

~~~java
package dev.example.osgi;

public final class GreetingService {
    private GreetingService() {
    }

    public static String message() {
        return "OSGi build extension OK";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

### 6.4. Building, Running Java, and Inspecting the Manifest

Inside `osgi-demo`:

~~~bash
mvn -B -ntp clean package
java -cp target/classes dev.example.osgi.GreetingService
jar tf target/osgi-demo-1.0.0.jar
~~~

Java main stdout:

~~~text
OSGi build extension OK
~~~

Entries to look for inside the JAR include `dev/example/osgi/GreetingService.class` and `META-INF/MANIFEST.MF`. Extract the manifest in a dedicated `inspect` folder:

~~~bash
mkdir -p inspect
cd inspect
jar xf ../target/osgi-demo-1.0.0.jar META-INF/MANIFEST.MF
cat META-INF/MANIFEST.MF
~~~

`mkdir -p` and `cat` are for Linux/macOS; in Windows PowerShell use `New-Item -ItemType Directory` and `Get-Content`. The manifest normally contains OSGi headers such as `Bundle-SymbolicName`, `Bundle-ManifestVersion`, and `Export-Package`. Do not assert exact full manifest bytes, since Bnd/the plugin may generate additional metadata.

### 6.5. Removing the Extension to Observe the Difference

If you remove `<extensions>true</extensions>` while keeping `<packaging>bundle</packaging>`, Maven fails before compilation because it does not recognize the packaging type. Restore `extensions=true` to recover. When you only want an OSGi manifest while keeping `jar` packaging, Felix docs explain how to bind `bundle:manifest` with the JAR plugin to package the manifest without switching packaging to `bundle`.

## 7. Core Extensions: Loaded During Maven Bootstrap

### 7.1. Common Configuration `.mvn/extensions.xml`

Project-level core extensions have been supported by Maven since **3.3.1**. The file lives inside the `.mvn` directory at the Maven project/multi-module root.

Example using Apache Maven Build Cache Extension `1.3.0`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<extensions xmlns="http://maven.apache.org/EXTENSIONS/1.0.0"
            xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
            xsi:schemaLocation="http://maven.apache.org/EXTENSIONS/1.0.0
                                https://maven.apache.org/xsd/core-extensions-1.0.0.xsd">
    <extension>
        <groupId>org.apache.maven.extensions</groupId>
        <artifactId>maven-build-cache-extension</artifactId>
        <version>1.3.0</version>
    </extension>
</extensions>
~~~

`extensions.xml` is a Maven **core descriptor**, not a POM. `<extensions>` is the root, `<extension>` holds GAV; no `<executions>` or `<extensions>true</extensions>` is needed.

**Version caveat:** Maven 3.3.1 introduced the core descriptor mechanism, yet **Build Cache Extension 1.3.0 requires Maven 3.9.0+** per Apache docs. XML 1.0.0 uses only basic fields. Maven 3-LATEST offers descriptor schema `EXTENSIONS/1.1.0` adding `classLoadingStrategy`; Maven 4 offers schema `1.2.0` and `configuration`—always use the schema matching your Maven runtime.

### 7.2. Lab 3: Core Cache Extension on a Java 17 Project

Create directory:

~~~text
cache-core-demo/
├── pom.xml
├── .mvn/
│   └── extensions.xml
└── src/main/java/dev/example/cache/CacheDemo.java
~~~

`.mvn/extensions.xml` has the content from section 7.1. **Complete** POM:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example.cache</groupId>
    <artifactId>cache-core-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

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

Create `src/main/java/dev/example/cache/CacheDemo.java`:

~~~java
package dev.example.cache;

public final class CacheDemo {
    private CacheDemo() {
    }

    public static void main(String[] args) {
        System.out.println("CORE EXTENSION PROJECT OK");
    }
}
~~~

With JDK 17/Maven 3.9.0+:

~~~bash
mvn -version
mvn -B -ntp clean package
java -cp target/classes dev.example.cache.CacheDemo
~~~

Java stdout:

~~~text
CORE EXTENSION PROJECT OK
~~~

To confirm **the extension was loaded by Maven**, inspect startup/cache-related logs, cache configuration, and build-cache data per the docs. `BUILD SUCCESS` or Java stdout above **does not by itself prove a cache hit**. Cache extension 1.3.0 can create a `build-cache` directory next to the local Maven repo and write `buildinfo.xml`. You can disable caching for a single run to compare:

~~~bash
mvn -B -ntp -Dmaven.build.cache.enabled=false clean package
~~~

This flag only has effect when the Build Cache Extension is loaded. Do not assume Java main output changes on cache hit vs. miss.

### 7.3. Same Artifact in `build/extensions`: Different Load Timing

Instead of the core descriptor, you can choose **one** alternative in `pom.xml`:

~~~xml
<build>
    <extensions>
        <extension>
            <groupId>org.apache.maven.extensions</groupId>
            <artifactId>maven-build-cache-extension</artifactId>
            <version>1.3.0</version>
        </extension>
    </extensions>
</build>
~~~

Apache Maven Build Cache docs support both POM build extension and `.mvn/extensions.xml`, **preferring core** for deeper/earlier Maven API integration. Do not declare the same cache extension **in both POM and `.mvn`** thinking it improves reliability; duplicate registration can cause unpredictable behavior.

### 7.4. Why Is Early Core Extension Loading Necessary?

A custom lifecycle participant may want to receive `afterSessionStart`; if Maven only registered it while reading a POM build extension, that callback would already have passed. The Maven 3 lifecycle extension guide highlights this as a practical distinction between early and late loading.

Some core extensions interact with Maven dependency injection components or resolver behavior. Consequently, they are more prone to API/classloader compatibility conflicts than an ordinary Mojo operating on files after `compile`.

## 8. Other Ways to Register Core Extensions

Maven's Guide to Using Extensions and Configuring Maven note:

| Method | Scope | Notes |
| --- | --- | --- |
| `.mvn/extensions.xml` | Project/multi-module | Most common; can be version-controlled |
| `-Dmaven.ext.class.path=...` | Maven 3.x CLI invocation | Depends on local JARs and runtime support |
| `${maven.home}/lib/ext` | Maven installation | Global to that Maven install; hard to standardize across machines |
| `${user.home}/.m2/extensions.xml` | User (Maven 3.10+) | Can affect multiple projects for the same user |
| `${maven.home}/conf/extensions.xml` | Installation (Maven 3.10+) | Broad scope; requires governance |

Those settings/configs do not turn a core extension into a `plugin goal`. `.mvn/maven.config` is also a **different file**: it stores CLI arguments, not a replacement for `.mvn/extensions.xml`.

**Critical risk:** an untrusted source repository can include `.mvn/extensions.xml`, causing Maven to download and run an extension before reaching `compile`. Never supply release tokens to untrusted PR builds; verify extension GAV, version, source provenance, and permissions before running.

## 9. Classloading and Component Registration

### 9.1. Plugin Realm

Plugin goals execute in a class realm prepared by Maven for that plugin. In a consumer project, `build/plugins/plugin/dependencies` can supply extra dependencies to that plugin itself, without bundling them into the main application artifact.

### 9.2. Build Extension Realms

Per the Maven Classloading Guide, each build extension and each plugin marked `extensions=true` gets its own extension realm; Sisu/Plexus components are discovered and registered in the Maven container. The project realm sees APIs/classes exported by active build extensions. Extension realms do not automatically share all private dependency classes with each other. Hence assuming "build extension A has JAR X, so plugin B can import X" is risky.

### 9.3. Core Extension Realm

Core extensions load early into the appropriate core classloading/container setup. Core APIs between Maven 3 and Maven 4 can differ, and implementations may use Sisu/JSR-330/Plexus SPIs. Do not treat a `NoClassDefFoundError` during a Maven 4 upgrade as a missing library in the application POM; it may be a binary incompatibility between the extension and Maven core.

### 9.4. `classLoadingStrategy`

Newer core descriptor schemas offer `classLoadingStrategy` values such as `self-first`, `parent-first`, and `plugin` per Maven 3-LATEST docs. Do not tweak the strategy arbitrarily or copy the tag into a 1.0.0 schema; verify exact runtime and API support first.

## 10. Writing a Custom Core/Build Extension vs. Writing a Mojo

In Maven 3, extension points can include:

- `org.apache.maven.AbstractMavenLifecycleParticipant` for lifecycle callbacks.
- `org.apache.maven.eventspy.AbstractEventSpy` for events.
- JSR-330/Sisu/Plexus components resolved via Maven dependency injection.
- Components managing lifecycle/packaging mappings or transports.

An extension is not discovered just because it has a Java class with an `execute()` method. It needs the **right Maven SPI and component metadata/index**.

### 10.1. Illustrative Maven 3 Lifecycle SPI Code

This is an **illustrative fragment**, not a standalone runnable Java project; building it for real requires a Maven extension POM, `maven-core` in `provided` scope, `javax.inject`/Sisu indexing, and a matching Maven 3 API version:

~~~java
import javax.inject.Named;
import javax.inject.Singleton;
import org.apache.maven.AbstractMavenLifecycleParticipant;
import org.apache.maven.execution.MavenExecutionException;
import org.apache.maven.execution.MavenSession;

@Named("audit-lifecycle")
@Singleton
public final class AuditLifecycleExtension
        extends AbstractMavenLifecycleParticipant {

    @Override
    public void afterProjectsRead(MavenSession session)
            throws MavenExecutionException {
        System.out.println(
                "Projects loaded: " + session.getProjects().size());
    }
}
~~~

Do not run the class with `java AuditLifecycleExtension` expecting Maven to invoke it. It must be packaged, have metadata generated, and be registered as an extension. For Maven 4, consult migration API/documentation rather than copying Maven 3 internals verbatim.

### 10.2. Which Mechanism Fits a Policy Check at `verify`?

A security/quality check that reads compiled classes and reports PASS/FAIL at `verify` should be an **ordinary Mojo**. Writing a core extension for it adds coupling and debugging pain without adding value. Choose a core extension only when you must observe or alter Maven **before the project execution plan is constructed**.

## 11. Decision Tree for Picking the Right Tool

~~~text
Do you need a task/goal in the build lifecycle?
       |
       +-- YES --> ordinary Maven plugin / Mojo
       |           -> bind goal to phase via executions
       |
       +-- NO  --> Do you need a new packaging/lifecycle mapping,
                   or a project/build component?
                    |
                    +-- YES --> build extension
                    |           -> build/extensions
                    |           -> or plugin extensions=true
                    |
                    +-- NO  --> Do you need a Maven hook earlier than POM,
                                core/session behavior?
                                 |
                                 +-- YES --> core extension
                                 |           -> .mvn/extensions.xml
                                 |
                                 +-- NO  --> project dependency,
                                             settings, or another tool
~~~

Selection examples:

| Scenario | What to Choose? | Why? |
| --- | --- | --- |
| Compile Java 17 | Compiler plugin | Goal already exists |
| Run JUnit | Surefire/Failsafe plugin | Test goal |
| Generate sources | Codegen plugin at `generate-sources` | No core hook needed |
| Custom `greet` | Ordinary `@Mojo` | Single action with parameters |
| OSGi `bundle` packaging | Felix build extension | Registers packaging mapping |
| Maven-level build cache | Apache Maven Build Cache core extension | Docs recommend early registration |
| Need `afterSessionStart` callback | Core extension | Build extension loads too late |
| Download app library | `project.dependencies` | Not a Maven extension |
| Maven plugin needs its own library | Plugin POM/dependencies | Correct realm |
| Site report | Reporting plugin | Report goal, not core |
| Repo credential config | `settings.xml` | No extension needed for credentials |

## 12. Multi-Module, Inheritance, and Project Boundaries

In a reactor:

~~~text
company-parent/
├── pom.xml               packaging=pom
├── app/pom.xml           packaging=jar
└── osgi-module/pom.xml   packaging=bundle
~~~

- The parent can manage plugin versions in `pluginManagement`, without automatically creating new executions.
- `app` does not need the Felix extension just because `osgi-module` uses `bundle` packaging.
- Build extensions are affected by project POM/inheritance and the project's extension realm; do not assume every child sees every class.
- Core `.mvn/extensions.xml` typically sits at the root project/multi-module directory Maven is invoked on, affecting the whole Maven session/reactor.
- Changing a core extension can alter behavior across many modules; run full build/regression tests.
- Parallel Maven `-T` requires custom Mojos/extensions to manage shared state properly, not merely setting `threadSafe=true` and hoping.

## 13. Compatibility Across Maven 3.9, 3.10, and Maven 4

### 13.1. Maven 3.9.x

`.mvn/extensions.xml` has been supported since Maven 3.3.1, while **Build Cache Extension 1.3.0** requires Maven 3.9+. The custom plugin examples above use `maven-plugin-api` `3.9.16` and Plugin Tools `3.16.0`; verify exact Maven version and Java toolchain in CI.

### 13.2. Maven 3.10+

Maven also reads `user.home/.m2/extensions.xml` and `maven.home/conf/extensions.xml` in addition to the project core descriptor. Those entries can cause different behavior between a laptop and CI despite identical POM sources.

### 13.3. Maven 4

Maven 4 introduces its own APIs, descriptor schemas, and plugin tooling, including core descriptor 1.2.0 with new configuration elements. Extensions relying on Maven 3 internals may need upgrades/migration. Never simply point the Maven Wrapper at Maven 4 and claim compatibility without running integration tests. Fields like `classLoadingStrategy`/`configuration` must match the exact model schema/version.

## 14. Diagnosing Plugin and Extension Errors

### 14.1. `Unknown packaging: bundle`

Maven has not received the lifecycle mapping; check Felix Plugin version, `extensions=true`, and repository resolution. Do not try to fix it by adding `<dependency>maven-bundle-plugin</dependency>` to the runtime project.

### 14.2. Custom Goal Does Not Run

`@Mojo(defaultPhase)` does not auto-bind across all POMs. Check `build/plugins/plugin/executions` and goals. `pluginManagement` may only be managing the version. `mvn help:describe` inspects a goal without running it.

### 14.3. `No plugin descriptor found`

Check `<packaging>maven-plugin</packaging>` in the plugin producer, Maven Plugin Tools `descriptor` goal, version, class annotations, and `META-INF/maven/plugin.xml` in the JAR. Do not add a core extension to fix it.

### 14.4. `No plugin found for prefix`

Custom `groupId=dev.example` may not be in default `pluginGroups`. Invoke fully-qualified `dev.example:maven-greeting-plugin:1.0.0:greet` after local install or remote deploy.

### 14.5. Core Extension Fails to Load

Check `.mvn/extensions.xml` location, XML descriptor and GAV, Maven version, and whether repository/mirror/credentials/TLS can fetch the extension artifact during bootstrap. When early resolution fails, even `help:effective-pom` cannot run.

### 14.6. Core Extension Loads Yet Build Completes Unchanged (`BUILD SUCCESS`)

Some extensions only alter Maven runtime behavior (cache, listeners, metrics) rather than exposing a visible goal. Check loading logs, extension config, cache hits/events verification, and compare against disabled behavior.

### 14.7. Early Callback Does Not Fire with a Build Extension

`afterSessionStart` may already have occurred before the build extension was registered. Use a core extension when the SPI requires it; changing `<phase>` on a plugin execution will not fix it.

### 14.8. `ClassNotFoundException`, `NoClassDefFoundError`

Check which realm contains the class, extension/plugin transitive dependency versions, `provided` scopes, and JDK/Maven API compatibility. Never drop arbitrary JARs into Maven's `lib/ext` or lean on the project classpath to fix everything.

### 14.9. `NoSuchMethodError` After Upgrading Maven

The extension was compiled against different Maven APIs than the runtime, breaking binary compatibility. Pin the Maven Wrapper, upgrade to a supported extension version, and run integration tests before merging.

### 14.10. Extension Declared Twice

If Build Cache Extension is in both POM `build/extensions` and `.mvn/extensions.xml`, behavior can become unpredictable. Pick one mechanism per the docs; do not use both as a fallback.

### 14.11. Older Docs vs. New Classloading Flags

Maven 3/4 have different schemas/versions; do not copy `classLoadingStrategy` or `configuration` into an older descriptor when the parser does not support it. Read the Maven Embedder CoreExtensions Reference for your exact version.

### 14.12. Local Maven Cache Masks Errors

`mvn -o` may succeed on a laptop while a new extension/plugin is uncached in CI. Use `mvn -B -ntp -Dmaven.repo.local=./.m2-isolated clean package` to test independent resolution when network access is permitted; do not rush to delete `~/.m2`.

### 14.13. Bootstrap Extension Leaks Secrets

Core extensions load early and are executable code inside the Maven process. Audit `.mvn/extensions.xml` in PRs, withhold release tokens from untrusted builds, pin artifacts, and store credentials in a CI secrets manager.

### 14.14. Test-Phase Plugin Needs No Early Hook

If a plugin only runs tests or generates a report, an ordinary plugin goal suffices. Converting it into an extension widens privileges and coupling unnecessarily.

## 15. Practical Verification Workflow

### Step 1 — Maven/JDK Versions

~~~bash
mvn -version
java -version
~~~

In projects with Maven Wrapper, run `./mvnw -version` or `mvnw.cmd -version`. Know the runtime so you choose compatible plugin/extension APIs.

### Step 2 — Inspect the Effective POM

~~~bash
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
~~~

Inspect `build/plugins`, `build/extensions`, `pluginManagement`, `executions`, `packaging`, and `profiles`. Core descriptor `.mvn/extensions.xml` sits outside the effective POM and must be read separately.

### Step 3 — Inspect Maven Plugin Goals

~~~bash
mvn -B -ntp help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.14.0 -Dgoal=compile -Ddetail
~~~

`help:describe` reads the descriptor without running `compile`. To execute the goal, run `compiler:compile` or `mvn compile` through the lifecycle.

### Step 4 — Inspect the JAR Plugin Descriptor

~~~bash
jar tf target/maven-greeting-plugin-1.0.0.jar
~~~

Look for `META-INF/maven/plugin.xml`. If the JAR is an ordinary application library without a descriptor, do not invoke it as a Maven plugin.

### Step 5 — Verify Build Extension Packaging

With Felix, check `packaging=bundle` and `extensions=true`, then inspect manifest `Bundle-SymbolicName`. If Maven fails during model-building, debug `Unknown packaging` instead of editing Java source.

### Step 6 — Verify Core Extension Startup

Inspect `.mvn/extensions.xml`, Maven runtime, extension GAV, cache extension INFO logs, and local cache data. Avoid posting `-X` logs containing corporate paths/URLs/secrets to public issues.

### Step 7 — Compare in CI

Run a clean build in an independent workspace/cache with pinned Maven/JDK/plugin versions, and compare behavior with the extension enabled vs. disabled per docs. For build caching, verify output correctness, not merely build speed.

## 16. Selection and Implementation Checklist

- [ ] Does the task need only a goal, or genuinely a Maven component/lifecycle hook?
- [ ] Preferred an ordinary plugin if sufficient.
- [ ] Plugin producer has `packaging=maven-plugin` and `plugin.xml` descriptor if authoring a Mojo.
- [ ] Custom goals have `executions` or are invoked directly; never rely on `defaultPhase` alone.
- [ ] Plugin versions, Maven runtime, and JDK are pinned.
- [ ] Understand `build/extensions/extension` vs. plugin `extensions=true`.
- [ ] Do not confuse runtime dependencies with extension/plugin classpaths.
- [ ] Custom `packaging` has a valid provider/lifecycle mapping.
- [ ] Core descriptor sits at `.mvn/extensions.xml` with a matching schema.
- [ ] No duplicate loading of the same extension in both POM and core descriptor.
- [ ] Checked Maven 3.9/3.10/4 compatibility when upgrading versions.
- [ ] Checked class realms and Sisu/Plexus registration if writing an extension.
- [ ] Extension artifact resolves through an authorized repository/HTTPS/mirror.
- [ ] Do not enable a core extension installation-wide if only one project needs it.
- [ ] Regression tests cover multi-module/parallel builds.
- [ ] Extension artifacts are reviewed/pinned/audited as executable code.
- [ ] CI secrets are withheld from untrusted PR builds.
- [ ] Core cache extension has correctness checks rather than speed measurements alone.

## 17. Exercises and Answers

**1.** Does Maven Compiler Plugin need `<extensions>true</extensions>`? — **No:** it is an ordinary plugin providing the `compile` goal.

**2.** Does `@Mojo(defaultPhase=VALIDATE)` automatically bind the goal to every project? — **Not yet:** an execution or direct invocation is needed.

**3.** Why might `<packaging>bundle</packaging>` fail with `Unknown packaging`? — **Because** Maven has not received the lifecycle mapping from the Felix build extension.

**4.** What registration type is Build Cache Extension 1.3.0 in `.mvn/extensions.xml`? — **Core extension registration**, loaded early.

**5.** What registration type is the same JAR in `<build><extensions>`? — **Build extension registration**, loaded later; docs support both.

**6.** Can project `dependencies` alter Maven's lifecycle mapping? — **No:** that is the application classpath, not extension registration.

**7.** Does `mvn help:describe` call `GreetMojo.execute()`? — **No:** it only reads metadata/descriptor.

**8.** Does `pluginManagement` create new Mojo executions by itself? — **No**, unless the goal is bound or invoked.

**9.** To catch `afterSessionStart`, is a POM build extension sufficient? — **Usually not:** the early callback already fired; consider a core extension.

**10.** Does `.mvn/extensions.xml` require the artifact to contain Mojo goals? — **No**, it may supply only components.

**11.** What happens if `maven-greeting-plugin-1.0.0.jar` lacks `META-INF/maven/plugin.xml`? — **Maven cannot read the plugin descriptor/goals properly**; fix Plugin Tools packaging.

**12.** `mvn -o` works on a laptop yet the core extension fails in CI—is it a Maven bug? — **Not necessarily:** CI may not have cached the extension artifact or uses different settings.

**13.** What impact does user-level `.m2/extensions.xml` in Maven 3.10+ have? — **It can** affect many of the user's builds even when a project POM omits it.

**14.** Can Maven 4 reuse Java extensions built on Maven 3 internals without testing? — **No:** APIs/descriptors/classloaders may change.

**15.** Does enabling `extensions=true` make Surefire faster? — **Not automatically:** it is a loading mechanism, not an optimizer.

**16.** Can an ordinary plugin do dangerous things? — **Yes:** all build code requires trust; extensions can additionally load earlier/more broadly.

**17.** Must every extension JAR work in both core and build modes? — **No:** only when the artifact's docs explicitly state support for both.

**18.** What if you want an OSGi manifest without a custom packaging? — **You can** use the Felix goal to generate the manifest alongside the Maven JAR Plugin per Felix docs, keeping `jar` packaging.

## 18. Official Documentation

1. [Maven — Using Extensions](https://maven.apache.org/guides/mini/guide-using-extensions.html): defining and registering core/build extensions.
2. [Maven — Classloading](https://maven.apache.org/guides/mini/guide-maven-classloading.html): class realms for core/build/project/plugin.
3. [Maven — Configuring Maven](https://maven.apache.org/configure.html): `.mvn/extensions.xml` and user/global descriptors from 3.10+.
4. [Maven — Core Extensions Descriptor](https://maven.apache.org/ref/3-LATEST/maven-embedder/core-extensions.html): core GAV, schema, `classLoadingStrategy`.
5. [Maven 4 — Core Extensions Descriptor](https://maven.apache.org/components/ref/4.0.0-rc-7/api/maven-api-cli/core-extensions.html): schema `1.2.0` and new configuration.
6. [Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): lifecycle, phases, packaging mappings.
7. [Maven — Plugin Configuration](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): plugin versions, build/reporting plugins.
8. [Maven — Plugin Development](https://maven.apache.org/guides/plugin/guide-java-plugin-development): Java Maven plugin producer POM.
9. [Maven Plugin Tools — Annotations](https://maven.apache.org/plugin-tools/maven-plugin-plugin/examples/using-annotations.html): `@Mojo`, `@Parameter`, descriptor.
10. [Maven — Maven 3 Lifecycle Extensions](https://maven.apache.org/examples/maven-3-lifecycle-extensions.html): `AbstractMavenLifecycleParticipant`, early callbacks.
11. [Maven — Extension Demo Study](https://maven.apache.org/components/studies/extension-demo/): extension loading mechanisms.
12. [Maven Build Cache Extension 1.3.0](https://maven.apache.org/extensions/maven-build-cache-extension/): core/build loading options, Maven requirement.
13. [Maven Build Cache Usage](https://maven.apache.org/extensions/maven-build-cache-extension-1.3.0/usage.html): activation, cache config, and disabling.
14. [Apache Felix — Maven Bundle Plugin](https://felix.apache.org/documentation/subprojects/apache-felix-maven-bundle-plugin-bnd.html): `bundle` packaging, `extensions=true`, and bnd manifest.
15. [Apache Felix Release Catalog](https://release-catalog.apache.org/felix-maven-bundle-plugin/index.html): version `6.2.0` released 2026-09-18.
16. [Maven — Artifact Coordinates](https://maven.apache.org/repositories/artifacts.html): build extensions vs. artifact file extensions.