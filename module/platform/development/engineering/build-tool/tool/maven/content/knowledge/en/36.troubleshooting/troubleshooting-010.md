# Plugin Classloader Conflicts vs. Application Classpath in Maven

## 1. Scenario: Dependency Is Declared Yet Plugin Still Reports Missing Class

A Java application compiles cleanly and shows the library in `mvn dependency:tree`. Yet a Maven plugin fails:

~~~text
[ERROR] A required class was missing while executing ...
[ERROR] java.lang.NoClassDefFoundError: org/example/Helper
[ERROR] realm = plugin>org.example:sample-maven-plugin:1.0.0
~~~

There is no contradiction here. **Maven plugins and the application do not share a single default classpath.** The project declares dependencies to compile/run application code; a plugin runs its own code inside a **separate class realm**. Each has its own dependency graph, version mediation, and class-loading timing.

Another symptom is:

~~~text
java.lang.NoSuchMethodError: ...
~~~

The class was actually loaded, yet the JAR version inside the **executing loader** lacks the method with the binary signature the caller invokes. That is a binary compatibility problem, not merely a missing `.jar`.

This lesson belongs to **Troubleshooting**. We will isolate the exact cause before editing `pom.xml`, avoiding workarounds like adding the same dependency everywhere, modifying `$MAVEN_HOME/lib`, or wiping all of `~/.m2/repository`.

### Objectives

After this lesson, you will be able to:

1. Distinguish the **Maven core/API realm**, **plugin realm**, **build-extension realm**, and **project compile/runtime/test classpaths**.
2. Explain why `<project><dependencies>` does not automatically supply JARs to a plugin.
3. Explain why `<plugin><dependencies>` does not automatically supply JARs to an application running outside Maven.
4. Recognize `NoClassDefFoundError`, `ClassNotFoundException`, `NoSuchMethodError`, `ClassCastException`, `ServiceConfigurationError`, and `UnsupportedClassVersionError`.
5. Use `mvn -e -X`, `help:effective-pom`, `dependency:tree`, and class origins to narrow down the issue.
6. Practice on a Java 17/JUnit 5 Maven project with **two Commons Lang versions in two separate graphs**.
7. Intentionally trigger a missing-class error and fix it with the right Exec Maven Plugin configuration.
8. Distinguish `exec:java` from `exec:exec` and `java -jar` on a thin JAR.
9. Prove that **identical class names with different defining classloaders** create two distinct Java types.
10. Know when to fix plugin dependencies, project dependencies, annotation processor paths, or launcher/runtime packaging.
11. Design a CI checklist to reproduce errors, preserve exit codes, and protect debug logs.

The demo pins **Maven 3.9.x**, **Java 17+**, Maven Compiler Plugin **3.14.1**, Surefire **3.5.4**, JAR Plugin **3.4.2**, Dependency Plugin **3.10.0**, Exec Maven Plugin **3.6.4**, Commons Lang **3.17.0** (project), **3.12.0** (plugin), and JUnit Jupiter **5.11.4**. These versions are for learning purposes, not a recommendation to skip security patches in production.

---

## 2. How Maven Loads Classes: Separate Spaces

~~~text
JVM running Maven
  |
  +-- Maven core / exported API realm
  |      Maven APIs, container, and lifecycle infrastructure
  |
  +-- Build extensions (if declared)
  |      Extension realm(s) and exported API packages
  |
  +-- Plugin realm: maven-compiler-plugin
  |      Compiler plugin + plugin dependencies
  |
  +-- Plugin realm: exec-maven-plugin
  |      Exec plugin + plugin dependencies
  |      Does NOT automatically include target/classes or project dependency JARs
  |
  +-- Project classpaths resolved by Maven
         compile: classes + compile/provided dependencies
         runtime: classes + compile/runtime dependencies
         test: test-classes + classes + test dependencies
~~~

Maven uses **Plexus Classworlds** to organize realms. This diagram illustrates logical boundaries; parent/import rules have specifics depending on realm type and Maven version. The Maven **project classloader** supports build extensions and must not be confused with **project compile/runtime/test classpaths**.

### 2.1. Maven core/API

Maven core supplies APIs and build infrastructure. Plugins consume Maven APIs exported into their realm per Maven's mechanism. Adding a JAR to a project does not cause Maven core to swap its own internal libraries to that version.

### 2.2. Plugin class realm

A plugin realm typically contains:

- The plugin's resolved JAR.
- Dependencies declared in the plugin's own POM.
- Additional dependencies from `<build><plugins><plugin><dependencies>`.
- Permitted Maven API exports.

**Key point from the Apache Maven Guide to Maven Classloading:** a plugin realm **does not include project dependencies or compiled main/test classes by default**. Any plugin that genuinely needs project runtime classes must retrieve the classpath from `MavenProject` or an appropriate API and **create/manage its own loader or process**.

### 2.3. Project compile/runtime/test classpaths

Project dependencies serve code being compiled, tests, or application runtime. Maven Compiler Plugin receives the project compile classpath even though the **Compiler Plugin realm** itself remains a separate space.

### 2.4. One JVM can host multiple loaders

Maven plugins execute inside the Maven process, yet not every plugin loads the same version of a class. `exec:java` creates another classloader to run the App inside the Maven JVM. `exec:exec` spawns a separate OS process; `java -jar` from a terminal is also a separate JVM. Identify which command runs the failing code.

---

## 3. Where Should Dependencies Be Declared?

### 3.1. Application dependency

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.17.0</version>
    </dependency>
</dependencies>
~~~

Commons Lang is selected for the **project graph**. Application Java sources can import `org.apache.commons.lang3.StringUtils`.

### 3.2. Plugin dependency

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.codehaus.mojo</groupId>
            <artifactId>exec-maven-plugin</artifactId>
            <version>3.6.4</version>
            <dependencies>
                <dependency>
                    <groupId>org.apache.commons</groupId>
                    <artifactId>commons-lang3</artifactId>
                    <version>3.12.0</version>
                </dependency>
            </dependencies>
        </plugin>
    </plugins>
</build>
~~~

This dependency belongs to the **plugin graph**. It does not enter the compiled App JAR and does not replace `commons-lang3:3.17.0` on the project compile classpath.

### 3.3. Two versions across two realms is not necessarily an error

~~~text
Project:     commons-lang3:3.17.0
Exec plugin: commons-lang3:3.12.0
~~~

Errors arise only when the **classloader executing the code** receives the wrong API version, misses a class, or crosses a class-identity boundary improperly.

### 3.4. `dependencyManagement` and `pluginManagement`

`dependencyManagement` manages dependency versions in the project model; it does not automatically inject managed dependencies into plugin realms.

`pluginManagement` manages plugin versions/configuration, yet a plugin will not execute a goal merely by being listed there. When debugging, inspect the **effective POM of the failing module**, not just the root POM. Child modules can override plugin dependencies or configuration.

---

## 4. Reading the Right Exception Type

| Error/symptom | Investigation track | What not to assume |
| --- | --- | --- |
| `ClassNotFoundException` | ClassLoader/reflection failed to look up class name | Not yet proof of wrong dependency version |
| `NoClassDefFoundError` | JVM needed to define/link a class and could not resolve it | Could be missing transitive JAR or prior static init error |
| `NoSuchMethodError` | Class loaded yet lacks method descriptor | Usually binary ABI/version mismatch |
| `NoSuchFieldError` | Runtime class lacks field referenced in bytecode | Not simply a missing class file |
| `AbstractMethodError` | Incompatible interface/implementation | Likely version skew |
| `IllegalAccessError` | Linkage blocked by access flags | Not always JDK module opens |
| `ClassCastException` | Object is not the type expected by loader | Could be same FQCN under different defining loaders |
| `ServiceConfigurationError` | ServiceLoader/provider/resources/type mismatch | Inspect TCCL and service descriptors |
| `UnsupportedClassVersionError` | Classfile compiled for newer Java than running JVM | Cannot fix via project release flag |
| `InaccessibleObjectException` | Reflection/module encapsulation | Different from missing class |
| `PluginResolutionException` | Failed to download/resolve plugin artifact | Not Mojo classloading yet |
| `PluginContainerException` | Plugin/Mojo failed to start due to API/class issue | Read root cause and realm |

### 4.1. Static initialization errors

~~~text
NoClassDefFoundError: Could not initialize class ...
~~~

can follow an `ExceptionInInitializerError`. The class file exists, yet the JVM marked initialization as failed. Locate the **first cause** in the logs.

### 4.2. Binary method signature

`NoSuchMethodError` involves the method name, parameter list, and return type in the JVM descriptor. Do not look solely at current source versions and assume the runtime class carries that method.

### 4.3. Do not conflate plugin errors with application errors

A `NoClassDefFoundError` inside Mojo startup is a plugin realm/loader issue. A `NoClassDefFoundError` inside Java `main` during `java -jar` is an application runtime issue. Identical exception names **do not** imply the same place to fix.

---

## 5. Diagnostic Workflow Before Editing the POM

1. **Record the failing command**: `mvn compile`, `mvn verify`, `mvn exec:java`, `java -jar`, or forked tests?
2. **Capture the stack trace**: `Caused by`, missing FQCN/method/field, Mojo/main/test class name.
3. **Record Maven/JDK versions**: `mvn -version`, `java -version`.
4. **Inspect plugin realm**: `mvn -e -X` when a goal/plugin fails.
5. **Inspect effective POM** of the exact module and dependency scopes.
6. **Locate class source/loader** via `CodeSource`, `getClassLoader`, `jar tf`, and `javap`.
7. **Fix the right graph**, then rerun the failing goal and the full Maven verify/test suite.

### 5.1. Maven debug

~~~bash
mvn -e -X clean verify
~~~

Or the exact failing goal:

~~~bash
mvn -e -X exec:java
~~~

Maven logs may look like:

~~~text
[DEBUG] Created new class realm plugin>org.codehaus.mojo:exec-maven-plugin:3.6.4
[DEBUG] Populating class realm ...
[DEBUG] Included: org.apache.commons:commons-lang3:jar:3.12.0
~~~

**Log lines illustrate the format, not exact output across every Maven version.** Read the actual loaded JAR versions and realm identities.

`-e` enables stack traces; `-X` enables debug logging. `-q` suppresses logs and is unsuitable for tricky classloading bugs. Debug logs can reveal repository URLs/secret-bearing config, so review for sensitive info before sharing.

### 5.2. Effective POM

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

Inspect **two distinct branches**: top-level `dependencies` and `build/plugins/plugin/dependencies`. Check plugin `version`, `configuration`, profiles, and child overrides as well.

### 5.3. Project dependency tree

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree
~~~

Or filtered:

~~~bash
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

This command does not list JARs in plugin realms; it shows the **project dependency graph**.

### 5.4. Project classpath

~~~bash
mvn dependency:build-classpath -Dmdep.outputFile=target/project-classpath.txt
~~~

The file records the project's dependency classpath per goal/options. Never treat it as proof that a plugin realm holds the same JARs.

### 5.5. Exec goal help

~~~bash
mvn org.codehaus.mojo:exec-maven-plugin:3.6.4:help -Ddetail=true -Dgoal=java
~~~

Reveals official plugin parameters: `includeProjectDependencies`, `includePluginDependencies`, `classpathScope`, and `addOutputToClasspath`.

---

## 6. Runnable Java 17 Maven Demo with Two Commons Lang Versions

Single-module project with **3 files**:

~~~text
maven-realm-boundary-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/realm/App.java
    └── test/java/vn/example/realm/AppTest.java
~~~

Purpose: the project uses Commons Lang **3.17.0**, while Exec Plugin declares its own dependency on Commons Lang **3.12.0**. Then we toggle the classpath constructed by `exec:java`.

**Careful distinction:** `exec:java` intentionally builds a loader to run App inside the Maven JVM. It does not mean ordinary plugins load project classes into their plugin realms automatically; they remain separated.

### 6.1. Complete `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>maven-realm-boundary-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <demo.includeProjectDependencies>true</demo.includeProjectDependencies>
        <demo.includePluginDependencies>false</demo.includePluginDependencies>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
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
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.realm.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.10.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.6.4</version>
                <configuration>
                    <mainClass>vn.example.realm.App</mainClass>
                    <classpathScope>runtime</classpathScope>
                    <includeProjectDependencies>${demo.includeProjectDependencies}</includeProjectDependencies>
                    <includePluginDependencies>${demo.includePluginDependencies}</includePluginDependencies>
                    <addOutputToClasspath>true</addOutputToClasspath>
                </configuration>
                <dependencies>
                    <dependency>
                        <groupId>org.apache.commons</groupId>
                        <artifactId>commons-lang3</artifactId>
                        <version>3.12.0</version>
                    </dependency>
                </dependencies>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Explanation:

- `commons-lang3:3.17.0` in top-level `<dependencies>` serves project compile/test/runtime.
- `commons-lang3:3.12.0` under Exec `<plugin><dependencies>` serves the plugin graph.
- `demo.includeProjectDependencies` / `demo.includePluginDependencies` drive effective goal config, allowing mode switching via CLI `-Ddemo...`.
- `addOutputToClasspath=true` keeps `target/classes` on the application loader even when project **dependency JARs** are disabled.
- `classpathScope=runtime` supplies compile/runtime project dependencies when enabled.
- Having two versions in two places is an **intentional experiment**, not a recommendation to copy verbatim to production.

### 6.2. `App.java`

File `src/main/java/vn/example/realm/App.java`:

~~~java
package vn.example.realm;

import java.net.URL;
import java.security.CodeSource;
import java.security.ProtectionDomain;
import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String normalize(String input) {
        return StringUtils.capitalize(StringUtils.trimToEmpty(input));
    }

    public static String libraryOrigin() {
        ProtectionDomain domain = StringUtils.class.getProtectionDomain();
        CodeSource source = domain == null ? null : domain.getCodeSource();
        URL url = source == null ? null : source.getLocation();
        return url == null ? "unknown" : url.toExternalForm();
    }

    public static void main(String[] args) {
        System.out.println("APP_RESULT=" + normalize("  maven  "));
        System.out.println("LANG_ORIGIN=" + libraryOrigin());
    }
}
~~~

When the right Commons Lang class is supplied by the loader, **the exact first output line**:

~~~text
APP_RESULT=Maven
~~~

The second line starts with `LANG_ORIGIN=` followed by a machine-specific URL/path, e.g. for reference:

~~~text
LANG_ORIGIN=file:/.../commons-lang3/3.17.0/commons-lang3-3.17.0.jar
~~~

This is **not** fixed absolute stdout. If `CodeSource` is absent, App prints `LANG_ORIGIN=unknown`. `CodeSource` identifies the actual JAR; never assert against an absolute path in unit tests.

### 6.3. `AppTest.java`

File `src/test/java/vn/example/realm/AppTest.java`:

~~~java
package vn.example.realm;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void normalizesInput() {
        assertEquals("Maven", App.normalize("  maven  "));
    }

    @Test
    void treatsNullAsEmpty() {
        assertEquals("", App.normalize(null));
    }
}
~~~

There are **two** JUnit 5 tests. They run on the project test classpath and do not rely on the plugin-level 3.12.0 version.

---

## 7. Run Baseline and Inspect Origin

At the project root:

~~~bash
mvn -version
java -version
mvn -B -ntp clean verify
~~~

When Maven/JDK, network/repositories, and sources align, expected outcome:

~~~text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

This is **expected from the demo source/POM**, not a claim that the author ran Maven live.

After building:

~~~bash
mvn -q exec:java
~~~

Expect first line:

~~~text
APP_RESULT=Maven
~~~

Check the `LANG_ORIGIN` line. Normally it points to project Commons Lang 3.17.0. If it differs, inspect effective POM, project classpath, and actual loader settings.

### 7.1. Note on standalone goal invocation

`mvn exec:java` does not guarantee compiling the project before each call. On a clean checkout lacking `target/classes`, it can fail unable to find the main class. Run:

~~~bash
mvn -B -ntp compile exec:java
~~~

or `clean verify` first. This is a **timing/build output issue**, not something to fix by stuffing `src/main/java` into the plugin realm.

---

## 8. Intentionally Trigger Missing Class

After `mvn clean verify`, run:

~~~bash
mvn -e \
  "-Ddemo.includeProjectDependencies=false" \
  "-Ddemo.includePluginDependencies=false" \
  exec:java
~~~

The POM still sets `addOutputToClasspath=true`, so the App loader sees `target/classes`. Yet it receives neither project nor plugin dependency JARs; when invoking `StringUtils`, the Maven goal is expected to fail with a nested cause like:

~~~text
java.lang.NoClassDefFoundError: org/apache/commons/lang3/StringUtils
~~~

Maven/Exec Plugin may wrap the exception and format the console message differently, so **do not treat this sample as the exact full log**.

### 8.1. Which loader failed here?

**The application execution classloader created by Exec Plugin**, not evidence that Exec Mojo failed to load into the **plugin realm**. The identical exception class can arise from two different loaders. That is why knowing where code fails is critical.

### 8.2. Why won't adding Commons Lang to project dependencies fix it?

The project already has the dependency. However, `includeProjectDependencies=false` intentionally withholds project dependency JARs from the application execution loader. Bumping versions or deleting cache does not flip a `false` flag.

### 8.3. Restore with the right flag

~~~bash
mvn -q \
  "-Ddemo.includeProjectDependencies=true" \
  "-Ddemo.includePluginDependencies=false" \
  exec:java
~~~

First line returns to:

~~~text
APP_RESULT=Maven
~~~

---

## 9. Run with Plugin Dependencies: Observe the Boundary

Try enabling only plugin dependencies:

~~~bash
mvn -q \
  "-Ddemo.includeProjectDependencies=false" \
  "-Ddemo.includePluginDependencies=true" \
  exec:java
~~~

Because the plugin graph declares Commons Lang 3.12.0 and the demo's `StringUtils` methods exist in that version, the app can print:

~~~text
APP_RESULT=Maven
LANG_ORIGIN=file:/.../commons-lang3/3.12.0/commons-lang3-3.12.0.jar
~~~

The `LANG_ORIGIN` line is an **illustrative path** only; always inspect actual output because dependency mediation, loader/classpath ordering, and repo paths vary.

### 9.1. Why shouldn't a plugin library be used as an application runtime library?

When launching the App via the Java launcher outside Maven, Exec Plugin's dependencies do not exist automatically. An application needing a runtime library must declare and distribute it via **project runtime dependencies**. Never leave plugin-only mode as a production “fix”.

### 9.2. Enabling both can create duplicate classes

~~~bash
mvn -q \
  "-Ddemo.includeProjectDependencies=true" \
  "-Ddemo.includePluginDependencies=true" \
  exec:java
~~~

Now the App loader may hold two JAR versions containing the same class names. **Do not guess which version wins** from POM order. Inspect actual origin, effective flags, and classpath order, and strive to expose only a single compatible version inside one execution loader.

---

## 10. Thin JAR and `java -jar` Errors Are Not Plugin Realm Errors

The demo POM uses Maven JAR Plugin to build a thin JAR, **not embedding** Commons Lang classes. Running:

~~~bash
java -jar target/maven-realm-boundary-demo-1.0.0.jar
~~~

can fail with `NoClassDefFoundError` because the Java launcher knows nothing about Maven's local dependency repository.

This is an **application runtime classpath issue**, not Maven Plugin Realm. `Main-Class` in the manifest locates the entry point, yet does not transitively bring libraries along.

Bash/Linux/macOS, assuming the default Maven repo:

~~~bash
java -cp \
  "target/classes:$HOME/.m2/repository/org/apache/commons/commons-lang3/3.17.0/commons-lang3-3.17.0.jar" \
  vn.example.realm.App
~~~

First line:

~~~text
APP_RESULT=Maven
~~~

Adjust the path if using a custom Maven local repo. On Windows use `;` instead of `:`. Proper deployment options include thin JAR + `lib` launcher, Shade/Assembly distributions, or Spring Boot executable JARs when using that framework.

**Never copy all Maven plugin dependencies into application runtime** just to fix `java -jar`.

---

## 11. Inspecting Defining Loader and CodeSource

Java snippet to place near the failure site:

~~~java
Class<?> type = org.apache.commons.lang3.StringUtils.class;
System.out.println("name=" + type.getName());
System.out.println("loader=" + type.getClassLoader());

java.security.ProtectionDomain domain = type.getProtectionDomain();
java.security.CodeSource source =
        domain == null ? null : domain.getCodeSource();
System.out.println("origin=" +
        (source == null ? "unknown" : source.getLocation()));
~~~

This is a **snippet**, not a standalone file: it requires Commons Lang as a compile dependency. Place it in App if App fails, or in the plugin if the Mojo fails. Logging class origin inside App **does not** prove the plugin realm uses the same JAR.

### 11.1. Loader and TCCL can differ

~~~java
Thread.currentThread().getContextClassLoader()
~~~

is the **thread context classloader (TCCL)**. Frameworks such as `ServiceLoader` rely on TCCL. The defining loader of `SomeClass.class` can differ from TCCL. Whenever a plugin temporarily switches TCCL, it must save and restore it inside `finally` so later executions are unaffected.

### 11.2. CodeSource is not always present

`ProtectionDomain.CodeSource` can be null for custom loaders; `App.libraryOrigin()` explicitly prints `unknown` in that case. Never cast every loader to `URLClassLoader`: Maven Classworlds and Java 9+ use distinct loader implementations.

### 11.3. Bootstrap loader

`String.class.getClassLoader()` can return null because bootstrap classes are defined by the bootstrap loader; this is not a missing class.

---

## 12. Pure Java 17 Demo: Same Class Name, Two Java Types

Create a separate directory:

~~~text
loader-identity-demo/
└── src/vn/example/identity/
    ├── Token.java
    └── LoaderIdentityDemo.java
~~~

### 12.1. `Token.java`

~~~java
package vn.example.identity;

public final class Token {
    public Token() {
    }
}
~~~

### 12.2. `LoaderIdentityDemo.java`

~~~java
package vn.example.identity;

import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public final class LoaderIdentityDemo {
    private LoaderIdentityDemo() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Expected directory with compiled Token.class"
            );
        }

        Path path = Path.of(args[0]).toAbsolutePath();
        URL url = path.toUri().toURL();

        try (URLClassLoader first =
                     new URLClassLoader(new URL[] {url}, null);
             URLClassLoader second =
                     new URLClassLoader(new URL[] {url}, null)) {

            String name = "vn.example.identity.Token";
            Class<?> a = Class.forName(name, true, first);
            Class<?> b = Class.forName(name, true, second);
            Object valueA = a.getDeclaredConstructor().newInstance();

            System.out.println("sameName="
                    + a.getName().equals(b.getName()));
            System.out.println("sameClass=" + (a == b));
            System.out.println("compatible=" + b.isInstance(valueA));
        }
    }
}
~~~

### 12.3. `javac` and `java`

From `loader-identity-demo` root:

~~~bash
javac -d isolated-classes src/vn/example/identity/Token.java
javac -d launch-classes src/vn/example/identity/LoaderIdentityDemo.java
java -cp launch-classes vn.example.identity.LoaderIdentityDemo isolated-classes
~~~

**Exact stdout:**

~~~text
sameName=true
sameClass=false
compatible=false
~~~

Both `URLClassLoader` instances have parent `null` and define `Token` independently from the exact same bytecode file. Thus class names match yet Java types differ. If plugin and project loaders each define a shared API type separately, passing objects across the boundary causes `ClassCastException`.

**Note:** Maven uses import/delegation rules; do not assume every Maven plugin duplicates classes this way. This experiment demonstrates the rule that **the defining loader is part of type identity**.

---

## 13. Diagnosing `NoSuchMethodError` with Class Origin and `javap`

When plugin code compiled against a newer library version runs in a realm holding an older version, bytecode invokes a method absent from the runtime class:

~~~text
java.lang.NoSuchMethodError: ...
~~~

Identify three facts:

1. **Who calls the method?** Mojo, test, application, or processor?
2. **Where is the class loaded from?** JAR URL/CodeSource, plugin `-X` realm.
3. **What is in the binary descriptor?** Run `javap` on that exact JAR.

Illustrative commands:

~~~bash
jar tf path/to/library.jar
javap -classpath path/to/library.jar -public com.example.Library
javap -classpath path/to/library.jar -s com.example.Library
~~~

Replace placeholder paths/classes with actual artifacts. `javap -s` prints descriptors to spot mismatched overloads or return types.

If the mismatch is inside a **plugin realm**, upgrade to a compatible plugin or add the library under `<plugin><dependencies>` where supported by the plugin. If it is inside **App runtime**, fix project dependencies/launcher. Never force Maven core to load a project version by hacking a global `CLASSPATH`.

---

## 14. `ServiceLoader` and Java Module/Resource Visibility

`java.util.ServiceLoader` and similar frameworks inspect `META-INF/services` to locate providers. If a provider exists in a JAR yet is invisible to the searching loader, or provider and interface live in different loaders, you can hit:

~~~text
java.util.ServiceConfigurationError:
  java.some.Service: Provider vn.example.Provider not found
~~~

When encountering this:

- Check the service interface's loader.
- Check the provider class's loader/CodeSource.
- Check `META-INF/services/<service-interface>` inside the right JAR.
- Check provider transitive dependencies.
- Check TCCL and realm imports.
- Check whether Shade Plugin relocated classes without transforming service resources.

Never dump all libraries into a plugin realm just to make `ServiceLoader` find them. Design a clean **shared API type boundary** and configure loaders/service discovery properly.

---

## 15. Annotation Processors Differ from Application Runtime

Maven Compiler Plugin can use a dedicated **annotation processor path**, such as `annotationProcessorPaths`. When processor code lacks a helper class, fixing **processor dependencies/path** may be required; adding the helper to application runtime dependencies will not necessarily help.

Check:

- Compiler plugin version/config and processor discovery.
- Processor artifact + transitive dependencies.
- JDK/compiler version.
- Processor path, generated sources, and phase timing.

The same principle applies to Surefire test provider classpaths, Failsafe integration tests, and plugins with custom runtime loaders: **each has its own designed scope/loader**.

---

## 16. Authoring Custom Maven Plugins: `requiresDependencyResolution`

A Mojo needing to inspect the project runtime dependency graph can declare:

~~~java
@org.apache.maven.plugins.annotations.Mojo(
    name = "inspect",
    requiresDependencyResolution =
        org.apache.maven.plugins.annotations.ResolutionScope.RUNTIME
)
public final class InspectMojo
        extends org.apache.maven.plugin.AbstractMojo {

    @Override
    public void execute()
            throws org.apache.maven.plugin.MojoExecutionException {
        getLog().info("Inspect goal running");
    }
}
~~~

**Illustrative snippet only.** Building a real Maven plugin requires `packaging=maven-plugin`, Maven Plugin Plugin to generate descriptors, and plugin API/annotation dependencies. The snippet above does not load any project classes yet.

`requiresDependencyResolution=RUNTIME` asks Maven to resolve project runtime dependencies so the Mojo can **access the project classpath** from `MavenProject`/APIs; it does not mix those JARs into the plugin realm. If the plugin must execute project classes, the author should create a controlled classloader or process, restore TCCL, and close resources cleanly per lifecycle.

Never load and run static initializers of untrusted code if the task only requires inspecting bytecode.

---

## 17. Shade/Relocation and API Boundaries

When a plugin needs its own implementation library that risks colliding with shared APIs, plugin authors can **shade/relocate** implementation dependencies into a private namespace:

~~~text
com.vendor.internal.Helper
    -> vn.example.plugin.shaded.com.vendor.internal.Helper
~~~

This does not solve every conflict. ServiceLoader descriptors, reflection, and resources may require transformers. **Never blindly relocate Maven core APIs or shared interfaces**, as that breaks class identity expected by the framework.

Distinguish:

- Plugin-level dependency: supplies libraries for the **Mojo**.
- Project-level dependency: supplies libraries for **App** compile/run.
- Annotation processor path: classpath for processors.
- Custom loader/launcher: executes project code purposefully.
- Shade/relocate: rewrites package names of implementation dependencies inside a managed artifact.

---

## 18. Maven Local Repository Does Not Break Realm Boundaries

Deleting `~/.m2/repository` will not give a plugin access to project dependencies. While POM/config remain wrong, Maven simply re-downloads the same plugins/JARs and repeats the failure.

Consider cache refresh only when evidence shows a corrupted artifact, `.lastUpdated` from a failed download, stale SNAPSHOTs, wrong local `mvn install` artifacts, or anomalous mirror metadata.

Test a sandbox repository:

~~~bash
mvn -B -ntp "-Dmaven.repo.local=.m2-diagnostic/repository" clean verify
~~~

If the fresh repository passes, investigate cache/origin; if both fail with the same plugin classloading cause, fix the POM/plugin design.

`mvn -U` tells Maven to recheck updated snapshots/missing releases per update policy; it **does not** fix plugin realms.

---

## 19. Multi-module/CI/IDE: Avoid Misdiagnosis

A reactor can include both a custom plugin module and an App module. If App invokes an unresolved plugin lacking a plugin descriptor, the failure may be `PluginResolutionException` or `NoPluginFoundForPrefixException` — **distinct** from `NoClassDefFoundError` once the Mojo starts executing.

When suspecting plugin prefix resolution:

~~~bash
mvn org.codehaus.mojo:exec-maven-plugin:3.6.4:java
~~~

A fully-qualified command pins the exact plugin GAV/goal, though it will not fix every loader error.

Maven Wrapper, IDE bundled Maven, and CI runners may use different JDKs/Mavens. Unpinned plugin versions, differing `settings.xml`/mirrors, active profiles, or module selections also cause drift.

Collect:

~~~bash
mvn -version
java -version
mvn help:effective-pom
mvn dependency:tree
mvn -e -X exec:java
~~~

Inspect exact **goal, Maven/JDK versions, module, and profiles**. Do not compare an IDE running only `compile` against CI running `verify` + codegen and assume they tested the same classloader.

### 19.1. Do not mask exit codes in CI

Bash:

~~~bash
set -o pipefail
mvn -e -X exec:java | tee build-debug.log
status=$?
exit "$status"
~~~

Without `pipefail`, you capture `tee`'s exit code rather than Maven's. Never use `-fn` or `|| true` as a release quality gate. When saving debug logs, always check for secrets/URLs/configs.

---

## 20. Quick Troubleshooting

| Symptom | Inspect first | Resolution |
| --- | --- | --- |
| Mojo missing `Helper` | Plugin realm dump, plugin deps | Pin compatible plugin/dependency version |
| Project compiler missing `StringUtils` | Project compile deps | Add project dependency with right scope |
| App missing `StringUtils` during `exec:java` | Exec flags and runtime classpath | Include project deps, compile first |
| App missing `StringUtils` during `java -jar` | Thin JAR launcher | Package runtime libs/launcher |
| Plugin `NoSuchMethodError` | Actual version in plugin realm | Inspect method signature, align plugin |
| Unit test CNFE | Surefire/JUnit test classpath | Fix test deps/provider/fork config |
| Annotation processor NCDFE | Processor path | Fix processor dependencies |
| `Token` cannot cast to `Token` | Different defining loaders | Shared API boundary/loader strategy |
| `ServiceLoader` provider not found | TCCL, service file, provider deps | Align resource/type visibility |
| `UnsupportedClassVersionError` | Java running Maven too old | Compatible JDK/plugin |
| `PluginResolutionException` | Maven repo/plugin artifact | Fix coordinates/settings/credentials |
| IDE passes, CI fails | JDK/Maven/plugin/profile drift | Align environments and logs |
| Deleting cache still fails | Class realm separation unchanged | Fix the right dependency graph/config |

---

## 21. Exercises

**Exercise 1.** Why does project dependency Commons Lang 3.17.0 not make the Exec Plugin realm automatically use that version?

**Exercise 2.** Create the exact three demo files, run `mvn clean verify`, check both JUnit tests, and run `mvn -q exec:java`. What is the first output line?

**Exercise 3.** Using `LANG_ORIGIN`, distinguish the class origin in project-only mode from plugin-only mode.

**Exercise 4.** Turn off both `demo.includeProjectDependencies` and `demo.includePluginDependencies`. Why is `App` found while `StringUtils` is missing?

**Exercise 5.** Restore project=true/plugin=false. Why is this better than bumping versions or wiping cache in the experiment?

**Exercise 6.** Enable project=false/plugin=true. Why does App work with plugin dependencies, yet why must production never deploy this way?

**Exercise 7.** Enable both true. What must you check before concluding which Commons Lang version loaded?

**Exercise 8.** Run `java -jar` on the thin JAR. Why doesn't the runtime automatically know about Maven's local repository?

**Exercise 9.** Using `mvn -e -X`, find the plugin realm and inspect its dependencies. Why can't project `dependency:tree` replace this step?

**Exercise 10.** A plugin calls a Guava 32.x method while its realm holds an older release. Where do you diagnose and fix?

**Exercise 11.** Run the two-`URLClassLoader` demo. Explain `sameName=true` yet `sameClass=false`.

**Exercise 12.** A provider is discovered by `ServiceLoader` yet fails to cast to the interface. What are the roles of defining loaders and TCCL?

**Exercise 13.** A compiler annotation processor lacks `Helper`; why might adding an application runtime dependency fail to fix it?

**Exercise 14.** A plugin built with JDK 21 runs under Maven on JDK 17. Does the app's `maven.compiler.release=17` fix `UnsupportedClassVersionError`?

**Exercise 15.** A plugin Mojo needs project runtime classes. Why doesn't `requiresDependencyResolution=RUNTIME` automatically place them in its realm, and what step is needed next?

**Exercise 16.** CI fails on a plugin while IDE does not. List Maven/JDK/plugin/settings/profile differences to compare.

**Exercise 17.** A cached JAR is corrupted; when should you test a local repository sandbox or targeted purge? Why avoid deleting the entire repository?

**Exercise 18.** Design a CI script that preserves Maven's exact exit code and archives secret-redacted debug logs for troubleshooting.

---

## 22. Practical Checklist

- [ ] Know whether the failure occurs in Mojo, compiler, test JVM, or App runtime.
- [ ] Read the root cause and binary FQCN/method signature.
- [ ] Pin Maven/JDK/plugin versions.
- [ ] Inspect `-e/-X` and the exact plugin realm when a Mojo fails.
- [ ] Separate project dependencies from plugin dependencies in the effective POM.
- [ ] Do not treat project `dependency:tree` as a plugin realm dump.
- [ ] Measure class origin/defining loader when possible.
- [ ] Understand Exec goal include flags and `addOutputToClasspath`.
- [ ] Distinguish `exec:java` from `exec:exec` and `java -jar`.
- [ ] Check scopes and phases/`target/classes` before running main.
- [ ] If processor/test fails, fix the exact processor/test path.
- [ ] If class identity conflicts occur, locate the shared API boundary.
- [ ] Never use global `CLASSPATH` or modify Maven home/lib as a workaround.
- [ ] Never delete all of `~/.m2` without evidence of cache corruption.
- [ ] Never share Maven `-X` logs containing credentials.
- [ ] Rerun the exact failing goal and full `mvn verify` after fixing.
- [ ] CI must fail reliably whenever classpath/ABI conflicts remain.

**Conclusion:** **Plugin class realms and application classpaths are two separate class-loading scopes**. Project dependencies let App compile/run; plugin dependencies serve the Mojo. `NoClassDefFoundError`, `NoSuchMethodError`, or `ClassCastException` must be analyzed from the exact process, loader, origin JAR, and exception cause. Fixing **the right dependency graph/configuration** resolves the bug without breaking Maven core or shipping unnecessary libraries.

## 23. Official References

- [Apache Maven — Guide to Maven Classloading](https://maven.apache.org/guides/mini/guide-maven-classloading.html): plugin realm, project classpath, classloader graph.
- [Apache Maven — Maven 3.x Class Loading](https://cwiki.apache.org/confluence/spaces/MAVEN/pages/3475335/Maven+3.x+Class+Loading): realms in Maven 3.
- [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): plugin dependencies and versions.
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scopes, mediation, transitive dependencies.
- [MojoHaus Exec Maven Plugin — exec:java](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html): `includeProjectDependencies`, `includePluginDependencies`, `classpathScope`, `addOutputToClasspath`.
- [MojoHaus Exec Maven Plugin — exec:exec](https://www.mojohaus.org/exec-maven-plugin/exec-mojo.html): external process execution.
- [MojoHaus Exec Maven Plugin — Plugin Info](https://www.mojohaus.org/exec-maven-plugin/plugin-info.html): requirements/goal versions.
- [Apache Maven Dependency Plugin — tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): resolved project graph.
- [Apache Maven Dependency Plugin — build-classpath](https://maven.apache.org/plugins/maven-dependency-plugin/build-classpath-mojo.html): project classpath.
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): effective plugin config.
- [Apache Maven — Guide to Developing Java Plugins](https://maven.apache.org/guides/plugin/guide-java-plugin-development.html): Mojo.
- [Maven Surefire — Class Loading and Forking](https://maven.apache.org/surefire/maven-surefire-plugin/examples/class-loading.html): test classloader.
- [Java 17 — ClassLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html): defining loader/type identity.
- [Java 17 — URLClassLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLClassLoader.html): custom loader.
