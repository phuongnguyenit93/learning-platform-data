# Packaging and Deploying a Minimal Servlet Application

A Servlet application can only run inside a compatible servlet container. Apache Tomcat handles receiving HTTP requests, matching a Servlet by URL mapping, managing the Servlet lifecycle, and returning the HTTP response. To verify this flow, we will build a small Java application, package it as a WAR file, and deploy it to Tomcat.

This lab follows a complete workflow: preparing a Maven project, declaring the right Servlet API version, writing a Servlet and an HTML page, building the WAR, deploying, sending test requests, reading logs, and undeploying the application. The examples use Tomcat 10.1 with Jakarta Servlet 6.0. This is a suitable combination for learning modern Servlet deployment on Tomcat.

## 1. Lab Objectives and Environment

Upon completion, you will be able to:

- Explain the roles of a WAR file and a servlet container in deploying Java web applications.
- Create a Servlet using the @WebServlet annotation and handle HTTP GET requests.
- Declare the Servlet API as a container-provided dependency.
- Package a Maven project into a WAR and inspect the artifact contents.
- Deploy a WAR to Tomcat, determine the context path, and test the endpoint.
- Diagnose deployment issues using logs and HTTP status codes.

Environment used in this lab:

| Component | Choice |
|---|---|
| JDK | JDK 11 or later |
| Build tool | Apache Maven 3.8 or later |
| Servlet container | Apache Tomcat 10.1.x |
| Servlet API | Jakarta Servlet 6.0 |
| Artifact | WAR |
| HTTP endpoint | /hello |

Tomcat 10.1 requires Java 11 or later and implements Jakarta Servlet 6.0. Verify your actual JDK and Tomcat versions before starting:

~~~bash
java -version
mvn -version
$CATALINA_HOME/bin/catalina.sh version
~~~

On Windows, the command to check Tomcat is:

~~~powershell
& "$env:CATALINA_HOME\bin\catalina.bat" version
~~~

Linux/macOS examples use catalina.sh; Windows examples use catalina.bat. Set the CATALINA_HOME variable to point to the Tomcat installation directory. If you are using a separate CATALINA_BASE, the instance's configuration, applications, and logs directories live under CATALINA_BASE.

**API compatibility note:** Tomcat 9 uses the Servlet API under the javax.servlet namespace; Tomcat 10 and later switched to the jakarta.servlet namespace. You cannot compile an application against jakarta.servlet and deploy it directly to Tomcat 9. If your project must target Tomcat 9, use javax.servlet:javax.servlet-api:4.0.1 and change source imports to javax.servlet.*. Do not mix both namespaces in the same application.

## 2. Creating the Maven Project Structure

Create a project directory named minimal-servlet with this layout:

~~~text
minimal-servlet/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── vn/
        │       └── example/
        │           └── HelloServlet.java
        └── webapp/
            └── index.html
~~~

Maven uses src/main/java for Java source code and src/main/webapp for web content. When built with war packaging, Maven assembles these parts into a web application archive structured for Tomcat.

Create pom.xml:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>minimal-servlet</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <properties>
        <maven.compiler.release>11</maven.compiler.release>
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
        <finalName>minimal-servlet</finalName>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>11</release>
                </configuration>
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

Key configuration details to understand:

- packaging=war tells Maven to produce a web application archive instead of a standard JAR.
- jakarta.servlet-api provides types such as HttpServlet, HttpServletRequest, and HttpServletResponse for compiling the source code.
- scope=provided indicates that this dependency is already supplied by the runtime environment. Tomcat provides the Servlet API, so the application should not bundle its own copy of the Servlet API inside WEB-INF/lib.
- maven.compiler.release=11 constrains bytecode and Java API usage to Java 11.
- failOnMissingWebXml=false allows the project to omit web.xml because the Servlet is declared using an annotation.

The WAR filename is fixed to minimal-servlet.war via finalName. When deployed into the webapps directory, Tomcat typically uses the filename as the context path, meaning the application URL starts with /minimal-servlet.

## 3. Writing a Servlet to Handle HTTP GET

Create src/main/java/vn/example/HelloServlet.java:

~~~java
package vn.example;

import java.io.IOException;
import java.io.PrintWriter;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet(name = "HelloServlet", urlPatterns = "/hello")
public class HelloServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        response.setContentType("text/plain;charset=UTF-8");

        String name = request.getParameter("name");
        if (name == null || name.isBlank()) {
            name = "Tomcat";
        }

        PrintWriter writer = response.getWriter();
        writer.println("Hello, " + name + "!");
        writer.println("Servlet container: Apache Tomcat");
    }
}
~~~

The HelloServlet class extends HttpServlet. The @WebServlet annotation registers the Servlet with the container and maps the /hello URL within the application scope. When a GET request arrives at this URL, Tomcat invokes doGet().

The method receives two objects created and passed by the container:

- HttpServletRequest holds request details such as parameters, headers, method, and URI.
- HttpServletResponse lets you set the status, headers, content type, and response body.

The application reads the name parameter; if absent, it uses a default value. The response sets the content type to text/plain with UTF-8 charset before obtaining the writer to output content.

A Servlet instance is typically created once by the container and serves many requests. Concurrent requests can enter the same instance on different threads. Therefore, do not store request-specific data in mutable fields on the Servlet. Keep request data in local variables or a storage scope with an appropriate lifecycle.

## 4. Creating a Web Page to Call the Servlet

Create src/main/webapp/index.html:

~~~html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Minimal Servlet Application</title>
</head>
<body>
    <h1>Minimal Servlet Application</h1>
    <p>Tomcat is serving the application's static content.</p>
    <p><a href="hello?name=Servlet">Call HelloServlet</a></p>
</body>
</html>
~~~

When a user opens the application's home page, Tomcat returns the static index.html content. The relative path hello?name=Servlet is resolved by the browser within the current context path and invokes the Servlet.

This application uses annotations for mappings, so a manual web.xml is unnecessary. In larger projects, you can use a deployment descriptor to declare Servlets, filters, listeners, security constraints, or other settings. When migrating a mapping from an annotation to web.xml, verify that you do not create duplicate or conflicting configurations.

## 5. Building and Inspecting the WAR

Open a terminal in the minimal-servlet root directory and run:

~~~bash
mvn clean package
~~~

If the build succeeds, Maven creates:

~~~text
target/
└── minimal-servlet.war
~~~

Inspect the WAR structure:

~~~bash
jar tf target/minimal-servlet.war
~~~

In the output list, you should see entries similar to:

~~~text
index.html
WEB-INF/classes/vn/example/HelloServlet.class
~~~

Because this project does not declare web.xml, the WAR may omit WEB-INF/web.xml. Modern Servlet APIs support annotation scanning, so Tomcat still detects the @WebServlet mapping. If a project requires a deployment descriptor, create src/main/webapp/WEB-INF/web.xml and manage mappings there according to project standards.

Verify the following points before deploying:

1. The WAR file exists and its size is greater than 0.
2. HelloServlet.class is located under the right package inside WEB-INF/classes.
3. index.html is located at the root of the WAR.
4. The Servlet API is not packaged as an application library inside WEB-INF/lib.
5. The build has no compilation errors or API compatibility warnings that need attention.

If you need a checksum to track the artifact, run:

~~~bash
sha256sum target/minimal-servlet.war
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ".\target\minimal-servlet.war"
~~~

Checksums help uniquely identify the deployed WAR file. If two environments are supposed to run the same build, the checksum is one of the simplest pieces of evidence to compare.

## 6. Deploying the Application to Tomcat

### 6.1. Deploying via the webapps Directory

This is a simple deployment method suitable for lab environments. Tomcat monitors the Host's application base directory, typically webapps. Placing a WAR in this directory allows Tomcat to deploy the application automatically according to Host settings.

First, make sure you target the right Tomcat instance. If CATALINA_BASE is unset, Tomcat defaults to using CATALINA_HOME as its base. If a separate CATALINA_BASE is configured, place the WAR in that base's webapps directory.

A separate CATALINA_BASE must be initialized with a valid Tomcat configuration, especially the conf directory and server.xml. Do not point this variable to an empty directory and expect Tomcat to pull all configuration automatically from CATALINA_HOME.

Linux/macOS example:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat-10.1
# If using a separate base, set CATALINA_BASE before running commands.
# export CATALINA_BASE=/opt/tomcat-instances/lab

"$CATALINA_HOME/bin/catalina.sh" configtest

if [ -n "${CATALINA_BASE:-}" ]; then
    WEBAPPS_DIR="$CATALINA_BASE/webapps"
else
    WEBAPPS_DIR="$CATALINA_HOME/webapps"
fi

mkdir -p "$WEBAPPS_DIR"
cp target/minimal-servlet.war "$WEBAPPS_DIR/minimal-servlet.war"

"$CATALINA_HOME/bin/catalina.sh" run
~~~

The configtest command checks configuration readability before startup. The run command starts Tomcat in the foreground so you can watch logs directly in the terminal. Open another terminal to send test requests. Use Ctrl+C in the terminal running Tomcat to stop the instance during the lab.

On Windows PowerShell, you can deploy with:

~~~powershell
$webapps = if ($env:CATALINA_BASE) {
    Join-Path $env:CATALINA_BASE "webapps"
} else {
    Join-Path $env:CATALINA_HOME "webapps"
}

New-Item -ItemType Directory -Force -Path $webapps | Out-Null
Copy-Item -LiteralPath ".\target\minimal-servlet.war" -Destination (Join-Path $webapps "minimal-servlet.war")

& "$env:CATALINA_HOME\bin\catalina.bat" configtest
& "$env:CATALINA_HOME\bin\catalina.bat" run
~~~

If Tomcat runs as a Windows Service, starting and stopping the service depends on how it was installed. Deploy the WAR into the service's actual CATALINA_BASE and check that instance's logs.

With default settings, Tomcat automatically unpacks the WAR into webapps/minimal-servlet. The unpackWARs attribute in the Host configuration controls WAR unpacking; autoDeploy governs detecting and deploying applications while Tomcat is running. Actual behavior depends on the instance configuration.

### 6.2. Determining the Context Path

The context path is normally derived from the WAR filename:

| Artifact Name | Context Path | Home Page URL |
|---|---|---|
| minimal-servlet.war | /minimal-servlet | /minimal-servlet/ |
| ROOT.war | / | / |
| customer-portal.war | /customer-portal | /customer-portal/ |

With the current WAR, the full default local URLs are:

~~~text
http://localhost:8080/minimal-servlet/
http://localhost:8080/minimal-servlet/hello
~~~

If Tomcat listens on another port, replace 8080 with the actual Connector port. If the application is deployed under a custom context path via a Context descriptor, use the configured context path rather than inferring it from the WAR name.

### 6.3. Deploying via Tomcat Manager

Tomcat Manager can deploy WARs via a web UI or an administrative endpoint. This is convenient for development and controlled testing environments.

Before using Manager, configure an account and appropriate role in conf/tomcat-users.xml of the target Tomcat instance. Grant only the role needed for the operation; do not use a full-privilege administrative account for routine application deployments. Manager should not be exposed publicly on the Internet. Restrict source IP addresses, use HTTPS over the network, and protect credentials.

In automated environments, you can use Manager's scripted interface with an account holding the manager-script role. Do not store usernames/passwords in source code or CI logs; use the pipeline's secret store. If environment policy prohibits Manager, deploy through your release pipeline or managed application directory.

## 7. Verifying the Deployed Application

Send a request to the home page:

~~~bash
curl -i http://localhost:8080/minimal-servlet/
~~~

The expected result is HTTP 200 and HTML content titled "Minimal Servlet Application". Next, call the Servlet:

~~~bash
curl -i "http://localhost:8080/minimal-servlet/hello"
~~~

Expected response:

~~~text
HTTP/1.1 200
Content-Type: text/plain;charset=UTF-8

Hello, Tomcat!
Servlet container: Apache Tomcat
~~~

Try passing a query parameter:

~~~bash
curl -i "http://localhost:8080/minimal-servlet/hello?name=Lan"
~~~

Expected body:

~~~text
Hello, Lan!
Servlet container: Apache Tomcat
~~~

You can also test directly in a browser by opening the home page and clicking the link to call the Servlet. If the home page works but the /hello endpoint returns 404, check the annotation mapping and deployment logs. If both URLs return 404, verify the context path, WAR filename, and target Tomcat instance.

Do not rely solely on HTTP 200 to conclude the application is production-ready. This lab only verifies a basic HTTP GET flow. Real-world applications also need testing for data persistence, sessions, authentication, authorization, TLS, downstream connections, and behavior under load.

## 8. Understanding the Request Flow and Servlet Lifecycle

When a request arrives at Tomcat, the high-level processing flow is as follows:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat Connector
    participant H as Host / Context
    participant S as HelloServlet
    C->>T: HTTP GET /minimal-servlet/hello
    T->>H: Route request to web application
    H->>S: Match Servlet mapping /hello
    S->>S: doGet(request, response)
    S-->>H: Write response content
    H-->>T: Complete response
    T-->>C: HTTP 200 + response body
~~~

The servlet container manages the Servlet lifecycle:

1. **Loading and instantiation:** the container loads the Servlet class and creates an instance as needed according to loading configuration.
2. **Initialization:** the container calls init() once for the instance before serving requests.
3. **Request handling:** the container calls service(); for HttpServlet, this dispatches by HTTP method to doGet(), doPost(), and corresponding methods.
4. **Destruction:** when the application is undeployed or the container stops, the container calls destroy() so the Servlet can release resources.

In the example, we only override doGet(); instance management is still handled by Tomcat. Do not spawn threads to process requests without a clear requirement and proper lifecycle management. Do not close container-managed resources. For database connections or shared resources, use an appropriate pooling/JNDI mechanism and release borrowed resources according to contract.

## 9. Reading Logs When Deployment Fails

When a WAR is deployed, Tomcat logs startup and deployment details. Logs are typically located under:

~~~text
$CATALINA_BASE/logs/
~~~

Common files include catalina.out on Unix environments when startup redirects stdout/stderr to a file, daily rotating logs, and application logs. Exact filenames depend on the logging configuration and how Tomcat is launched.

When investigating, inspect the logs of the right instance and the right time window:

- Startup logs to confirm Tomcat uses the expected JDK, ports, and configuration.
- Host/Context logs to see whether the WAR was detected and deployed cleanly.
- Application logs to find exceptions thrown during initialization or request handling.
- Access logs, if enabled, to confirm requests reached Tomcat along with URLs and HTTP statuses.

The following table summarizes common errors:

| Symptom | Possible Cause | What to Check |
|---|---|---|
| HTTP 404 on every application URL | WAR not deployed, wrong name/context path, or wrong instance targeted | Check webapps directory, deployment logs, port, and CATALINA_BASE |
| Home page returns 200 but /hello returns 404 | Wrong urlPatterns, annotation not scanned, or class missing from WAR | Check @WebServlet, WEB-INF/classes structure, and startup logs |
| HTTP 500 | Exception in Servlet or application initialization error | Read stack traces in logs at the request timestamp |
| NoClassDefFoundError: jakarta/servlet/... | Application deployed to a container lacking the matching Jakarta Servlet API or misconfigured classloader | Check Tomcat version and API namespace |
| ClassNotFoundException: javax.servlet... | Application uses javax.servlet API on an incompatible runtime or missing compile dependency | Check whether target is Tomcat 9 or Tomcat 10+ and verify dependencies |
| UnsupportedClassVersionError | Bytecode compiled with a newer Java version than the JRE running Tomcat | Compare maven.compiler.release with java -version of the Tomcat process |
| Tomcat fails to start | Port already in use, invalid XML config, missing permissions, or incompatible JDK | Run configtest, check logs and directory permissions |
| WAR is not unpacked or deployed | Write permissions, disk space, corrupted WAR, or Host configuration | Check checksum, webapps permissions, deployment logs, and unpackWARs |

A critical pitfall is running Maven with one JDK while the Tomcat service runs on another JDK. Running java -version in a terminal only reflects Java on that terminal's PATH. To identify the Java runtime Tomcat actually uses, check the startup log, process command line, or run the version command within the actual service/container environment.

## 10. Updating the Application and Rolling Back

When modifying the Servlet, rebuild the WAR and record the new artifact's checksum. In a lab environment, you can stop Tomcat, replace the WAR, and start Tomcat again to keep deployment deterministic:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" stop
cp target/minimal-servlet.war "$CATALINA_HOME/webapps/minimal-servlet.war"
"$CATALINA_HOME/bin/catalina.sh" start
~~~

The example assumes the default CATALINA_BASE equals CATALINA_HOME. If using a separate base, change the destination path to $CATALINA_BASE/webapps. In live environments, follow your system's release procedure to avoid swapping files while requests are in flight or losing persistent state.

Before replacing an artifact, save the current WAR and its checksum. If the new release fails, stop or undeploy the new version per procedure, restore the saved WAR, redeploy, and verify endpoints. Each release should carry a version or build identifier so logs, manifests, and artifacts can be correlated.

Do not edit class files directly inside an unpacked WAR directory to fix bugs. Such changes are untracked outside the artifact, can be overwritten on redeploy, and make environments non-reproducible. Fix the source code, rebuild the WAR, and release a new artifact.

## 11. Removing the Application After the Lab

Stop Tomcat if the instance is dedicated to this lab. If Tomcat also serves other applications, undeploy only the minimal-servlet application using the appropriate procedure.

In a lab environment using the webapps directory, you can stop Tomcat and delete the WAR and unpacked directory:

~~~bash
rm -f "$CATALINA_HOME/webapps/minimal-servlet.war"
rm -rf "$CATALINA_HOME/webapps/minimal-servlet"
~~~

If using a separate CATALINA_BASE, change the paths to that base's webapps directory. Remove only the lab application; do not delete the entire webapps folder or data directories of a shared instance.

## 12. Extension Exercises and Completion Criteria

After completing the basic GET flow, you can extend the lab in these directions:

- Add doPost() to accept form data and inspect how the Servlet handles HTTP methods.
- Add a second Servlet with another URL mapping to observe how Tomcat routes requests.
- Add a filter to log request processing time and a correlation ID.
- Declare a listener to observe web application initialization and destruction events.
- Build a new WAR version, record its checksum, deploy it, and perform a rollback to verify the release process.
- Try deploying the same application on Tomcat 9 after switching the API to javax.servlet, and compare the differences against Tomcat 10.1.

Completion checklist:

- [ ] JDK, Maven, and Tomcat versions have been verified.
- [ ] The Maven project declares packaging=war and the Servlet API with the right namespace.
- [ ] HelloServlet compiles cleanly and maps /hello.
- [ ] The WAR contains the HTML page and Servlet class in the right layout.
- [ ] The Servlet API is declared with provided scope.
- [ ] Tomcat deploys the WAR at the expected context path.
- [ ] Requests to the home page and Servlet endpoint return expected results.
- [ ] You know how to read logs and recognize 404, 500, and Java/API compatibility errors.
- [ ] You know how to replace artifacts, verify versions, and roll back in a lab environment.

Through this lab, you have walked through the basic lifecycle of a Servlet application: writing source code, declaring the API, packaging a WAR, deploying to Tomcat, receiving HTTP requests, and returning responses. This provides the foundation for learning Context configuration, Filters, Listeners, sessions, JNDI, security, and operating Tomcat applications in production.
