# `provided` Dependencies When the Servlet Environment Supplies Libraries — Maven WAR and Spring Boot

## 1. The Problem: Compilation Needs the Servlet API, but the WAR Should Not Carry Its Own Copy

A Java web application using `HttpServlet`, `HttpServletRequest`, `HttpServletResponse`, or `@WebServlet` must have the **Servlet API** on the classpath during compilation. However, when deploying a WAR onto a **Servlet container** such as Apache Tomcat, the container already provides the Servlet API and its corresponding implementation at runtime.

Therefore, a dependency like:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

means: **Maven may use these classes for compiling and testing, but the deployment environment is responsible for supplying them when the application runs**.

This is not a command for Maven to "auto-discover libraries inside Tomcat", nor does it manually copy files from a Tomcat installation directory into the build. Maven still downloads the API dependency from a repository for compile/test; the `provided` keyword only controls **classpath scope and dependency propagation/packaging**.

This lesson explains `provided` in standard WARs and Spring Boot WARs, how to choose the right API for the container, how to inspect `WEB-INF/lib`, buildable/deployable Java 17 examples, and common class loading errors.

### Learning Outcomes

After this lesson, you can:

1. Distinguish `compile`, `provided`, `runtime`, and `test`.
2. Explain who is responsible for providing the Servlet API at each build/test/deploy step.
3. Choose `jakarta.servlet-api` matching Tomcat 10.1 without confusing it with `javax.servlet`.
4. Build a standard WAR using `packaging=war`, `@WebServlet`, and the Maven WAR Plugin.
5. Verify that the `provided` API does not appear as a JAR in `WEB-INF/lib`, while `compile`-scoped application libraries do.
6. Deploy a WAR to an external Tomcat and test an HTTP endpoint.
7. Distinguish a standard WAR from a **Spring Boot executable WAR**, where `WEB-INF/lib-provided` has a distinct role.
8. Recognize `ClassNotFoundException`, `NoClassDefFoundError`, `NoSuchMethodError`, `javax`/`jakarta` mismatches, and container conflicts.
9. Choose reproducible CI configurations without mistakenly bundling container APIs/implementations into the WAR.

## 2. What Does the `provided` Scope Actually Do?

In Maven, scope affects **the classpath of the current project** and how dependencies propagate to dependent projects.

| Scope | Compile classpath | Test classpath | Maven runtime classpath | Propagated to consumers | Example |
| --- | --- | --- | --- | --- | --- |
| `compile` (default) | Yes | Yes | Yes | Yes | Application library needed at runtime |
| `provided` | Yes | Yes | No | No | Servlet API supplied by the container |
| `runtime` | No | Yes | Yes | Yes | JDBC driver when code only uses JDBC API |
| `test` | No | Yes | No | No | JUnit, Mockito |

Here, runtime classpath refers to **the classpath Maven resolves for the project**, excluding classes added by an external server upon deployment.

Example:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Effects:

- **Compile:** `javac` finds `jakarta.servlet.http.HttpServlet` and its annotations.
- **Test:** unit/integration test compilation can reference the Servlet API.
- **Maven-generated runtime dependency graph:** this API is excluded from the runtime classpath under `provided` scope.
- **Standard WAR:** the Servlet API JAR is not placed into `WEB-INF/lib` just because the dependency is declared `provided`.
- **Dependency propagation:** another project depending on your artifact does not automatically receive `provided` as a regular transitive dependency.

Note: `provided` is a **contract with the runtime environment**. If the environment does not supply a compatible API, runtime errors can occur. Scope does not automatically install the Servlet API onto a server.

### "Provided" Does Not Mean "Compile-Only"

Many resources simplify this to "compile-only". However, Maven `provided` is still present on the project's **test classpath**. This is why test code can use the Servlet API, and also why tests often fail to detect that the **actual external container is missing or has an incompatible API**. To verify the deployment contract, you must use an integration/deployment smoke test on the target container.

## 3. `provided` Is a Contract Between Build and Runtime

There are three distinct boundaries:

~~~text
Developer / CI Maven build
  |
  +-- Maven repository downloads jakarta.servlet-api JAR (provided)
  +-- Compiler uses servlet types to produce .class files
  +-- Test classpath includes the Servlet API
  +-- WAR Plugin creates the web archive
  |
  v
Standard WAR
  |
  +-- WEB-INF/classes/... application classes
  +-- WEB-INF/lib/... application libraries needed at runtime
  +-- Does NOT embed jakarta.servlet-api JAR due to provided scope
  |
  v
External Tomcat 10.1
  |
  +-- Container supplies Jakarta Servlet 6.0 API and implementation
  +-- Container manages request/response, class loading, servlet lifecycle
  +-- Application uses runtime API from the container
~~~

Maven does not verify that a Tomcat instance is running in CI simply because the POM specifies `provided` scope. Each environment must verify the **actual contract**:

- Is there a compatible Servlet container?
- Is the Servlet API namespace `javax.servlet` or `jakarta.servlet`?
- Which specification version does the container implement?
- Can the container's Java runtime execute the project's bytecode?
- Are any other classes/interfaces overridden by the container?
- Does it have specific class loading and package protection policies?
- If running the WAR via a Java launcher instead of an external container, does the archive contain an executable launcher/implementation?

**Do not use scope as a substitute for checking the compatibility matrix and running deployment tests.**

## 4. `war` Packaging and Locations Inside a WAR

With:

~~~xml
<packaging>war</packaging>
~~~

the Maven WAR Plugin typically runs the `war:war` goal in the `package` phase. A WAR is a ZIP archive following the Java web application layout.

A standard WAR might look like:

~~~text
servlet-provided-demo-1.0.0.war
├── index.html
├── META-INF/
│   └── MANIFEST.MF
└── WEB-INF/
    ├── classes/
    │   └── com/example/web/
    │       ├── HelloServlet.class
    │       └── GreetingService.class
    └── lib/
        └── commons-lang3-3.17.0.jar
~~~

Explanation:

- `src/main/java` compiles into classes under `WEB-INF/classes`.
- `src/main/resources` typically goes into `WEB-INF/classes`.
- `src/main/webapp` places static assets, JSPs, and deployment descriptors at the webapp root according to the WAR Plugin's mapping.
- `WEB-INF/lib` holds the web application JARs selected for packaging by WAR packaging.
- `jakarta.servlet-api-6.0.0.jar` **does not need to be in `WEB-INF/lib`** for this example because it is declared `provided`.
- The external container places Servlet API classes/implementations into the class loader hierarchy managed by the container.

**Not every `provided` dependency is the Servlet API.** Only mark a dependency `provided` when the target environment genuinely guarantees a compatible API/implementation. Libraries such as Commons Lang, Jackson, JDBC drivers, or application utilities **are not automatically supplied by Tomcat under the Servlet contract**.

### Distinguishing Different Directories

`WEB-INF/classes` holds **application classes**. `WEB-INF/lib` holds **application libraries**. The server runtime typically has Tomcat's own `lib` directories (for example, `$CATALINA_BASE/lib` or `$CATALINA_HOME/lib`), which **are not the WAR's `WEB-INF/lib`**.

Do not manually copy `servlet-api.jar` from Tomcat into `WEB-INF/lib` "just to be safe". Doing so can cause duplicate APIs, version management headaches, or violate the container's deployment guidelines.

## 5. Servlet API Must Match the Container: `javax` and `jakarta`

This is one of the biggest sources of errors when migrating Servlet or Spring Boot projects from Java EE to Jakarta EE.

| Container | Servlet Specification | Namespace the App Must Use | Minimum Java Requirement of the Tomcat Line |
| --- | --- | --- | --- |
| **Tomcat 9.0.x** | Servlet 4.0 (Java EE 8) | `javax.servlet.*` | Java 8+ |
| **Tomcat 10.1.x** | Jakarta Servlet 6.0 | `jakarta.servlet.*` | Java 11+ |
| **Tomcat 11.0.x** | Jakarta Servlet 6.1 | `jakarta.servlet.*` | Java 17+ |

The table shows **compatibility families**, not a guarantee that every framework/Tomcat/JDK combination is supported. When deploying, check exact releases, security patches, and the compatibility matrix of the framework in use.

### 5.1. Example for Tomcat 10.1

Compile/test dependency:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Java source:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
~~~

Maven provides API 6.0 and compiles classes referencing `jakarta.servlet.*` types; Tomcat 10.1 supports Servlet 6.0, matching the example.

### 5.2. Legacy Tomcat 9 Example

A legacy application might use:

~~~java
import javax.servlet.http.HttpServlet;
~~~

and a corresponding Servlet 4.0 `javax.servlet-api`.

**Do not change only the groupId/artifactId while keeping `javax.servlet` in Java source.** `javax.servlet.http.HttpServlet` and `jakarta.servlet.http.HttpServlet` are **two different class names** and are not binary-compatible just because their functionality is similar. You must migrate imports/frameworks, dependencies, `web.xml`/schemas, and servlet components.

### 5.3. Do Not Force a Newer API onto an Older Container

If you compile against Servlet 6.1 API and deploy to Tomcat 10.1 (Servlet 6.0), your source may call methods that do not exist at runtime and trigger `NoSuchMethodError` or other linkage errors.

**Rule:** choose the API version **supported by the target container**, rather than blindly picking the latest `jakarta.servlet-api`. If deploying across multiple container types, determine the lowest API level that must be supported and test on each target.

## 6. Complete Maven WAR Example — Java 17 + Tomcat 10.1

This is a Java 17 project using the Servlet API with `provided` scope, alongside Commons Lang as a **normal application dependency**. This lets us verify two classpath kinds:

- **Servlet API**: present during compile/test, provided by Tomcat at runtime.
- **Commons Lang**: used by the project at runtime, packaged by the WAR into `WEB-INF/lib`.

The example requires JDK 17+, Maven 3.9+, and a running external Tomcat 10.1 to test the HTTP endpoint. Building/testing the project **does not require** an external Tomcat; only the deploy and HTTP smoke test steps do.

### 6.1. Project Structure

~~~text
servlet-provided-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/com/example/web/
    │   │   ├── GreetingService.java
    │   │   └── HelloServlet.java
    │   └── webapp/
    │       └── index.html
    └── test/
        └── java/com/example/web/
            └── GreetingServiceTest.java
~~~

`index.html` is included to illustrate static web content and is not required for a `@WebServlet` class to work in a container with annotation scanning enabled.

### 6.2. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>servlet-provided-demo</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.0.0</version>
            <scope>provided</scope>
        </dependency>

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
                <version>3.13.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-war-plugin</artifactId>
                <version>3.5.0</version>
                <configuration>
                    <failOnMissingWebXml>false</failOnMissingWebXml>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Key points:

1. `packaging=war` makes Maven use the WAR Plugin in the `package` phase, with no need to add another `war:war` execution that would run twice.
2. `jakarta.servlet-api:6.0.0` is declared **`provided`** because Tomcat 10.1 already supplies Servlet 6.0 upon deployment.
3. Commons Lang 3.17.0 declares no scope, so its scope is `compile`; application code uses it at runtime.
4. JUnit Jupiter 5.11.4 has `test` scope and is not packaged into the runtime WAR.
5. `maven.compiler.release=17` ensures the Java compile release target.
6. Maven WAR Plugin 3.5.0 supports WARs without `web.xml`; `<failOnMissingWebXml>false</failOnMissingWebXml>` expresses intent explicitly.
7. The demo uses `@WebServlet` so the container automatically registers the servlet when annotation scanning is enabled per Servlet rules; **no `web.xml` is needed in the default deployment configuration**.
8. Illustrative plugin and library versions are pinned; there is no claim these are the latest releases at time of use.
9. There is no embedded Tomcat dependency in a standard WAR project, because the application runs inside an **external Tomcat**.

### 6.3. GreetingService.java

Create `src/main/java/com/example/web/GreetingService.java`:

~~~java
package com.example.web;

import org.apache.commons.lang3.StringUtils;

public final class GreetingService {

    private GreetingService() {
    }

    public static String message() {
        return "Hello from external Tomcat: "
                + StringUtils.upperCase("maven");
    }
}
~~~

This is a plain Java class using Commons Lang to turn `maven` into `MAVEN`. That library must be present at runtime. Without Commons Lang on the Tomcat webapp classpath, the application will fail when calling `StringUtils.upperCase`.

### 6.4. HelloServlet.java

Create `src/main/java/com/example/web/HelloServlet.java`:

~~~java
package com.example.web;

import java.io.IOException;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet(name = "helloServlet", urlPatterns = "/hello")
public final class HelloServlet extends HttpServlet {

    private static final long serialVersionUID = 1L;

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println(GreetingService.message());
    }
}
~~~

Explanation:

- `HelloServlet` extends `jakarta.servlet.http.HttpServlet`.
- `@WebServlet(..., urlPatterns="/hello")` declares the servlet mapping via annotation.
- On receiving an HTTP GET, **Tomcat invokes `doGet`**; the source code does not start a web server by itself.
- `HttpServletResponse` is **provided by the container** during the request lifecycle.
- `response.setContentType` sets content type and encoding.
- `println` appends a newline after the message.
- `GreetingService` uses Commons Lang, a dependency that must be inside the WAR.
- `serialVersionUID` is a standard Java declaration; it does not alter dependency scope.

If the container is configured with annotation scanning disabled or uses a deployment descriptor marked metadata-complete, `@WebServlet` may not be discovered. In that case, check the scanning policy or declare the mapping appropriately in `web.xml`; do not blindly change the Servlet API scope to fix it.

### 6.5. index.html

Create `src/main/webapp/index.html`:

~~~html
<!doctype html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Servlet Provided Demo</title>
</head>
<body>
    <h1>Servlet Provided Demo</h1>
    <p>Open <a href="hello">the hello servlet</a>.</p>
</body>
</html>
~~~

This file will be packaged by the WAR Plugin at the webapp root. The path `hello` is relative to the application context; with the default WAR filename, the URL may be `/servlet-provided-demo-1.0.0/hello` if the WAR is not renamed on deployment.

### 6.6. Unit Test `GreetingServiceTest.java`

Create `src/test/java/com/example/web/GreetingServiceTest.java`:

~~~java
package com.example.web;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingServiceTest {

    @Test
    void buildsGreeting() {
        assertEquals(
                "Hello from external Tomcat: MAVEN",
                GreetingService.message());
    }
}
~~~

**This unit test does not start Tomcat.** It verifies that a regular application dependency works on the Maven test classpath. Having the Servlet API on the test classpath does not prove the WAR deploys cleanly; separate deploy/HTTP testing is needed.

### 6.7. Build and Inspect the WAR

In the project directory:

~~~bash
mvn -version
mvn -B clean verify
~~~

When dependencies resolve, Maven compiles the source, runs 1 JUnit test, and packages the WAR in the `package` phase. Expected file:

~~~text
target/servlet-provided-demo-1.0.0.war
~~~

Inspect the archive with the Java `jar` tool:

~~~bash
jar tf target/servlet-provided-demo-1.0.0.war
~~~

The listing must include key entries:

~~~text
index.html
WEB-INF/classes/com/example/web/HelloServlet.class
WEB-INF/classes/com/example/web/GreetingService.class
WEB-INF/lib/commons-lang3-3.17.0.jar
~~~

There must NOT be a JAR entry such as:

~~~text
WEB-INF/lib/jakarta.servlet-api-6.0.0.jar
~~~

The line above is an **unwanted entry** for a standard WAR targeting Tomcat 10.1, not a file that should exist. Besides these entries, the WAR may contain metadata, a manifest, and additional files; the listing only highlights what to observe.

Note: the WAR may contain `META-INF/maven/.../pom.xml` naming the dependency in metadata. Therefore, **merely grepping for `jakarta.servlet` anywhere in the archive is not enough**; check the **JAR paths inside `WEB-INF/lib`**.

### 6.8. Deploying to External Tomcat 10.1

You need an installed Tomcat 10.1 running on an appropriate JDK. This example assumes:

- Tomcat listens for HTTP on `localhost:8080`.
- Servlet annotation scanning works with default configuration.
- The user has permission to deploy applications to Tomcat.
- No stale WAR or conflicting custom context config is present.
- No reverse proxy is altering the context path.

One deployment approach in a local/sandbox environment is copying the WAR file:

~~~text
target/servlet-provided-demo-1.0.0.war
    ->
$CATALINA_BASE/webapps/servlet-provided-demo.war
~~~

This is a **location description**, not a portable shell command: `CATALINA_BASE` must be replaced with the actual Tomcat instance path. Do not use this manual copy if the deployment environment is managed by a pipeline/manager with its own policy.

If Tomcat auto-deploys the WAR from `webapps/servlet-provided-demo.war`, the default context path is typically:

~~~text
/servlet-provided-demo
~~~

From a terminal with `curl`:

~~~bash
curl -fsS http://localhost:8080/servlet-provided-demo/hello
~~~

**Expected HTTP response body**, with a trailing newline from `println`:

~~~text
Hello from external Tomcat: MAVEN
~~~

This is the response body returned by the Servlet, **not `mvn` stdout**. If Tomcat uses a custom port/context, adjust the URL accordingly. `-f` makes curl fail on HTTP error statuses, preventing a 404 page from being mistaken for a pass.

If no external Tomcat is available, `mvn clean verify` and `jar tf` still verify the build/packaging; the HTTP deployment step cannot yet be confirmed. Do not claim "end-to-end deployed PASS" without actually running the container and sending a request.

## 7. Checking the Classpath per Phase to Verify `provided`

A breakdown checklist:

| Context | Servlet API JAR present via `provided` dependency? | Commons Lang present? |
| --- | --- | --- |
| Maven compile | Yes | Yes |
| Maven test | Yes | Yes |
| Maven runtime graph of WAR project | No | Yes |
| Standard WAR inside `WEB-INF/lib` | No | Yes |
| External Tomcat 10.1 when app runs | Container supplies Servlet API | WAR supplies Commons Lang |

Use:

~~~bash
mvn dependency:tree
~~~

In the dependency tree you will see the direct dependency with `provided` scope, for example meaningful lines:

~~~text
jakarta.servlet:jakarta.servlet-api:jar:6.0.0:provided
org.apache.commons:commons-lang3:jar:3.17.0:compile
~~~

These are **illustrative extracted scope labels**, not the full dependency tree stdout.

`dependency:tree` identifies the scopes Maven resolved, but it is not the sole proof of WAR contents. You must **inspect the actual archive** with `jar tf` and verify `WEB-INF/lib`.

### Do Not Randomly Use `provided` to "Optimize Size"

Suppose Commons Lang is switched from `compile` to `provided`:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
    <scope>provided</scope>
</dependency>
~~~

The standard WAR may no longer contain the Commons Lang JAR. If Tomcat is not configured to supply that library and the code still calls `StringUtils`, the Servlet may fail at runtime. **Tomcat does not promise to supply every application library**; `provided` is only valid when the runtime actually provides the exact dependency.

In a test project, do not modify a production WAR directly to experiment with scope changes; use a copy/branch and inspect the dependency tree, WAR contents, and HTTP tests.

## 8. When to Use `provided` vs. When to Use `compile`

An evaluation checklist for dependencies:

1. Does the code reference this type at compile time?
2. Does the type need to exist when the application runs?
3. Does the container/JDK **officially** supply it at runtime?
4. If so, which version/namespace is supported?
5. Is this dependency a spec API, an implementation, or a business logic library?
6. Might it be deployed to a different runtime that does not supply that library?
7. Do tests need a different implementation or mock API?
8. Could the library be loaded by a different container classloader and cause version conflicts?

| Dependency | Typical Scope for External Servlet WAR | Explanation |
| --- | --- | --- |
| `jakarta.servlet-api` | `provided` | Container implements the Servlet API |
| `jakarta.servlet.jsp-api` | `provided` when container supplies JSP API | Match container API and whether JSP is used |
| Jakarta WebSocket API | Can be `provided` if container guarantees WebSocket | Do not assume all servers support the same spec |
| Commons Lang | `compile` | App needs it at runtime; container does not promise to supply it |
| JDBC driver | `runtime` or `provided` depending on runtime data source policy | If server pool manages driver in common lib, a clear contract is needed |
| JUnit/Mockito | `test` | Only for tests |
| Tomcat implementation | Do not embed in standard WAR running on external Tomcat | External container is already the implementation |
| Logging implementation | Depends on app/container and framework | Avoid multiple bindings/providers causing conflicts |

**Scope does not replace runtime architecture.** For example, a plain Java `main` application not running inside a container will not magically gain the Servlet API just because Maven built `provided` successfully.

## 9. Duplicate Servlet API Errors: Why Avoid Packaging `servlet-api.jar`?

In a container environment, classes can come from:

~~~text
Container class loader
  - Servlet API/spec implementation managed by Tomcat
  - Container internals
        |
Web application class loader
  - WEB-INF/classes
  - WEB-INF/lib/*.jar
~~~

Classloader behavior has special rules for certain Java/Servlet API packages; it should not be oversimplified as "always parent-first" or "always child-first" for every class. Tomcat has its own class loading and delegation mechanisms.

If a WAR brings along `jakarta.servlet-api` or another embedded Tomcat implementation, issues may include:

- Duplicate/split classes between container and webapp.
- A newer API version unsupported by the container.
- `NoSuchMethodError` or linkage errors when calling methods with mismatched versions.
- Container-specific startup/scanning failures.
- Successful deployment followed by endpoint failures upon request.
- Resource/JAR metadata conflicts.
- Errors in JSP/WebSocket/EL integrations.

Thus, `provided` is a **way of expressing API ownership**: the container owns the runtime API, while the WAR owns application code and remaining libraries.

### Merely Marking `provided` Cannot "Fix" Every Conflict

If `mvn dependency:tree` reveals another dependency pulling in a Servlet API transitively with `compile` scope, or a library that bundles `jakarta.servlet.*` classes itself, marking the direct dependency `provided` may not solve everything. Inspect the resolved dependency graph and the **actual WAR contents**.

When encountering multiple dependency paths to the same class, check `dependencyManagement`, exclusions, container compatibility, and runtime classloading. Avoid copy/pasting exclusions blindly before finding the root cause.

## 10. `provided` Does Not Automatically Test Container Compatibility

The unit test in Section 6 runs on the Maven test classpath, which has both Servlet API and Commons Lang. However, the test does not instantiate or dispatch servlet requests the way Tomcat does.

A quality test suite should have multiple layers:

1. **Unit tests** verifying business logic (no server needed).
2. **WAR packaging check** confirming the Servlet API JAR is absent from `WEB-INF/lib`.
3. **Deployment smoke test** deploying the WAR into a real Tomcat and requesting `/hello`.
4. **Integration tests** testing filters, sessions, security, JSP/EL, database, WebSocket, or features used by the app.
5. **Compatibility tests** on the exact container version/JDK used in production.
6. **Security checks** on container versions, app libraries, TLS/header configs, and server permissions.

Do not equate `mvn verify` on the sample project with "the WAR ran on Tomcat". The sample only includes a JUnit unit test; the deployment smoke test is a separate step outside Maven unless Failsafe/CI integration is configured.

### Integrating Smoke Tests into a Pipeline

You can use the Maven Failsafe Plugin for `*IT` tests in `integration-test`/`verify`, while having CI or a controlled plugin manage the Tomcat test container lifecycle. If Maven itself starts the container in `pre-integration-test`, cleanup in `post-integration-test` and a fallback mechanism for aborted builds are required.

**Avoid using `mvn integration-test` alone as a release gate** if Failsafe verification has not run; `mvn verify` is the appropriate command once the suite is properly configured.

## 11. Special Case: Spring Boot with an Embedded Servlet Container

Spring Boot `spring-boot-starter-web` typically pulls in `spring-boot-starter-tomcat`, which serves as **embedded Tomcat** when running the application as an executable JAR.

Executable JAR example:

~~~text
spring-boot-starter-web
   |
   +-- spring-webmvc
   +-- spring-web
   +-- spring-boot-starter-tomcat
           |
           +-- Tomcat embedded libraries
~~~

When running:

~~~bash
java -jar target/app.jar
~~~

the Spring Boot launcher starts the application and the embedded servlet container inside the runtime process. **There is no external Tomcat providing the Servlet API** in this model.

If converting the application into a **WAR deployed to an external Tomcat**, packaging and scope must change so the external container takes over the web server role. Spring Boot documentation instructs:

1. Change `packaging` from `jar` to `war`.
2. Extend `SpringBootServletInitializer` on the application class and override `configure` so an external Servlet container can bootstrap the Spring app.
3. Mark the `spring-boot-starter-tomcat` dependency as **`provided`**.
4. Keep Spring web/application libraries in the WAR.
5. Use the Spring Boot Maven Plugin if you want an executable WAR supporting both `java -jar` and external deployment.

### Spring Boot Dependency Snippet Example

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-tomcat</artifactId>
        <scope>provided</scope>
    </dependency>
</dependencies>
~~~

This is a **POM snippet**; it requires Spring Boot dependency management/parent and an appropriate build section. `spring-boot-starter-web` can bring the Tomcat starter into the graph; directly declaring the Tomcat starter with `provided` scope establishes the intent that the container is provided at external runtime.

**Do not set all of `spring-boot-starter-web` to `provided`.** The web framework and application libraries are still needed inside the WAR; only the embedded container part replaced by the external container should be marked `provided` per Spring Boot documentation.

## 12. A Very Important Exception: `WEB-INF/lib-provided` in a Spring Boot Executable WAR

A standard WAR from the Maven WAR Plugin and an executable WAR **repackaged by the Spring Boot Maven Plugin** are not identical.

### 12.1. Standard WAR

~~~text
regular-app.war
  WEB-INF/classes/...
  WEB-INF/lib/application-lib.jar
  (no jakarta.servlet-api.jar due to provided)
~~~

When deployed to an external Tomcat, the container supplies the Servlet API. A standard WAR **does not run on its own with `java -jar`** because it lacks a Boot launcher/executable entry point.

### 12.2. Spring Boot Executable WAR

An executable WAR typically has the layout:

~~~text
boot-provided-war-1.0.0.war
├── META-INF/MANIFEST.MF
├── WEB-INF/classes/...
├── WEB-INF/lib/...
├── WEB-INF/lib-provided/
│   └── ... embedded container dependencies ...
└── org/springframework/boot/loader/...
~~~

With the Spring Boot Maven Plugin:

- `WEB-INF/lib` contains application libraries needed for the webapp.
- `WEB-INF/lib-provided` contains **dependencies marked `provided`** for executable WAR purposes.
- When the WAR is deployed to an external Servlet container, `WEB-INF/lib-provided` libraries **are not a regular webapp library directory** that the container adds to the `WEB-INF/lib` classpath.
- When running `java -jar` on the executable WAR, the **Spring Boot launcher** can use those dependencies to run the embedded container itself.
- This allows a single artifact to support **both execution modes**, provided container/API/framework versions are compatible.

**Do not conclude that "`provided` is always completely absent from every WAR file".** That statement is true in the sense of **not being packaged into runtime `WEB-INF/lib` of a standard WAR**, but you must distinguish Spring Boot repackaging and `lib-provided`.

This is behavior of the **Spring Boot Maven Plugin**, not a rule of every Maven plugin; it should not be generalized to Shade/Assembly or standard WARs.

## 13. Complete Spring Boot WAR Example — Java 17 + Boot 3.5.x

This example demonstrates **how to switch embedded Tomcat to `provided` in Maven** while preserving executable WAR capability. For a reproducible build, it uses **Spring Boot 3.5.0**, a released version compatible with Java 17. This is a **pinned learning version**, not a recommendation to use an older release instead of the latest security patches. Before production, update to a supported patch and verify compatibility.

### 13.1. Structure

~~~text
boot-provided-war/
├── pom.xml
└── src/
    ├── main/java/com/example/bootwar/
    │   ├── BootWarApplication.java
    │   └── HelloController.java
    └── test/java/com/example/bootwar/
        └── BootWarTest.java
~~~

### 13.2. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>boot-provided-war</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-tomcat</artifactId>
            <scope>provided</scope>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Part-by-part explanation:**

- `spring-boot-starter-parent:3.5.0` manages versions of many Spring dependencies/plugins.
- `<packaging>war</packaging>` creates a web archive instead of the default executable JAR.
- `spring-boot-starter-web` provides Spring MVC/web components for the application.
- `spring-boot-starter-tomcat` is directly declared as `provided`, because on external deployment the **external Tomcat** is responsible for supplying the container.
- `spring-boot-starter-test` is only for tests.
- `spring-boot-maven-plugin` creates an executable archive via the `repackage` execution already configured by the starter parent; **no need to declare a duplicate `repackage` execution**.
- The final WAR can both run via the Spring Boot launcher with `java -jar` and deploy as a WAR into an external Tomcat.
- The project uses JDK 17+ and Spring Boot 3.x `jakarta.servlet` namespace, compatible with Tomcat 10.1.
- Do not add a separate `jakarta.servlet-api` as a `compile` dependency just to "supplement the API"; the Tomcat starter dependency already supplies the parts Spring Boot needs for compile/test and is `provided` for external deployment.

### 13.3. BootWarApplication.java

Create `src/main/java/com/example/bootwar/BootWarApplication.java`:

~~~java
package com.example.bootwar;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class BootWarApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(BootWarApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(BootWarApplication.class, args);
    }
}
~~~

`SpringBootServletInitializer` allows an external Servlet container to bootstrap the Spring application when deploying the WAR. `main` is for the executable archive. The two launch paths are **different** but both build the application context from `BootWarApplication`.

### 13.4. HelloController.java

Create `src/main/java/com/example/bootwar/HelloController.java`:

~~~java
package com.example.bootwar;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class HelloController {

    @GetMapping("/hello")
    public String hello() {
        return "Hello from Spring Boot WAR";
    }
}
~~~

Spring MVC returns the string `Hello from Spring Boot WAR` as the response body. The controller does not create/start a Servlet container; it registers a handler inside the Spring application.

### 13.5. BootWarTest.java

Create `src/test/java/com/example/bootwar/BootWarTest.java`:

~~~java
package com.example.bootwar;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class BootWarTest {

    @LocalServerPort
    int port;

    @Test
    void endpointRunsUsingTestClasspath() throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:" + port + "/hello"))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("Hello from Spring Boot WAR", response.body());
    }
}
~~~

Notes:

- `@SpringBootTest(RANDOM_PORT)` starts an embedded container **for the test** on a random port.
- Maven `provided` scope is present on the **test classpath**, so the test can still use embedded Tomcat via Spring Boot test bootstrap.
- This test does not require an external Tomcat 10.1 instance to be pre-installed.
- The test verifies the HTTP endpoint in the **Maven test runtime**, but does not prove the WAR deploys successfully to a **real external Tomcat**.
- `@LocalServerPort` injects the actual port, avoiding hardcoding `8080`.
- The `Autowired` import is not needed in the code above; it can be removed if the IDE flags an unused import. **The Java compiler does not fail on valid unused imports**, though in real projects you should clean them up.

### 13.6. Build and Run in Two Ways

Run:

~~~bash
mvn -B clean verify
~~~

When dependencies resolve, Spring Boot `repackage` creates the executable WAR:

~~~text
target/boot-provided-war-1.0.0.war
~~~

**Method A — Run as an executable WAR**

~~~bash
java -jar target/boot-provided-war-1.0.0.war
~~~

Once Spring Boot/embedded Tomcat finishes starting (usually port 8080 by default if unconfigured), open another terminal:

~~~bash
curl -fsS http://localhost:8080/hello
~~~

**Expected HTTP response body:**

~~~text
Hello from Spring Boot WAR
~~~

This line is the HTTP body, not the entire stdout of the Java process; the console also shows Spring Boot startup logs.

**Method B — Deploy to external Tomcat**

Deploy the same WAR into Tomcat 10.1 (for example, context path derived from basename `boot-provided-war`) and access:

~~~bash
curl -fsS http://localhost:8080/boot-provided-war/hello
~~~

**Expected HTTP response body:**

~~~text
Hello from Spring Boot WAR
~~~

Method B only works after the WAR has been successfully deployed by external Tomcat. If Tomcat uses a different context or sits behind a reverse proxy, adjust the URL.

**Do not run embedded Boot and external Tomcat simultaneously on port 8080** on the same host without changing ports; the two processes will contend for the socket. Run them at different times or configure different ports.

### 13.7. Inspecting `lib-provided` in the Boot WAR

~~~bash
jar tf target/boot-provided-war-1.0.0.war
~~~

Typical output contains paths such as:

~~~text
WEB-INF/classes/com/example/bootwar/BootWarApplication.class
WEB-INF/classes/com/example/bootwar/HelloController.class
WEB-INF/lib/...
WEB-INF/lib-provided/...
org/springframework/boot/loader/...
~~~

In Spring Boot 3.5.0, JARs related to embedded Tomcat marked `provided` typically reside under `WEB-INF/lib-provided`. Exact filenames depend on managed versions, so do not hardcode a list of library patch versions without inspecting the actual JAR.

Key distinction:

| Archive | `WEB-INF/lib` | `WEB-INF/lib-provided` |
| --- | --- | --- |
| Standard Maven WAR (Section 6) | Application runtime libraries | Normally absent |
| Spring Boot executable WAR | Application libraries | Container dependencies provided on external deploy, used by launcher when running `java -jar` |

**Do not manually copy JARs from `lib-provided` into `WEB-INF/lib`** to fix external deployment errors; first check compatibility and Boot plugin config.

## 14. Do Not Arbitrarily Switch Tomcat to `provided` in a Spring Boot Executable JAR

A Spring Boot web application run only via:

~~~bash
java -jar target/app.jar
~~~

with `packaging=jar` requires an embedded Servlet container (usually Tomcat) if it is a Servlet MVC application. If you change `spring-boot-starter-tomcat` to `provided` scope in an **executable JAR** without understanding how the Boot Plugin packages it, runtime behavior may change and packaging/runtime requirements become unclear.

The combination **`packaging=war` + `spring-boot-starter-tomcat:provided` + Boot Maven repackage** is the pattern documented by Spring Boot for traditional deployment and executable WARs.

Do not apply that formula to:

- Spring WebFlux apps running purely on Reactor Netty: traditional Servlet WAR deployment **is not supported by Spring Boot documentation** in the same way.
- Native image deployment.
- Plain Java `main` applications without a Servlet container.
- Older Spring Boot versions using `javax.servlet` deployed onto Tomcat 10.1 without migration.
- Frameworks with their own packaging/container launchers other than Spring Boot.

## 15. Why Do Boot WAR Tests Run Even Though the Tomcat Starter Is `provided`?

Maven `provided` is still on the **test classpath**. In the Boot example, `@SpringBootTest(webEnvironment=RANDOM_PORT)` needs an embedded web server to execute HTTP requests. The test classpath has the `provided` Tomcat dependencies, so starting the web server in tests works as expected.

This **does not mean** the Tomcat implementation is placed in `WEB-INF/lib` of a standard WAR. The contexts differ:

1. **Test JVM:** Maven supplies dependencies per the test classpath, including `provided`.
2. **External WAR runtime:** External Tomcat supplies the Servlet engine and API.
3. **Executable Boot WAR:** The Boot launcher uses dependencies in `WEB-INF/lib-provided` when running `java -jar`.

A common mistake is confusing test behavior with deployment behavior. Passing tests where JUnit/Spring Boot starts an embedded server does not guarantee external Tomcat uses the right Servlet version, classloader policy, and security settings.

## 16. `provided` Is Not the Same as `optional`, `system`, or Exclusions

These mechanisms solve different problems:

| Mechanism | Function | Used to express container-supplied API? |
| --- | --- | --- |
| `<scope>provided</scope>` | On compile/test, not in runtime graph; non-transitive | **Yes**, when the container truly supplies it |
| `<optional>true</optional>` | Limits transitive propagation to consumers | Does not replace `provided` scope |
| `<scope>system</scope>` | Resolves JAR via local filesystem path | Should not be used to point to `tomcat/lib` on a developer machine |
| `<exclusions>` | Removes a specific transitive dependency from resolution path | Helps resolve conflicts; does not assert an API contract |
| `<dependencyManagement>` | Manages versions/scopes per Maven rules | Does not add a dependency if only listed in management |
| Maven profile | Activates configuration conditionally | Not a switch to replace runtime library ownership |

### Common Mistake: `system` Scope Pointing to a Local Tomcat Installation

Discouraged example:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>system</scope>
    <systemPath>C:/tomcat/lib/servlet-api.jar</systemPath>
</dependency>
~~~

Why you should avoid this:

- The path only works on one machine.
- CI does not have the same directory as the developer.
- Maven does not fetch the API from a standard repository as expected.
- Does not guarantee the file at that path is actually Servlet 6.0.
- May be incompatible when deployed to a different container.
- Hard to reproduce/audit provenance.

Using `jakarta.servlet-api` from a repository with `provided` scope and checking the external container version separately is a much cleaner model.

## 17. Dependency Mediation and Transitive APIs Leaking into the WAR

A project often has many dependencies, some of which may pull API/spec libraries into the graph. If a BOM/parent or another dependency manages `jakarta.servlet-api`, do not inspect only one direct declaration and assume the WAR is clean.

Diagnostic commands:

~~~bash
mvn help:effective-pom
mvn dependency:tree
mvn dependency:tree -Dincludes=jakarta.servlet:jakarta.servlet-api
~~~

Action items:

1. Inspect the **effective POM** of the WAR module, not just a parent fragment.
2. Verify whether the direct dependency has `scope=provided`.
3. Check other transitive paths to APIs/specs/implementations.
4. Use `dependencyManagement`/exclusions intentionally to control versions.
5. Inspect the built WAR archive with `jar tf`, especially `WEB-INF/lib`.
6. Run against the actual target container to catch runtime linkage issues.
7. Do not delete libraries randomly just to make the tree "shorter" if the app genuinely needs them.

In Maven, a direct dependency closer in dependency mediation can determine the effective version/scope over transitive definitions. Thus, **the dependency tree and the actual packaged artifact** are two pieces of evidence to inspect together.

### `provided` Does Not Propagate to Downstream Modules

If module A is a library declaring the Servlet API as `provided` and module B depends on A, B **cannot assume it automatically receives the Servlet API transitively**. When B's source directly uses the Servlet API, B should declare the API dependency with the appropriate scope for itself.

Especially in a multi-module Maven reactor: a parent POM with `dependencyManagement` only manages versions; it **does not automatically add the Servlet API to every module**. Each web module must declare the actual dependency.

## 18. Parent POM and Profiles: Do Not Let `provided` Leak to the Wrong Place

A parent POM can manage the Servlet API version:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.0.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The child WAR module uses:

~~~xml
<dependencies>
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
    </dependency>
</dependencies>
~~~

When the corresponding managed metadata applies, the child can inherit the managed version/scope. However, inspect the **effective POM** and confirm the dependency is actually in `<dependencies>`; appearing only in `dependencyManagement` does not put the API on the classpath.

Also note:

- A multi-module project may contain a core library, a WAR webapp, and a CLI service.
- `provided` Servlet API may suit the **WAR module** but not a separate executable JAR.
- Parent `<dependencies>` can pass unwanted dependencies down to children; consider managing via `dependencyManagement`.
- Profiles per target server version can help but easily create divergent builds; pin and test each combination.
- If a library module exposes a public API using Servlet types, consumers must have a matching API on their classpath.

**Do not use a shared POM to turn all dependencies into `provided` just because one module in the reactor deploys to Tomcat.**

## 19. How Specific Should Servlet API Selection Be?

For the demo:

~~~text
Java release: 17
Servlet spec: Jakarta Servlet 6.0
API artifact: jakarta.servlet:jakarta.servlet-api:6.0.0
External container: Tomcat 10.1
Packaging: war
~~~

This is a coherent combination. However, when a real application uses Jakarta Pages (JSP), Expression Language (EL), WebSocket, or security annotations, you must also consider their spec versions and container capabilities, not just the Servlet API.

**If a framework's API requires a higher spec than the container supports**, changing scope alone cannot fix it. For example, a Java/Spring framework compiled against Servlet 6.1 classes/methods targeting Tomcat 10.1 (which only supports Servlet 6.0) can hit compatibility errors.

Do not prioritize "grabbing the latest artifact" over **running reliably on the real environment**. Choose the matching spec version, JDK target, and framework compatibility matrix, and upgrade them together with testing.

## 20. When Do You Need to Package the Servlet API Yourself?

For an **external Servlet container**, the answer is usually **no**. The container owns the API per the specification. There are special environments such as embedding a servlet container programmatically, test fixtures, custom launchers, or embedded applications, where you must clarify:

- Who starts the server?
- Which classloader provides the Servlet API?
- Does the application deploy a WAR or run a Java `main`?
- Which plugin packages the API/implementation?
- Does it duplicate another server runtime?

**Do not solve an embedded application issue by copying a Servlet API JAR into a WAR.** The Servlet API only contains specification interfaces/classes; it does not replace a Tomcat/Jetty/Undertow implementation.

In a Spring Boot executable WAR, the Boot Plugin has dedicated packaging for `provided` dependencies so embedded mode works. That is a mechanism-specific exception, not a reason for every WAR to carry `servlet-api.jar`.

## 21. Common Errors and How to Check Them

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `package jakarta.servlet.http does not exist` at compile | Missing Servlet API dependency or missing from compile path | Add the proper `jakarta.servlet-api` as `provided` |
| Compiles, deploy fails with `NoClassDefFoundError: jakarta/servlet/...` | Container lacks Jakarta namespace or is Tomcat 9 | Choose Tomcat 10.1+ or migrate back |
| `javax.servlet.*` not found on Tomcat 10.1 | App still uses Java EE `javax` namespace | Migrate to Jakarta API/compatible framework |
| `NoSuchMethodError` in Servlet API | Compiled against newer API version than runtime | Align Servlet API/spec with target server |
| Servlet deploys but `/hello` returns 404 | Annotation scanning/config/context path wrong | Check `@WebServlet`, logs, WAR name, `web.xml` |
| WAR contains two different Servlet API JARs | Dependency or packaging pulls in extra API | Inspect dependency tree and `WEB-INF/lib` |
| `ClassNotFoundException: org.apache.commons.lang3.StringUtils` | Commons Lang marked `provided` without container supplying it | Package application library into WAR/runtime |
| WAR missing Spring MVC classes | Marked entire `starter-web` as `provided` or filters excluded libs | Keep application libraries at proper scope |
| Spring Boot WAR fails on external Tomcat | Missing `SpringBootServletInitializer` or container/version mismatch | Fix initializer and compatibility matrix |
| Boot `java -jar` WAR lacks embedded Tomcat | Not repackaged or `lib-provided` mistakenly excluded | Check Boot Maven Plugin and archive layout |
| Boot WAR `WEB-INF/lib-provided` mistaken for duplicate | Confused with standard `WEB-INF/lib` | Distinguish executable WAR loader from external container classpath |
| Unit tests pass but WAR fails to deploy | Tests do not start external container | Add deployment/integration smoke test |
| `mvn package` produces `.jar` instead of `.war` | POM `packaging` is `jar` or misconfigured | Set proper packaging and check effective POM |
| WAR Plugin complains about missing `web.xml` | Legacy plugin/project config | Use appropriate servlet annotations; `failOnMissingWebXml=false` |
| `java -jar app.war` does not run | Standard WAR lacks executable launcher | Deploy to external container; only Boot executable WAR has launcher |
| Tomcat fails to start due to Java version | Container requires newer JDK than runtime | Check Tomcat compatibility table |
| `ClassCastException`/linkage after deploy | Duplicate API/implementation or classloader conflicts | Audit `WEB-INF/lib` and container `lib` |
| Web app works on Tomcat but fails on another server | Container spec/policies differ | Test on each target server; avoid assumptions |
| Spring Boot 2 WAR using `javax` fails on Tomcat 10.1 | Framework generation namespace mismatch | Pick compatible runtime or migrate Boot |
| Seeing `provided` in dependency tree and assuming WAR contains JAR | Confused build dependency with packaged lib | Check `jar tf` and `WEB-INF/lib` |
| `provided` dependency missing in standalone test | Test run outside Maven/Failsafe/Surefire with different classpath | Check IDE/test-runner classpath |
| Using `systemPath` pointing to developer machine | Local path is non-reproducible | Use repository artifact with `provided` |

Runtime errors must be correlated against the **full stack trace** and Tomcat deployment logs. A missing class name can result from a wrong version, wrong namespace, or excluded dependency — do not assume the same root cause automatically.

## 22. Layered Debugging Workflow: POM → WAR → Container

**Step 1 — Check JDK and Maven**

~~~bash
mvn -version
java -version
~~~

Verify the **container's JDK separately** from the build JDK if they run on different hosts/processes.

**Step 2 — Inspect the Maven Model**

~~~bash
mvn help:effective-pom
mvn dependency:tree
~~~

Look for `packaging=war`, `jakarta.servlet-api:provided`, plugin versions, and application dependencies.

**Step 3 — Clean Build**

~~~bash
mvn -B clean verify
~~~

Confirm unit tests actually ran; do not rely solely on `BUILD SUCCESS` if tests were skipped.

**Step 4 — Inspect WAR Entries**

~~~bash
jar tf target/servlet-provided-demo-1.0.0.war
~~~

Check `WEB-INF/classes/HelloServlet.class`, `WEB-INF/lib/commons-lang3-3.17.0.jar`, and the **absence** of `WEB-INF/lib/jakarta.servlet-api-6.0.0.jar`.

**Step 5 — Verify the Real Server**

Check Tomcat major version, Servlet specification, Java runtime, deployment configuration, logs, servlet annotation scanning, and context path.

**Step 6 — Request the Endpoint**

~~~bash
curl -i http://localhost:8080/servlet-provided-demo/hello
~~~

On a successful response, status is HTTP 200 and body contains `Hello from external Tomcat: MAVEN`. `-i` also prints headers, so do not treat the entire curl stdout as a single line.

**Step 7 — Correlate Errors**

- Compile failure → missing API / scope / source imports.
- WAR packaging failure → WAR plugin / config / web resources.
- Deploy startup failure → Servlet namespace, container API, classloading.
- HTTP 404 → servlet mapping / context path.
- HTTP 500 → servlet code / runtime dependency / exception.

**Step 8 — Check Release Security**

Even though the WAR does not carry the Servlet API, the **Tomcat container** still needs CVE patches. Setting a dependency to `provided` does not reduce the responsibility of updating the container in production.

## 23. Testing and Security When Depending on the Container

When the container supplies the Servlet API and implementation, you must manage two update lifecycles:

1. **Application:** update Maven dependencies, source code, and the WAR artifact.
2. **Container/JDK:** update Tomcat, Servlet implementation, TLS configuration, threads, connectors, and security patches.

Practical notes:

- Do not package passwords/tokens inside the WAR.
- Do not pull container-internal libraries into the application unless needed.
- Pin the appropriate API spec while tracking actual container patches.
- Verify request encoding, security headers, session cookies, thread lifecycle, and class loading on the target server.
- Each CI/staging/prod environment should maintain a clear compatibility matrix.
- A Servlet API JAR is not itself a "Tomcat installation"; do not try to fix server errors by copying this JAR.
- Scan dependencies in `WEB-INF/lib` and scan the runtime image/server separately.
- With a Spring Boot executable WAR, also manage CVEs for embedded Tomcat in `lib-provided` for `java -jar` execution mode.
- Do not run an untrusted app under a Tomcat instance that has access to all production secrets.

## 24. Self-Check Exercises

**Q1.** Why declare `jakarta.servlet-api` if Tomcat already has the API?

**Answer:** So the Maven compiler/test compiler can see the Servlet classes during build. `provided` indicates Tomcat will supply them **at runtime**, not during Maven compile.

**Q2.** Is `provided` on the test classpath?

**Answer:** Yes. Maven `provided` is present on the compile and test classpaths, not in the runtime dependency graph.

**Q3.** With `packaging=war`, is `war:war` bound to `package` by default?

**Answer:** Yes. There is no need to add a separate `war:war` execution to build a standard WAR.

**Q4.** For Tomcat 10.1, which imports are appropriate?

**Answer:** `jakarta.servlet.*`, with Jakarta Servlet 6.0 API. `javax.servlet.*` belongs to Servlet versions prior to the Jakarta namespace migration.

**Q5.** A WAR has `WEB-INF/lib/commons-lang3-3.17.0.jar` but not `WEB-INF/lib/jakarta.servlet-api-6.0.0.jar`. Is a library missing?

**Answer:** No, if deploying to Tomcat 10.1. The Servlet API is provided by the container; Commons Lang is needed by the app at runtime.

**Q6.** Is switching Commons Lang to `provided` always safe?

**Answer:** No. Only valid when the external runtime guarantees a compatible version; Tomcat does not provide Commons Lang to webapps by default.

**Q7.** Can a standard WAR be run with `java -jar` by default?

**Answer:** No. A standard WAR deploys to a Servlet container; an executable launcher is a separate mechanism.

**Q8.** Where can a Spring Boot executable WAR store `provided` Tomcat JARs?

**Answer:** `WEB-INF/lib-provided`, managed by Spring Boot Maven Plugin repackage to support the launcher when running `java -jar`.

**Q9.** Why is `WEB-INF/lib-provided` different from `WEB-INF/lib`?

**Answer:** The former serves Boot's executable WAR launcher, while the latter holds webapp runtime libraries loaded by an external Servlet container.

**Q10.** If a Spring Boot WAR does not extend `SpringBootServletInitializer`, is external Tomcat guaranteed to bootstrap the app properly?

**Answer:** No. Traditional deployment per Spring Boot docs requires a suitable initializer mechanism; the example provides a subclass overriding `configure`.

**Q11.** What is the risk of compiling with Servlet 6.1 and running on Tomcat 10.1?

**Answer:** Tomcat 10.1 provides Servlet 6.0, so newer APIs may be missing and cause runtime linkage errors.

**Q12.** Does `mvn verify` with passing unit tests prove the WAR runs on external Tomcat?

**Answer:** No. A deployment smoke/integration test on an actual container is required.

**Q13.** Does `provided` scope automatically ensure Tomcat is installed in CI/prod?

**Answer:** No. That is a runtime contract that provisioning/ops must guarantee.

**Q14.** Should `system` + `systemPath` pointing to a developer's Tomcat be the default?

**Answer:** No. Use a repository artifact with `provided` and verify the container version separately.

**Q15.** Why can Boot `@SpringBootTest(RANDOM_PORT)` run embedded Tomcat even when the Tomcat starter is `provided`?

**Answer:** Because Maven `provided` is present on the **test classpath**. That differs from external WAR runtime.

## 25. Pre-Release WAR Checklist

1. Determine the **deployment model**: external Tomcat WAR, Spring Boot executable JAR, or Boot executable WAR.
2. Choose `packaging=war` for a WAR.
3. Confirm Servlet API `javax` or `jakarta` matches the container.
4. Pin the API spec version supported by the container.
5. Set Servlet API scope to `provided` for a standard WAR running on an external container.
6. Do not embed another Servlet implementation/embedded server in a standard WAR without reason.
7. Keep runtime-needed application libraries in `compile` or `runtime` scope as appropriate.
8. Inspect effective POM and dependency tree.
9. Use a Maven WAR Plugin version compatible with the JDK/Maven.
10. Register Servlets via `@WebServlet` or `web.xml` according to scanning policy.
11. Inspect `WEB-INF/classes` and `WEB-INF/lib` of the actual WAR.
12. Confirm `provided` API JARs are not packaged into `WEB-INF/lib`.
13. For a Spring Boot traditional WAR, use `SpringBootServletInitializer` and `provided` Tomcat starter.
14. For a Boot executable WAR, inspect `WEB-INF/lib-provided` instead of assuming no container libs exist anywhere in the archive.
15. Run `mvn clean verify` and read test reports.
16. Deploy the WAR to the target container/JDK version for smoke testing.
17. Verify context path, mapping, and HTTP response status/body.
18. Do not accidentally deploy a test WAR to staging/production when only testing.
19. Scan CVEs/licenses in application dependencies and the container runtime.
20. Plan container API upgrades alongside JDK/framework upgrades.
21. Use version-controlled container images or deployment manifests.
22. Do not hardcode secrets in the WAR or Maven profiles.
23. In multi-module builds, avoid propagating `provided` scope mistakenly to CLIs/executable JARs without a container.
24. Check for classloader conflicts and do not copy `servlet-api` JARs manually into Tomcat/webapp.
25. Only declare **deployment verified** after testing HTTP or actual behavior on the external server.

## Official Reference Documentation

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven WAR Plugin — Introduction](https://maven.apache.org/plugins/maven-war-plugin/)
- [Apache Maven WAR Plugin — war:war](https://maven.apache.org/plugins/maven-war-plugin/war-mojo.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Tomcat — Which Version Do I Want?](https://tomcat.apache.org/whichversion)
- [Apache Tomcat — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html)
- [Jakarta EE — Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/)
- [Spring Boot — Traditional Deployment](https://docs.spring.io/spring-boot/how-to/deployment/traditional-deployment.html)
- [Spring Boot Maven Plugin — Packaging Executable Archives](https://docs.spring.io/spring-boot/maven-plugin/packaging.html)
- [Spring Boot 3.5 — System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
