# Declaring Dependencies and Inspecting the Application Classpath

## 1. Objective of This Setup Step

In the **MYBATIS** module, the Java application actively writes SQL, while MyBatis assists with parameter binding, result mapping, and coordinating execution via Mappers, `SqlSession`, and related components. Before diving deeply into `resultMap`, dynamic SQL, `TypeHandler`, transactions, caching, or batching, you must ensure the program actually loads the right libraries at runtime.

This lesson belongs to the **Setup** chapter and focuses on two tasks:

1. Properly declaring the dependencies required for your MyBatis environment.
2. Verifying the classpath of the running program, rather than only looking at declaration files or IDE compile status.

After this lesson, you should be able to distinguish missing library errors, version conflict errors, missing configuration resource errors, and database connection errors. These errors often appear near one another but require different remedies.

## 2. Dependency Layers in a MyBatis Application

A plain Java application accessing PostgreSQL through MyBatis has the following conceptual structure:

```mermaid
flowchart TD
    A[Application Java Code and Mappers] --> B[MyBatis core]
    B --> C[JDBC API in JDK]
    C --> D[PostgreSQL JDBC driver]
    D --> E[PostgreSQL Database]
    A --> F[Config Resources and Mapper XML]
```

With Spring Boot integration, an integration and lifecycle management layer is added:

```text
Spring Boot Application
  → compatible MyBatis-Spring starter/integration
    → MyBatis core
    → Spring JDBC and configured transaction management
    → DataSource and JDBC driver
```

Components have distinct responsibilities:

| Component | Role | Replaced by MyBatis? |
| --- | --- | --- |
| JDK | Runs Java bytecode, provides JDBC API | No |
| MyBatis core | Mappers, SqlSession, execution, and mapping | Main library of this lesson |
| JDBC driver | Communicates with a specific DBMS | No |
| Connection pool | Manages and reuses connections if configured | Does not appear automatically just because JDBC API exists |
| MyBatis-Spring or starter | Integrates Mappers, sessions, and transactions with Spring | Only needed when using that integration environment |
| Test libraries | Run selected tests | Not needed just to run the main application |
| Logging backend | Outputs logs via the project's chosen mechanism | Not a JDBC driver or mapping tool |

The JDBC API lives inside the JDK, but the PostgreSQL JDBC driver is a separate library. Compiling code that uses `java.sql.Connection` does not prove the program has the PostgreSQL driver at runtime.

## 3. Dependency Coordinates and Choosing Versions

Two coordinates used in the plain Java example:

| Library | Maven coordinates | Typical identifying class |
| --- | --- | --- |
| MyBatis core | `org.mybatis:mybatis` | `org.apache.ibatis.session.SqlSession` |
| PostgreSQL JDBC driver | `org.postgresql:postgresql` | `org.postgresql.Driver` |

If using MySQL or another DBMS, you must choose the corresponding driver and JDBC URL. Do not keep the PostgreSQL driver and merely change the URL to another DBMS's syntax.

The configuration snippets below are **templates requiring version values**; they do not prescribe a latest or default version suitable for every project. Before running, replace the placeholders with versions selected and compatibility-checked by your project.

Record at minimum:

- Compile JDK and runtime JDK.
- Pinned MyBatis version.
- Driver version compatible with the JDK and target DBMS.
- For Spring Boot, the compatible Spring Boot, MyBatis-Spring, and starter version set.
- The project's version management policy, such as parent POM, BOM, version catalog, or dependency constraints.

Do not use dynamic versions or values like "latest" to reproduce a learning environment. If the project already has centralized version management, declare dependencies through it rather than adding separate versions per module.

## 4. Declaring in Maven

### 4.1. Plain Java Template

Place the following inside a valid project POM structure. Both `THAY_BANG_...` values are mandatory replacement markers, not downloadable version names:

```xml
<properties>
    <mybatis.version>THAY_BANG_PHIEN_BAN_MYBATIS_DA_CHON</mybatis.version>
    <postgresql.version>THAY_BANG_PHIEN_BAN_DRIVER_DA_CHON</postgresql.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.mybatis</groupId>
        <artifactId>mybatis</artifactId>
        <version>${mybatis.version}</version>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>${postgresql.version}</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

MyBatis omits `scope`, so it uses Maven's `compile` scope. Application code imports MyBatis types at compile time and still needs them at runtime.

Using `runtime` for the driver is appropriate when code only references the JDBC API and supplies the driver name via a configuration string. If code directly imports driver-specific types, the driver must also be on the compile classpath; in that case, revisit the scope or dependency design.

### 4.2. Scopes Commonly Misused

| Maven Scope | Main Compile | Main Runtime | Tests | Notes |
| --- | --- | --- | --- | --- |
| `compile` | Yes | Yes | Yes | Default, suitable for MyBatis core when used directly |
| `runtime` | No | Yes | Yes | Commonly used for drivers if no vendor types are imported |
| `test` | No | No | Yes | Does not satisfy main application needs |
| `provided` | Yes | Not in standard Maven execution | Yes | Only use when the runtime environment actually provides the library |

Putting the driver in `test` can let tests pass while the main application reports a missing driver. Putting MyBatis in `provided` in a standalone app can compile successfully yet fail with missing classes at startup.

`dependencyManagement` only manages metadata such as versions; it does not automatically add libraries to the classpath. You still need a dependency declaration or transitive path that actually brings the library into the project.

### 4.3. Inspecting the Dependency Tree

In PowerShell, learners can use the project's Maven Wrapper:

```powershell
.\mvnw.cmd dependency:tree
.\mvnw.cmd dependency:tree '-Dincludes=org.mybatis:mybatis,org.postgresql:postgresql'
```

If the project has no wrapper, run the installed Maven command instead. Run it in the module containing the application or select the right module in a multi-module project.

Look for the selected version, scope, and paths bringing the library in. If MyBatis appears on multiple branches, do not jump to the conclusion that multiple JARs exist at runtime; the dependency resolver may have selected one version. Check both the resolution output and the actual runtime classpath.

## 5. Declaring in Gradle

Example using Kotlin DSL in `build.gradle.kts`, assuming the project applies the appropriate Java plugin:

```kotlin
val mybatisVersion = providers.gradleProperty("mybatisVersion").get()
val postgresqlVersion = providers.gradleProperty("postgresqlVersion").get()

dependencies {
    implementation("org.mybatis:mybatis:$mybatisVersion")
    runtimeOnly("org.postgresql:postgresql:$postgresqlVersion")
}
```

Supply both properties from the configuration mechanism used by the project. If using `gradle.properties`, the template content is:

```properties
mybatisVersion=THAY_BANG_PHIEN_BAN_MYBATIS_DA_CHON
postgresqlVersion=THAY_BANG_PHIEN_BAN_DRIVER_DA_CHON
```

Replace these markers with actual versions before resolving dependencies. If the project has a version catalog, use the catalog-managed alias rather than creating a parallel version source.

### Distinguishing Common Configurations

| Gradle Configuration | Usage Meaning |
| --- | --- |
| `implementation` | Main code dependency, participates in compile and runtime per Java plugin model |
| `runtimeOnly` | Needed only when running main code |
| `compileOnly` | Present only at compile time; runtime must be supplied elsewhere |
| `testImplementation` | Serves test code |
| `testRuntimeOnly` | Needed only when running tests |

If developing a library whose public API exposes MyBatis types, consider how that library publishes dependencies, such as `api` with the `java-library` plugin. That is a different problem from an application using MyBatis internally.

### Inspecting Resolution Results

The following commands are tools for learners to inspect their own project:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency mybatis --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency postgresql --configuration runtimeClasspath
```

In a multi-module project, tasks may need a module prefix, such as `:app:dependencies`. If the `runtimeClasspath` configuration is absent, check the applied plugins and module type instead of creating a new configuration just to run the command verbatim.

Do not deduce the final version from a single `implementation` line alone: platforms, constraints, dependency substitution, and resolution rules can all affect the outcome.

## 6. Compile Classpath and Runtime Classpath Differ

The compile classpath answers: "Which types can the compiler see?". The runtime classpath answers: "Which classes and resources can this process's JVM load?".

Two typical scenarios:

### Compiles Successfully but Missing Classes at Runtime

Code imports `SqlSession`, yet the application is launched with a command that includes only the `.class` directory without placing the MyBatis JAR on the runtime classpath. The result can be `ClassNotFoundException` or `NoClassDefFoundError` depending on how the class is loaded and used.

### Tests Pass but Main Application Lacks the Driver

The driver is declared in test scope. The test classpath has the driver, whereas the main program's classpath does not. Fix the scope declaration instead of copying a JAR into a random IDE folder.

### Runs in IDE but Packaged Artifact Fails

The IDE may assemble a classpath from module dependencies. A regular JAR typically contains only the project's own classes and resources, not all transitive dependencies.

Determine what kind of deployment artifact you are producing:

- Regular JAR paired with a dependency directory and launch script.
- Distribution generated by the build tool.
- JAR packaged with a custom loader mechanism.
- WAR or artifact running in a container where the environment supplies libraries.

Do not pick a launch command first and assume every packaging style shares the same classpath layout.

## 7. The Classpath Also Contains Configuration Resources

MyBatis needs both Java classes and resources such as configuration and Mapper XML files. A typical Maven/Gradle Java layout may look like:

```text
src/main/java/
  example/mybatis/CustomerMapper.java
  example/mybatis/ClasspathProbe.java
src/main/resources/
  mybatis-config.xml
  mapper/CustomerMapper.xml
```

After resource processing, they must appear in the runtime output and packaged artifact according to the build configuration.

Common points of confusion:

- `src/main/resources` is the source location in standard layouts; the resource name on the classpath does not include that prefix.
- For the resource above, the usual name is `mapper/CustomerMapper.xml`.
- MyBatis locates resources through its classloader mechanism, not relative to the terminal's current working directory.
- Resource names and letter casing must be consistent. A path that happens to work on a development machine may fail inside a JAR or on another operating system.
- Resource paths inside a JAR use `/`, and should not be assembled using Windows drive-path rules.

Example check using a classloader:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
if (loader == null) {
    loader = ClasspathProbe.class.getClassLoader();
}
java.net.URL resource = loader.getResource("mapper/CustomerMapper.xml");
System.out.println(resource == null ? "Missing Mapper XML" : resource);
```

A resource existing does not prove it has been registered with MyBatis. Check the Mapper registration step or scanning configuration in the integration environment.

## 8. Diagnostic Program for Classes and Load Sources

The following program uses only JDK APIs to check for the presence of MyBatis and the PostgreSQL driver. Because it does not import MyBatis types, it remains useful even when the classpath is missing those libraries.

```java
package example.mybatis;

import java.net.URL;
import java.security.CodeSource;
import java.util.Enumeration;

public final class ClasspathProbe {
    private ClasspathProbe() {
    }

    public static void main(String[] args) throws Exception {
        ClassLoader loader =
                Thread.currentThread().getContextClassLoader();
        if (loader == null) {
            loader = ClasspathProbe.class.getClassLoader();
        }

        inspectClass("org.apache.ibatis.session.SqlSession", loader);
        inspectClass("org.postgresql.Driver", loader);
        inspectResources("org/apache/ibatis/session/SqlSession.class", loader);
        inspectResources("mybatis-config.xml", loader);
        inspectResources("mapper/CustomerMapper.xml", loader);
    }

    private static void inspectClass(String name, ClassLoader loader) {
        try {
            Class<?> type = Class.forName(name, false, loader);
            CodeSource source = type.getProtectionDomain().getCodeSource();
            String location = source == null
                    ? "No CodeSource information"
                    : source.getLocation().toExternalForm();
            String version = type.getPackage().getImplementationVersion();
            System.out.println("CLASS OK: " + name);
            System.out.println("  source=" + location);
            System.out.println("  version=" + version);
        } catch (ClassNotFoundException exception) {
            System.out.println("CLASS MISSING: " + name);
        } catch (LinkageError error) {
            System.out.println("CLASS LINKAGE ERROR: " + name);
            System.out.println("  " + error.getClass().getSimpleName());
        }
    }

    private static void inspectResources(String name, ClassLoader loader)
            throws Exception {
        Enumeration<URL> resources = loader.getResources(name);
        int count = 0;
        while (resources.hasMoreElements()) {
            count++;
            System.out.println("RESOURCE " + name + ": "
                    + resources.nextElement());
        }
        System.out.println("RESOURCE COUNT " + name + " = " + count);
    }
}
```

### How to Read the Output

- `CLASS OK` indicates the classloader used found and loaded the class at this check level.
- `source` helps identify the directory or JAR providing the class, depending on the loader environment.
- `version=null` does not by itself prove the library is broken; the manifest may simply omit the corresponding version attribute.
- Multiple URLs for the same resource indicate duplicate sources to investigate, not an automatic conclusion that the JVM uses all copies simultaneously.
- Missing XML resources are normal if the application intentionally uses Java/annotation configuration and does not need those resources.

`Class.forName(name, false, loader)` does not trigger static class initialization. Success here therefore does not guarantee every indirect dependency will load cleanly during full execution. You still need to build MyBatis and run a test query.

A single process can have multiple classloaders. `ClasspathProbe` must run in the exact environment experiencing the issue to provide relevant evidence; running it with a different IDE run configuration may only demonstrate that other configuration's classpath.

## 9. Checking the Runtime Classpath and Launch Commands

### 9.1. Standard Classpath Execution on Windows

Conceptual example for a Maven application that has prepared its dependencies in `lib`:

```powershell
java -cp 'target/classes;lib/*' example.mybatis.ClasspathProbe
```

This command only makes sense when `target/classes` holds compiled output and `lib` actually contains the required runtime JARs. Merely declaring dependencies in the POM does not create a `lib` directory.

With Gradle Java, classes and resources may live in separate directories; do not include only `build/classes/java/main` on the classpath while omitting `build/resources/main`.

The classpath separator on Windows is `;`. On Linux/macOS it is `:`. In PowerShell, quote the classpath string so `;` is not interpreted as a command separator.

### 9.2. Notes on java -jar

When running `java -jar`, the JVM launches according to the JAR's own mechanism, such as its manifest and packaged loader. Do not expect a separate classpath option to be merged in the same way as `java -cp ... MainClass`.

With a Spring Boot executable JAR, dependencies typically reside inside a structure handled by Boot's loader. Pointing directly to a class inside the JAR is generally not equivalent to running through that loader.

Test using the exact script or launch method used for deployment. Avoid concluding "packaging is right" solely because the IDE runs.

### 9.3. Reading the java.class.path Property

You can inspect:

```java
System.out.println(System.getProperty("java.class.path"));
```

This information is helpful for a standard classpath, but may not list every dependency managed by a custom classloader or an executable JAR loader. Combine it with class load sources and resource checks rather than treating it as sole proof.

## 10. MyBatis Smoke Test and Live Connection

Once classes and resources are checked, you need a step smaller than the full application yet stronger than checking JAR presence: initialize MyBatis and execute a query over a real connection.

The example below uses **plain Java, PostgreSQL, and Java-based configuration**. Neither `mybatis-config.xml` nor Mapper XML is needed for this specific check, which helps isolate classpath/JDBC issues from XML path issues.

```java
package example.mybatis;

import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.datasource.unpooled.UnpooledDataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class MyBatisSmokeTest {
    public interface ProbeMapper {
        @Select("SELECT 1")
        int selectOne();
    }

    private MyBatisSmokeTest() {
    }

    public static void main(String[] args) {
        String url = requiredEnvironment("DB_URL");
        String username = requiredEnvironment("DB_USERNAME");
        String password = requiredEnvironment("DB_PASSWORD");

        UnpooledDataSource dataSource = new UnpooledDataSource(
                "org.postgresql.Driver", url, username, password);
        Environment environment = new Environment(
                "classpath-smoke", new JdbcTransactionFactory(), dataSource);
        Configuration configuration = new Configuration(environment);
        configuration.addMapper(ProbeMapper.class);
        SqlSessionFactory factory =
                new SqlSessionFactoryBuilder().build(configuration);

        try (SqlSession session = factory.openSession()) {
            int result = session.getMapper(ProbeMapper.class).selectOne();
            if (result != 1) {
                throw new IllegalStateException("Unexpected verification result");
            }
            System.out.println("MYBATIS_JDBC_OK");
        }
    }

    private static String requiredEnvironment(String name) {
        String value = System.getenv(name);
        if (value == null || value.isEmpty()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }
}
```

Supply the environment variables using your runtime's secure mechanism. `DB_URL` for this example must be a valid PostgreSQL JDBC URL without embedded passwords. The helper here requires non-empty values; if your test environment uses another authentication mechanism, adjust according to the actual connection contract.

`UnpooledDataSource` keeps the example free of an external pool library. This is a brief check, not a recommendation that production applications use unpooled connections.

### What Does This Smoke Test Prove?

The `MYBATIS_JDBC_OK` output shows that in that run:

- The MyBatis classes needed for the execution path were loaded.
- The PostgreSQL driver was used to establish a connection.
- Configuration was built, the Mapper was registered, and the test SQL statement executed.
- A numeric result was successfully mapped back to Java.

It does not yet prove that other Mapper XML files are packaged, business table permissions are sufficient, multi-step transactions behave properly, or performance meets requirements. Checking XML and business behavior are the next steps.

## 11. When Using Spring Boot

Common starter coordinates for integration:

```text
org.mybatis.spring.boot:mybatis-spring-boot-starter
```

Choose a version matching the project's compatibility set. Do not add the starter while arbitrarily pinning a different MyBatis-Spring or MyBatis core version without reading the dependency resolution output.

Items to verify:

1. The starter matches the Spring Boot generation and JDK in use.
2. The database driver is on the main application's runtime classpath.
3. The DataSource is configured from the appropriate environment.
4. Mappers are scanned or registered properly.
5. Mapper XML files, if used, are packaged and configured at the right locations.
6. The application starts from the packaged artifact, not only via an IDE run configuration.

Having a starter does not mean every dependency must be re-declared manually. Conversely, do not assume the starter picks a driver for every DBMS the application might use.

When multiple DataSources or factories exist, errors binding Mappers to factories usually belong to integration configuration. Loading the `SqlSessionFactory` class only rules out one group of classpath errors and does not prove bean wiring is right.

## 12. Detecting Conflicts and Duplicate Libraries

### Scenario 1: Transitive Dependency Brings in a Different Version

An integration library may pull in MyBatis transitively, while the project also declares MyBatis directly with another version.

How to handle:

1. Inspect the dependency tree or dependency insight.
2. Identify the selected version and why it was chosen.
3. Cross-check against the integration component's compatibility requirements.
4. Pin it through the project's version management mechanism.
5. Only add an exclusion after understanding the dependency path and which component will supply the replacement version.

Do not remove all transitive dependencies just to make the tree look shorter.

### Scenario 2: Manually Copied JAR Coexists with Build Dependencies

An IDE or deployment folder contains an old manually copied JAR, while the build resolves a newer version. The build tool's dependency tree does not necessarily reflect JARs outside its management.

Use the class load source in the failing process to locate the actual origin. Standardize on a single dependency management source instead of fixing it by adding yet another JAR.

### Scenario 3: Container Supplies Another Library

A deployment environment may have a parent classloader or shared libraries. A properly packaged application can still load a class from an unexpected location depending on classloader policy.

Investigate the environment's classloading policy and library ownership. Do not assume the IDE classpath order matches the deployment environment.

### Scenario 4: Merging JARs Drops Metadata

Some fat-JAR assembly methods require special handling for duplicate resources, such as service metadata under `META-INF/services`. For JDBC, automatic driver discovery can break if required resources are dropped or overwritten.

Do not add `Class.forName(...)` everywhere as a workaround to mask packaging bugs. Determine whether the build artifact process preserves needed metadata. An executable JAR mechanism and merging all classes into one JAR are not the same packaging approach.

## 13. Common Error Diagnostic Table

| Error or Symptom | What Might Be Happening | First Check |
| --- | --- | --- |
| `package org.apache.ibatis... does not exist` | MyBatis missing from compile classpath | Module dependency, scope, and build sync |
| `ClassNotFoundException: org.postgresql.Driver` | Driver absent from active loader | Runtime dependency and packaging source |
| `NoClassDefFoundError` | Missing related class or class failed initialization | Class name, root cause, and full stack trace |
| `NoSuchMethodError` | Loaded class has an API differing from what caller expects | Dependency tree and actual CodeSource |
| `UnsupportedClassVersionError` | Runtime JDK does not support class bytecode | Runtime JDK vs. target and library requirements |
| `No suitable driver` | Driver unavailable or rejects the JDBC URL | Runtime driver, URL, and registration/loading |
| `mybatis-config.xml` not found | Missing resource or wrong path name | Packaged artifact contents and resource name |
| `Invalid bound statement` | Statement unregistered or id/namespace mismatch | Mapper XML, namespace, id, and scan setup |
| Auth failure or connection refused | Reached connection layer, environment failed to respond | URL, network, credentials, and database service |
| Runs in IDE, fails as JAR | Both environments have different runtime classpaths | Launch command and deployment artifact contents |

`NoClassDefFoundError` does not always mean "the specific JAR for the named class is missing." If an earlier initialization failed, the root cause may appear earlier in the log. Keep and read the `Caused by` chain rather than fixing only the final line.

A missing statement error also does not always mean MyBatis core is missing. If the app already created a session and obtained a Mapper, check statement registration before changing library versions.

## 14. Concise, Evidence-Based Verification Workflow

Follow this order to avoid changing multiple variables at once:

1. **Identify the exact process and module.** Record runtime JDK, launch command, and executed artifact.
2. **Read dependency declarations.** Check coordinates, scopes, and version management sources.
3. **Inspect resolution results.** Use dependency tree or dependency insight on the right runtime configuration.
4. **Check actual classes.** Load classes by name and inspect their source inside the failing environment.
5. **Check resources.** Locate configuration and Mapper XML by exact classpath names if the application uses them.
6. **Initialize MyBatis and run a probe query.** Separate library loading errors from connection and mapping errors.
7. **Run via the packaged artifact.** Use the exact launch method intended for deployment.
8. **Test a minimal business Mapper.** Verify real data, namespace, parameters, and concrete results.

Clean build outputs or caches only when you have reason to suspect stale, corrupted, or out-of-sync artifacts. Clearing every cache will not put a `test`-scoped dependency onto the main runtime classpath, nor will it fix a wrong URL.

## 15. Practice Exercises

### Exercise 1: Demonstrate the Role of the Runtime Driver

In a test project, declare MyBatis core and the driver in the proper scopes. Run `ClasspathProbe` and the smoke test. Then temporarily remove the driver from the test project's runtime, observe the difference, and restore the declaration.

Clearly separate two pieces of evidence: MyBatis can still load, while connecting with the driver fails.

### Exercise 2: Demonstrate the Role of Resources

Create a Mapper XML under `src/main/resources/mapper`. Check the resource by classpath name. In the test project, misspell the resource name or omit it from the packaged artifact, then observe the failure.

The conclusion to explain is that correct dependencies do not guarantee application resources are packaged properly.

### Exercise 3: Compare IDE and Deployment Artifact

Run `ClasspathProbe` via the IDE configuration and via the packaged artifact launch command. Compare the load sources for MyBatis, the driver, and resources.

If they differ, trace the cause in the run or packaging configuration. Do not manually copy libraries onto the deployment machine while bypassing build declarations.

### Exercise 4: Inspect an Intentional Conflict

In a separate test project, create two dependency paths requesting different versions of the same library. Use dependency tools to identify the final selected version. You do not need to force an incompatible library set to run in a real environment.

Completion evidence is explaining why the tool picked that version and where the project should manage it.

## 16. Self-Check Questions

1. Why does being able to import `java.sql.Connection` not prove a JDBC driver is present?
2. When is declaring the driver as `runtime` sufficient, and when does the compile classpath also need it?
3. Why might a dependency listed in `dependencyManagement` still be absent at runtime?
4. Tests having the driver while the main application lacks it usually relates to which scope?
5. Why does a plain JAR normally not carry all project dependencies?
6. How do `version=null` in the manifest and `CLASS MISSING` differ in meaning?
7. Does a resource existing on the classpath mean MyBatis has registered its statements?
8. Why must diagnostic tools run inside the exact environment experiencing the error?
9. Why does `NoSuchMethodError` suggest inspecting the actually loaded version?
10. What does the `SELECT 1` smoke test prove, and what still needs checking before using business Mappers?

The goal of this setup step is a reproducible execution path: dependencies are clearly managed, classes load from expected sources, resources reside in the right places, and a MyBatis query runs successfully. From that foundation, lessons on configuration, Mappers, mapping, transactions, and Spring Boot integration can be practiced without classpath issues obscuring them.