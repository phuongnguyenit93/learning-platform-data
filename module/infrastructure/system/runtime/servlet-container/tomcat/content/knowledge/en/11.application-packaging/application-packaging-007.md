# Servlet API and the Risk of Packaging Duplicate Container APIs

The Servlet API is the contract a web application uses to communicate with the servlet container. Tomcat provides the implementation of this contract when deploying a WAR. Therefore, a typical WAR needs to compile against a compatible Servlet API without packaging another copy of the Servlet API inside `WEB-INF/lib`.

If packaged improperly, the application can run against an API version different from the one provided by the container, encountering class linkage errors, type errors, or deployment failures. The risk increases when moving applications between Tomcat 9 using the `javax.servlet` namespace and Tomcat 10 or later using the `jakarta.servlet` namespace. You must choose the exact API for the target version and declare the dependency in a scope limited to compilation and testing.

## 1. The Servlet API Is the Contract Between Application and Container

The Servlet API defines the types used by web applications, for example:

- `Servlet`, `HttpServlet`, and `Filter` for handling requests.
- `ServletRequest`, `HttpServletRequest`, and response types.
- `ServletContext`, `ServletConfig` for accessing the application environment.
- `HttpSession` for managing sessions.
- Annotations such as `@WebServlet`, `@WebFilter`, and `@WebListener`.
- Types supporting async, multipart, listeners, and dispatching.

The API describes class/interface names, methods, annotations, and rules that the application is allowed to use. The container implements those contracts: creating requests/responses, managing the Servlet lifecycle, invoking the Filter Chain, managing sessions, processing mappings, and integrating with the Connector.

This can be visualized as:

```mermaid
flowchart LR
    CLIENT["HTTP client"]
    CONNECTOR["Tomcat Connector"]
    CONTAINER["Tomcat Servlet container<br/>Servlet API implementation"]
    APP["WAR application<br/>Servlet / Filter / Listener"]
    API["Servlet API<br/>Compile-time contract"]
    CLIENT --> CONNECTOR --> CONTAINER --> APP
    API -. "compile against" .-> APP
    CONTAINER -. "implements and provides" .-> API
```

The application compiles against the API so it knows how to call the container. Upon deployment, Tomcat supplies the required API classes and implementation. For a WAR running on external Tomcat, the application does not need to carry the servlet container implementation.

Distinguish three kinds of dependencies:

| Type | Example | Where Provided When Running a WAR |
|---|---|---|
| Specification API | Servlet API, JSP API, EL API | Compatible container |
| Container implementation | Tomcat's Catalina, Coyote, Jasper | Tomcat installation |
| Application-specific libraries | Jackson, business libraries, JDBC driver if managed by app | Usually inside `WEB-INF/lib` or intentionally provided on shared classpath |

Do not package all Tomcat libraries into the WAR to "guarantee enough dependencies." Doing so blurs the boundary between application and container, causes classloader conflicts, and ties the artifact to implementation details of a specific server.

## 2. Which APIs Does Tomcat Provide?

Tomcat is a Servlet container. Depending on its version, it implements web specifications such as Servlet, Pages/JSP, Expression Language, WebSocket, and related components. The corresponding APIs are supplied by Tomcat when the application is deployed.

Certain library files in the Tomcat distribution contain APIs or implementations. You should not copy them into the WAR application's `WEB-INF/lib`.

For instance, an application using `jakarta.servlet.http.HttpServlet` needs the `jakarta.servlet-api` dependency to compile. When running on Tomcat 10.1, Tomcat supplies the matching Servlet API. The WAR does not need to package that API JAR.

The same rule applies to other container-provided APIs. Check the specifications and target Tomcat version before picking dependencies for JSP, EL, or WebSocket. If the application uses a library outside the specifications provided by Tomcat, that library still needs to be packaged or supplied via a managed shared library mechanism.

## 3. javax and jakarta Namespaces: A Critical Compatibility Boundary

Starting in Jakarta EE 9, Java EE APIs moved from the `javax.*` namespace to `jakarta.*`. This change directly impacts the Servlet API.

| Tomcat Platform | Servlet Specification | Servlet Namespace |
|---|---:|---|
| Tomcat 9.0 | Servlet 4.0 | `javax.servlet.*` |
| Tomcat 10.0 | Servlet 5.0 | `jakarta.servlet.*` |
| Tomcat 10.1 | Servlet 6.0 | `jakarta.servlet.*` |
| Tomcat 11.0 | Servlet 6.1 | `jakarta.servlet.*` |

This table helps select the API family. Beyond namespace, check the Java level, specification level, and API changes of the target Tomcat version.

For example, a class compiled with:

```java
import javax.servlet.http.HttpServlet;
```

cannot be treated as the same type as:

```java
import jakarta.servlet.http.HttpServlet;
```

The binary names of the two classes differ. A class implementing `javax.servlet.Servlet` does not automatically implement `jakarta.servlet.Servlet`. Therefore, a WAR compiled for Tomcat 9 cannot simply be renamed and run unmodified on Tomcat 10+.

### Do Not Replace Every javax with jakarta

Only Java EE/Jakarta EE APIs whose namespaces moved need to change. Java SE packages retain the `javax.*` namespace when belonging to the JDK, such as `javax.crypto`, `javax.net`, and `javax.sql`.

Do not perform a blind `javax.` string replacement across the entire repository. Classify imports, dependencies, XML descriptors, TLDs, service providers, and framework configurations according to the APIs that actually migrated.

### Choosing the Right Dependency Version

For applications running on Tomcat 9, use the Servlet API from the `javax.servlet` family. For Tomcat 10.1, use the `jakarta.servlet` family and the API matching Servlet 6.0. Do not automatically grab the latest dependency version if the target container does not yet support that specification.

## 4. Why Not Package the Servlet API Inside the WAR?

A standard WAR should contain only the application's own code and libraries. The Servlet API is a container-provided dependency. Including the API JAR in the WAR creates a duplicate copy of the contract the container already supplies.

Common risks:

- The application compiles against a newer API while Tomcat only provides an older API.
- A library transitively pulls the Servlet API into `WEB-INF/lib`.
- Multiple classloaders see identically named classes lacking the same identity.
- A container environment has delegation rules different from the test environment.
- The WAR contains container implementation classes like Catalina/Coyote, conflicting with the running Tomcat instance.
- The application works on a developer machine but fails when deployed to a real server.

In Tomcat, the web application classloader has special rules: Java platform classes and APIs implemented by Tomcat are loaded preferentially from the parent classloader. Thus, a Servlet API JAR in `WEB-INF/lib` does not necessarily override Tomcat's provided API. However, redundant packaging is still a misconfiguration: it obscures artifact dependencies, can cause compile/runtime drift, and creates issues when switching containers or using custom classloaders.

Example scenario:

- The application compiles against a Servlet API version introducing a new method.
- The target Tomcat instance only provides an older API.
- At runtime, the container's API is loaded per delegation rules.
- Application code invokes a method absent at runtime.
- The result can be `NoSuchMethodError` or a similar linkage error.

Another case is a framework library packaged against the `javax.servlet` namespace while the application runs on Tomcat 10.1. The container provides `jakarta.servlet`; the two types are incompatible even though method names look identical.

## 5. Declaring the Dependency Correctly in Maven

For a WAR running on Tomcat 10.1, declare the Servlet API in scope `provided`:

```xml
<dependencies>
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <version>6.0.0</version>
        <scope>provided</scope>
    </dependency>

    <!-- Application-specific dependencies -->
</dependencies>
```

`provided` means:

- The dependency is on the compile classpath to compile Servlets, Filters, and Listeners.
- The dependency is available during testing per Maven's model.
- The dependency is not packaged as a regular runtime library inside the WAR.
- The target container is responsible for providing the API when the application runs.

For Tomcat 9, use the dependency from the old namespace, for example:

```xml
<dependency>
    <groupId>javax.servlet</groupId>
    <artifactId>javax.servlet-api</artifactId>
    <version>4.0.1</version>
    <scope>provided</scope>
</dependency>
```

Do not declare both `javax.servlet-api` and `jakarta.servlet-api` simultaneously in the same WAR just to support two Tomcat generations. A single artifact should target one namespace and one defined runtime platform. If you must release for two container generations, produce two separate build profiles/artifacts or migrate the application in a controlled way.

## 6. Declaring the Dependency Correctly in Gradle

For a Gradle project using the `war` plugin, use `compileOnly` for APIs provided by Tomcat:

```groovy
plugins {
    id 'java'
    id 'war'
}

dependencies {
    compileOnly 'jakarta.servlet:jakarta.servlet-api:6.0.0'

    testImplementation 'jakarta.servlet:jakarta.servlet-api:6.0.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'

    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

`compileOnly` puts the API onto the compile classpath of main sources without adding it to the runtime classpath used to package the WAR. `testImplementation` serves only tests; the WAR task does not package test dependencies.

Double-check dependency configurations if the project uses convention plugins, custom WAR tasks, or custom configurations. Do not assume every internal plugin preserves the exact semantics of `compileOnly`.

For Tomcat 9, replace the dependency with:

```groovy
dependencies {
    compileOnly 'javax.servlet:javax.servlet-api:4.0.1'
    testImplementation 'javax.servlet:javax.servlet-api:4.0.1'
}
```

Do not use `implementation` or `runtimeOnly` for the Servlet API in a normal WAR, because those configurations can cause the API to be included in the artifact.

## 7. Distinguishing Container-Provided APIs from Application Libraries

Not every dependency containing `jakarta` or `javax` must be marked provided. Determine whether the target container actually implements that specification/API.

| Dependency | Typical Handling for WAR on Tomcat |
|---|---|
| Servlet API compatible with Tomcat | `provided` or `compileOnly` |
| JSP/EL APIs supplied by the Tomcat version | Usually `provided`/`compileOnly` when app compiles against them directly |
| Tomcat Catalina/Coyote implementation | Do not package in WAR |
| Tomcat embedded core used to run standalone | Used only in embedded architectures; do not arbitrarily place in an external WAR |
| Jackson or business libraries | Usually packaged in WAR |
| JDBC driver | Packaged in WAR or provided on shared classpath per operational decision |
| Logging API/framework | Follows application and container logging architecture; avoid conflicting bindings/providers |
| Framework-specific libraries | Check dependency tree and classloader scope before deciding |

For example, an application using Jackson to parse JSON generally needs Jackson at runtime. Tomcat does not automatically supply Jackson just because it is a web server. Conversely, `HttpServletRequest` is a Servlet API supplied by Tomcat.

A library may depend transitively on the Servlet API. In that case, inspect the dependency tree and exclude the API dependency at runtime scope if the container will provide it. Do not exclude implementation libraries that the application genuinely needs.

## 8. Tomcat Classloaders and API Placement

Tomcat uses a classloader hierarchy to separate platform classes, shared libraries, and individual web applications. The model is typically illustrated through layers:

```mermaid
flowchart TB
    BOOT["Bootstrap ClassLoader<br/>Java platform classes"]
    SYSTEM["System ClassLoader<br/>Tomcat startup classes"]
    COMMON["Common ClassLoader<br/>Shared Tomcat libraries"]
    WEB1["Webapp ClassLoader A<br/>WEB-INF/classes + WEB-INF/lib"]
    WEB2["Webapp ClassLoader B<br/>WEB-INF/classes + WEB-INF/lib"]
    BOOT --> SYSTEM --> COMMON
    COMMON --> WEB1
    COMMON --> WEB2
    API["Servlet API / container APIs"]
    COMMON -. "container provides API" .-> API
    WEB1 -. "uses API" .-> API
    WEB2 -. "uses API" .-> API
```

Classloader details may vary by `catalina.properties` configuration and version. However, the core principles are:

- `WEB-INF/classes` holds application classes.
- `WEB-INF/lib` holds application runtime libraries.
- Common classloader provides shared libraries and Tomcat components per configuration.
- Each web application has its own classloader, isolating classes and resources across applications.
- Platform classes and APIs implemented by Tomcat follow special delegation rules so applications use the container's exact contract.

Classes with the same fully qualified name defined by two different classloaders can be treated by the JVM as two distinct types. This is why an object from classloader A cannot always be cast to a class of the same name loaded by classloader B.

### Classloader Leaks on Redeploy

If a thread created by the application retains a reference to a web application class after the Context is undeployed, the old classloader may fail to be reclaimed by the garbage collector. Executors, ThreadLocals, JDBC driver registrations, logging threads, or static caches can retain references unintentionally.

When using libraries or spawning threads in the application, stop executors, clear ThreadLocals, close resources, and remove listeners properly when the Context stops. Do not put a copy of the Servlet API in the WAR trying to fix classloader errors; that does not resolve reference leaks.

## 9. JARs That Should Not Be in WEB-INF/lib

For a WAR deployed to external Tomcat, inspect and exclude container libraries already supplied by the runtime from the artifact.

Types that typically should not be packaged:

- `servlet-api.jar` or `jakarta.servlet-api-*.jar`.
- `javax.servlet-api-*.jar` when targeting Tomcat 10+.
- Catalina, Coyote, and internal Tomcat JARs.
- JSP/EL APIs duplicating the specification supplied by Tomcat.
- Different version copies of libraries managed and required to be shared by the container.

Not every JAR containing `tomcat` in its name is necessarily wrong: embedded Tomcat projects have a different packaging goal. However, if the artifact is a WAR deployed to standalone Tomcat, finding Tomcat implementation JARs in `WEB-INF/lib` usually signals misconfigured dependencies.

Application libraries such as JSON parsers, validation libraries, HTTP clients, ORMs, or JDBC drivers normally belong in the WAR unless provided via a managed shared classpath. Do not exclude a library solely because its package name resembles a container API.

## 10. Inspecting the Dependency Tree Before Packaging

Duplicate packaging errors often originate from transitive dependencies rather than directly declared ones. Therefore, inspect the dependency tree.

### Maven

List Servlet-related dependencies:

```bash
mvn dependency:tree -Dincludes=javax.servlet:*,jakarta.servlet:*
```

See which dependency pulls the API in:

```bash
mvn dependency:tree -Dverbose
```

If a library pulls in an API unneeded at runtime, exclude it on that dependency:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-web-library</artifactId>
    <version>2.4.0</version>
    <exclusions>
        <exclusion>
            <groupId>javax.servlet</groupId>
            <artifactId>javax.servlet-api</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

Add an exclusion only after verifying that the library does not require a different API at runtime. If the dependency is a required implementation, choose a compatible version or replace the library.

### Gradle

Inspect WAR runtime dependencies:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Inspect compile dependencies:

```bash
./gradlew dependencies --configuration compileClasspath
```

Trace which dependency pulls in the Servlet API:

```bash
./gradlew dependencyInsight \
  --dependency jakarta.servlet-api \
  --configuration runtimeClasspath
```

The objective is for the Servlet API to appear on the compile classpath without appearing in the runtime dependency set packaged into the WAR. In multi-project Gradle builds, inspect the specific subproject producing the WAR.

## 11. Inspecting WAR File Contents

A WAR is a ZIP archive. You can list its contents with the JDK `jar` tool or a ZIP utility.

On Linux:

```bash
jar tf build/libs/orders.war | grep -Ei \
  'WEB-INF/lib/.*(servlet-api|catalina|coyote|jasper)'
```

On Windows PowerShell:

```powershell
jar tf .\build\libs\orders.war |
    Select-String -Pattern 'WEB-INF/lib/.*(servlet-api|catalina|coyote|jasper)'
```

If the command returns Servlet API or Tomcat implementation JARs in `WEB-INF/lib`, identify which dependency introduced them and fix the build configuration. A valid WAR typically contains:

```text
orders.war
├── META-INF/
│   └── MANIFEST.MF
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   └── com/example/...
│   └── lib/
│       ├── jackson-databind-....jar
│       └── application-library-....jar
└── index.html
```

The example above contains no Servlet API in `WEB-INF/lib`. Actual library names and counts vary by application.

You can add a CI check to fail builds when a WAR contains disallowed artifact names. However, inspect contents and dependency coordinates rather than relying purely on filenames, since a JAR can be renamed while still carrying duplicate API classes.

## 12. Common Errors When APIs Are Duplicated or Mismatched by Namespace

| Error / Symptom | Possible Cause | Resolution |
|---|---|---|
| `ClassNotFoundException: javax.servlet...` on Tomcat 10+ | Application or library still references old namespace | Migrate application and dependencies to Jakarta namespace or use a controlled migration tool |
| `ClassNotFoundException: jakarta.servlet...` on Tomcat 9 | Artifact compiled for Tomcat 10+ | Rebuild for Servlet 4.0/`javax.servlet` |
| `NoSuchMethodError` | Compiled against newer API than runtime API or incompatible library | Compare compile classpath with Tomcat-provided API |
| `NoClassDefFoundError` | Missing class at runtime, mistakenly excluded dependency, or namespace mismatch | Inspect WAR, dependency tree, and full stack trace |
| `ClassCastException` between two classes of the same name | Class loaded by different classloaders or different API namespaces | Check source classloader, remove duplicate JARs, and unify API |
| `LinkageError` / `AbstractMethodError` | Binary incompatibility between interface/API and implementation | Align framework, API, and container versions |
| `Servlet class ... is not a Servlet` | Class does not implement the Servlet API recognized by container | Check import namespace and dependencies |
| Deploy fails initializing Filter/Listener | Class compiled against wrong API or missing dependency | Check class signatures, annotations, and startup logs |

Do not look only at the first exception line. Read the entire `Caused by` chain, identify the JAR containing the class, and check which classloader loaded it. Tomcat startup logs usually indicate which Context and component failed.

## 13. Migrating an Application from Tomcat 9 to Tomcat 10+

Upgrading from Tomcat 9 to Tomcat 10+ is a namespace transition. A migration plan should include:

1. Inventory `javax.servlet` and other Java EE API imports in source code.
2. Identify frameworks and third-party libraries that have releases supporting the Jakarta namespace.
3. Switch the Servlet API dependency to the `jakarta.servlet-api` matching the target Tomcat version.
4. Update `web.xml`, tag library descriptors, and related configs to the matching schema/namespace.
5. Check `ServiceLoader` metadata, annotations, reflection strings, and class names stored in configuration.
6. Build a clean WAR, inspect the dependency tree and `WEB-INF/lib` contents.
7. Deploy to the target Tomcat in staging and test all endpoints, Filters, Listeners, JSPs, sessions, and uploads.
8. Inspect startup logs, runtime linkage errors, classloaders, and integrated library behavior.
9. Release only after having a rollback plan to the prior compatible artifact and container.

The Apache Tomcat Migration Tool for Jakarta EE can help convert certain artifacts from the Java EE namespace to the Jakarta EE namespace. The tool does not replace upgrading incompatible frameworks and dependencies, nor does it guarantee that every reflection config or custom integration converts cleanly. Use it in a migration pipeline with diff inspection and testing.

Do not run a namespace-converted WAR backward on Tomcat 9. Two separate artifacts may need to be built and released.

## 14. External WARs and Embedded Tomcat Applications Are Two Different Models

The `provided` rule applies to a WAR deployed onto an installed Tomcat container. In the embedded model, the application starts Tomcat itself inside the Java process and requires the embedded container's runtime dependencies.

Conceptual example:

```java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.addWebapp("", "/opt/apps/orders");
tomcat.start();
tomcat.getServer().await();
```

This is API-level embedded Tomcat usage, not a normal WAR configuration. With embedded, Tomcat core/implementation dependencies may be needed on the launcher application's runtime classpath. Do not copy WAR packaging rules directly to the embedded model, nor place embedded Tomcat JARs into a WAR intended for deployment onto standalone Tomcat.

Before selecting scopes, answer: is the final artifact a WAR running on an external container, or an executable JAR/application bootstrapping Tomcat itself? The two models differ in who supplies APIs and implementations.

## 15. Dependency Checklist Before Releasing a WAR

- [ ] Identify the target Tomcat version and the Servlet specification it implements.
- [ ] Choose the right namespace: `javax.servlet` or `jakarta.servlet`.
- [ ] Declare the Servlet API as `provided` in Maven or `compileOnly` in Gradle.
- [ ] Check transitive dependencies so APIs are not pulled into WAR runtime.
- [ ] Do not package Catalina/Coyote and Tomcat implementation JARs in an external WAR.
- [ ] Check JSP, EL, and WebSocket APIs if used by the application.
- [ ] Package the application libraries actually needed at runtime.
- [ ] Inspect `WEB-INF/lib` after building.
- [ ] Ensure frameworks and libraries support the target container's namespace.
- [ ] Check XML descriptors, annotations, reflection, and ServiceLoader metadata.
- [ ] Test deploy on the exact production target Tomcat version.
- [ ] Monitor for ClassNotFoundException, NoSuchMethodError, ClassCastException, and LinkageError.
- [ ] Store artifacts by target container version and maintain a rollback plan.

The Servlet API is the contract Tomcat provides to a WAR. Applications need the API on the compile classpath to build, but a WAR deployed to an external container should not carry a copy of the container's API or implementation. Choosing the right namespace, specification, and dependency scopes gives artifacts clear boundaries, reduces classloader errors, and keeps Tomcat upgrades controllable.
