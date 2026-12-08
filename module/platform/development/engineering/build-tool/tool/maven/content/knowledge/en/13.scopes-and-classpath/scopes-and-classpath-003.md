# `provided` and the runtime environment's responsibility to supply libraries in Maven

## 1. Objective and key idea

When declaring a library in `pom.xml`, Maven needs to know **which stage the library is used at**. The `<scope>provided</scope>` tag tells Maven that **the project needs the library to compile and test, but the execution environment is expected to supply that library itself**.

The classic example is a web application using the Servlet API:

- You need `jakarta.servlet.*` classes to compile servlets.
- When deploying the WAR onto a **compatible Servlet container**, the container provides the Servlet API and the HTTP handling implementation.
- A regular WAR does not need to package its own copy of the Servlet API inside `WEB-INF/lib`.
- If you run the servlet in an environment **without a compatible Servlet container**, declaring `provided` **does not make the API appear on its own**.

This is a **classpath and deployment contract**, not a command for Maven to install libraries onto the server automatically. The packager and operator must verify that the actual environment supplies the right API, version, and deployment support.

After this lesson, you will:

1. Understand the difference between `compile`, `provided`, `runtime`, and `test`.
2. Know when a `provided` dependency is present on compile/test classpaths but absent from the runtime dependency classpath computed by Maven.
3. Distinguish between **Maven excluding a dependency from the runtime graph** and **a regular JAR not bundling dependencies in the first place**.
4. Build a Java 17 example using a `provided` library and manually supply the library on the classpath when running.
5. Write a WAR using `jakarta.servlet-api` in `provided` scope and understand the contract with the Servlet container.
6. Diagnose `ClassNotFoundException`, `NoClassDefFoundError`, `NoSuchMethodError`, and common version/classloader mismatches.
7. Know when **not** to use `provided`.

Dependency/plugin versions below are pinned for reproducibility, not to claim they are the latest. The guide targets Java 17, Maven 3.x, and POM model 4.0.0.

## 2. Understanding scope through three classpaths

Maven processes dependencies in different contexts:

- **Compile classpath:** the set of classes and JARs used to compile source code in `src/main/java`.
- **Test classpath:** the set of classes and JARs used for compiling and running tests.
- **Runtime classpath:** the set of libraries Maven considers necessary for the application when running, excluding APIs expected to be supplied by the environment.

For **directly declared dependencies**, you can remember the following table:

| Scope | Compile | Test | Runtime per Maven | Typical scenario |
| --- | :---: | :---: | :---: | --- |
| `compile` (default) | Yes | Yes | Yes | Libraries required by source code at both build time and runtime. |
| `provided` | Yes | Yes | **No** | Servlet API supplied by the container. |
| `runtime` | No | Yes | Yes | Drivers or implementations needed only at runtime; main code does not reference them directly at compile time. |
| `test` | No | Yes | No | JUnit and test-only tools. |

This table models **direct scopes**; Maven also has rules for the dependency graph, transitivity, and mediation. It does not claim every Java execution tool automatically receives Maven's runtime classpath.

### Why is `provided` still present during tests?

When writing code that references a server-provided API, the Java compiler still must check the types, methods, and signatures of that API. Your tests also typically need to compile against or even mock/stub the API. Therefore Maven includes `provided` dependencies on both the **compile and test classpaths**.

However, when the application runs in the target environment, Maven **does not put `provided` dependencies into the runtime dependencies set**. If the environment fails to supply it, the program may fail when loading classes or invoking methods needing that library.

**Note:** `provided` means **"I expect this library to exist at runtime,"** not **"Maven guarantees this library exists at runtime."**

## 3. Syntax for declaring `provided`

A dependency in the POM is declared as:

~~~xml
<dependencies>
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <version>6.0.0</version>
        <scope>provided</scope>
    </dependency>
</dependencies>
~~~

Meaning:

- `groupId`, `artifactId`, `version` identify the **artifact** Maven downloads.
- `scope=provided` determines the **usage context of the dependency** in the project.
- Maven still downloads the JAR to the local repository when needed for compilation or testing; `provided` **does not** mean Maven skips downloading the dependency.
- Maven **does not** copy the JAR onto Tomcat/Jetty/server just because you used `provided`.
- You must use the exact artifact and version matching the **API actually supplied by the runtime**.

If you omit `<scope>`, the default scope of a direct dependency is normally `compile`, not `provided`.

### Do not confuse `provided` with the `optional` attribute

`<optional>true</optional>` and `<scope>provided</scope>` answer two different questions:

- `provided`: the dependency is needed for the **current project's classpath** at compile/test time, but is excluded from the normal runtime graph; this dependency is also not propagated transitively to downstream consumers under Maven's scope rules.
- `optional=true`: the dependency can be used by the current project according to its declared scope, while Maven **does not automatically propagate it** as a required transitive dependency to projects using this library.

For example, a library integrating with a server API might have both `provided` considerations and documentation requirements for consumers. Do not treat these two tags as synonyms and do not swap one for the other arbitrarily.

## 4. Scope is not JAR packaging

This is where many people get confused.

With the regular Maven JAR Plugin, `mvn package` builds a **JAR containing the project's classes and resources**. It **does not automatically pack all dependency JARs inside** just because a dependency has `compile` scope.

For example:

~~~text
target/demo-1.0.jar
├── META-INF/MANIFEST.MF
└── com/example/App.class
~~~

Even a `compile` dependency will not have its `lib.jar` stuffed inside this JAR. Java code launched with `java -cp demo.jar com.example.App` still needs dependency JARs on the classpath if it uses them.

Therefore, distinguish between:

1. **Maven scope:** which compile/test/runtime sets a dependency belongs to.
2. **Packaging plugin:** which libraries the plugin actually copies/bundles into the artifact.
3. **Application launcher:** which command, script, framework, or container constructs the actual runtime classpath.
4. **Deployment environment:** which server/OS/image/runtime already provides the required classes or implementations.

In a **traditional WAR**, Maven WAR Plugin normally copies eligible dependencies into `WEB-INF/lib`, while `provided` dependencies are omitted from that location; this scenario makes the effect of `provided` very visible.

With **fat JARs, shaded JARs, executable WARs, Spring Boot repackaging**, or custom plugins, packaging rules can differ. Always read the actual plugin configuration and inspect the resulting archive instead of guessing from scope alone.

## 5. Java 17 example: a `provided` library must be supplied when running from CLI

We pick Apache Commons Lang to show clearly the difference between compile time and runtime. In this example, **we intentionally** mark Commons Lang as `provided` to simulate an **operating environment committed to pre-providing the library**. This is a lesson on mechanics; **for a real standalone CLI application**, you would normally choose `compile` if nothing externally supplies the library.

Structure:

~~~text
provided-cli-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── App.java
~~~

### 5.1. Complete POM

Create `provided-cli-demo/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>provided-cli-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
            <scope>provided</scope>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Points to verify:

- The project builds for Java 17 using a compatible compiler plugin.
- Commons Lang `3.14.0` is on the classpath at **compile** time because `provided` includes compile scope.
- Commons Lang is not in Maven's **runtime dependency set**.
- Plain `jar` packaging does not automatically pack Commons Lang into the JAR, regardless of scope.

### 5.2. Runnable Java file

Create `src/main/java/com/example/App.java`:

~~~java
package com.example;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String value = StringUtils.capitalize("maven");
        System.out.println("Hello " + value + "!");
    }
}
~~~

`StringUtils.capitalize("maven")` returns `"Maven"`, so stdout when run **with the full classpath** is:

~~~text
Hello Maven!
~~~

If you invoke `javac` standalone, you also have to add Commons Lang to the compile classpath; `javac` does not read `pom.xml`. When using Maven, dependency resolution supplies the artifact based on the POM.

### 5.3. Build success does not guarantee runtime has all libraries

From the `provided-cli-demo` directory, run:

~~~bash
mvn clean package
~~~

Assuming Maven downloads dependencies and plugins, the build succeeds and creates:

~~~text
target/
├── classes/com/example/App.class
└── provided-cli-demo-1.0-SNAPSHOT.jar
~~~

Next, intentionally use only the application's own classpath, **without adding Commons Lang**:

~~~bash
java -cp target/classes com.example.App
~~~

When the JVM reaches the call to `StringUtils.capitalize(...)`, loading/linking the dependent class can fail, typically with an error like:

~~~text
java.lang.NoClassDefFoundError: org/apache/commons/lang3/StringUtils
~~~

This is only an **identifying error line**, not necessarily the entire stack trace since stack traces vary by JVM/class. The program does not print `Hello Maven!` in this missing-class scenario.

**Exact analysis:** `java -cp target/classes` manually provides too minimal a classpath. Even a `compile` dependency does not appear automatically when running the Java launcher directly without adding the JAR. This example illustrates that **runtime must have the JAR**; the distinctive trait of `provided` is that Maven **does not treat that dependency as belonging to the runtime dependency graph**, while Maven still provides it at compile/test time.

### 5.4. Supplying the library externally at runtime

Maven typically downloads Commons Lang to the default local repository at:

~~~text
~/.m2/repository/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar
~~~

If you have a custom `localRepository` or override `maven.repo.local`, use the actual path. This is the **downloaded dependency file**, not a copy inside the application JAR.

**Bash on Linux/macOS** (classpath separator is `:`):

~~~bash
java -cp "target/classes:$HOME/.m2/repository/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar" com.example.App
~~~

**PowerShell on Windows** (classpath separator is `;`):

~~~powershell
java -cp "target\classes;$env:USERPROFILE\.m2\repository\org\apache\commons\commons-lang3\3.14.0\commons-lang3-3.14.0.jar" com.example.App
~~~

**Exact stdout when the right JAR is present:**

~~~text
Hello Maven!
~~~

The `App` source and `App.class` file **do not change** between the two runs. The difference is the **runtime classpath**. That is the responsibility the application or deployment environment must fulfill when choosing `provided`.

For applications not managed by a dedicated container or launcher, you may need a startup script configuring the classpath and a `lib/` folder, or choose a scope better suited for dependency packaging. Do not treat the `~/.m2` cache path as a production requirement: an actual deployment server may not have Maven installed or a local repository present.

### 5.5. If you want to test directly with `javac`

This is a **separate manual approach** for Bash, without running Maven:

~~~bash
javac --release 17 \
  -cp "$HOME/.m2/repository/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar" \
  -d manual-classes src/main/java/com/example/App.java

java -cp "manual-classes:$HOME/.m2/repository/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar" com.example.App
~~~

These commands assume the Commons Lang JAR was already downloaded by `mvn package` and the default path exists. The Java command's stdout is still `Hello Maven!`. If you omit `-cp` from `javac` when compiling, the compiler will not find `org.apache.commons.lang3.StringUtils`. This explains why `provided` must still be on the **compile classpath**.

## 6. Checking scopes with Maven instead of inferring from runtime errors

In the CLI project, the following command prints the dependency tree:

~~~bash
mvn dependency:tree
~~~

You should look for a direct dependency line similar to:

~~~text
com.example:provided-cli-demo:jar:1.0-SNAPSHOT
\- org.apache.commons:commons-lang3:jar:3.14.0:provided
~~~

This is an **illustrative snippet with log prefixes stripped**; display structure may vary by Maven Dependency Plugin version.

If you only want to view the relevant portion:

~~~bash
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

To inspect the effective POM model:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

In the generated file, find the `<dependency>` with `artifactId=commons-lang3` and `<scope>provided</scope>`. The effective POM shows the result of inheritance/properties/profiles, but **does not prove the production server already has the library**.

### You must verify both Maven's classpath and the actual runtime

A reliable verification checklist:

1. **Compile:** does `mvn compile` succeed with classes referencing the `provided` dependency?
2. **Model:** does `mvn dependency:tree` display `provided` scope as expected?
3. **Packaging:** what contents do `jar tf ...` or `jar tf ...war` show?
4. **Runtime:** with what classpath/module path/classloader is the real process launched? Does the container provide the right API?
5. **Compatibility:** does the runtime have an API and implementation version compatible with the one compiled against?

Note that `jar tf target/provided-cli-demo-1.0-SNAPSHOT.jar` **cannot by itself prove the special effect of `provided`**: a plain JAR normally contains neither `compile` nor `provided` dependencies. With a WAR, `WEB-INF/lib` is a much more visible verification point.

## 7. Most important example: Servlet API supplied by a web container

Suppose you write a Jakarta Servlet application to deploy on a **Servlet container compatible with Jakarta Servlet 6.0**, such as a suitable Tomcat 10.1 setup. Java code needs `jakarta.servlet.*` to compile, while the container must supply a compatible API and request-processing implementation at runtime.

Project structure:

~~~text
servlet-provided-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/
    │   │   └── com/example/web/HelloServlet.java
    │   └── webapp/
    │       └── index.html
    └── test/
        └── java/
~~~

The test directory is not required to contain tests for this example; it just illustrates the standard Maven layout.

### 7.1. Complete WAR POM

Create `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>servlet-provided-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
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
                <artifactId>maven-war-plugin</artifactId>
                <version>3.4.0</version>
                <configuration>
                    <failOnMissingWebXml>false</failOnMissingWebXml>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Here:

- `<packaging>war</packaging>` selects the artifact type suitable for deploying Servlet web applications.
- `jakarta.servlet-api:6.0.0` contains the APIs the compiler needs for the example.
- `provided` expresses that the container **must supply** that API at runtime.
- `failOnMissingWebXml=false` allows the example to use the `@WebServlet` annotation without creating a `web.xml` file; the Servlet container must still support annotation scanning per the corresponding specification.
- The POM pins compiler and WAR plugin versions only to keep the example easy to verify.

### 7.2. Servlet source code

Create `src/main/java/com/example/web/HelloServlet.java`:

~~~java
package com.example.web;

import java.io.IOException;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet("/hello")
public final class HelloServlet extends HttpServlet {
    private static final long serialVersionUID = 1L;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("Hello from the container!");
    }
}
~~~

This is a valid Servlet class when compiled against Jakarta Servlet API 6.0. It **has no `main` method**; the servlet is instantiated by the container and `doGet` is invoked when handling HTTP requests matching `/hello`.

### 7.3. Static HTML page

Create `src/main/webapp/index.html`:

~~~html
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <title>Servlet provided demo</title>
</head>
<body>
    <h1>Servlet provided demo</h1>
    <p>Send a GET request to /hello after deployment.</p>
</body>
</html>
~~~

This file is placed under the webapp root so Maven WAR Plugin has web content to include in the WAR.

### 7.4. Building and inspecting the WAR

From the `servlet-provided-demo` directory:

~~~bash
mvn clean package
jar tf target/servlet-provided-demo-1.0-SNAPSHOT.war
~~~

When the build succeeds, the entry listing should include paths such as:

~~~text
index.html
WEB-INF/classes/com/example/web/HelloServlet.class
~~~

**You should not see** `WEB-INF/lib/jakarta.servlet-api-6.0.0.jar` in this standard WAR, because the dependency is declared `provided`. There may be other metadata entries depending on the Maven WAR Plugin.

Do not run:

~~~bash
java -jar target/servlet-provided-demo-1.0-SNAPSHOT.war
~~~

expecting the Servlet to start by itself. This WAR is **not an executable WAR** with an embedded server and `main`; it is designed to be deployed onto an external servlet container.

### 7.5. Who actually supplies the library at runtime?

**The container** is responsible for supplying the Servlet API/implementation per the specification it supports, as well as managing the lifecycle:

1. Reads and deploys the web application, scanning annotations or deployment descriptors.
2. Loads application classes from `WEB-INF/classes` and needed libraries in `WEB-INF/lib`.
3. Creates the servlet instance and calls lifecycle methods.
4. Accepts HTTP requests and invokes `doGet` on the matching servlet.
5. Manages sessions, context, request/response, and related resources.

If the WAR is deployed properly at context path `/servlet-provided-demo`, visiting:

~~~text
http://localhost:8080/servlet-provided-demo/hello
~~~

can return the response body:

~~~text
Hello from the container!
~~~

**This is a conditional expected result**, not proof that a server is already running on your machine: port, context path, annotation scanning, and deployment behavior depend on container configuration. If deployed at the root context, the path may be `/hello` instead of having the WAR name prefix.

### Distinguishing Jakarta and Javax

Older servlet APIs typically use the `javax.servlet.*` package. Jakarta Servlet 5.0 and later use `jakarta.servlet.*`. They **are not two equivalent spellings of the same class**.

- The example code uses `jakarta.servlet.http.HttpServlet`.
- Tomcat 10.1 corresponds to the Jakarta Servlet 6.0 generation.
- A container supporting only `javax.servlet.*`, such as a standard Tomcat 9 environment, cannot be considered compatible merely because it also provides a "Servlet API."

If you compile against an API whose package/version the container does not supply, the application may fail class loading, bytecode verification, method linkage, or deployment. **Do not arbitrarily copy multiple Servlet API versions into the WAR** to mask a container incompatibility; choose the right runtime and dependency scope/API version.

## 8. Why is using `provided` for the Servlet API important?

If you change `jakarta.servlet-api` from `provided` to `compile` in a traditional WAR, the Maven WAR Plugin can place that API dependency into `WEB-INF/lib`. Then the same system may contain:

- The Servlet API copy provided by the container.
- The Servlet API copy packaged by the application inside the WAR.

The result does not always fail immediately: classloading depends on the container, yet you have introduced a risk of **classloader/API conflicts**, duplicate libraries, classloading-order-dependent behavior, and compatibility bugs. In many containers, copying container APIs into the application is unnecessary or discouraged.

`provided` signals that **this API is the deployment environment's responsibility**. However:

- It does not force the container to upgrade its API version.
- It does not automatically guarantee the environment has a matching implementation.
- It does not force every container to use the exact `jakarta.servlet-api` JAR from Maven Central.
- It does not replace reading the container's compatibility matrix.
- It does not automatically put the library on the classpath of an application run via `java -cp` outside a container.

If the container lacks a suitable API, the right fix may be **switching containers, selecting a compatible API version, or changing the deployment model**, rather than simply changing `provided` to `compile`.

## 9. When should and shouldn't you use `provided`?

| Scenario | Should use `provided`? | Reason |
| --- | --- | --- |
| Servlet API in a WAR running on a compatible Servlet container | **Usually yes** | The container provides the matching API/implementation. |
| API of a server-managed application server | **Usually yes**, after verification | The server manages libraries and lifecycle. |
| API supplied by a plugin host/platform to deployed plugins | **Possibly**, if the host has a clear contract | Plugin code must be compatible with the host's version. |
| Regular Java library in a standalone CLI application | **Usually no** | No runtime commits to providing it; use `compile`/`runtime` scope and proper packaging/launcher. |
| JDBC driver managed by a server container in a shared classloader | **Possibly**, depending on deployment | Use only if the server truly supplies the exact driver and datasource. |
| JDBC driver packaged by the application itself | **Should not be `provided`** | The application is responsible for bringing the driver to runtime. |
| JUnit/TestNG used only for unit tests | **No**; use `test` | Not needed in main code or production runtime. |
| Dependency loaded only via reflection at runtime | **Consider `runtime`** | Main code does not need the API dependency at compile time, while the app needs the JAR at runtime. |
| Java Standard Library (`java.base`, `java.sql`) | **No Maven dependency needed for standard JDK parts** | A compatible JDK/JRE already provides standard modules; do not use `provided` to describe ordinary Java SE classes. |

### Questions to answer before choosing scope

1. **Who supplies the library at runtime?** What specific container, base image, host application, plugin platform, or runtime launcher?
2. **Which version is guaranteed?** Is there a compatibility matrix and testing process?
3. **Which classloader loads the API?** Bootstrap/platform classloader, container classloader, webapp classloader, or a dedicated launcher?
4. **Can the application run standalone?** If yes, how will the dependency reach the proper classpath?
5. **Do downstream consumers need this dependency?** `provided` does not propagate transitive dependencies downstream.
6. **What type of artifact is being packaged?** Plain JAR, WAR, shaded JAR, or executable archive? Always verify the actual output.

If you do not have an answer to question (1), you likely **do not yet have sufficient basis** to use `provided`.

## 10. Transitivity: `provided` is not passed on to consumers

Suppose you have:

~~~text
application
    └── library-a
            └── api-x (provided)
~~~

If `library-a` declares `api-x` with `provided` scope, Maven **does not automatically add `api-x` as a transitive dependency of `application`** in the normal dependency graph.

This matches the assumption that a separate **runtime host** supplies the API, though it can leave a consumer unaware of what environment needs to be prepared. Therefore, a library using a `provided` API should:

- Document the supported host environment and API versions.
- Not assume consumers automatically receive the API JAR via dependency transitivity.
- Indicate when consumers must declare the API directly to compile.
- Have real integration tests against a suitable host or runtime.
- Clarify cases where the same API classes are loaded by host and app classloaders.

For example: a library is compiled with Servlet API `provided`, yet another app depends on that library outside a Servlet container; merely "having library-a" is not enough to load `jakarta.servlet.*` types. The consumer needs a proper runtime API or an architectural change.

### Distinguishing `dependencyManagement` from declaration

If you put a dependency's version/scope in `<dependencyManagement>` without **declaring the dependency in `<dependencies>`**, Maven does not automatically add that JAR to the project's classpath. `dependencyManagement` manages dependencies **when they are used**; it does not mean every listed entry is loaded.

In a multi-module reactor, each module still has its own dependency graph and packaging. Scope in a WAR module does not automatically apply to every other Java module unless declared/inherited/managed under the appropriate POM rules. Always inspect the effective POM and dependency tree in the **specific module**.

## 11. Tests pass yet production fails: how can this happen?

A Java module with a `provided` dependency can:

- Compile main code successfully.
- Compile test code successfully.
- Pass unit tests because **the test classpath includes `provided` dependencies**.
- Package the JAR/WAR successfully.
- Fail on deployment because **the runtime host lacks the JAR or has an incompatible API**.

This is not Maven contradicting itself; it follows the scope's assumptions. Tests in the build environment **do not prove** the deployment host provides the right classes.

Therefore, you need:

1. **Unit tests**: test logic on the build/test classpath.
2. **Integration tests against a real runtime**: deploy the WAR or plugin into the actual supported container/host and exercise relevant endpoints/features.
3. **Compatibility tests** if supporting multiple host/API versions.
4. **Deployment validation**: verify container, image, shared libraries, and startup logs.
5. **Observability**: emit clear errors if an API or version is missing, rather than "patching" with ad-hoc classpaths.

Do not fix production errors by immediately changing `provided` to `compile` without first understanding which APIs the server provides.

## 12. Runtime errors related to `provided`

| Error/symptom | Possible cause | How to investigate |
| --- | --- | --- |
| `ClassNotFoundException: ...` | Runtime classloader cannot find the dynamically loaded class by name. | Verify the JAR/API on the runtime classpath/host and package name. |
| `NoClassDefFoundError: ...` | A class needed at runtime cannot be found/initialized or its own dependency is missing. | Check root cause, classpath, host libraries, and nested causes. |
| `NoSuchMethodError` | Compiled against an API version with the method, but runtime loads a class version without it. | Compare compile-time API version against the actual class loaded at runtime. |
| `NoSuchFieldError` | Binary API mismatch between compile and runtime versions. | Check versions, dependency mediation, and classloaders. |
| `ClassCastException` even though class names look identical | Classes loaded by different classloaders, or incompatible API/protocol. | Inspect classloaders and runtime host; avoid two duplicate copies of the API. |
| `UnsupportedClassVersionError` | Runtime JVM is older than the compiled Java bytecode. | Compare `maven.compiler.release`, `mvn --version`, and `java -version` on the server. |
| WAR deployment fails while unit tests are green | Test classpath differs from container runtime. | Run integration tests on a real container, read deployment logs. |
| `javax.servlet.*` not found on Tomcat 10+ | App uses old Servlet API namespace while container supports new Jakarta namespace. | Check compatibility, source imports, and migration requirements. |
| Standalone JAR fails with `java -cp app.jar` | Launcher lacks dependency JARs on classpath. | Configure full classpath or use an appropriate packaging process. |
| `mvn compile` fails unable to find `provided` classes | Dependency not downloaded, wrong coordinates/version, scope excluded by profile, or undeclared in project. | Check `dependency:tree`, repositories, effective POM, compiler log. |
| Conflict when packaging Servlet API into WAR | Library collision with container, classloader order, or version mismatch. | Check `WEB-INF/lib` and container policy. |

### Two errors easily confused

- **`ClassNotFoundException`** is a checked exception typically thrown when loading a class by name, such as `Class.forName(...)` or framework mechanisms.
- **`NoClassDefFoundError`** is an `Error` related to loading/initializing a class at runtime. Its deeper cause can be an earlier initialization failure, not merely a missing JAR.

Do not conclude every `NoClassDefFoundError` is caused by `provided`; examine the full cause chain, dependency graph, classpath, and actual classloaders.

## 13. Verifiable diagnostic sequence

When facing runtime library errors, follow this order:

### Step 1 — Verify scope and coordinates

~~~bash
mvn dependency:tree
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Check that the dependency is declared in the right module, right version, and right scope. If Maven Help/Dependency Plugin is not yet cached, these commands may need repository access to download the plugin.

### Step 2 — Identify the artifact type

- **Plain JAR:** use `jar tf` to check which classes/resources are inside; do not assume dependencies are bundled automatically.
- **WAR:** inspect `WEB-INF/classes` and `WEB-INF/lib`, especially the presence or absence of APIs expected to be container-supplied.
- **Fat JAR/executable archive:** check the specific rules of Shade/Assembly/Spring Boot Plugin because they differ from plain JARs and traditional WARs.

For example:

~~~bash
jar tf target/servlet-provided-demo-1.0-SNAPSHOT.war
~~~

### Step 3 — Verify the real runtime

Gather non-sensitive details:

~~~bash
java -version
~~~

And from runtime documentation/ops: Servlet container version, list of provided APIs, shared libraries location, deployment context, and classloader policy. Do not run `java -version` on the build machine and assume the production server has the same JDK.

### Step 4 — Compare compile/runtime versions

If compiled against Servlet 6.0 API while the runtime only provides an older version or the `javax.servlet` namespace, do not expect Maven scope to convert bytecode automatically. Select a compatible version or perform an explicit migration.

### Step 5 — Run integration tests

Deploy the exact artifact to a production-like environment and send real requests/tests. Distinguish tests with mock/stub APIs on the Maven test classpath from tests on the real host.

### Step 6 — Fix where responsibility belongs

If the runtime **commits to providing** the API yet lacks it: fix the runtime configuration/version or deployment. If the runtime **does not supply it** and the app needs the JAR: reconsider `provided`, packaging, launcher, and deployment documentation. Do not introduce duplicate dependencies or blindly change scopes without understanding the mechanism.

## 14. Important traps in real environments

### 14.1. A Docker container does not automatically become a "Servlet container"

The word "container" causes confusion:

- A **Docker/OCI container** is a packaging and process-isolation runtime; an image containing only a JRE and an app JAR **does not automatically contain a Servlet API/Servlet container**.
- A **Servlet container** like Tomcat/Jetty is the component implementing the Servlet API/lifecycle.
- A Docker image **with Tomcat** properly configured can provide the Servlet API; a plain `eclipse-temurin:17-jre` image does not do that on its own.

Look at the **contents of the image and startup process**, not just the word "container."

### 14.2. Plugin platforms differ from standard JVMs

If you write a plugin for a host application, APIs supplied by the host may suit `provided`. However, differing host API versions can cause linkage errors; host dependencies must be documented and tested. Just because the host runs on the JVM does not mean all of the plugin's Java dependencies are supplied.

### 14.3. Same groupId/artifactId does not guarantee identical binary API

The runtime may contain a library with the same name but a different version. The Java classloader loads **actual classes**, without validating Maven coordinates as a source of truth at runtime. `NoSuchMethodError` and `LinkageError` can happen if your bytecode relies on a newer API than what sits on the server.

### 14.4. Do not copy libraries into places that "seem to work" bypassing governance

On production servers, dropping JARs into `shared/lib` directories can affect all applications, create security risks, and alter classloader behavior. Do so only when operations supports it, under change control, with verified versions.

### 14.5. Other dependencies accompanying an API

A `provided` dependency may have sub-dependencies of its own, and `provided` scope affects propagation and classpaths; it **does not replace full runtime verification**. If the host supplies only an API class without an implementation or another module, the program can still fail. In web applications, the Servlet API is supplied by the container and the container's implementation, not merely a Maven JAR file named `servlet-api`.

## 15. Scope selection and deployment checklist

Before putting `<scope>provided</scope>` on a dependency, confirm:

- [ ] I can name the **specific host/container/launcher** responsible for supplying the API/JAR at runtime.
- [ ] I know the **version, namespace, and binary compatibility** supported by the host.
- [ ] I understand the dependency is present at compile/test time but excluded from Maven's default runtime graph.
- [ ] I have checked the **artifact type** (JAR/WAR/fat archive) and packaging plugin rules.
- [ ] For a traditional WAR, container-supplied APIs are not accidentally copied into `WEB-INF/lib`.
- [ ] For a standalone app, the launcher or deployment image constructs a **complete runtime classpath**.
- [ ] I am not relying on `provided` dependencies as required transitive dependencies for downstream consumers.
- [ ] Unit tests and integration tests are separated; there is at least one verification against the real runtime.
- [ ] No tokens/passwords/secrets exist in artifacts or debug logs.
- [ ] Build profile, JDK, Maven version, and runtime host are recorded to reproduce issues.

If an important condition has not been verified, document the limitation and check the environment before deploying.

## 16. Practice exercises

### Exercise A — CLI `provided` dependency

1. Create project `provided-cli-demo` with the POM and `App.java` from section 5.
2. Run `mvn clean package`, verify the JAR exists in `target`.
3. Run `java -cp target/classes com.example.App` without Commons Lang and identify the class-loading error.
4. Add the right version of Commons Lang to the classpath and verify exact stdout `Hello Maven!`.
5. Run `mvn dependency:tree` and locate `commons-lang3:jar:3.14.0:provided`.
6. Explain why a plain JAR not containing Commons Lang **does not by itself prove** that `provided` differs from `compile`.

### Exercise B — WAR and Servlet container

1. Create `servlet-provided-demo` with the POM, `HelloServlet.java`, and `index.html` from section 7.
2. Run `mvn clean package` and use `jar tf` to list entries.
3. Verify the servlet class is under `WEB-INF/classes`, while `jakarta.servlet-api` is not inside `WEB-INF/lib`.
4. Choose a Servlet container with a compatible Jakarta Servlet API. Explain why versions must be checked **before** deploying.
5. If a container practice environment is available, deploy the WAR, call `/hello` at the actual context path, and inspect the HTTP response body.
6. Explain why a servlet without `main` cannot be run like a Java CLI app simply via `java -jar`.

### Exercise C — Scenario thinking

- A CLI app uses Commons Lang and has no launcher supplying external libraries. Should you keep `provided` or change the packaging/scope design?
- A WAR uses `jakarta.servlet-api`, while the server only supports `javax.servlet`. Can this be "fixed" merely by switching scope to `compile`?
- Unit tests pass yet production throws `NoSuchMethodError`. How will you compare API versions, classloaders, and actual artifacts?
- Project A declares API X as `provided`, and project B depends on A. Can B assume API X is a transitive dependency downloaded automatically?
- When should you change the **runtime host**, when should you change **scope/launcher**, and when must you edit **source code**?

### Self-assessment questions

1. Is `provided` on the compile classpath? The test classpath? Maven's runtime dependency set?
2. Does Maven automatically upload `provided` dependencies to the server when you run `mvn package`?
3. Why can a plain JAR with a `compile` dependency still lack that JAR when running `java -cp`?
4. Is a WAR with a `provided` Servlet API supposed to package that API into `WEB-INF/lib`?
5. How do classloaders and the `jakarta.servlet`/`javax.servlet` difference relate to runtime compatibility?
6. Is `provided` the same as `optional` or `test`?
7. Why is a passing `mvn test` insufficient to guarantee a Servlet container can deploy the WAR?

## 17. Conclusion

**`provided` is a pledge about the runtime environment:** Maven allows using the library during **compile/test**, but does not treat it as a dependency to put into the runtime dependency set like `compile`. That configuration fits when a Servlet container, application server, or plugin host **actually supplies a compatible API**.

It **does not** automatically install, copy, or upgrade the library on the server. Designers and operators must ensure appropriate runtime classpaths/classloaders, versions/namespaces, packaging, and integration testing. If no host is responsible for supplying the library, using `provided` for a runtime-needed dependency is usually the wrong choice.

**Remember:** *Builds need classes to compile; runtimes need compatible classes to execute; `provided` shifts responsibility for supplying the runtime API from the artifact to the deployment environment.*

## Official documentation

- Apache Maven — Dependency Mechanism (Dependency Scope): https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html
- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Maven Dependency Plugin — dependency:tree: https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html
- Maven WAR Plugin: https://maven.apache.org/plugins/maven-war-plugin/
- Jakarta Servlet Specification: https://jakarta.ee/specifications/servlet/
- Apache Tomcat — Which Version: https://tomcat.apache.org/whichversion.html
