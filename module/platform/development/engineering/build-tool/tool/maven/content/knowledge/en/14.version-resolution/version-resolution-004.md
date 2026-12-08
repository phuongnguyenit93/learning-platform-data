# Distinguishing Version Conflicts from Class or Resource Collisions in Maven

When a Java application reports dependency errors, it is tempting to lump every problem together as a **"dependency conflict"**. In practice, you must distinguish at least three different phenomena:

1. **Version conflict:** multiple paths in the Maven graph request **different versions of the same artifact**; Maven must resolve which effective version to select.
2. **Class collision (duplicate class):** two or more artifacts or classpath entries **contain the same Java fully qualified class name (FQCN)**, such as `vn.example.api.User`. Maven can resolve each artifact's version completely validly and the JVM will still encounter duplicate classes.
3. **Resource collision (duplicate resource):** two or more JARs, class directories, or classloaders **provide the same resource path**, such as `config.properties` or `META-INF/services/javax.annotation.processing.Processor`. Which resource is seen or how they are merged depends on APIs and packaging tools.

**Key takeaway:** Maven primarily resolves conflicts of **artifact/version coordinates** in the dependency graph. Maven core **does not guarantee** that the resolved set of JARs contains no duplicate class or resource names. Conversely, seeing `NoSuchMethodError` is not enough on its own to conclude there is a duplicate class: a binary compatibility error can stem from Maven selecting a version different from the one the code was compiled against.

## 1. Identification Table for the Three Conflict Types

| Perspective | Version Conflict | Class Collision | Resource Collision |
| --- | --- | --- | --- |
| Colliding/duplicated item | **Same dependency artifact** with multiple requested versions | **Same FQCN** packaged inside multiple classpath entries/artifacts | **Same resource path** with multiple copies |
| Example | `com.example:api:1.0` and `com.example:api:2.0` | `alpha.jar` and `beta.jar` both contain `vn/demo/Shared.class` | Both JARs contain `banner.txt` |
| Does Maven mediation handle it? | **Yes**, via dependency graph and dependency management | **No automatic detection/resolution by class name** | **No automatic semantic merging** |
| Primary symptom | Dependency tree shows selected version or version omitted for conflict | Two JARs contain the same class; runtime may load the unwanted copy | `getResource` picks one copy, `getResources` may see many; merging can lose data |
| Potential errors | `NoSuchMethodError`, `NoClassDefFoundError`, `ClassNotFoundException` due to version mismatch/missing API | `NoSuchMethodError`, altered behavior, `LinkageError`, or classloader-dependent errors | Wrong configuration, missing `ServiceLoader` providers, overwritten metadata |
| How to investigate | `dependency:tree`, `dependencyManagement`, BOM, effective POM | `jar tf`, actual classpath, loaded class location, duplicate-class scanner | `jar tf`, `ClassLoader.getResources`, shade/assembly configuration |
| Fix direction | Pin compatible version, BOM/management, remove wrong path | Remove/change dependency, fix packaging, relocation if truly needed | Rename resource, intentional merge, transformer for special metadata |

**A single build can hit all three problems simultaneously.** For example, Maven selects `api:2.0`, while two vendor JARs with different coordinates privately bundle an old `com.example.api.Client` class and also both contain `META-INF/services/...`. Fixing the dependency version will not necessarily fix the duplicate class or service metadata.

## 2. Understanding Version Conflicts Under the Maven Resolver

Maven reads the project's `<dependencies>` and transitive POMs to construct a dependency graph. A version conflict typically occurs when **the same artifact identity** is requested at different versions by multiple branches.

Within normal Java dependencies, an artifact is identified by attributes such as `groupId`, `artifactId`, `type`, and `classifier`; **version** is the part Maven must pick when competing candidates exist. Two artifacts with different `groupId:artifactId` values are **not** treated by Maven as two versions of the same artifact simply because they both contain a Java class with the same name.

### 2.1. Nearest Definition: The Closest Path Usually Wins

Conceptual example graph (the names `lib-a`/`lib-b`/`shared-api` are hypothetical artifacts):

```text
my-app
├── lib-a:1.0
│   └── shared-api:1.0
└── lib-b:1.0
    └── shared-api:2.0
```

`shared-api` is requested on two branches of **equal depth**. Under dependency mediation, Maven prefers the declaration encountered first at equal depth (typically following dependency branch order in the POM). In the diagram above, if `lib-a` is declared first, `shared-api:1.0` may be chosen.

If the graph is:

```text
my-app
├── lib-a:1.0
│   └── lib-c:1.0
│       └── shared-api:1.0
└── lib-b:1.0
    └── shared-api:2.0
```

`shared-api:2.0` is closer to the root and will be preferred under normal mediation. This is a **depth** rule, not "the newest version always wins". Scopes, exclusions, optional dependencies, dependency management, graph transformations, and other factors also affect the actual set of dependencies.

### 2.2. Controlling Versions with dependencyManagement

In the application's POM, you can actively manage versions:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>shared-api</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is a **POM snippet**, not a standalone XML file; the coordinate names are illustrative only. Management helps control the version when the corresponding dependency is used; it **does not automatically add** that dependency to the graph. You can import an appropriate BOM to manage a consistent set of versions.

You can also declare a direct dependency with an explicit version in `<dependencies>` so the path at the root is clear. However, **do not force a version merely because its version number is larger**: if `lib-a` was compiled against an old API removed in the newer release, build/runtime can still fail. Version management solves **artifact selection**, not binary or behavioral compatibility.

### 2.3. A Version Conflict Does Not Necessarily Create Two Duplicate JARs

Under normal dependency mediation, Maven selects one effective version for the same artifact identity on the resolved classpath; two branches requesting different versions **do not by default** put both JARs onto the classpath. That is why you use the dependency tree to see the **selected version**, rather than searching for every version mentioned in dependency POMs.

Exceptions occur in environments that **do not use a single flat Maven classpath**: isolated plugin classloaders, application servers, WAR/EAR deployments, hand-assembled classpaths, shading, or Java module layers. You must analyze the classpath/classloader of the exact failing process, rather than generalizing from one dependency tree to every runtime context.

## 3. Duplicate Class: Different Coordinates, Still Colliding Class Names

Suppose a project depends on:

```xml
<dependencies>
    <dependency>
        <groupId>vn.example</groupId>
        <artifactId>alpha-library</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>vn.example</groupId>
        <artifactId>beta-library</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

Both artifacts have **different `artifactId`s**, so Maven can include both in the dependency tree. Yet if **each JAR contains**:

```text
demo/shared/Message.class
```

then there is a duplicate class. Maven has no understanding of bytecode semantics to "pick the best class copy" by class name.

### 3.1. Consequences Depend on the Classloader, Not Always a Build Error

When both JARs reside on the **same application classloader**, a class with the same binary name is typically loaded from one classpath entry according to the classloader's search mechanism; the other copy may go unused. Classpath ordering can alter the choice in a standard command-line Java run.

Several scenarios:

- The class in `alpha.jar` has method `run()` while the copy in `beta.jar` does not: code compiles against alpha, runtime loads beta and may throw `NoSuchMethodError` when calling the method.
- Both copies share the same signature but have different implementations: the program **throws no error** and silently runs the wrong behavior.
- Two different classloaders load identically named classes: the JVM defines class identity by **binary name + defining classloader**, so casts/bridges may hit `ClassCastException` or `LinkageError` even though printed class names match.
- If programming with the Java module path and module declarations, split-package/module resolution issues can arise that **differ** from how traditional classpaths handle duplicate classes. Do not mix the two models when drawing conclusions.

**Duplicate classes do not guarantee that Maven/Javac will automatically fail.** Which class the compiler picks and which class runtime picks must be verified against the classpath, classloader, and packaging tools in use.

### 3.2. Common Sources of Duplicate Classes

- Two dependencies with different coordinates both bundle an upstream library.
- A vendor library **embeds (repackages)** another dependency's classes without relocating packages.
- An "all-in-one"/"fat" JAR and the original library JAR appear **together** on the classpath.
- A `target/classes` directory and an old JAR appear simultaneously via a manual run script.
- A container/app server provides its own copy of a library while the application WAR contains another copy.
- A shading plugin merges JARs and lets duplicate entries overwrite one another or keep the unwanted copy.

In the case of duplicate classes, **changing the version of one artifact achieves nothing if both artifacts still contain the colliding class name**. You must determine precisely which JAR files carry that class.

## 4. Duplicate Resource: Same File Path, Not Necessarily Colliding Classes

Resources in Java can be `.properties`, `.xml`, `.json`, templates, internal data, license files, `META-INF` metadata, or Java service provider descriptors.

For example, two JARs both contain:

```text
greeting.txt
META-INF/services/com.example.spi.PaymentProvider
```

Two `greeting.txt` files may both be valid yet hold **different values**. Two `META-INF/services/...` files may need to be **merged into a combined provider list**, rather than arbitrarily keeping one and discarding the other.

On a traditional classpath:

- `ClassLoader.getResource("greeting.txt")` typically returns the first URL found per the classloader mechanism, or `null` if absent.
- `ClassLoader.getResources("greeting.txt")` can return **multiple URLs** if multiple JARs provide that path.
- `Class.getResource("/greeting.txt")` searches from the classpath root if prefixed with `/`; without `/`, it searches relative to the class's package.
- When JARs are merged using Shade/Assembly, the duplicate-resource handling policy **differs** from keeping separate JARs on the runtime classpath.

Practical consequences:

| Resource | Risk When Duplicated | Remediation Direction |
| --- | --- | --- |
| `application.properties` or `config.properties` | Application loads the wrong config; frameworks have their own precedence rules | Use a distinct namespace/path, document loading order, test configuration |
| `META-INF/services/<interface>` | ServiceLoader fails to discover all providers after fat-JAR merge | Merge service descriptors with an appropriate transformer, test ServiceLoader |
| `META-INF/spring.factories` or framework metadata | Part of auto-discovery configuration is lost | Use a transformer/merge compatible with the framework version |
| Identically named i18n files | Locale messages are loaded from an unintended JAR | Place resources inside a module/package namespace |
| `META-INF/LICENSE`, `NOTICE` | Packaging loses required copyright/attribution notices | Handle metadata resources per license policy; do not delete blindly |

**Note:** Maven dependency mediation does not use resource names to choose JARs. Two artifacts with different coordinates and colliding resources can both be resolved completely validly.

## 5. Multi-Module Java 17 Example: Maven Does Not Resolve Duplicate Classes/Resources

The following example is **runnable** and requires no third-party Java libraries. It creates **two JARs with different Maven coordinates**, each containing a class with the same FQCN and a resource with the same path. The consumer depends on both. We then vary the JAR order on the classpath at runtime to observe the effect.

### 5.1. Directory Structure

```text
collision-lab/
├── pom.xml
├── alpha-library/
│   ├── pom.xml
│   └── src/main/
│       ├── java/demo/shared/Message.java
│       └── resources/greeting.txt
├── beta-library/
│   ├── pom.xml
│   └── src/main/
│       ├── java/demo/shared/Message.java
│       └── resources/greeting.txt
└── consumer/
    ├── pom.xml
    └── src/main/java/demo/app/Main.java
```

### 5.2. Root POM: `collision-lab/pom.xml`

The root acts as both a shared parent and an **aggregator** for the three modules. Not every parent POM is an aggregator; here it plays both roles so the example builds with a single command.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>collision-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>alpha-library</module>
        <module>beta-library</module>
        <module>consumer</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-resources-plugin</artifactId>
                    <version>3.3.1</version>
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
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-clean-plugin</artifactId>
                    <version>3.3.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

### 5.3. The Two Library POMs

File `alpha-library/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>collision-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>alpha-library</artifactId>
    <packaging>jar</packaging>
</project>
```

File `beta-library/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>collision-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>beta-library</artifactId>
    <packaging>jar</packaging>
</project>
```

Thus alpha and beta have different `artifactId`s despite sharing `groupId` and `version`. Maven treats them as **two distinct dependencies**; there is no "version conflict of the same artifact" for mediation to eliminate one of them.

### 5.4. Two Classes with the Same FQCN but Different Bodies

File `alpha-library/src/main/java/demo/shared/Message.java`:

```java
package demo.shared;

public final class Message {
    private Message() {
    }

    public static String origin() {
        return "alpha-library";
    }
}
```

File `beta-library/src/main/java/demo/shared/Message.java`:

```java
package demo.shared;

public final class Message {
    private Message() {
    }

    public static String origin() {
        return "beta-library";
    }
}
```

The two source files exist in **two separate Maven modules**, so each module compiles successfully. Yet both JARs contain `demo/shared/Message.class`. If both JARs are placed on the **same classpath**, only one definition of `demo.shared.Message` is used by the standard application classloader for that class name.

Two resources:

File `alpha-library/src/main/resources/greeting.txt`:

```text
alpha-resource
```

File `beta-library/src/main/resources/greeting.txt`:

```text
beta-resource
```

The root classpath path is `greeting.txt` in **both** JARs. Maven does not reject the two JARs because of this.

### 5.5. Consumer POM and Code Reading the Class/Resource

File `consumer/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>collision-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>consumer</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>alpha-library</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>beta-library</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

File `consumer/src/main/java/demo/app/Main.java`:

```java
package demo.app;

import java.io.InputStream;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Enumeration;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws Exception {
        Class<?> type = Class.forName("demo.shared.Message");
        String source = (String) type.getMethod("origin").invoke(null);
        System.out.println("Class: " + source);

        ClassLoader loader = Main.class.getClassLoader();
        Enumeration<URL> found = loader.getResources("greeting.txt");

        int count = 0;
        while (found.hasMoreElements()) {
            URL url = found.nextElement();
            try (InputStream in = url.openStream()) {
                String value = new String(
                    in.readAllBytes(), StandardCharsets.UTF_8
                ).strip();
                System.out.println("Resource[" + (++count) + "]: " + value);
            }
        }
    }
}
```

`Class.forName` uses reflection so consumer code does not compile a direct reference to `Message` from alpha or beta. The code uses standard Java 17 APIs; `getResources` lets us observe multiple copies of a resource with the same name.

### 5.6. Build with Maven, Inspect the Dependency Tree and JARs

From the `collision-lab` directory, with JDK 17+, a compatible Maven 3.9.x, and Maven plugins pre-downloaded or network access available:

```bash
java -version
mvn --version
mvn -B clean install
mvn -pl consumer dependency:tree -Dincludes=vn.example
```

`mvn clean install` builds the reactor according to module dependencies and installs artifacts into the **local repository** so the consumer-specific inspection command can resolve easily. The `dependency:tree` command may need to download the Maven Dependency Plugin on first run. Normally the consumer dependency tree will contain **both** `vn.example:alpha-library:jar:1.0.0` and `vn.example:beta-library:jar:1.0.0`.

Inspect the JAR files:

```bash
jar tf alpha-library/target/alpha-library-1.0.0.jar
jar tf beta-library/target/beta-library-1.0.0.jar
```

The output of **both** commands must include at least:

```text
demo/shared/Message.class
greeting.txt
```

Those two lines are the entries to look for, **not** the entire stdout or a guaranteed ordering from `jar tf`. Each JAR also contains `META-INF` metadata.

### 5.7. Run with Classpath Order alpha First

Linux/macOS, inside `collision-lab`:

```bash
java -cp "consumer/target/consumer-1.0.0.jar:alpha-library/target/alpha-library-1.0.0.jar:beta-library/target/beta-library-1.0.0.jar" demo.app.Main
```

Windows PowerShell, where the classpath separator is `;`:

```powershell
java.exe -cp "consumer/target/consumer-1.0.0.jar;alpha-library/target/alpha-library-1.0.0.jar;beta-library/target/beta-library-1.0.0.jar" demo.app.Main
```

With the **standard application classloader**, no duplicate classes/resources in parent classloaders, and the exact JAR order specified, stdout will be:

```text
Class: alpha-library
Resource[1]: alpha-resource
Resource[2]: beta-resource
```

Maven did not "select alpha's class" here. **The Java command and classloader** determined classpath order; Maven built two valid artifacts and consumer depended on both.

### 5.8. Swap JAR Order: beta First

Linux/macOS:

```bash
java -cp "consumer/target/consumer-1.0.0.jar:beta-library/target/beta-library-1.0.0.jar:alpha-library/target/alpha-library-1.0.0.jar" demo.app.Main
```

Windows PowerShell:

```powershell
java.exe -cp "consumer/target/consumer-1.0.0.jar;beta-library/target/beta-library-1.0.0.jar;alpha-library/target/alpha-library-1.0.0.jar" demo.app.Main
```

Corresponding stdout:

```text
Class: beta-library
Resource[1]: beta-resource
Resource[2]: alpha-resource
```

**Proof point:** without editing POMs, changing versions, or rebuilding, **the loaded class and resource order changed**. This is a **classpath contents** collision, not a dependency version conflict.

This example intentionally uses a simple command-line application classloader. In a WAR/app server, servlet container, Spring Boot launcher, OSGi, or custom classloader, ordering and delegation can differ. When diagnosing a real system, observe the actual classloader that loaded the class and its runtime packaging.

## 6. Why Doesn't NoSuchMethodError Automatically Mean Duplicate Class?

Consider a library `util-api` version 1.0 with `String format(String)`; application code is compiled against version 2.0 which adds a new method `String format(String, int)`. If runtime only has version 1.0 due to dependency mediation, calling the new method can trigger `NoSuchMethodError`.

This is a **version/binary compatibility mismatch** even though the classpath contains **only one** `util-api` JAR holding that class. No duplicate class is needed for the error to occur.

Conversely, if a vendor JAR with different coordinates also bundles an old `util.api.Formatter` class and precedes the right JAR on the classpath, the error can look identical to `NoSuchMethodError` while **the cause is a duplicate class**, not the resolver picking the wrong version of `util-api`.

Therefore, proper diagnosis must answer **two independent questions**:

1. **Which artifact version** did Maven select, according to the dependency tree/effective POM?
2. **Which JAR did the JVM actually load the class from**, according to the classloader and code source/logs?

Answering only question (1) is not enough.

### Observing the Class Source the JVM Is Using

For a class you can validly reference in your application:

```java
System.out.println(
    demo.shared.Message.class.getProtectionDomain()
        .getCodeSource().getLocation()
);
```

This is an **illustrative Java snippet**, not a complete program. In some classloader/security/module environments, code source may be `null`, wrapped by a launcher, or not show the JAR file in a simple way. On a standard Java command line, it usually prints the JAR source path.

You can enable class-loading logging on Java 17:

```bash
java -Xlog:class+load=info -cp "<actual-classpath>" demo.app.Main
```

Here `<actual-classpath>` is a placeholder: replace it with a real JAR classpath string. The log is quite long and its format depends on the JVM; search for the FQCN you are diagnosing and its load source. If logs go to a monitoring system, sanitize sensitive paths/metadata before sharing.

## 7. Reading the Dependency Tree Properly: What Does It Solve and What Does It Not?

In the application project:

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=vn.example
mvn dependency:tree -Dscope=runtime
mvn help:effective-pom -Doutput=effective-pom.xml
```

- `dependency:tree` displays the resolved dependency graph, useful for seeing current versions and paths.
- `-Dincludes=...` filters by a group/artifact to inspect. Replace `vn.example` with the real groupId.
- `-Dscope=runtime` filters the graph by runtime scope; remember compile/test classpaths may differ.
- `help:effective-pom` lets you inspect management, BOMs, exclusions, profiles, and project configuration after inheritance.

Some Maven Dependency Plugin versions support `-Dverbose` to display nodes omitted during conflict resolution. **Check the documentation of the exact plugin version running**: verbose behavior has changed across versions, so do not treat "not seeing `omitted for conflict`" as proof that no version conflict exists. When you need a definitive conclusion, check the actual output and plugin version or use a supported dependency graph format.

**Limitation:** `dependency:tree` does not scan `.class` file contents and does not merge resource paths. If the tree contains alpha and beta, Maven is only saying both coordinates are valid dependencies, **not that they have no colliding classes**.

Several other goals/features are also easily misunderstood:

- `dependency:analyze` mainly checks declared vs. used/unused dependencies via bytecode analysis; it is **not** a general-purpose duplicate class/resource scanner.
- `dependency:analyze-duplicate` detects **duplicate dependency declarations in a POM**, which is different from two artifacts with different coordinates containing the same FQCN.
- Maven Enforcer with rules like **dependencyConvergence** or **requireUpperBoundDeps** helps control **version consistency**; they do not by default scan for all duplicate classes.
- Third-party extensions/rules exist, such as **BanDuplicateClasses** in Extra Enforcer Rules, for detecting duplicate classes; you must manage their version, configuration, and plugin compatibility.

## 8. Investigating Duplicate Classes and Duplicate Resources with JDK Tools

### 8.1. Verifying Whether Specific Files Contain a Class

Once you know the suspect JARs:

```bash
jar tf path/to/alpha.jar
jar tf path/to/beta.jar
```

Look for the `demo/shared/Message.class` path or the relevant package. `jar tf` reads **JAR contents**, whereas `dependency:tree` reads **Maven artifact relationships**; the two perspectives complement each other.

On Unix, you can filter:

```bash
jar tf path/to/alpha.jar | grep 'demo/shared/Message.class'
jar tf path/to/beta.jar | grep 'demo/shared/Message.class'
```

Windows PowerShell:

```powershell
jar.exe tf path/to/alpha.jar | Select-String "demo/shared/Message.class"
jar.exe tf path/to/beta.jar | Select-String "demo/shared/Message.class"
```

This is a command to **search for a class in individual known JARs**, not a scanner across all artifacts. If there are hundreds of JARs, use a duplicate-class scanner or an appropriate inventory script instead of manual inspection.

### 8.2. Comparing Bytecode APIs

`javap` can display the methods/fields of a class in each JAR:

```bash
javap -classpath path/to/alpha.jar demo.shared.Message
javap -classpath path/to/beta.jar demo.shared.Message
```

When both JARs have the same FQCN, **do not** pass both JARs together in `-classpath` if your goal is to compare them: doing so can load one copy according to classpath order and shadow the other.

`javap` helps identify signature/API mismatches; it does not prove which copy is loaded at runtime inside a complex container.

### 8.3. Checking Whether a Resource Has Multiple Copies

Java API:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
var urls = loader.getResources("config.properties");
while (urls.hasMoreElements()) {
    System.out.println(urls.nextElement());
}
```

This is a **Java snippet inside a method that declares `throws IOException` or handles exceptions**, not a standalone Java file. `getResources` finds multiple URLs according to the classloader and delegation. The name `config.properties` is an example; substitute your application's actual resource path. With frameworks, the context classloader may differ from the classloader that loaded a class, so check both when needed.

If running a merged fat JAR and only **one** resource remains, `getResources` cannot recover metadata copies that were discarded during packaging. You must check the Shade/Assembly configuration and the final output artifact.

## 9. How to Fix a Version Conflict

A safe workflow:

1. Run `dependency:tree` for the exact module, profile, and scope.
2. Identify the **artifact coordinates** with competing versions and the transitive paths bringing them into the graph.
3. Verify actual API/binary compatibility, not just higher/lower version numbers.
4. Use `dependencyManagement`/BOM or a tested direct dependency version to lock the right version.
5. If a branch brings in an unwanted/wrong artifact, apply `<exclusions>` intentionally on the corresponding dependency.
6. Re-test compile, unit tests, integration tests, and runtime to verify compatibility.
7. Pin versions in the parent/BOM, enforce in CI, and monitor dependency graph changes to reduce drift across modules.

Example excluding an unwanted transitive dependency (illustrative POM snippet):

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-sdk</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example</groupId>
            <artifactId>shared-api</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

An exclusion **removes a dependency path**, without changing `legacy-sdk`'s API. If the SDK actually needs `shared-api` at runtime and no suitable replacement is present, removing it can cause `ClassNotFoundException`/`NoClassDefFoundError` or other errors. You must test and document the reason for exclusion.

When multiple dependencies are managed by a single platform, importing the appropriate BOM is usually more reliable than hand-picking individual versions. Still, a BOM cannot fix two differently coordinated artifacts that embed the same class.

## 10. How to Fix Duplicate Classes

**Principle:** identify **all owners of the FQCN**, then choose a strategy to keep one authoritative source or isolate intentionally.

- **Remove a JAR from the classpath** if it is a redundant packaging; fix direct/transitive dependencies, WAR classpath, or launch scripts.
- If two vendor SDKs collide due to bad bundling, **upgrade/fix the SDK** so it does not embed an uncontrolled copy, or contact the vendor.
- When you must use two libraries whose private implementations collide in package/class name, consider **relocation via the Maven Shade Plugin** in a controlled packaging module. Relocation renames bytecode packages and has limitations with reflection, serialization, service descriptors, and resource names; it is not a universal cure.
- In app servers/frameworks using multiple classloaders, distinguish parent-first/child-first and classloader isolation; **never** intentionally reorder the classpath to mask a collision as a long-term strategy.
- Add automated tests/checks to detect duplicate classes if project policy requires it. Document and verify any legitimate exceptions (if any) via a transparent allowlist.

**Do not simply add `dependencyManagement` for alpha and beta in the example.** Both artifacts have different IDs, and each holds a `demo.shared.Message` class. Management can choose each artifact's version, but it does not tell the JVM which class to load.

## 11. How to Fix Duplicate Resources

The strategy depends on the resource's semantics:

1. **Application configuration:** put resources under namespaced paths such as `vn/example/alpha/config.properties` or use distinct names; do not use a generic `config.properties` unless overriding is intended.
2. **Aggregating provider metadata:** when building a fat JAR, use an appropriate transformer to **merge `META-INF/services/...`** if `ServiceLoader` must discover all providers. The Maven Shade Plugin provides `ServicesResourceTransformer` for this purpose.
3. **Intentionally overridden resources:** document classpath/classloader order or framework priority rules and write tests; do not rely on accidental name collisions.
4. **A resource packaged twice:** fix `maven-resources-plugin`, Shade/Assembly packaging, or use appropriate excludes; avoid stripping files required by frameworks or licenses.
5. **License/notice files:** comply with legal obligations when merging rather than blindly deleting duplicate files.

With `getResource`, "getting one URL" does not mean only one resource exists. Use `getResources` and inspect JAR contents to determine how many copies are present. For `META-INF/services` metadata, a service provider going undetected may be due to the service descriptor being lost during packaging, the class not existing, or a different classloader/module layer — investigate each possibility.

## 12. Distinguishing Errors by Symptom

| Symptom | Possibility to Investigate | Evidence to Gather |
| --- | --- | --- |
| Maven shows different versions of the same artifact along dependency paths | **Version conflict** | Dependency tree, effective POM, BOM/management |
| `NoSuchMethodError` after updating a library | Version/API mismatch **or** duplicate class | Version Maven selected **and** class source the JVM loaded |
| `ClassNotFoundException` | Missing artifact, wrong scope/runtime path, classloader isolation | Runtime dependency tree, JAR contents, launch classpath |
| `NoClassDefFoundError` | Class absent or failed to initialize/resolve properly | Full stack trace and root cause, runtime classpath |
| Two JARs with different coordinates contain the same `com/acme/Foo.class` | **Duplicate class** | `jar tf` of each JAR, class-loading log |
| Application loads the wrong config even though Maven build PASSES | **Resource collision** or framework precedence | `getResources`, resource paths, config-loading rules |
| Fat JAR is missing a service provider | `META-INF/services` descriptor may have been overwritten | Final JAR contents, shade transformers, ServiceLoader |
| Build passes, fails in server, yet works with `java -cp` | Container classloader/packaging/scope differs | Runtime launcher, WAR contents, server libraries |

A clue you should not jump to conclusions from: **seeing multiple versions in the local repository `~/.m2/repository`** only indicates that the machine has previously downloaded multiple artifacts. It **does not prove** Maven puts all those versions onto the current application's classpath. Inspect the dependency tree and the actual runtime process.

## 13. Diagnostic Checklist in the Right Order

1. **Record the symptom:** compile, test, runtime, framework config, or fat-JAR packaging failure; capture the stack trace and exact FQCN/resource path.
2. **Identify the scope:** which module, phase/profile, compile/test/runtime, Java `-cp`, WAR/container, or Spring Boot launcher.
3. **Inspect the Maven graph:** `dependency:tree` to find actual resolved coordinates and versions; inspect management, exclusions, optional, and BOMs if a version conflict is suspected.
4. **Inspect physical JARs:** use `jar tf` to check whether classes/resources collide across multiple artifacts.
5. **Inspect runtime:** classloading logs, code source, `getResources`, or framework/container-specific tools.
6. **Choose the right fix:** version management/BOM for version mismatches; removing/relocating JARs for duplicate classes; renaming/merging/transforming resources for resource collisions.
7. **Re-test on the final artifact:** do not stop at compile; run unit/integration tests, `java -cp`/`java -jar`, or an actual server deployment.
8. **Prevent recurrence:** pin versions, dependency convergence rules, duplicate-class scanning, verify service metadata, and keep BOM/packaging configurations under review.

**In summary:** resolving Maven dependencies properly is necessary, but it does not guarantee a classpath free of duplicate classes or resources. The Maven resolver answers **"which artifact, which version?"**; JAR/classloader inspection answers **"which class or resource is actually used?"**. Diagnosing both layers is what resolves instabilities between build and runtime.

## Official References

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Common Misconceptions About Dependency Resolution](https://maven.apache.org/repositories/dependency-resolution-misconceptions.html)
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Maven Dependency Plugin — dependency:analyze-duplicate](https://maven.apache.org/plugins/maven-dependency-plugin/analyze-duplicate-mojo.html)
- [Maven Enforcer Plugin — Dependency Convergence Rule](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html)
- [Maven Enforcer Plugin — Require Upper Bound Dependencies](https://maven.apache.org/enforcer/enforcer-rules/requireUpperBoundDeps.html)
- [Maven Shade Plugin — Resource Transformers](https://maven.apache.org/plugins/maven-shade-plugin/examples/resource-transformers.html)
- [Java SE 17 — ClassLoader#getResources](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html#getResources(java.lang.String))
