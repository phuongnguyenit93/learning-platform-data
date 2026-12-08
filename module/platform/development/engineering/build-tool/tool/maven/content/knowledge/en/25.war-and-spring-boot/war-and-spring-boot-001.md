# Maven WAR Plugin and Packaged Web Application Structure

## 1. Why Does Maven Have the WAR Format?

**WAR (Web Application Archive)** is the packaging format for a Java web application intended for deployment into a **servlet container** such as Apache Tomcat. A WAR follows a directory layout defined by the Servlet specification: static files at the web root, classes/resources at `WEB-INF/classes`, runtime libraries at `WEB-INF/lib`, and optionally `WEB-INF/web.xml`.

When `pom.xml` specifies `<packaging>war</packaging>`, Maven typically binds the `maven-war-plugin:war` goal to the `package` phase. After compilation, resource processing, and unit testing, the plugin creates the archive `target/<artifactId>-<version>.war`.

Example:

~~~text
war-layout-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/dev/example/web/HelloServlet.java
    │   ├── resources/version.properties
    │   └── webapp/
    │       ├── index.html
    │       └── assets/site.css
    └── test/
        └── java/dev/example/web/GreetingServiceTest.java
~~~

After building, the WAR may contain:

~~~text
index.html
assets/site.css
WEB-INF/
  classes/
    dev/example/web/HelloServlet.class
    version.properties
  lib/
    commons-lang3-3.17.0.jar
  web.xml                           (if the project uses a descriptor)
META-INF/
  MANIFEST.MF
~~~

**A traditional WAR is not itself an executable JAR.** `java -jar app.war` typically will not run if you only use the Maven WAR Plugin. The standard approach is to deploy the WAR to Tomcat or a compatible application server. A Spring Boot executable WAR is different because it includes the Spring Boot Maven Plugin `repackage` and a launcher.

### Learning Objectives

1. Understand `packaging=war`, the `package` phase, and `war:war`.
2. Distinguish `src/main/java`, `src/main/resources`, and `src/main/webapp`.
3. Understand `WEB-INF/classes`, `WEB-INF/lib`, `WEB-INF/web.xml`, and `META-INF`.
4. Know when `web.xml` is needed and when the `@WebServlet` annotation is sufficient.
5. Configure dependency scopes so the WAR has the right runtime JARs.
6. Use WAR Plugin `warSourceDirectory`, `webResources`, `packagingExcludes`, and overlays.
7. Create a Java 17 + Jakarta Servlet 6.0 + JUnit 5 project with a complete POM.
8. Build the WAR, inspect it with `jar tf`, deploy it to Tomcat 10.1, and make HTTP calls.
9. Distinguish between a traditional WAR and a Spring Boot executable WAR.
10. Diagnose `404`, `500`, missing classes, `javax`/`jakarta` mismatches, and resource/secret leaks.

## 2. Distinguishing WAR from Other Java Packaging Formats

| Artifact Type | Contents | Common Way to Run |
| --- | --- | --- |
| Library JAR | Code/resources for other projects | Added to classpath via Maven or launcher |
| Thin JAR | Application classes; dependencies external | `java -jar` when manifest/classpath are valid |
| Fat/uber JAR | Merged application classes/resources and dependencies | Usually `java -jar` |
| **Traditional WAR** | Web root, WEB-INF/classes, and WEB-INF/lib | **Deploy to a servlet container** |
| **Spring Boot executable WAR** | WAR layout and Boot loader/repackage | Can run with `java -jar` or an external container if configured appropriately |

A WAR is a ZIP-based archive, so the JDK command:

~~~bash
jar tf target/war-layout-demo-1.0.0.war
~~~

lets you inspect its entries. However, a servlet container has different class loading, file serving, and lifecycle semantics than a Java launcher using only `-cp`.

## 3. Paths for Java Sources, Resources, and Web Root

### 3.1. Java Sources

~~~text
src/main/java/dev/example/web/HelloServlet.java
   -> target/classes/dev/example/web/HelloServlet.class
   -> WAR: WEB-INF/classes/dev/example/web/HelloServlet.class
~~~

The Maven Compiler Plugin compiles Java files. The WAR Plugin packages the result; it does not compile `.java` files placed arbitrarily in the web root.

### 3.2. Main Resources

~~~text
src/main/resources/version.properties
   -> target/classes/version.properties
   -> WAR: WEB-INF/classes/version.properties
~~~

This is a classpath resource that can be read via:

~~~java
InputStream in = Thread.currentThread()
        .getContextClassLoader()
        .getResourceAsStream("version.properties");
~~~

Files in `WEB-INF/classes` **are not served directly as a static URL** `/version.properties`. If you want to expose a file publicly, place it intentionally in the web root.

### 3.3. Web Root

~~~text
src/main/webapp/index.html        -> WAR: index.html
src/main/webapp/assets/site.css   -> WAR: assets/site.css
~~~

When the WAR is deployed at context `/war-layout-demo`, the URLs can be:

~~~text
/war-layout-demo/index.html
/war-layout-demo/assets/site.css
~~~

Because the web root can be public, **do not put secrets, private keys, backups, or internal files in `src/main/webapp`**.

### 3.4. WEB-INF/classes and WEB-INF/lib

`WEB-INF/classes` is a classpath root of the webapp. Each dependency JAR needed at runtime is typically packaged **as a whole JAR** into `WEB-INF/lib`, for example:

~~~text
WEB-INF/lib/commons-lang3-3.17.0.jar
~~~

The servlet container uses these entries when loading classes. There is no requirement to shade/unpack every dependency into an uber JAR. However, `WEB-INF` only restricts direct HTTP access; anyone who has the WAR file can still extract and read the code/config. It is not a place to store real credentials.

### 3.5. WEB-INF/web.xml and META-INF

`WEB-INF/web.xml` is the deployment descriptor for Servlets, Filters, Listeners, mappings, security constraints, and init parameters. Since Servlet 3.0, many of these can be declared via annotations or programmatic initialization, so `web.xml` **is not mandatory for every webapp**.

`META-INF/MANIFEST.MF` is archive metadata; `META-INF/maven` may store Maven project metadata. It does not replace `WEB-INF` in Servlet packaging.

### 3.6. Test Output

`src/test/java` and `src/test/resources` are typically placed by Maven into `target/test-classes`, **not into the production WAR**. A JUnit dependency with `scope=test` should not appear in `WEB-INF/lib`. If test fixtures leak into the WAR, custom `webResources`/copy logic may be including them by mistake.

## 4. The `war` Packaging Lifecycle

The POM declares:

~~~xml
<packaging>war</packaging>
~~~

Typical steps of the default lifecycle:

~~~text
process-resources        resources:resources
compile                  compiler:compile
process-test-resources   resources:testResources
test-compile             compiler:testCompile
test                     surefire:test
package                  war:war
verify                   verification goals if declared
~~~

This is an abbreviated diagram and does not list all lifecycle phases. Plugins, parent POMs, and profiles can alter the execution plan.

~~~bash
mvn -B -ntp clean package
mvn -B -ntp clean verify
mvn -B -ntp org.apache.maven.plugins:maven-war-plugin:3.5.0:war
~~~

`clean package` runs from the beginning up to `package`, typically compiling and testing before creating the WAR. `clean verify` goes further to `verify`. Invoking the `war:war` goal directly **does not guarantee that classes/resources have been prepared**. Do not create another `war:war` execution with a different ID in the `package` phase just to enable the plugin: with `packaging=war`, the goal is already bound by default.

## 5. Maven WAR Plugin Parameters

| Parameter | Purpose |
| --- | --- |
| `warSourceDirectory` | Web root source directory, defaults to `src/main/webapp` |
| `warSourceIncludes`/`warSourceExcludes` | Include/exclude patterns from the webapp source |
| `webResources` | Additional web file sources; supports `targetPath`, includes/excludes, and filtering |
| `webXml` | Sets a custom deployment descriptor path |
| `failOnMissingWebXml` | Whether to fail if `web.xml` is not found |
| `filteringDeploymentDescriptors` | Enables filtering of `web.xml`, defaults to false |
| `nonFilteredFileExtensions` | Prevents text filtering on binary file types |
| `packagingIncludes`/`packagingExcludes` | Filters paths in the final WAR |
| `warName` | WAR name without extension |
| `webappDirectory` | Where the exploded webapp is staged in target |
| `archiveClasses` | Packages compiled classes into a JAR under `WEB-INF/lib` |
| `attachClasses` | Creates an attached classes JAR for reuse |
| `overlays` | Merges dependent WAR artifacts in order |
| `outputTimestamp` | Supports reproducible archive timestamps |

Minimal configuration:

~~~xml
<build>
    <plugins>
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
~~~

This is a POM fragment, not a complete project. `failOnMissingWebXml=false` makes intent explicit when the application uses annotation registration and has no `web.xml`. The WAR Plugin documentation notes that since version 3.1.0 it may default to false if the project depends on Servlet API 3.0 or higher.

### 5.1. Source Excludes vs. Packaging Excludes

~~~xml
<warSourceExcludes>**/*.bak,**/*.tmp,**/.DS_Store</warSourceExcludes>
~~~

only filters files from `warSourceDirectory`. Meanwhile:

~~~xml
<packagingExcludes>**/*.map,**/*.bak</packagingExcludes>
~~~

filters the assembled archive contents. Both snippets are illustrative fragments; do not apply them if `.map` files are required by the project. Accidentally excluding `WEB-INF/lib` or `WEB-INF/classes` can cause WAR deployment failures. Excludes **do not replace proper secret handling**.

## 6. Tomcat and Jakarta Servlet Versions

| Container | API and Namespace | Minimum Java |
| --- | --- | --- |
| Tomcat 9 | Servlet 4.0, `javax.servlet.*` | Java 8 |
| Tomcat 10.1 | Jakarta Servlet 6.0, `jakarta.servlet.*` | Java 11 |
| Tomcat 11 | Jakarta Servlet 6.1, `jakarta.servlet.*` | Java 17 |

The example will use **JDK 17, Tomcat 10.1, and Jakarta Servlet API 6.0**:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

`provided` is necessary because the container supplies the Servlet API at runtime, while Maven only needs the API to compile/test. If you deploy a WAR importing `javax.servlet.http.HttpServlet` onto Tomcat 10.1 without migration, compatibility cannot be assumed. Migrating from `javax` to `jakarta` also affects libraries, frameworks, `web.xml`, and other filters/listeners.

## 7. Java 17 + Jakarta Servlet 6.0 + JUnit 5 Lab

### 7.1. Project Structure

~~~text
war-layout-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/dev/example/web/
    │   │   ├── GreetingService.java
    │   │   └── HelloServlet.java
    │   ├── resources/version.properties
    │   └── webapp/
    │       ├── index.html
    │       └── assets/site.css
    └── test/
        └── java/dev/example/web/GreetingServiceTest.java
~~~

Requires Maven 3.9.x, JDK 17+, and repository/mirror access to download plugins/dependencies. To test HTTP requests, Tomcat 10.1 is needed; simply building/inspecting the WAR does not require a container. The lab uses `@WebServlet` and **has no `web.xml`**.

### 7.2. Complete POM

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>war-layout-demo</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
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
                <version>3.14.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-war-plugin</artifactId>
                <version>3.5.0</version>
                <configuration>
                    <failOnMissingWebXml>false</failOnMissingWebXml>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This is a **traditional WAR** POM, not Spring Boot. The Servlet API is `provided`; Commons Lang is a compile/runtime dependency that must be in `WEB-INF/lib`; JUnit is test-only. `maven-war-plugin` is invoked automatically when `packaging=war` reaches `package`.

### 7.3. GreetingService.java

Create `src/main/java/dev/example/web/GreetingService.java`:

~~~java
package dev.example.web;

import org.apache.commons.lang3.StringUtils;

public final class GreetingService {
    private GreetingService() {
    }

    public static String greet(String name) {
        String normalized = StringUtils.isBlank(name)
                ? "world"
                : name.trim();
        return "Hello, " + normalized + "!";
    }
}
~~~

`StringUtils.isBlank` handles null/whitespace. `greet(null)` returns `Hello, world!` and `greet(" Maven ")` returns `Hello, Maven!`. Commons Lang is not part of the JDK; if the JAR is missing at runtime, it can cause a `NoClassDefFoundError`.

### 7.4. HelloServlet.java

Create `src/main/java/dev/example/web/HelloServlet.java`:

~~~java
package dev.example.web;

import java.io.IOException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet(name = "helloServlet", urlPatterns = "/hello")
public final class HelloServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        String name = request.getParameter("name");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().print(GreetingService.greet(name));
    }
}
~~~

`@WebServlet("/hello")` registers the URL **inside the context path**. `HttpServlet` comes from Servlet 6.0's `jakarta.servlet.*`. `PrintWriter.print` does not append a newline automatically. This is a `text/plain` lab; in real projects, add appropriate validation, output encoding/escaping, and security policies.

### 7.5. Static Files

`src/main/webapp/index.html`:

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Maven WAR Demo</title>
  <link rel="stylesheet" href="assets/site.css">
</head>
<body>
  <h1>Maven WAR Demo</h1>
  <p>Static HTML in the WAR web root.</p>
  <a href="hello?name=Maven">Call servlet</a>
</body>
</html>
~~~

`src/main/webapp/assets/site.css`:

~~~css
body {
    font-family: system-ui, sans-serif;
    margin: 2rem;
}
a {
    color: #175c9e;
}
~~~

Both files are copied into the **root of the WAR**. The link `hello?name=Maven` is a relative URL, so when opened under the `/war-layout-demo` context it calls `/war-layout-demo/hello?name=Maven`.

### 7.6. Classpath Properties

`src/main/resources/version.properties`:

~~~properties
app.name=war-layout-demo
app.version=1.0.0
~~~

Located at `WEB-INF/classes/version.properties` after packaging. The values are literal; there is no automatic Maven filtering if filtering has not been enabled for the resource root.

### 7.7. JUnit Test

`src/test/java/dev/example/web/GreetingServiceTest.java`:

~~~java
package dev.example.web;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
import org.junit.jupiter.api.Test;

class GreetingServiceTest {

    @Test
    void normalizesNames() {
        assertEquals("Hello, world!", GreetingService.greet(null));
        assertEquals("Hello, world!", GreetingService.greet("  "));
        assertEquals("Hello, Maven!", GreetingService.greet(" Maven "));
    }

    @Test
    void loadsVersionProperties() throws IOException {
        try (InputStream in = GreetingService.class.getClassLoader()
                .getResourceAsStream("version.properties")) {
            assertNotNull(in);
            Properties p = new Properties();
            p.load(in);
            assertEquals("war-layout-demo", p.getProperty("app.name"));
            assertEquals("1.0.0", p.getProperty("app.version"));
        }
    }
}
~~~

Surefire runs these two tests without needing Tomcat. They check business logic and classpath resources, **not proving that HTTP mapping works**. The properties file in the lab contains only ASCII values, which suits `Properties.load(InputStream)`.

### 7.8. Building and Inspecting the WAR

From `war-layout-demo`:

~~~bash
java -version
mvn -version
mvn -B -ntp clean package
~~~

When the build succeeds, the log typically contains:

~~~text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

These are the **values to look for**, not the entire Maven stdout. Output WAR:

~~~text
target/war-layout-demo-1.0.0.war
~~~

Inspect:

~~~bash
jar tf target/war-layout-demo-1.0.0.war
~~~

Expected entries:

~~~text
index.html
assets/site.css
WEB-INF/classes/dev/example/web/GreetingService.class
WEB-INF/classes/dev/example/web/HelloServlet.class
WEB-INF/classes/version.properties
WEB-INF/lib/commons-lang3-3.17.0.jar
META-INF/MANIFEST.MF
~~~

`META-INF/maven` and directory entries may also appear. **Not expected**:

~~~text
WEB-INF/lib/jakarta.servlet-api-6.0.0.jar
WEB-INF/lib/junit-jupiter-5.11.4.jar
WEB-INF/classes/dev/example/web/GreetingServiceTest.class
WEB-INF/web.xml
~~~

Because the Servlet API is `provided`, JUnit is `test`, test classes reside in test output, and the lab uses annotations instead of a descriptor. `StringUtils.class` resides inside the dependency JAR `WEB-INF/lib/commons-lang3-3.17.0.jar`, not as a loose class at the WAR root.

### 7.9. Deploying to Tomcat 10.1

Requires a Tomcat 10.1 installation and Java 17. On Linux/macOS with a valid `TOMCAT_HOME`:

~~~bash
cp target/war-layout-demo-1.0.0.war "$TOMCAT_HOME/webapps/war-layout-demo.war"
"$TOMCAT_HOME/bin/catalina.sh" run
~~~

If Tomcat is already running, use the existing deploy/redeploy procedure rather than starting a second instance on the same port. Do not do this directly on production without authorization.

Windows PowerShell (replace the Tomcat path with your actual installation path):

~~~powershell
$tomcat = 'C:\tools\apache-tomcat-10.1'
Copy-Item -LiteralPath 'target/war-layout-demo-1.0.0.war' -Destination (Join-Path $tomcat 'webapps\war-layout-demo.war')
& (Join-Path $tomcat 'bin\catalina.bat') run
~~~

With standard Tomcat Host settings, the WAR `war-layout-demo.war` under `webapps` is deployed at context `/war-layout-demo`. If the container/proxy uses a different context, adjust the URL accordingly.

After successful deployment:

~~~bash
curl -fsS "http://localhost:8080/war-layout-demo/hello?name=Maven"
~~~

**Exact HTTP body:**

~~~text
Hello, Maven!
~~~

When no query parameter is passed:

~~~bash
curl -fsS "http://localhost:8080/war-layout-demo/hello"
~~~

Body:

~~~text
Hello, world!
~~~

`PrintWriter.print` does not add a newline, so the terminal prompt may appear immediately after the body. The static page is typically accessed at `http://localhost:8080/war-layout-demo/index.html`.

A `BUILD SUCCESS` result does not prove the app can deploy on a container; this is why a separate HTTP smoke test is needed.

## 8. `web.xml`: An Alternative Way to Register Servlets

If you want to declare mappings via a descriptor, create `src/main/webapp/WEB-INF/web.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <servlet>
        <servlet-name>hello</servlet-name>
        <servlet-class>dev.example.web.HelloServlet</servlet-class>
    </servlet>

    <servlet-mapping>
        <servlet-name>hello</servlet-name>
        <url-pattern>/hello</url-pattern>
    </servlet-mapping>
</web-app>
~~~

**This is an alternative approach**, not a file from the original lab. If you switch to descriptor mapping, remove `@WebServlet` from the class so the same route is not registered twice. `metadata-complete="true"` in the descriptor can affect annotation scanning, so if a route returns 404 even though the class is packaged, check the registration mechanism.

Do not copy an old `javax.servlet`/Java EE descriptor and just change one number when deploying to Tomcat 10.1. The namespace/schema must also match Jakarta Servlet.

## 9. Adding `webResources`, Filtering, and Excludes

### 9.1. `webResources` Additional Sources

Suppose you have `src/main/branding/logo.svg` that needs to go to `assets/branding/logo.svg` in the WAR:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-war-plugin</artifactId>
    <version>3.5.0</version>
    <configuration>
        <webResources>
            <resource>
                <directory>src/main/branding</directory>
                <targetPath>assets/branding</targetPath>
                <filtering>false</filtering>
                <includes>
                    <include>**/*.svg</include>
                </includes>
            </resource>
        </webResources>
    </configuration>
</plugin>
~~~

This is a fragment **not present in the lab POM**; the actual file/folder must be created for output to appear. `webResources` is not `build/resources`: it places files relative to the WAR root or the specified `targetPath`.

If `targetPath=WEB-INF/config`, files are not automatically found by the classloader like `WEB-INF/classes/config/...`. To read them, use `ServletContext.getResourceAsStream` or an appropriate API.

### 9.2. Filtering

The WAR Plugin can filter text in `webResources` with `filtering=true`, or filter deployment descriptors with `filteringDeploymentDescriptors=true` (defaults to false). Example filtering only text:

~~~xml
<webResources>
    <resource>
        <directory>src/main/web-templates</directory>
        <targetPath>WEB-INF/templates</targetPath>
        <filtering>true</filtering>
        <includes>
            <include>**/*.txt</include>
        </includes>
    </resource>
</webResources>
~~~

Text filtering performs string substitution and does not parse every XML/YAML/JSON format. **Do not filter binary files** such as PNG, PDF, ZIP, fonts, or keystores because it can corrupt bytes. Use an unfiltered root or `nonFilteredFileExtensions`. Avoid filtering credentials into a release WAR.

### 9.3. WAR Overlay

A project can declare a WAR dependency:

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>shared-web-assets</artifactId>
    <version>1.0.0</version>
    <type>war</type>
</dependency>
~~~

The WAR Plugin can use a dependent WAR as an **overlay**, merging static files/JSPs/descriptors into the current WAR. The order of `overlays` and `dependentWarIncludes`/`dependentWarExcludes` matters when multiple sources share the same path. This snippet is only a fragment when a real source artifact exists, **not part of the runnable lab**. A WAR overlay is not equivalent to a dependency JAR packaged whole under `WEB-INF/lib`.

## 10. `war:exploded`, `war:inplace`, and Reusing Classes

| Goal | Purpose |
| --- | --- |
| `war:war` | Build the WAR archive |
| `war:exploded` | Assemble the webapp into an exploded directory |
| `war:inplace` | Assemble directly inside the source webapp directory; may modify the source tree |

After building:

~~~bash
mvn -B -ntp clean package
mvn -B -ntp org.apache.maven.plugins:maven-war-plugin:3.5.0:exploded
~~~

You can inspect `target/war-layout-demo-1.0.0` or the configured `webappDirectory`. `war:inplace` should not be used casually in CI due to the risk of writing files into `src/main/webapp`.

`archiveClasses` can put compiled project classes into a JAR inside `WEB-INF/lib`; `attachClasses` can generate an attached classes JAR. When business logic needs to be reused across multiple modules, it is usually better to extract an independent `jar` module and have the WAR depend on that JAR.

## 11. Spring Boot WAR: Differences from Traditional WAR

The parent context of this lesson is **WAR and Spring Boot**, so it is important to know:

- Plain Maven WAR Plugin creates a traditional WAR, without an embedded server launcher.
- A Spring Boot **deployable WAR** typically uses `<packaging>war</packaging>`, with the app extending `SpringBootServletInitializer` and overriding `configure`.
- When deploying to an external Tomcat, the embedded `spring-boot-starter-tomcat` is typically declared `provided` to avoid container conflicts.
- When the Spring Boot Maven Plugin **repackages** an executable WAR, the Boot loader/manifest makes `java -jar` work; provided libraries may be placed in `WEB-INF/lib-provided`.

The following Java snippet is illustrative only **within a Spring Boot project that already has the appropriate POM/dependencies**:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class DemoApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder builder) {
        return builder.sources(DemoApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(DemoApplication.class, args);
    }
}
~~~

Do not treat the Boot code above as standalone Java 17 if Spring Boot dependencies are missing. Do not arbitrarily add the Boot plugin to a plain Servlet lab POM. Spring WebFlux on Reactor Netty is also not a traditional Servlet WAR deployment by default.

## 12. Scopes, Transitive Dependencies, and Multi-Module Builds

| Maven Scope | Standard WAR |
| --- | --- |
| `compile` | Runtime dependency JAR placed in `WEB-INF/lib` |
| `runtime` | Runtime dependency JAR placed in `WEB-INF/lib` |
| `provided` | Compile/test; container is responsible for providing it |
| `test` | Unit tests; does not enter production WAR |
| `system` | Relies on a specific filesystem path; avoid for reproducible releases |
| `import` in dependencyManagement | BOM version management; not a runtime JAR |

Transitive dependencies `A → B` also matter. Inspect with:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

If the application needs B but B is excluded, the WAR may build but hit `NoClassDefFoundError` at runtime. Do not copy all of `~/.m2` into `WEB-INF/lib`; that easily causes test-library leaks and duplicate versions.

For multi-module builds:

~~~text
workspace/
├── pom.xml            parent/aggregator
├── domain/pom.xml     packaging=jar
└── web/pom.xml        packaging=war
~~~

`web` should declare `domain` as a dependency if it uses domain code. Maven reactor can build both, but **`<modules>` does not automatically create a dependency or inheritance**. `<parent>` establishes inheritance; dependencies must be declared with appropriate GAV coordinates.

Classloader conflicts can also occur when server common libraries and `WEB-INF/lib` contain incompatible versions. In particular, Servlet APIs are provided by the container; when facing `NoSuchMethodError`/`ClassCastException`, inspect the source JAR and classloader before changing scopes blindly.

## 13. Context Path and URL Mapping

If `war-layout-demo.war` is deployed in Tomcat `webapps/` with default Host settings, the context is typically `/war-layout-demo`. The servlet mapping `@WebServlet("/hello")` is a path **inside the context**.

~~~text
http://localhost:8080/war-layout-demo/hello?name=Maven
                      | context |    | route |
~~~

If calling `http://localhost:8080/hello` returns 404, the Servlet is not necessarily wrong; you may have omitted the context path. `ROOT.war`, context descriptors, virtual hosts, reverse proxies, and custom deployment policies can change the context. Do not change the annotation to `/war-layout-demo/hello` just to prepend the context, because the container already applies the context path.

Static `index.html` at the WAR root is usually at `/<context>/index.html`. JSPs under `WEB-INF/jsp` are typically only forwarded internally, not fetched directly via GET.

## 14. Common Errors

**1. WAR Plugin requires `web.xml`:** If the app is annotation-based, use `failOnMissingWebXml=false` and compatible Servlet API/plugin versions. Do not create an invalid XML descriptor just to get past the build.

**2. `java -jar app.war` does not run:** A traditional WAR requires a container; an executable Boot WAR requires Boot repackage and a valid launcher.

**3. HTTP 404:** Check context path, `@WebServlet`, `web.xml`, annotation scanning, Tomcat deploy status, and proxy.

**4. `NoClassDefFoundError: jakarta/servlet/http/HttpServlet`:** You may have deployed to the wrong Tomcat major version or mixed `javax` vs `jakarta`; check API compatibility.

**5. `NoClassDefFoundError: org/apache/commons/lang3/StringUtils`:** Missing Commons Lang in `WEB-INF/lib` or incorrect dependency scope/exclusion.

**6. HTTP 500:** Unit tests do not start Tomcat; read the Servlet stack trace in container logs, check for library conflicts, configuration, and initialization errors.

**7. Static assets 404:** Check `warSourceDirectory`, `warSourceExcludes`, `packagingExcludes`, WAR entries, and URL context.

**8. JUnit/test fixtures leak into the WAR:** Custom `webResources`/copy tasks may be pulling files from `src/test`/`target/test-classes` into the archive.

**9. Servlet API JAR ends up in `WEB-INF/lib`:** Scope should be `provided` when Tomcat supplies it; check overlays/custom packaging.

**10. Old descriptor schema:** Java EE `javax` and Jakarta Servlet `jakarta` are not equivalent; migrate namespaces/frameworks.

**11. WAR contains secrets:** Placing them under `WEB-INF` does not protect them. Halt release and handle the leak/rotate credentials according to procedure.

**12. WAR runs an old version:** Verify WAR hash/name/context, Tomcat instance, and redeploy status; do not delete production state arbitrarily.

**13. No `WEB-INF/lib`:** Can be valid if all dependencies are `provided`/`test`. In this lab, Commons Lang is `compile`, so its JAR must be present.

**14. Build differs on CI:** Pin Maven Wrapper, JDK/plugins, and profiles; inspect effective POM, dependency tree, and the actual WAR rather than relying only on `BUILD SUCCESS`.

## 15. Reproducible Debugging Workflow

1. Run `mvn -version`, `java -version`, and confirm Tomcat 10.1/Jakarta Servlet 6.0.
2. Export the effective POM of the specific WAR module:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom.xml
~~~

3. Inspect packaging, WAR Plugin, `warSourceDirectory`, `webResources`, scopes, exclusions, and active profiles.
4. Run `dependency:tree` to check the runtime dependency graph.
5. Run `mvn -B -ntp clean verify` on a clean build.
6. Run `jar tf target/war-layout-demo-1.0.0.war` and verify `WEB-INF/classes`, `lib`, and web root.
7. Deploy the final WAR to a compatible local/staging Tomcat.
8. `curl` the live endpoint and inspect status/body; check Tomcat logs on 404/500.
9. On CI, run a smoke test against the actual built WAR artifact, not only tests on the Maven classpath.
10. After making adjustments, rebuild the WAR/package and compare results; avoid relying on stale exploded output.

## 16. Pre-Release Checklist

- [ ] `packaging=war` and appropriate Maven WAR Plugin version.
- [ ] Java/classes, resources, and static web files placed in the proper source roots.
- [ ] `WEB-INF/classes` contains compiled classes and classpath resources.
- [ ] `WEB-INF/lib` contains required runtime JARs, with no JUnit or unnecessary `provided` Servlet APIs.
- [ ] Servlet registration via annotations/`web.xml`/framework is consistent.
- [ ] `failOnMissingWebXml` matches the application design.
- [ ] Tomcat/Java/Servlet API namespaces are compatible.
- [ ] Context path, Servlet URLs, and static asset URLs are correct.
- [ ] `webResources`/overlays/exclusions do not drop essential files.
- [ ] No binary files are filtered and no secrets are written into the WAR.
- [ ] `mvn clean verify` succeeded and `jar tf` verified the archive.
- [ ] HTTP smoke test ran against a compatible container.
- [ ] Traditional WAR is not confused with a Spring Boot executable WAR.
- [ ] Dependency/license/security/reproducibility policies are satisfied for release.

## 17. Review Questions

**A.** Where does `src/main/java/dev/example/web/HelloServlet.java` go in the WAR? **Answer:** `WEB-INF/classes/dev/example/web/HelloServlet.class` after compilation.

**B.** Where does `src/main/resources/version.properties` go? **Answer:** `WEB-INF/classes/version.properties`.

**C.** Where does `src/main/webapp/index.html` go? **Answer:** The web root of the WAR.

**D.** Why is the Servlet API declared `provided`? **Answer:** Tomcat provides it at runtime, while the project needs the API to compile.

**E.** Can a Servlet run without `web.xml`? **Answer:** Yes, if annotation/programmatic registration is valid and the plugin does not require a descriptor.

**F.** Which goal does `mvn package` invoke on a WAR project? **Answer:** `war:war` under standard lifecycle bindings.

**G.** Does Tomcat 10.1 support `javax.servlet` out of the box? **Answer:** Not like Tomcat 9; Jakarta Servlet-compatible code and dependencies are required.

**H.** Does `warSourceExcludes` exclude all dependency JARs in `WEB-INF/lib`? **Answer:** No; it only filters the webapp source directory.

**I.** Does passing unit tests prove HTTP `/hello` works? **Answer:** No; WAR deployment and an HTTP smoke test are required.

**J.** Where does `WEB-INF/lib-provided` in a Spring Boot WAR come from? **Answer:** Boot executable repackage/loader; a plain WAR Plugin does not create it.

**K.** Should secrets be placed in `WEB-INF/classes`? **Answer:** No; anyone with the WAR can extract it.

**L.** How does a WAR overlay differ from a JAR dependency? **Answer:** A dependent WAR can be merged as webapp files; a runtime JAR is placed whole under `WEB-INF/lib`.

## 18. Official Documentation

1. [Maven WAR Plugin — Introduction](https://maven.apache.org/plugins/maven-war-plugin/) — overview.
2. [Maven WAR Plugin 3.5.0 — war:war](https://maven.apache.org/plugins-archives/maven-war-plugin-3.5.0/war-mojo.html) — parameters and `package` phase.
3. [WAR Plugin — Usage](https://maven.apache.org/plugins/maven-war-plugin/usage.html) — war/exploded/inplace.
4. [WAR Plugin — Web Resources](https://maven.apache.org/components/plugins-archives/maven-war-plugin-3.5.0/examples/adding-filtering-webresources.html) — resource filtering and `targetPath`.
5. [WAR Plugin — Overlays](https://maven.apache.org/plugins-archives/maven-war-plugin-3.5.0/overlays.html) — WAR dependency merging.
6. [WAR Plugin — FAQ](https://maven.apache.org/components/plugins-archives/maven-war-plugin-3.5.0/faq.html) — `web.xml`, packaging classes.
7. [Maven Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — lifecycle bindings.
8. [Maven Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout.html) — `src/main/webapp`.
9. [Jakarta Servlet 6.0](https://jakarta.ee/specifications/servlet/6.0/) — API/schema.
10. [Tomcat Version Matrix](https://tomcat.apache.org/whichversion) — JDK/Servlet versions.
11. [Tomcat Migration 10.1](https://tomcat.apache.org/migration-10.1.html) — Jakarta API compatibility.
12. [Tomcat Manager Deployment](https://tomcat.apache.org/tomcat-10.1-doc/html-manager-howto.html) — WAR naming/context.
13. [Spring Boot Traditional Deployment](https://docs.spring.io/spring-boot/how-to/deployment/traditional-deployment.html) — initializer/provided.
14. [Spring Boot Maven Plugin Packaging](https://docs.spring.io/spring-boot/maven-plugin/packaging.html) — executable WAR/lib-provided.
