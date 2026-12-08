# Distinguishing Provided Libraries from Packaged Libraries

A Java web application can compile successfully on a developer machine and yet fail immediately when deployed to Apache Tomcat. A common cause is that the application depends on a library present on the build classpath that is missing from the WAR, or it mistakenly packages a library already provided by Tomcat. The first case typically leads to `ClassNotFoundException` or `NoClassDefFoundError`; the second can cause version conflicts, `ClassCastException`, `NoSuchMethodError`, or unpredictable behavior because the same API is loaded from multiple classloaders.

When packaging a WAR, you must distinguish two dependency groups: **provided** refers to libraries supplied by the deployment environment at runtime; **packaged** refers to libraries the application must carry with it to run. This decision directly affects the `WEB-INF/lib` structure, Tomcat's classloaders, WAR self-containment, and cross-environment deployability. This lesson explains how to classify dependencies, configure Maven/Gradle, understand the scope of libraries Tomcat provides, and inspect WAR contents before release.

## 1. What Do Provided and Packaged Mean?

A dependency is called provided when the application needs it to compile or test, while an external component will supply that library when the application runs. The providing component can be:

- The Java runtime supplying Java platform APIs;
- The Servlet container supplying Servlet, JSP, EL, and web APIs implemented by the container;
- An application server or deployment platform supplying an API/service under a defined contract;
- An operations environment installing a shared library into the container's classloader.

A packaged dependency is a library needed at runtime that must be included in the deployment artifact. For a standard WAR, application runtime libraries are placed in `WEB-INF/lib`; compiled classes and application resources are placed in `WEB-INF/classes`.

| Group | On compile classpath? | Present at application runtime? | Included in WAR? | Who is responsible for providing it? |
|---|---|---|---|---|
| Provided | Usually yes | Yes, from container/environment | No | Deployment platform |
| Packaged | Yes, if needed for compilation | Yes, from artifact | Yes | Application/build |
| Runtime-only packaged | Not needed for compile | Yes, from artifact | Yes | Application/build |
| Test-only | Only for testing | Not used when running the application | No | Test/build |

Specific scope names and the classpaths created by build tools differ between Maven and Gradle. Do not look at a scope name and assume every compile, test, run, and war task handles it identically.

### Simple Example

A Servlet using `HttpServlet` needs the Servlet API to compile. When running on Tomcat, the container already provides the Servlet API implementation, so the application normally declares the Servlet API as provided and does not package a copy in the WAR.

Conversely, if the Servlet uses Jackson to serialize objects to JSON, Tomcat does not provide Jackson out of the box. The application must package the required Jackson libraries into `WEB-INF/lib`, unless the organization has an explicit container-level shared library contract with controlled versioning.

The core rule is: mark a dependency as provided only when you know clearly which component will supply the compatible API and version at runtime.

## 2. Which APIs Does Tomcat Provide?

Tomcat is a servlet container. It implements the web APIs required to run Servlet applications and related web technologies. The exact scope depends on the Tomcat branch:

| Tomcat Branch | Servlet API | Namespace |
|---|---|---|
| Tomcat 9.0.x | Servlet 4.0 | `javax.servlet.*` |
| Tomcat 10.1.x | Jakarta Servlet 6.0 | `jakarta.servlet.*` |
| Tomcat 11.0.x | Jakarta Servlet 6.1 | `jakarta.servlet.*` |

Tomcat also provides APIs/implementations related to JSP, Expression Language, and WebSocket for the corresponding versions. When building an application, select the API artifact matching the target container version.

### Tomcat Is Not a Full Jakarta EE Application Server

Not every API named `jakarta.*` is provided by Tomcat. Tomcat does not become a full Jakarta EE server simply because an application uses the Jakarta namespace. Technologies such as Jakarta Persistence (JPA), Jakarta Enterprise Beans (EJB), Jakarta CDI, or Jakarta Messaging are not provided as a default full platform runtime in Tomcat.

For example:

| API / Library | Provided by Tomcat by default? | Common Packaging Approach |
|---|---|---|
| Servlet API matching the Tomcat branch | Yes | `provided` |
| Matching JSP API/implementation | Yes | `provided` |
| Matching Jakarta EL | Yes | `provided` |
| Matching Jakarta WebSocket API/implementation | Yes, in the corresponding configuration/distribution | Usually `provided` when using Tomcat's implementation |
| Jackson JSON | No | Packaged in WAR |
| Spring Framework | No | Packaged in WAR |
| Hibernate ORM | No | Packaged in WAR if used by the application |
| Jakarta Persistence API | Not a Tomcat container-provided API | Package the API and compatible provider, or use another platform that provides it |
| JDBC driver | No | Packaged in WAR if app creates DataSource; placed in Tomcat lib if Tomcat creates a JNDI DataSource needing that driver |
| JUnit/Mockito | Not needed in production | `test`, not packaged in WAR |

Check the list of features and APIs supported by your exact Tomcat version. If the application requires EJB, CDI, or a full Jakarta EE platform, choose a suitable application server or add and integrate the implementations intentionally.

## 3. Where Does a WAR Store Libraries?

A WAR is a structured ZIP file for web applications. Example:

~~~text
shop.war
├── index.jsp
├── assets/
│   ├── app.css
│   └── app.js
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   ├── com/example/shop/OrderServlet.class
    │   ├── com/example/shop/OrderService.class
    │   └── application.properties
    └── lib/
        ├── jackson-databind-2.x.jar
        ├── jackson-core-2.x.jar
        ├── jackson-annotations-2.x.jar
        └── application-runtime-library.jar
~~~

Meaning:

- `WEB-INF/classes` holds compiled classes and resources on the application classpath.
- `WEB-INF/lib` holds JARs the application needs at runtime.
- `WEB-INF/web.xml` holds the deployment descriptor if the application uses this file.
- Contents at the WAR root can be JSPs, HTML, CSS, JavaScript, and public resources.

Files inside `WEB-INF` cannot be directly accessed by clients via URL. However, classes and resources in `WEB-INF/classes` or JARs in `WEB-INF/lib` remain accessible to the application via the classloader.

### Classification Rules When Packaging

Suppose an application uses:

- `jakarta.servlet-api`: provided by Tomcat container, do not place in `WEB-INF/lib`;
- `jackson-databind`: needed by the application to serialize JSON, place in `WEB-INF/lib`;
- `slf4j-api` and logging provider: needed by the application if using its own logging framework, packaged per chosen logging setup;
- `junit-jupiter`: used only in tests, do not include in the WAR;
- JDBC driver: depends on who creates and manages the DataSource.

Do not copy all JARs present on a developer machine into `WEB-INF/lib`. Let the build tool determine the artifact based on the declared dependency graph and scopes/configurations.

## 4. Tomcat's Classloaders and Library Scope

Tomcat creates multiple classloaders to separate container layers and web applications. A simplified diagram:

~~~text
Bootstrap
   |
System
   |
Common
   |
   +-------------------+
   |                   |
WebappClassLoader A   WebappClassLoader B
   |                   |
WEB-INF/classes       WEB-INF/classes
WEB-INF/lib/*.jar     WEB-INF/lib/*.jar
~~~

Each web application has its own classloader. Classes and resources in `WEB-INF/classes` and JARs in `WEB-INF/lib` of application A are not automatically visible from application B. This isolation allows two applications to use different library versions without sharing a single classpath.

Libraries placed in Tomcat's Common area, typically `CATALINA_BASE/lib` or `CATALINA_HOME/lib`, are visible to multiple web applications. Therefore, placing a library in Common is a container-level decision affecting every application on the instance.

### Default Class Loading Order

Tomcat's web application classloader by default prefers the application's local repositories before the parent classloader, with mandatory exceptions such as Java platform classes and APIs implemented by Tomcat. From a web application's perspective, the general order is:

1. JVM bootstrap classes.
2. Application's `WEB-INF/classes`.
3. JARs in `WEB-INF/lib`.
4. System classloader.
5. Common classloader.

Tomcat always delegates to the parent first for Jakarta EE APIs implemented by the container, such as Servlet, JSP, EL, and WebSocket. An application cannot replace the container's Servlet API by dropping a different JAR into `WEB-INF/lib`.

If `<Loader delegate="true"/>` is configured, the webapp classloader switches to standard parent-first delegation for classes outside the exception groups. Change this attribute only after understanding its impact on all dependencies and testing thoroughly.

### Why Not Package the Servlet API?

If a WAR contains a Servlet API copy mismatched with Tomcat, the application can encounter class loading errors, linkage errors, or incompatible behavior. Tomcat needs control over the interfaces it invokes, such as `Servlet`, `Filter`, `ServletRequest`, and `ServletResponse`. Thus, the Servlet API is a provided dependency, while the implementation is managed by the container.

In particular, do not put `javax.servlet-api` into a WAR running on Tomcat 10/11, and do not put `jakarta.servlet-api` into a WAR running on Tomcat 9. The two namespaces are two distinct sets of classes and are not binary compatible.

## 5. Maven Configuration: Provided Scope and Packaged Dependencies

Maven uses dependency scopes to determine which classpaths a dependency appears on and whether it propagates to dependent projects. The default scope is `compile`.

| Maven Scope | Compile | App Runtime | Test | Standard WAR Packaging |
|---|---:|---:|---:|---|
| `compile` | Yes | Yes | Yes | Yes |
| `provided` | Yes | Not in project runtime classpath | Yes | No |
| `runtime` | No | Yes | Yes | Yes |
| `test` | No | No | Yes | No |
| `system` | Yes | Yes | Yes in standard WAR | Avoid; relies on local JAR path |

`provided` is not transitive like `compile`. Dependencies marked provided typically do not propagate to downstream dependent projects. The Maven WAR Plugin excludes provided dependencies from the WAR. The `system` scope requires specifying a JAR via `systemPath` on the local filesystem; Maven does not fetch this JAR from a repository. Because it participates in compile and execution classpaths, inspect the actual WAR if a legacy project still uses this scope. Prefer publishing internal libraries to a private Maven repository so builds remain reproducible.

The `import` scope is used only for POM-type dependencies in `dependencyManagement` to import managed dependency versions from a BOM; it is not a runtime library and is not packaged into the WAR.

### Example POM for Tomcat 11

An application using Jakarta Servlet 6.1 and Jackson:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>shop</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <dependencies>
        <!-- Tomcat 11 provides the Servlet API when deploying the WAR. -->
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.1.0</version>
            <scope>provided</scope>
        </dependency>

        <!-- Application needs Jackson at runtime, so it must be packaged. -->
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.0</version>
        </dependency>

        <!-- Used only in tests, not included in WAR. -->
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

Versions in the example only illustrate declaration syntax; in actual builds, choose releases approved by your organization and compatible with your application's Java baseline.

For Tomcat 10.1, choose Jakarta Servlet API 6.0. For Tomcat 9, choose Servlet API 4.0 in the `javax.servlet` namespace. Do not swap a dependency alone if source code, frameworks, and other libraries still use the other namespace.

### Runtime Dependencies

A library needed only at runtime and not imported in source code can use the `runtime` scope. For example, a JDBC driver initialized by the application itself can be declared runtime if driver types are not referenced in source:

~~~xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.4</version>
    <scope>runtime</scope>
</dependency>
~~~

When packaging the WAR, the Maven WAR Plugin places runtime dependencies into `WEB-INF/lib`. If the driver is used by Tomcat to initialize a JNDI DataSource from container configuration, the driver must be supplied on a classloader visible to Tomcat's pool/DataSource, usually `CATALINA_BASE/lib` or `CATALINA_HOME/lib`. In that scenario, do not package another copy in the WAR without an explicit purpose.

### Inspecting the Maven Dependency Graph

View the dependency tree:

~~~bash
mvn dependency:tree
~~~

Filter runtime dependencies:

~~~bash
mvn dependency:tree -Dscope=runtime
~~~

Inspect the effective POM:

~~~bash
mvn help:effective-pom
~~~

These commands help locate transitive dependencies, conflicting versions, and effective scopes after inheriting from a parent POM or BOM. You must still inspect the WAR contents afterward because plugins or build settings can customize the packaged file list.

## 6. Gradle War Plugin Configuration

The Gradle War Plugin provides dedicated configurations for dependencies supplied by the deployment environment:

- `providedCompile`: needed for compilation but supplied by the deployment environment at runtime.
- `providedRuntime`: needed at runtime but supplied by the deployment environment.
- `compileOnly`: present only on the compile classpath, not on runtime or test runtime.
- `implementation`: application dependency participating in compile/runtime per the Java Library model.
- `runtimeOnly`: needed only at runtime, such as a JDBC driver.
- `testImplementation` and `testRuntimeOnly`: used only for testing.

`providedCompile`/`providedRuntime` are not identical to `compileOnly`. With the War Plugin, `providedCompile` dependencies are present on both main and test compile and runtime classpaths; `providedRuntime` is present on main and test runtime classpaths. Both are excluded from the WAR. Provided configurations have transitive effects: if a provided dependency pulls in another JAR, that transitive JAR is also excluded from the WAR even if declared separately in `implementation`. Consult documentation for your exact Gradle version and inspect the artifact after building.

### Example build.gradle.kts

~~~kotlin
plugins {
    java
    war
}

repositories {
    mavenCentral()
}

dependencies {
    // API provided by Tomcat 11 when deployed.
    providedCompile("jakarta.servlet:jakarta.servlet-api:6.1.0")

    // Needed by application at runtime, packaged in WEB-INF/lib.
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.0")

    // Needed only at runtime; packaged in WAR if included by runtimeClasspath.
    runtimeOnly("org.postgresql:postgresql:42.7.4")

    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
~~~

The example uses `providedCompile` because the Servlet API is needed for compile and tests. If a container-provided library is needed only at runtime, consider `providedRuntime`. Avoid using `compileOnly` in place of provided when tests need those classes at runtime.

### Inspecting Gradle Dependency Configurations

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew war
~~~

On Windows you can use:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat war
~~~

Inspect the dependency report to see where libraries come from and which versions are resolved. For WARs, inspect the actual `war` and `providedRuntime` configurations rather than relying solely on IDE dependency lists.

## 7. Deciding Whether a JDBC Driver Is Provided or Packaged

A JDBC driver illustrates how the exact same library can belong in two different places depending on architecture.

### Application-Managed DataSource

If application code loads the driver and creates its own `DataSource` or `DriverManager` connections, the driver must exist in the application's classloader. You can declare Maven scope `runtime` or Gradle `runtimeOnly`; the build tool will package the JAR into `WEB-INF/lib`.

### Tomcat-Managed JNDI DataSource

If `<Resource>` is configured in Tomcat and Tomcat creates the connection pool, the pool runs on the container side. The driver must be visible to Tomcat's classloader when the resource is initialized. The common approach is placing the driver JAR in:

~~~text
$CATALINA_BASE/lib/
~~~

or the corresponding shared lib directory of the Tomcat installation. In this case, the driver is environment-provided and typically does not need to be packaged again in `WEB-INF/lib`.

Do not place the same JDBC driver in both the Common classloader and `WEB-INF/lib` without a specific reason. Two copies can produce two distinct driver classes, complicating driver registration, deregistration, and cleanup on undeploy.

## 8. Dependencies Commonly Misclassified

| Dependency | Common Classification | Reason |
|---|---|---|
| `jakarta.servlet-api` or `javax.servlet-api` | Provided | Tomcat supplies the Servlet API matching the branch |
| Matching JSP/EL/WebSocket APIs | Provided if supplied by container | Avoid packaging an API/implementation duplicate of the container |
| Spring Framework | Packaged | Tomcat does not provide Spring |
| Jackson/Gson | Packaged | Application needs the serializer at runtime |
| Hibernate | Packaged | Tomcat does not provide an ORM provider |
| JDBC driver for app-managed DataSource | Runtime packaged | Driver must be in the application classloader |
| JDBC driver for Tomcat-managed JNDI pool | Container-level provided | Tomcat needs the driver in the container classloader |
| SLF4J API | Usually packaged with app if used by app | Do not assume by default that Tomcat provides SLF4J |
| Logback/Log4j2 provider | Runtime packaged if chosen by app | Provider must be present when logger initializes |
| JUnit/Mockito | Test | Not needed in production |
| Annotation processor | Build-time | Not a runtime library |
| Lombok | Compile-time/annotation processor | Generated classes are in compiled output; no Lombok runtime needed |

### Do Not Mark Provided Just Because a Library Exists on a Machine

Libraries in `CATALINA_HOME/lib` or `CATALINA_BASE/lib` can be provided by the container classloader. However, a library present only on an IDE classpath, build agent, or a developer's Tomcat instance will not automatically exist in production.

Document clearly who owns each dependency, which version is deployed, how it is installed, and how it is updated. Without a reliable provisioning process on the target environment, that dependency must not be treated as provided.

## 9. Risks of Incorrect Packaging

### Missing Runtime Library

Application compiles but fails on deploy:

~~~text
java.lang.NoClassDefFoundError: com/fasterxml/jackson/databind/ObjectMapper
~~~

The cause may be that Jackson was set to provided scope or excluded from the WAR. Check `WEB-INF/lib`, the dependency tree, and WAR plugin configuration.

### Packaging the Servlet API

A WAR containing an incompatible `servlet-api.jar` or `jakarta.servlet-api-*.jar` can conflict with the API supplied by Tomcat. Exclude that dependency from the WAR with scope provided and verify the right namespace/version.

### Library Version Duplication

An application packages a newer `jackson-databind` version while Tomcat's Common classloader holds an older version. By default, the webapp classloader prefers local libraries for many classes, but if `delegate="true"` or a dependency is loaded from Common, the application may encounter an unexpected version.

Common errors:

- `NoSuchMethodError`: the loaded class has different methods from the API compiled against.
- `NoClassDefFoundError`: missing class or class failed initialization due to another dependency.
- `ClassCastException: X cannot be cast to X`: two copies of the same class name were loaded by two different classloaders.
- `LinkageError`: two components link against incompatible class definitions.

Do not solve this by copying more JARs into both locations. Identify which classloader is loading the class, remove duplicate copies, and pick one intentional source.

### Mismatched API Namespace

A WAR using `javax.servlet.*` is incompatible with Tomcat 10/11, which use `jakarta.servlet.*`. Placing both Servlet APIs in the WAR does not convert bytecode. You must upgrade frameworks, dependencies, and source code to the matching namespace or stay on the compatible Tomcat branch during migration.

## 10. Inspecting WAR Contents Before Deployment

After building, do not just check whether the build succeeded. Inspect the exact artifact to be deployed.

### Using jar to Inspect Structure

~~~bash
jar tf target/shop.war
~~~

Verify:

- application classes are in `WEB-INF/classes`;
- required configuration resources are packaged;
- runtime dependencies are in `WEB-INF/lib`;
- Servlet API does not appear in `WEB-INF/lib`;
- JUnit, Mockito, or test fixtures do not appear;
- no duplicate JAR versions or disallowed libraries exist.

On PowerShell, you can use the same `jar tf` command if the JDK is in PATH:

~~~powershell
jar tf .\target\shop.war
~~~

### Unpacking to Inspect Libraries

~~~bash
mkdir war-inspect
cd war-inspect
jar xf ../target/shop.war
ls WEB-INF/lib
~~~

This is a Linux/Unix example. On Windows, use `Expand-Archive` or an equivalent ZIP tool. Unpacking is strictly for artifact inspection; never edit a released WAR directly.

### Finding Unwanted JARs

Generate the library list in `WEB-INF/lib` and reconcile it against the dependency tree. Especially check for:

- Servlet/JSP/EL/WebSocket APIs;
- duplicate logging libraries or bridges forming loops;
- multiple versions of the same artifact;
- test-only libraries;
- internal JARs containing classes overlapping with other libraries;
- native dependencies or libraries requiring external configuration outside the WAR.

A well-built WAR can deploy onto any instance conforming to the declared runtime contract without depending on JARs accidentally present on a development host.

## 11. Process for Classifying Dependencies in a Project

Follow this sequence whenever adding a new library:

1. Determine whether the library is used at compile, runtime, test, or build-time only.
2. Identify who provides it in production: JDK, Tomcat, another platform, or the WAR itself.
3. Confirm the API version provided by Tomcat, not just the artifact name.
4. Inspect transitive dependencies and JARs pulled in by the library.
5. Select the appropriate Maven scope or Gradle configuration.
6. Build a clean WAR from the CI environment.
7. Inspect `WEB-INF/lib` and `WEB-INF/classes` inside the artifact.
8. Deploy to the exact intended Tomcat version.
9. Run smoke tests for endpoints, JSPs, sessions, JNDI/JDBC, and logging if used by the application.
10. Document container-provided dependencies so the operations team installs them consistently across environments.

### Dependency Ownership Table

For critical applications, maintain a dependency ownership table in build/release documentation:

| Artifact | Version | Owner | Runtime Location | Update Responsibility |
|---|---|---|---|---|
| Jakarta Servlet API | Per target Tomcat | Tomcat | Container classloader | Ops team upgrading Tomcat |
| Jackson | Per application | Application | `WEB-INF/lib` | Dev team upgrading dependency |
| PostgreSQL JDBC | Per DataSource model | App or Tomcat | `WEB-INF/lib` or `CATALINA_BASE/lib` | DataSource owner |
| JUnit | Per build | Build/test | Test classpath | Dev team |

This table prevents cases where a dependency is marked provided yet nobody takes responsibility for installing or updating it in production.

## 12. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Investigation Approach |
|---|---|---|
| `ClassNotFoundException` after deploy | Runtime JAR missing from WAR or container | Check `WEB-INF/lib`, scopes, and Tomcat lib directories |
| `NoClassDefFoundError` despite JAR existing | Missing transitive dependency, static initialization failure, or different classloader | Inspect full stack trace, dependency tree, and classloaders |
| `NoSuchMethodError` | Runtime library version differs from compile version | Find duplicate JARs, check classloader order and dependency mediation |
| `ClassCastException` between two classes with the same name | Same class loaded by different classloaders | Inspect `Class.getClassLoader()` and JAR locations |
| `javax.servlet` not found on Tomcat 10/11 | Application still uses old namespace | Migrate application to Jakarta or use compatible Tomcat 9 |
| `jakarta.servlet` not found on Tomcat 9 | WAR requires Jakarta namespace | Revert to compatible API or upgrade Tomcat |
| Compiles cleanly but WAR misses library | Dependency marked provided/compileOnly or excluded by plugin config | Inspect effective POM/Gradle configuration and WAR contents |
| Tests pass but production fails | Test runtime includes container APIs while production lacks exact API | Check Tomcat version and deployment target |
| JNDI DataSource cannot find driver | Driver exists only in `WEB-INF/lib`, invisible to Tomcat pool | Place driver in Common classloader and restart per process |
| Redeploy causes driver/thread/resource leak | Library registers global resources or placed wrongly in shared classloader | Check deregistration, shutdown hooks, and JAR locations |

### Inspecting Classloaders from Java Code

When you need to identify where a class comes from:

~~~java
Class<?> type = com.fasterxml.jackson.databind.ObjectMapper.class;
var codeSource = type.getProtectionDomain().getCodeSource();

System.out.println("Class: " + type.getName());
System.out.println("Loader: " + type.getClassLoader());
System.out.println("Source: " +
        (codeSource == null ? "unknown" : codeSource.getLocation()));
~~~

Use this check only in a controlled diagnostic environment. Some platform classes or classloaders may not provide a `CodeSource`; handle the `null` case.

You can check the Servlet API's classloader:

~~~java
System.out.println(
        jakarta.servlet.Servlet.class.getClassLoader());
~~~

The output helps tell whether the class is loaded from the container or another source. Do not print internal paths or sensitive info in public responses.

## 13. Principles to Remember

- `provided` means the deployment environment is responsible for supplying the library at runtime.
- `provided` is not a way to exclude arbitrary libraries from the WAR without an explicit provisioning source.
- Tomcat provides Servlet/JSP/EL/WebSocket APIs matching its branch, but it is not a full Jakarta EE application server.
- The Servlet API must match the Tomcat branch and namespace (`javax.servlet` or `jakarta.servlet`).
- Application libraries like Spring, Jackson, and ORMs usually must be packaged in `WEB-INF/lib`.
- `WEB-INF/classes` holds application classes/resources; `WEB-INF/lib` holds runtime JARs.
- Each web application has its own classloader; libraries in `CATALINA_BASE/lib` or `CATALINA_HOME/lib` have shared scope.
- Tomcat by default prefers web application libraries in many cases, but always prioritizes APIs implemented by the container.
- Maven `provided`, Gradle `providedCompile`/`providedRuntime`, and `compileOnly` have different semantics.
- Whether a JDBC driver belongs in the application or container classloader depends on who creates and manages the DataSource.
- Always inspect the actual WAR, dependency tree, and runtime version before releasing.
- Do not fix classloading errors by copying the same JAR into multiple classloaders.

## References

- [Apache Tomcat 11 - Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 11 - Loader Component](https://tomcat.apache.org/tomcat-11.0-doc/config/loader.html)
- [Apache Tomcat 11 - Application Developer's Guide: Deployment](https://tomcat.apache.org/tomcat-11.0-doc/appdev/deployment.html)
- [Apache Maven - Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven WAR Plugin - war:war goal](https://maven.apache.org/plugins/maven-war-plugin/war-mojo.html)
- [Gradle - The War Plugin](https://docs.gradle.org/current/userguide/war_plugin.html)
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html)
