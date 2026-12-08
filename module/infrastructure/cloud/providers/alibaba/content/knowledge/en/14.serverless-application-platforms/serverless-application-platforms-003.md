# Java Runtime, Custom Runtime, and Function Packaging on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** module, learners practice building and operating applications on Alibaba Cloud: account and RAM governance, VPC/ECS/OSS, databases, containers, serverless, event integration, security, monitoring, and cost control. This lesson in the **Serverless and Application Platforms** chapter shows how to package and deploy **Java** code to **Alibaba Cloud Function Compute (FC)** without confusing **built-in Java runtime**, **custom runtime**, and **custom container**.

A learning platform needs two different capabilities:

- When a submission file is uploaded to OSS, a **Java event function** reads metadata, verifies details, and records processing status. This workload fits the **built-in Java runtime**, rather than maintaining an HTTP server.
- A Spring Boot API returns student profile status and provides internal endpoints for the frontend. This workload fits **web function + custom runtime** or **custom container**, because Spring Boot is an HTTP server with its own lifecycle and dependencies.

**Core principle:** choose the **function type** first (Event, Web, Task…), then the **runtime environment**, and only then decide on the **artifact format** (JAR, ZIP, layer, or container image). Do not take a Spring Boot executable JAR and expect a built-in Java event handler to magically run the HTTP application, or drop a JAR containing `StreamRequestHandler` into a custom runtime without starting an HTTP server.

> **Version scope:** per Function Compute documentation updated in 2026, **built-in Java runtimes are listed for Java 8 and Java 11 (Linux x86_64)**. If a project requires **Java 17/21** or other JDK versions not in the active Region's built-in list, choose a **custom runtime with a compatible JRE/JDK provided via code package/layer**, or a **custom container**. Do not assume Spring Boot 3 (which requires Java 17+) runs on built-in Java 11.

## 1. Learning Objectives

After this lesson, you can:

1. Describe the three layers **function type → runtime → code artifact** in Function Compute 3.0.
2. Explain when to use **built-in Java 8/11**, **custom runtime running HTTP**, or **custom container image**.
3. Write Java handlers using `StreamRequestHandler` or `PojoRequestHandler<I,O>`; configure `package.Class::method` accurately.
4. Build a **Maven JAR with dependencies** and deploy a built-in event function via JAR/ZIP; distinguish regular JAR, shaded JAR, and Spring Boot executable JAR.
5. Configure **custom runtime startup command**, `/code/bootstrap`, `/code`, port **9000**, and HTTP listener `0.0.0.0`.
6. Package a Spring Boot Web Function using **ZIP + suitable runtime**, or **Dockerfile + ACR + custom container**.
7. Use **layers** to reuse dependencies/JRE and handle `CLASSPATH` properly in custom runtimes.
8. Control IAM/RAM execution roles, env vars, secrets, VPC/OSS/RDS connectivity, and temporary files.
9. Analyze **cold starts**, instance reuse, concurrency, timeouts, memory/CPU, monitoring, and cost.
10. Test packages with build/content-listing commands, test functions, and HTTP endpoints; troubleshoot handler, classpath, port, and permission errors.
11. Propose a versioned build/release pipeline with dependency security checks, rollback, and lab resource cleanup.

## 2. Three Decision Layers When Deploying Serverless Java

### 2.1. Function Type: How Is the Function Invoked?

Per current **Function Compute 3.0** documentation, FC offers several function types. The relevant ones for Java:

| Function type | Invocation model | Java scenario | Recommended runtime per FC |
| --- | --- | --- | --- |
| **Event Function** | OSS, MQ, SLS events or event payloads | Post-upload metadata scan, JSON processing, short tasks | **Built-in Runtime** |
| **Web Function** | HTTP request/response | Spring Boot API, BFF, website, REST service | **Custom Runtime** |
| **Task Function** | Async tasks with service-managed stage status | Media processing, ETL, scheduled/long-running tasks as supported | **Built-in Runtime** |
| **GPU Function** | Requires GPU compute | Model inference in container | **Custom Container** |
| **Sandbox Function** | Interactive session-preserving environment | Code execution/browser automation within permitted environments | **Custom Container** |

**Function type** and **runtime** are not the same concept. For instance, a Web Function can run a Java app on a custom runtime or custom container; a built-in Java Event Function runs a handler from a JAR and does not necessarily have an HTTP listener.

### 2.2. Runtime Environment: Who Runs the Program?

~~~mermaid
flowchart TB
  FC["Function Compute 3.0"]
  FC --> BI["Built-in Java Runtime"]
  FC --> CU["Custom Runtime"]
  FC --> CC["Custom Container"]
  BI --> HAND["JAR/ZIP: fc-java-core handler\nFC provides Java 8/11 JVM"]
  CU --> HTTP["ZIP: HTTP server + startup\nJava/JRE from env or layer/code"]
  CC --> IMG["ACR image: OS/JRE + app\nENTRYPOINT/CMD and HTTP listener"]
  HAND --> EVT["Event/Task processing"]
  HTTP --> WEB["Spring Boot Web API"]
  IMG --> WEB
~~~

| Characteristic | Built-in Java | Custom Runtime | Custom Container |
| --- | --- | --- | --- |
| How it starts | FC invokes Java **handler** | FC starts **HTTP server** via startup command/bootstrap | FC runs **container image** with entrypoint/command |
| JVM runtime | FC provides **Java 8/11** per 2026 support list | Must ensure desired Java **actually exists** | Self-managed JRE/JDK inside image |
| Artifact | JAR/ZIP containing classes and dependencies | ZIP with server artifact and startup file/runtime | OCI/Docker image in **Alibaba Cloud Container Registry (ACR)** |
| Needs `fc-java-core`? | **Yes** for Java handler | Not required for Spring Boot HTTP server | Not required for HTTP server |
| Needs listening port? | No for standard event handlers | **Yes** | **Yes** |
| Startup control | Handler `package.Class::method` | `customRuntimeConfig.command/args` or `/code/bootstrap` | Dockerfile `ENTRYPOINT/CMD` or FC startup config |
| Size/startup speed | Compact if code is light | Can be larger; starts JVM/web framework | Adds image pull; optimize image/layers |
| Java 17+ support | **Do not assume supported** | Yes, if supplying compatible JVM yourself | Yes, by choosing an appropriate base image |
| Environment control | Lower, simpler | Moderate | Highest; must maintain image/OS |

**Common confusion:** "custom runtime" does not mean "custom container." **Custom runtime** uses a **code package**, whereas **custom container** uses an **image from ACR**. Both require an HTTP server compatible with FC's invocation protocol when serving a Web Function.

### 2.3. Cold Start and Instance Reuse

When no pre-warmed environment is available, FC must prepare a sandbox, download the artifact/image, and initialize the JVM and framework before the first invocation. This is a **cold start**. Subsequent calls may reuse a **warm** instance, though there is no guarantee consecutive invocations hit the same instance.

- **Static variables, connection pools, and JIT caches** can persist across calls within one instance, reducing init overhead.
- State in **RAM or local filesystem** of an instance **is not durable storage** and must not be used as the sole source of business truth.
- FC can freeze/reclaim an instance after an invocation; **background threads** are not guaranteed to continue running once a response is returned.
- Java/Spring Boot typically has longer cold starts than lightweight handlers; measure `init duration`, `execution duration`, and p95/p99 latency.

## 3. Built-In Java Runtime: Configuration and Handler Contract

### 3.1. Versions and Limitations

Per Alibaba Cloud's **Java Runtime** page (updated **2026-06-04**), built-in Java supports:

| Java version | Operating system | Architecture | Notes |
| --- | --- | --- | --- |
| **Java 8** | Linux | x86_64 | For compatible legacy code; plan upgrades and security reviews |
| **Java 11** | Linux | x86_64 | Current built-in option for Java 11-compatible handler code |

**Do not assume Java 17/21 is built-in just because your laptop has a newer JDK.** Compiling for Java 17 and running on built-in Java 11 throws `UnsupportedClassVersionError`. Even with the same source code, compile with **`--release 11`** or a compatible target.

Built-in Java has no compiler at runtime. You must **pre-compile and upload the artifact**; Java code cannot be edited and compiled directly in the Console like scripting languages.

### 3.2. Handler Name and Interfaces

The handler takes the form:

~~~text
<package>.<ClassName>::<methodName>

Example:
com.learning.fc.SubmissionHandler::handleRequest
~~~

Interfaces provided by `com.aliyun.fc.runtime:fc-java-core`:

| Interface | Input/Output | When to use |
| --- | --- | --- |
| `StreamRequestHandler` | `InputStream` and `OutputStream` | Need raw event bytes, variable payloads, or custom parsing |
| `PojoRequestHandler<I, O>` | Java POJOs mapped from JSON | Well-defined schema serialized to/from JSON |

The handler also receives `com.aliyun.fc.runtime.Context`, containing invocation/runtime details and temporary credentials for the execution role. **Never put credentials in outputs or logs**; SDKs provide mechanisms to pull credentials from the runtime/role when calling other services.

**A Java handler does not require `public static void main(String[] args)`.** FC calls the configured method directly, unlike running Spring Boot via `java -jar`.

### 3.3. `StreamRequestHandler` Example for Submission Events

Example processing a small event payload. To illustrate the contract without depending on Jackson, the handler caps input at **64 KiB**, reads bytes, and returns simple JSON. In a real application, parse the OSS/SMQ event per its selected schema and fetch objects via the SDK:

~~~java
package com.learning.fc;

import com.aliyun.fc.runtime.Context;
import com.aliyun.fc.runtime.StreamRequestHandler;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

public class SubmissionHandler implements StreamRequestHandler {
    private static final int MAX_BYTES = 64 * 1024;

    @Override
    public void handleRequest(
            InputStream input,
            OutputStream output,
            Context context
    ) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        byte[] block = new byte[4096];
        int n;
        int total = 0;
        while ((n = input.read(block)) != -1) {
            total += n;
            if (total > MAX_BYTES) {
                throw new IOException("Event payload exceeds lab limit");
            }
            buffer.write(block, 0, n);
        }

        // Lab only verifies event receipt; does NOT assert file was scanned.
        String response = "{\"ok\":true,\"eventBytes\":" + total + "}";
        output.write(response.getBytes(StandardCharsets.UTF_8));
        output.flush();
    }
}
~~~

**Explanation:**

- `InputStream` holds the invocation payload, **not automatically the full bytes of an OSS object**.
- `MAX_BYTES` is a limit **set by this example**, not an official FC quota; follow service quotas for the actual invocation type and upload model.
- When handling multi-MB objects, pass only **bucket/key/version** in the event and stream the object from storage within size and deadline limits.
- In production, do not simply return `ok:true` after counting bytes; validate schemas, deduplicate, handle errors, and confirm success only once durable state is committed.

### 3.4. `PojoRequestHandler` Example with Schema-Defined JSON

~~~java
package com.learning.fc;

import com.aliyun.fc.runtime.Context;
import com.aliyun.fc.runtime.PojoRequestHandler;

public class GreetingHandler
        implements PojoRequestHandler<GreetingHandler.Request,
                                      GreetingHandler.Response> {

    public static class Request {
        private String name;

        public Request() {}
        public String getName() { return name; }
        public void setName(String name) { this.name = name; }
    }

    public static class Response {
        private String message;

        public Response() {}
        public Response(String message) { this.message = message; }
        public String getMessage() { return message; }
        public void setMessage(String message) { this.message = message; }
    }

    @Override
    public Response handleRequest(Request request, Context context) {
        String name = request == null || request.getName() == null
                ? "visitor" : request.getName();
        return new Response("Xin chào, " + name);
    }
}
~~~

Test JSON event:

~~~json
{"name":"Alibaba Cloud"}
~~~

Handler for the class above: `com.learning.fc.GreetingHandler::handleRequest`. POJOs must have constructors and getters/setters compatible with the serializer supported by the runtime. For unstructured data or very large events, use a stream handler with an appropriate parser.

## 4. Packaging Java Built-In Runtime with Maven

### 4.1. Project Structure

~~~text
learning-fc-handler/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── learning/
                    └── fc/
                        ├── SubmissionHandler.java
                        └── GreetingHandler.java
~~~

You do not have to deploy both handlers in one function. You can package them into one artifact and create separate functions pointing to their respective handlers; each function has its own IAM, memory, timeout, and event trigger.

### 4.2. Minimal `pom.xml` Using Maven Shade

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>
    <groupId>com.learning</groupId>
    <artifactId>learning-fc-handler</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>11</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.aliyun.fc.runtime</groupId>
            <artifactId>fc-java-core</artifactId>
            <version>1.4.1</version>
        </dependency>
        <!-- Optional when handling built-in event classes:
             com.aliyun.fc.runtime:fc-java-event:1.2.0
             Verify current artifact/version before adding. -->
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
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.2.1</version>
                <executions>
                    <execution>
                        <phase>package</phase>
                        <goals>
                            <goal>shade</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`fc-java-core:1.4.1` and **maven-shade-plugin** are the values listed in FC documentation updated in 2026; in production, check security advisories and use project-approved versions.

**Why Shade?** A default regular JAR mostly holds **project classes**; libraries not present in the runtime will be missing, causing `NoClassDefFoundError`. A **shaded/fat JAR** bundles code and required dependencies into one artifact so built-in Java FC finds them on the classpath. Projects with signed JARs, service loaders, duplicate resources, or native libraries require explicit merge/filter rules rather than blindly adding Shade and assuming every framework works.

### 4.3. Building, Inspecting the Artifact, and Wiring the Handler

In the project directory **created by the learner on a dev/CI machine**:

~~~bash
java -version
mvn -version

# Use a JDK toolchain compatible with --release 11.
mvn clean verify

# Verify handler classes and dependencies are inside the artifact.
jar tf target/learning-fc-handler-1.0.0.jar | grep 'com/learning/fc/'
jar tf target/learning-fc-handler-1.0.0.jar | grep 'com/aliyun/fc/runtime/'

# Check exact class name in the package.
jar tf target/learning-fc-handler-1.0.0.jar | grep 'SubmissionHandler.class'
~~~

**Note:** Build commands are hands-on instructions and **are not verified as executed** within this lesson. Maven requires repository access and a properly installed JDK. For Java 11, choose FC built-in Java 11 and the exact Handler:

~~~text
Code package: target/learning-fc-handler-1.0.0.jar
Runtime: Java 11
Handler: com.learning.fc.SubmissionHandler::handleRequest
Test payload: {"source":"manual-test","objectKey":"source/test.txt"}
~~~

### 4.4. Uploading JAR/ZIP and Testing Invocation

In **Function Compute Console (FC 3.0)**:

1. Create an **Event Function** and select **Built-in Runtimes → Java 11**, if supported in your Region/account.
2. Choose **Upload ZIP/JAR**, or upload the code package to OSS and select the OSS object as supported by the Console.
3. Select the built JAR and enter Handler `com.learning.fc.SubmissionHandler::handleRequest`.
4. Configure memory, timeout, execution role, network, and logging; grant OSS permissions only if the handler actually reads objects.
5. Open **Test/Invoke**, send a small JSON payload, and inspect `{"ok":true,"eventBytes":...}` and function logs.
6. Attach OSS/SMQ/SLS triggers per business needs; verify the **real event shape** rather than treating a manual JSON test as proof the trigger works.
7. Create a suitable version/alias before shifting production traffic and prepare a rollback plan.

Function Compute **does not** automatically run `mvn package` or compile uploaded `.java` files. With **Serverless Devs**, proper template configuration can run Maven builds in the pipeline before deploying; do not assume every `s deploy` builds automatically if templates/build hooks differ.

## 5. Understanding JAR, ZIP, Layers, and Spring Boot Executable JARs

### 5.1. Four Commonly Confused Package Formats

| Artifact | Typical contents | Correct deployment approach |
| --- | --- | --- |
| **Regular JAR** | Code classes, `META-INF/MANIFEST.MF`, omits third-party deps | Suitable only if classpath/runtime supplies all deps |
| **Shaded/fat JAR (Maven Shade)** | Handler classes + dependencies on classpath | Built-in Java event function, Handler `Class::method` |
| **Spring Boot executable JAR** | `BOOT-INF/classes`, `BOOT-INF/lib`, and launcher | `java -jar app.jar` under **custom runtime/custom container** |
| **ZIP package** | Code files, libs, startup script, and possibly JRE | Built-in per FC-supported layout; custom runtime with `bootstrap` or startup config |
| **Layer ZIP** | Shared dependencies/Java runtime under `/opt` | Reference layer and configure classpath/runtime accurately |
| **Container image** | Base OS/JRE + app + config/entrypoint | Push to **ACR**, create Custom Container Function |

**Do not confuse "fat JAR" with "Spring Boot executable JAR."** Both bundle dependencies, but **their classloader structure and entrypoints differ**. For built-in Java handlers, follow FC's packaging contract; for Spring Boot servers, build an executable JAR with the Boot plugin and launch via a Java command.

### 5.2. Layers for Dependencies and the Classpath Issue

Function Compute **layers** hold shared libraries or runtimes. Per FC documentation, layers are extracted to `/opt`. For built-in Java, the convention is:

~~~text
my-java-layer.zip
└── java/
    └── lib/
        ├── commons-lang3.jar
        └── jackson-databind.jar

Runtime sees:
/opt/java/lib/commons-lang3.jar
/opt/java/lib/jackson-databind.jar
~~~

Built-in Java automatically searches standard dependency paths per docs. **Custom runtimes differ:** FC **does not automatically add** layer paths to the Java classpath. When using Java libraries from a layer, include them explicitly:

~~~bash
# Example startup running via classpath, without -jar.
java -cp "/code/classes:/code/app.jar:/opt/java/lib/*" \
  com.learning.CustomServer
~~~

**Do not pass `-jar` and `-cp` together expecting layer libraries to load:** with `java -jar`, the Java launcher ignores command-line classpath flags. If a Spring Boot executable JAR uses a custom runtime, package dependencies in Boot's layout or design a verified custom launcher/classpath.

### 5.3. Rules for Self-Packaging

- Use a compile/target JDK matching **Java 11** runtime or the bundled JVM.
- If using **JNI/native libraries**, build specifically for **Linux x86_64** and supported libc/architecture/OS; never put Mac/Windows binaries inside a ZIP and deploy.
- Never commit AccessKeys/private certificates into JARs/ZIPs/layers/images. Secrets must come from **RAM roles, KMS/Secrets Manager, and config**.
- Scan dependencies and images for CVEs and pin versions; do not rely on `latest` in production.
- Keep artifact sizes within FC upload/OSS/image limits; large packages can lengthen cold starts.
- Inspect build contents using `jar tf`, `unzip -l`, `docker inspect`, or equivalent tools.
- Code packages may be reused while the execution environment stays warm; **never persist critical state solely to the code directory or local disk**.

## 6. Custom Runtime: Running a Java/Spring Boot HTTP Server

Function Compute **Custom runtime** is a customizable execution environment using a **code package**. For a **Web Function**, FC **starts the application's HTTP server** during cold start, then forwards requests to that server. This option works when keeping a Spring Boot app close to traditional deployment without building Docker images.

### 6.1. HTTP Server Contract

Per **Custom Runtime Principles** documentation:

| Requirement | Value/interpretation | Symptom if violated |
| --- | --- | --- |
| Code directory | `/code` | Startup command cannot find JAR/bootstrap |
| Startup | `customRuntimeConfig.command/args`; if unset, uses `/code/bootstrap` | Application fails to start |
| Bind address | **`0.0.0.0`** or `*`, **not only `127.0.0.1`** | `FunctionNotStarted`, connection refused |
| Listening port | Must match **CAPort**, default **9000** | FC health ping fails |
| Startup readiness | Server must be ready within roughly **120 seconds** per custom runtime mechanism docs | Timeout when JVM/Spring Boot boots too slowly |
| HTTP connection | Support **keep-alive** and timeouts suitable for long requests | Connections closed prematurely |
| Runtime binaries | JVM of the right version/architecture/OS **must actually exist** | `java: not found`, binary won't execute, class version error |
| Dependencies | Correct Boot JAR/layer/classpath | `ClassNotFoundException` on startup |

Do not assume Java 17 is preinstalled in every custom runtime: a custom runtime based on a specific Debian image may **lack the desired JRE**. To run Spring Boot 3/Java 17, **include a Linux x86_64 Java 17 JRE in the ZIP/layer as supported**, or use a **custom container** for exact JVM control.

### 6.2. Example Spring Boot Web Application

Suppose you use **Spring Boot 3.x with Java 17**, generating a `jar` project via Spring Initializr in an environment verified for supported Spring Boot versions and security patches.

~~~text
learning-web/
├── pom.xml
├── src/
│   └── main/
│       ├── java/
│       │   └── com/
│       │       └── learning/
│       │           └── web/
│       │               └── LearningWebApplication.java
│       └── resources/
│           └── application.properties
└── target/
    └── learning-web-1.0.0.jar    # After build
~~~

`LearningWebApplication.java`:

~~~java
package com.learning.web;

import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class LearningWebApplication {
    public static void main(String[] args) {
        SpringApplication.run(LearningWebApplication.class, args);
    }
}

@RestController
class StatusController {
    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/greet")
    public Map<String, String> greet(
            @RequestParam(defaultValue = "student") String name) {
        return Map.of("message", "Xin chào, " + name);
    }
}
~~~

Configuration `src/main/resources/application.properties`:

~~~properties
# Match the Function Compute Web Function port.
server.port=9000

# Important: FC must be able to reach the HTTP server inside the container.
server.address=0.0.0.0

# For production: add error handling, metrics, auth, and separate config.
~~~

Required `pom.xml` sections (assuming the file already uses Spring Boot parent/plugin management from Initializr):

~~~xml
<properties>
    <java.version>17</java.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>

<build>
    <finalName>learning-web-1.0.0</finalName>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

This XML is a **configuration snippet** added to an Initializr-generated POM, **not a complete POM file**; dependency versions are managed by the chosen Spring Boot parent/BOM. Do not mix the handler's Shade plugin into a Boot project without verifying launcher structure.

Build and test on a dev machine with Java 17:

~~~bash
java -version
mvn -version
mvn clean verify

# Run locally (separate terminal):
java -jar target/learning-web-1.0.0.jar

# Another terminal:
curl -i http://127.0.0.1:9000/health
curl -i 'http://127.0.0.1:9000/greet?name=FC'
~~~

Locally you can hit `127.0.0.1`, but **the Java server must bind `0.0.0.0`** when accessed by FC in the sandbox environment. `/health` should return `200` and `/greet?name=FC` should return JSON.

### 6.3. Packaging a ZIP for Custom Runtime with Java 17

Suppose the chosen Custom Runtime environment **does not bundle JRE17**. Illustrative ZIP layout:

~~~text
function.zip
├── bootstrap              # With Linux executable permission
├── app.jar                # Spring Boot executable JAR
└── jre/                   # Linux x86_64 Java 17 runtime, binary verified
    ├── bin/java
    └── lib/...
~~~

`bootstrap`, placed at the **root of the ZIP**:

~~~bash
#!/bin/sh
set -eu
cd /code

# Java 17 runtime must be completely packaged and compatible with OS/CPU.
exec /code/jre/bin/java \
  -XX:MaxRAMPercentage=70.0 \
  -jar /code/app.jar \
  --server.address=0.0.0.0 \
  --server.port=9000
~~~

Build the package (on Linux x86_64 or an environment that preserves execute bits):

~~~bash
# After building Spring Boot, copy the right artifact and compatible Java runtime.
mkdir -p package/jre
cp target/learning-web-1.0.0.jar package/app.jar

# Copy verified Linux x86_64 JRE (path is an example).
# cp -a /path/to/linux-amd64-jre17/. package/jre/

cp bootstrap package/bootstrap
chmod 755 package/bootstrap
# Verify runtime exists before zipping:
test -x package/jre/bin/java

# ZIP root must have bootstrap, app.jar, jre/ (not nested inside package/).
cd package
zip -r ../function.zip bootstrap app.jar jre
cd ..
unzip -l function.zip | head -n 30
~~~

**Do not use a JRE from macOS/Windows.** Select Linux x86_64 and verify **glibc, native libraries, architecture, permissions, and runtime version** against the actual Debian target. If the ZIP exceeds FC size limits or the JRE proves incompatible, use a **supported public/custom layer**, or a **custom container** (Section 7) for consistent image management.

For custom runtimes, you can configure the Startup Command directly without a bootstrap script, e.g., when a `java` binary already exists in the environment:

~~~yaml
# Configuration model example, NOT a complete FC 3.0 deploy file.
customRuntimeConfig:
  command:
    - "/code/jre/bin/java"
  args:
    - "-jar"
    - "/code/app.jar"
    - "--server.address=0.0.0.0"
    - "--server.port=9000"
  port: 9000
~~~

In **FC Console Web Function**, choose **Custom Runtime**, upload the ZIP (or pick code in OSS), and set **Listening Port = 9000** and the matching **Startup Command/Args**. If startup is unspecified, FC looks for `/code/bootstrap`. Do not mistake illustrative API YAML fields for Serverless Devs syntax—each tool has its own schema.

### 6.4. Java 8/11 in Custom Runtime

Java 8 or 11 can run in a custom runtime if the app uses a compatible framework and a JRE is provided. An example from FC docs looks like:

~~~yaml
customRuntimeConfig:
  command: ["java"]
  args: ["-jar", "demo.jar"]
~~~

**Example limitation:** This command works only if `java` is on the `PATH` of the selected custom runtime; there is no guarantee every FC Debian image has Java preinstalled. If dependencies live in a layer, configure an appropriate classpath or launcher rather than passing `-cp` alongside `-jar` expecting the layer to load.

### 6.5. Checking Startup and Health

When a Function reports `FunctionNotStarted`:

1. Confirm the ZIP artifact has `bootstrap` at its root or the startup command points to a valid path.
2. Confirm the script has the executable bit and valid `#!/bin/sh` header; on Windows avoid CRLF causing `bad interpreter`.
3. Confirm the JRE matches Linux x86_64 with all required `lib` files; test booting inside a Linux container simulating the runtime.
4. Confirm Spring Boot listens on `0.0.0.0:9000`; Console port and app port must match.
5. Measure **startup duration**; slow Java/Spring initialization or waiting on DB connections before opening the port can exceed limits.
6. Inspect initialization/startup logs and health checks rather than blindly raising timeouts when the bug is a wrong port.
7. Check `memory`, CPU share, required env vars, and RAM role/VPC if init accesses external services.

**Do not return 200 on the health endpoint while mandatory dependencies are unready.** Balance liveness (process alive) and readiness (ready to serve) to avoid receiving traffic too early.

## 7. Custom Container: Docker Image + ACR for Spring Boot

### 7.1. When Should You Switch to a Container Image?

Choose **custom container** when you need:

- Java 17/21+ with a **tested, CVE-managed base image**.
- Native dependencies, fonts, media tools, or specialized OS libraries.
- Existing CI/CD container build pipelines with SBOM, image signing, and vulnerability scanning.
- Complex package/layer sizes hard to manage in a ZIP.
- Deployment policies pinned by image digest with clear rollback and compatibility checks.

**Trade-off:** Images are usually heavier than ZIPs and cold starts may include an image pull step; you must operate ACR repositories, pull permissions, image provenance, and base image patches.

### 7.2. Dockerfile for Spring Boot Java 17

Using the built executable JAR, e.g., `target/learning-web-1.0.0.jar`:

~~~dockerfile
# Lab example; production should pin image by digest and patch regularly.
FROM eclipse-temurin:17-jre-jammy

WORKDIR /app
COPY target/learning-web-1.0.0.jar /app/app.jar

EXPOSE 9000

ENTRYPOINT ["java", "-XX:MaxRAMPercentage=70.0", "-jar", "/app/app.jar", "--server.address=0.0.0.0", "--server.port=9000"]
~~~

In an environment with a build engine and ACR permissions:

~~~bash
# Environment variable IMAGE is an ACR repository in an authorized lab account.
# Placeholder notation, not a real registry name.
IMAGE="<ACR_REGISTRY>/<NAMESPACE>/learning-web:1.0.0"

mvn clean verify
docker build --platform linux/amd64 -t "$IMAGE" .
docker push "$IMAGE"

# Inspect image architecture and metadata:
docker inspect "$IMAGE"
~~~

**Alibaba Cloud FC Custom Container currently requires `linux/amd64` images** for the documented supported types. When building on ARM machines (Apple Silicon), pass `--platform linux/amd64` and verify the image manifest. Choose an **ACR repository compatible with FC, account, and Region**; do not assume every edition or cross-account pull is supported. FC needs image-pull permissions via service configuration.

### 7.3. Deploying a Custom Container Function

1. Create a **Web Function** with Runtime = **Custom Container**.
2. Point to the pushed **ACR repository/image tag or digest**.
3. Set `Listening Port/CAPort = 9000`, matching `server.port`.
4. Use the image's **ENTRYPOINT/CMD** or intentionally override the startup command.
5. Configure execution role (if OSS/RDS is needed), VPC/vSwitch/security group, env vars, timeout, memory, concurrency, and logs.
6. Enable health check policy when supported by the function type, e.g., HTTP `/health`, distinguishing health from business readiness.
7. Test the HTTP trigger/function URL per granted permissions; if Internet-exposed, add appropriate authentication/API Gateway/WAF.
8. Create releases/versions/aliases as supported, using pinned digests and testing rollback.

**Both custom runtime and custom container serve HTTP**, but a container image brings its own OS/runtime; a custom runtime ZIP relies on the base environment + bundled runtime/layers. When standardizing a Spring Boot API with multiple native dependencies or requiring Java 21, custom containers are usually more reproducible.

### 7.4. Keeping Images Small and Up-to-Date Safely

- Use **runtime-only JRE images**, avoiding Maven/compiler/test files in the runtime image.
- Pick supported base images, scan CVEs, and **pin digests** in production; never treat `latest` as an immutable release.
- Never bake secrets via `ARG`/`ENV` in a Dockerfile pushed to a registry.
- Separate build and runtime stages if building inside Docker, reducing image pull/cold start time.
- Test the image running unprivileged and writing runtime data only to allowed paths.
- Keep SBOMs, digests, JAR checksums, tags, and scan results in release manifests.

## 8. How Event Invocation Differs from Web HTTP Invocation

### 8.1. Event Java Handler: Payload and Context

~~~mermaid
sequenceDiagram
  participant OSS as OSS event source
  participant FC as Function Compute
  participant JVM as Built-in Java Handler
  participant OUT as OSS/RDS/metadata
  OSS->>FC: ObjectCreated event
  FC->>JVM: Invoke StreamRequestHandler/PojoRequestHandler
  JVM->>OUT: Validate, GetObject, idempotent update
  JVM-->>FC: Return handler result or throw error
~~~

In this model, **a function invocation receives an event payload**, not a Spring MVC REST request. Receiving object info in an event **does not** mean the full object bytes are streamed into the Java InputStream. When processing OSS files, use the **OSS SDK** and an appropriate execution role.

### 8.2. Web Function: HTTP Routing Straight to the Application

~~~mermaid
sequenceDiagram
  participant B as Browser/API Client
  participant G as HTTP trigger/domain/API Gateway
  participant FC as FC Web Function
  participant APP as Spring Boot server
  B->>G: GET /greet?name=student
  G->>FC: HTTP request
  FC->>APP: Route to 0.0.0.0:9000
  APP-->>FC: HTTP 200 + JSON
  FC-->>G: HTTP response
  G-->>B: Response
~~~

This is an **HTTP server contract**, distinct from a `package.Class::handleRequest` handler. A Spring Boot `@RestController` handles paths/queries/HTTP headers inside the framework. If you want a built-in Java handler for an **HTTP trigger**, you must implement the exact **HTTP event/response schema** passed by FC to the handler; do not assume a `StreamRequestHandler` returning arbitrary JSON will be treated as a valid HTTP response.

### 8.3. Choosing Synchronous vs. Asynchronous

| Model | Suitable for | Key reminders |
| --- | --- | --- |
| **Synchronous HTTP** | REST APIs returning immediate results | Client timeouts, cold starts, auth, latency SLOs |
| **Event-triggered** | OSS/MQ/log ingestion | Event retries/deduplication, idempotent handling, DLQ |
| **Asynchronous task** | Media, ETL, long processing | State/timeout/checkpoints, status endpoint, retry handling |
| **Web → queue → worker** | API accepts job then processes in background | HTTP returns `202 Accepted` + job ID, durable status storage |

Do not spawn a background thread in a Web Function after returning HTTP `200` assuming the job will definitely finish: once the invocation completes, the instance may be frozen. Offload jobs to **SMQ/EventBridge/Task Function/workers** and persist status outside the instance.

## 9. OSS/RDS Integration, Runtime Configuration, and Security

### 9.1. Execution Role and Credentials

Function Compute can assume a **RAM execution role** to supply temporary credentials to running code. Design:

- Event function reading objects from a bucket: grant `oss:GetObject` on the **source prefix**; add `oss:PutObject` only if actually writing outputs.
- Web Function accessing RDS: configure VPC/networking, DB user/password from a secret store, and minimal security groups; never grant DB admin rights.
- CI/CD deployer: permission to create/update functions and publish code, separated from application data access rights.
- Event source trigger: the role invoking the function can **differ from the execution role**; do not mix event delivery rights with data processing rights.
- Never hardcode **AccessKey ID/Secret** into `pom.xml`, JARs, layers, bootstrap scripts, Dockerfiles, logged environments, or repos.

### 9.2. Environment Variables and Secrets

Use env vars for **non-secret** configuration such as Region, bucket, log level, and feature flags:

~~~properties
# Illustrative config values; inject per deployment environment.
APP_OSS_BUCKET=learning-uploads-example
APP_REGION=ap-southeast-1
APP_LOG_LEVEL=INFO
~~~

For secrets, use **Secrets Manager/KMS** or an approved secret management mechanism. Do not place long-lived secrets in artifacts or log all of `System.getenv()`. If the SDK supports a default credentials chain/instance role, use it instead of manually managing long-lived credentials.

### 9.3. Network and Filesystem

- **OSS**: when FC and OSS share a Region, use an appropriate endpoint, RAM, and bucket policy; internal endpoints have Region/network constraints and do not grant permissions by themselves.
- **RDS in VPC**: configure FC VPC connectivity, vSwitches, security groups, DNS, and network paths. RAM permissions do not open TCP routes to databases.
- **Temporary files**: store large files in OSS or NAS when durability is needed; scratch space/local writable layers are limited and lost on instance recycling.
- **DB connection pool**: each function instance may hold a pool; scaling out to many instances can exhaust `max_connections`. Keep pool sizes small relative to concurrency and use RDS proxies/appropriate mechanisms.
- **Outbound Internet/NAT**: if a function needs Internet egress, verify NAT networking/costs; do not assume every custom function has unrestricted Internet access.

### 9.4. Do Not Trust Events or HTTP Requests

Java handlers must validate event payloads, buckets, object keys, event sources, sizes, MIME types, and tenant authorization. A filename like `../../secret` must never be concatenated directly into a local disk path; object keys must be strictly sanitized.

Web Functions need:

- JWT/session/API key verification at the gateway/backend per security model.
- Controls for CORS, HTTPS, rate limiting, input validation, upload size, and safe error messages.
- Never expose stack traces or credentials in HTTP responses.
- For public endpoints, consider Alibaba Cloud API Gateway/WAF and abuse protections.
- Encryption in transit/at rest and audit policies per compliance requirements.

## 10. Cold Starts, Instance Concurrency, and Java Performance

### 10.1. Cold Start Phases

~~~mermaid
flowchart TD
  REQ["New invocation"] --> WARM{"Free warm instance?"}
  WARM -->|"Yes"| RUN["Invoke handler / HTTP"]
  WARM -->|"No"| PREP["FC prepares sandbox + downloads code/image"]
  PREP --> JVM["JVM init, class loading, JIT, Spring context"]
  JVM --> INIT["Create clients, network, initializer/health"]
  INIT --> RUN
  RUN --> RESULT["Return result and metrics"]
  RESULT --> REUSE["Instance may be reused or reclaimed"]
~~~

Java incurs class loading/JIT and Spring Boot adds autoconfiguration, bean creation, connections, and library loading, making cold starts significant. Optimizations:

1. **Trim dependencies and package/image size**; remove test resources and unused libraries.
2. Use **built-in** handlers for lightweight events; do not load an entire Spring context just to parse one JSON payload.
3. Initialize **OSS clients, HTTP clients, and connection pools** once per instance when feasible, with retries and thread safety.
4. Separate mandatory startup work from lazy initialization; avoid blocking the web port on DB connections if unnecessary.
5. Size memory/CPU to workload; increasing memory can allocate more CPU and speed startup, though unit cost rises.
6. For latency-sensitive paths, consider **minimum/provisioned instances**, measuring the cost of reserved capacity.
7. Measure p50/p95/p99, cold start frequency, invocation duration, and timeouts rather than tuning by guesswork.

### 10.2. Per-Instance Concurrency

Per **Function Compute 2026** docs, **custom runtimes and custom containers** support **instance concurrency 1–200** (subject to product quotas). Built-in runtimes do not use this concurrency mechanism in the same way.

| Workload | Suggested config to test | Why |
| --- | --- | --- |
| CPU-bound Java event handler | One invocation/instance per built-in | Isolates state, avoids CPU contention inside JVM |
| I/O-bound Spring Boot HTTP | Concurrency >1 after load testing | Network-waiting requests share an instance, reducing cold starts |
| CPU-heavy image processing | Low concurrency | Prevents GC pressure, CPU contention, OOM |
| Long-running streaming | Concurrency balanced against resources/connections | Watch memory, timeouts, and backpressure |
| DB-heavy API | Bounded concurrency + small connection pool | Prevents exhausting DB connections and cascade failures |

**Do not assume 200 is optimal.** If an instance has 1 GiB RAM and each request retains 50 MiB, excessive concurrency can OOM before hitting quotas. Monitor GC time, heap, thread count, latency, and request queues.

### 10.3. Initializer, PreStop, and Instance Lifespan

FC offers **instance lifecycle hooks** such as Initializer and PreStop depending on supported function type/runtime. Use them for:

- Initializer: warming clients, loading small metadata/caches, establishing connections.
- PreStop: best-effort flushing/cleanup within the configured deadline.
- For built-in Java, documentation requires `fc-java-core >= 1.4.0` to support PreStop; the sample project uses 1.4.1.

**Do not treat PreStop as a backup mechanism.** Instances can be reclaimed/crashed or lost before the hook runs; commit persistent state before returning responses and implement retries. Once an invocation ends, background threads may be frozen, so do not use them as a substitute for task queues.

### 10.4. Timeouts and Billing Rights

FC 3.0 2026 pages note maximum function duration up to **86,400 seconds** for supported CPU/GPU types, though **creation defaults are typically 60 seconds** and configurable limits depend on function type, quota, and Region. Do not assume an HTTP client/gateway will wait 24 hours simply because the function timeout is high.

Total cost can include:

\[
C_{\text{total}} =
C_{\text{compute/instance-time}}
+ C_{\text{invocations}}
+ C_{\text{provisioned capacity}}
+ C_{\text{network}}
+ C_{\text{OSS/SMQ/RDS}}
+ C_{\text{logs/monitoring}}.
\]

Exact unit prices and metering depend on FC instance type, elasticity mode, Region, and pricing plan. **Do not claim a smaller ZIP is always cheaper**; measure cold starts, memory, CPU, duration, invocation frequency, and provisioned capacity.

## 11. Controlled Build, Release, and Rollback Pipeline

### 11.1. General CI/CD Pipeline

~~~mermaid
flowchart LR
  GIT["Git commit / review"] --> TEST["Unit test + integration test"]
  TEST --> BUILD["Maven build -jar/-zip/-image"]
  BUILD --> SCAN["Scan CVE, SBOM, secrets, license"]
  SCAN --> ART["Immutable artifact: version + digest + checksum"]
  ART --> STAGE["Deploy FC staging"]
  STAGE --> E2E["Test event/HTTP + OSS/RDS + alerts"]
  E2E --> APPROVE{"Approve production?"}
  APPROVE -->|"Yes"| CANARY["Publish version/alias and phased rollout"]
  CANARY --> MON["Monitor p95 latency, errors, duration/cost"]
  MON -->|"Regression"| ROLLBACK["Rollback alias to prior version"]
  MON -->|"Healthy"| PROMOTE["Promote release"]
~~~

Do not deploy manually by dragging an arbitrary JAR from a laptop into the production FC Console with no record of the source commit. Every release should record:

| Attribute | Example | Benefit |
| --- | --- | --- |
| **Source commit** | Git SHA recorded by CI | Trace source version |
| **Artifact version** | `learning-handler-1.0.0.jar` | Identify package |
| **SHA-256 digest** | Output of `sha256sum` | Verify file before/after upload |
| **Runtime** | Built-in Java 11 / Custom Java 17 / ACR digest | Avoid running JAR on wrong JVM |
| **Handler/port** | `com.learning.fc.SubmissionHandler::handleRequest` / `9000` | Avoid classpath/startup mismatch |
| **Config version** | Non-secret env/config manifest | Know exact features/regions applied |
| **RAM role** | Role scoped to GetObject on exact prefix | Easy least-privilege audit |
| **Test evidence** | Unit tests, sample events, HTTP, cold-start tests | Evidence-based approval |
| **Rollback target** | Prior version/alias or image digest | Fast recovery on bad deployment |

### 11.2. Deployment Tools

Options include:

- **Function Compute Console:** good for labs and inspecting individual settings; upload JAR/ZIP, pick OSS object, or pick ACR image per runtime.
- **Serverless Devs:** uses FC templates/configs, can build Maven and deploy via `s deploy` when supported by the template. Verify current manifest structure and plugin/runtime versions.
- **Terraform/ROS/API/SDK:** suited for infrastructure as code, reviewing changes to functions, RAM roles, triggers, VPCs, configs, and versions/aliases.
- **CI pipelines:** orchestrate builds, tests, image scans, artifact signing, and release approvals.

Do not assume a static `s.yaml` snippet works across every Serverless Devs version; syntax and component names evolve. Initialize official templates with `s init` or consult current component docs and test `s deploy` in **staging**.

### 11.3. Configuration and Rollback

1. **Separate config from code:** the same JAR can run in staging/prod using different roles, endpoints, memory, and env vars, without baking in secrets.
2. **Version functions:** publish immutable versions and bind aliases per Function Compute support, rather than overwriting default state with no fallback.
3. **Canary or phased rollout:** shift partial traffic to the new version if triggers/HTTP paths support it; do not assume every event trigger splits traffic like HTTP.
4. **Rollback:** switch the alias/trigger back to the prior version, **verify DB schema and message replay compatibility**; code rollback does not undo already-written side effects.
5. **Delete artifacts:** only when no other release references them; deleting an image/layer/version still referenced by a function causes failures.

### 11.4. OSS Event Integration

Example pipeline:

~~~mermaid
sequenceDiagram
  participant U as Browser
  participant OSS as OSS private bucket
  participant FC as Built-in Java event function
  participant DB as RDS metadata
  U->>OSS: Upload submission
  OSS->>FC: Matching ObjectCreated event
  FC->>OSS: Authorized HeadObject/GetObject
  FC->>DB: Idempotent commit verified status
  FC-->>OSS: Success or fail for trigger-managed retry
~~~

In production, **OSS notifications can arrive late or be duplicated**. Handlers need an idempotency key on bucket/key/generation or version, retries, and DLQs/reconciliation per event source. Never let the function write outputs into the same prefix triggering it, preventing **recursive invocation loops** and runaway costs.

## 12. Monitoring, Logging, and Troubleshooting

### 12.1. Observing Three Stages

| Stage | Metrics/logs | Questions |
| --- | --- | --- |
| **Deploy/Initialization** | Package size, image pull, classpath errors, init duration, startup logs | Did JVM/JAR/bootstrap load properly? |
| **Execution** | Invoke count, duration, memory, CPU, HTTP latency, 4xx/5xx, retries | Does handler/app work accurately and fast enough? |
| **Dependency/Operations** | OSS Get/Put, RDS errors, queue backlog/DLQ, VPC network, cost | Is the error in FC or downstream? |

In Alibaba Cloud environments, consider **Function Compute Logs, Simple Log Service (SLS), CloudMonitor**, tracing, and auditing per account/Region. Do not assume metrics are enabled before configuring integrations. For Java, also track **heap used, GC pause, thread count, connection pool**, and init time to separate cold starts from application bugs.

### 12.2. Diagnostic Table

| Symptom | Common cause | Where to check |
| --- | --- | --- |
| Built-in Java returns `HandlerNotFound` or similar | Wrong handler package/class/method string, class not packaged | `jar tf` to confirm class; handler `package.Class::method` |
| `ClassNotFoundException` | Class absent from artifact or missed by classloader | Check JAR structure, package, Shade/ZIP contents |
| `NoClassDefFoundError` | Missing runtime dependency | Bundle dependencies with Maven Shade or layer at `/opt/java/lib` |
| `UnsupportedClassVersionError` | Compiled with JDK 17/21 on Java 11/8 runtime | Compile with `--release 11` or use runtime/container with newer JRE |
| `NoSuchMethodError` | Dependency version conflict | Inspect `mvn dependency:tree`, exclusions, and Shade |
| `ServiceConfigurationError` | Duplicate/lost ServiceLoader files during Shade | Use transformer/merge for `META-INF/services` |
| Java handler timeout | Slow parsing, slow downstream, low configured timeout | Measure handler duration and OSS/RDS latency; optimize or switch task type |
| Custom Runtime `FunctionNotStarted` | HTTP server failed to bind port or bootstrap error | Inspect logs, `0.0.0.0:9000`, Startup Command |
| `java: not found` | Custom runtime image lacks JRE or wrong `PATH` | Bundle JRE or suitable layer/runtime; custom container |
| `bad interpreter` running bootstrap | Windows CRLF script or missing execute bit | Use LF, `chmod +x bootstrap` on Linux, proper ZIP |
| `Exec format error` | ARM64/macOS binary in Linux x86_64 runtime | Build for Linux AMD64, inspect `file`/image architecture |
| `java.lang.OutOfMemoryError` / OOM killed | Heap/metadata/threads exceed FC memory | Tune workload, memory/heap, concurrency |
| Spring Boot runs locally but FC returns 502 | Listening on `127.0.0.1` or port 8080 while FC uses 9000 | Bind `0.0.0.0`, match CAPort |
| Custom runtime init timeout | Large Spring context, slow config/DB loading | Trim startup, decouple init, check network and CPU |
| HTTP 401/403 | Trigger auth, gateway, RAM/bucket policy, RDS auth | Separate HTTP auth from execution role permissions |
| HTTP event handler schema error | Raw JSON returned instead of trigger's HTTP response object | Use proper HTTP trigger adapter or Web Function |
| Function cannot read OSS object | Role lacks `GetObject`, bucket policy, or wrong Region endpoint | Inspect RAM role, bucket key, VPC/OSS endpoint |
| Function cannot reach RDS | VPC/vSwitch/security group, DNS, credentials, DB connection limit | Check networking and pool size |
| Memory grows across requests | Per-instance concurrency too high, leaks, global cache retention | Controlled heap dump/GC metrics, lower concurrency |
| 429 on traffic spikes | Concurrency quota, instance growth rate, downstream throttling | CloudMonitor, burst limits, retry backoff, provisioned capacity |
| Costs persist after traffic stops | Provisioned/min instances, logs, NAS/EIP, artifacts, storage | Inspect each resource and billing; tune retention |
| OSS events loop function | Trigger output prefix overlaps input or duplicate source events | Split prefixes/buckets, idempotency, avoid overly broad wildcards |
| Local JAR passes but deploy fails | Different JDK/OS, missing env/layer/native libs, wrong handler | Compare build reproducibility, test on Linux AMD64 |

### 12.3. Ordered Investigation Procedure

1. **Right function type/runtime?** Event + built-in Java or Web + custom runtime/container?
2. **Right artifact?** Verify file SHA256, JAR/ZIP/image architecture, deployed tag/digest.
3. **Right entrypoint?** Built-in needs handler; custom needs bootstrap/startup and listener.
4. **Right Java version?** `javap -verbose`/compiler target, verify actual JVM in runtime.
5. **Right config?** Memory, timeout, CAPort, concurrency, environment, trigger auth.
6. **Right identity/network?** Execution role, VPC, RDS SG, OSS bucket policy.
7. **Downstream errors?** 403, 404, 429, timeouts, DB saturation, OSS missing keys.
8. **Cold start or resource bottleneck?** Init duration, GC, CPU, OOM, image pull.
9. **Retries/duplicates?** Trace by request ID, idempotency key, event logs/queues.
10. **After fixing**, re-run smoke/integration tests and compare before-and-after SLOs rather than checking invocation status alone.

### 12.4. Runbook Before Increasing Concurrency or Memory

Do not change runtime version, image, memory, concurrency, and instance count simultaneously without knowing which variable helped or hurt. Record a baseline:

| Parameter | Baseline measurement to record |
| --- | --- |
| Runtime + code package | Version and SHA256 |
| Memory/CPU | Configured values |
| Instance concurrency | 1 or selected level |
| Init duration p95 | Measured |
| Handler duration p95 | Measured |
| HTTP 5xx / error rate | Measured |
| GC pause, heap usage | Measured |
| Cost per 1,000 calls | Derived from billing/metrics |
| RDS connections | Peak count |
| Recovery after restart | Test outcome |

Then raise memory or concurrency incrementally; load test at 1, 5, 20, 50 concurrent requests within budget, testing both cold and warm paths without sending unapproved load to production.

## 13. Comprehensive Lab for Both Java Deployment Paths

### 13.1. Lab A — Built-In Java Event Function

**Goal:** Java 11 handler receives a JSON event, returns a response, and needs no HTTP listener.

**Prerequisites:**

- Alibaba Cloud account authorized to create Function Compute lab resources in a Region with built-in Java.
- JDK 11 (or JDK supporting `--release 11`), Maven, FC Console, and deploy permissions.
- `SubmissionHandler.java`, `GreetingHandler.java`, and POM shown above.
- Keep memory/timeout appropriately low and tag resources for cost control.

**Steps:**

1. Create a Maven project with classes in package `com.learning.fc`.
2. Run `mvn clean verify` and inspect `target/learning-fc-handler-1.0.0.jar`.
3. Run `jar tf` to prove both handler classes and needed dependencies are present.
4. Create an **Event Function – Built-in Java 11**, upload the JAR/ZIP, and set Handler `com.learning.fc.SubmissionHandler::handleRequest`.
5. Send test event `{"type":"course-submission","assetId":"lab-001"}`; record JSON response and request ID.
6. Intentionally misconfigure Handler class in the lab; observe the error, then revert.
7. Create a second function or switch Handler to `GreetingHandler::handleRequest`, send `{"name":"student"}`, and verify POJO mapping.
8. If adding an OSS trigger, pick the upload-complete event and verify the role; never make a bucket public just to test.
9. Record cold/warm times, memory, logs, and actual invocation counts.
10. Delete or scale down lab resources when finished.

**PASS Evidence:** JAR builds cleanly, Handler maps properly, expected event response returned, no HTTP server listener needed, least-privilege role, logs verified, and rollback documented.

### 13.2. Lab B — Custom Runtime Web Function (Java 17)

**Goal:** Spring Boot Web Function runs an HTTP server on port 9000 via ZIP + compatible JVM.

**Prerequisites:**

- Java 17 and Maven on the build machine.
- Spring Boot 3 project with `/health` and `/greet`.
- Approved/maintained **Java 17 Linux x86_64 JRE**, packaged or layered so the custom runtime can invoke it; if oversized or incompatible, switch to Lab C.
- Function Compute Web Function enabled, ZIP upload and logging permissions.

**Steps:**

1. Build the executable Boot JAR; test locally with `java -jar` and `curl`.
2. Prepare `package/app.jar`, `package/bootstrap`, `package/jre/`; verify JRE `bin/java` works on compatible Linux.
3. Zip with `bootstrap` at the root, preserving executable mode; inspect with `unzip -l`.
4. Create **Web Function → Custom Runtime**, upload `function.zip`, and choose default `/code/bootstrap` or verified startup config.
5. Set **Listening Port = 9000**, reasonable memory/timeout, logging, and minimal execution role.
6. Call the Console-provided HTTP URL per the active auth mode: `GET /health` and `GET /greet?name=student`.
7. Record cold-start duration and JSON response time; confirm no `FunctionNotStarted`.
8. Simulate a wrong port **in a dedicated lab** to observe the error, then restore.
9. Test concurrency 1 then small increments per permitted load tests; compare p95 latency and memory.
10. Verify logs contain no secrets and delete lab functions/layers/OSS artifacts per policy.

**PASS Evidence:** HTTP server binds `0.0.0.0:9000`, returns responses, starts within limit, leaks no credentials, JRE matches Java 17/AMD64, logs captured, and rollback plan ready.

### 13.3. Lab C — Custom Container for the Same Spring Boot API

Package the same `app.jar` into an image, build for `linux/amd64`, push to ACR, and create a Custom Container Web Function with `CAPort=9000`. Call the same endpoints and measure cold starts and costs. Compare:

| Criterion | Custom Runtime ZIP+JRE | Custom Container |
| --- | --- | --- |
| Need to build image | No | Yes |
| Java 17 dependency | Supplied via ZIP/layer; check OS ABI | Java 17 base image from ACR |
| Startup | Bootstrap or config | ENTRYPOINT/CMD or override |
| Artifact/version | ZIP hash + function version | OCI image digest + function version |
| Sharing runtime | Layer by design | Shared base image/layers |
| Debugging startup | Bootstrap, port, executable bits, JRE | Entrypoint, image arch, pull permission, port |
| Size | ZIP can be large due to JRE | Image can be large due to OS/JRE |
| Security patching | Manage JRE in ZIP/layer | Manage base image/SBOM and rebuild |

**Do not declare one path universally faster or cheaper.** Measure cold/warm latency, artifact size, provisioned capacity costs, and actual CI/CD effort.

### 13.4. Evaluation Criteria for All Labs

| Category | Evidence |
| --- | --- |
| Runtime choice | Built-in for event handlers, custom runtime/container for Spring Boot HTTP |
| Packaging | Properly structured JAR/ZIP/image with version and checksum |
| Compatibility | Java class version matches JVM, Linux x86_64 image/runtime |
| Entrypoint | Accurate `Class::method` handler or HTTP startup/port |
| Invocation | Real JSON or HTTP test returning expected response |
| Security | Minimal RAM role, no AK/SK in artifacts/logs |
| Resilience | Safe duplicate event handling, durable DB/OSS state |
| Observability | Logs, duration, error rate, initialization time |
| Efficiency | Cold/warm baseline and appropriate concurrency tests |
| Operations | Canary/rollback/cleanup and billing review |

## 14. Design Scenario and Self-Check Questions

### 14.1. Scenario: Online Learning Platform with Three Components

A Java team operates:

- **Service A – Submission Checker:** receives events after PDF uploads, processes metadata in a few seconds.
- **Service B – Learning API:** Spring Boot 3, Java 17, serves REST APIs, spends 60% of time waiting on RDS/OSS.
- **Service C – Media Transcoder:** depends on FFmpeg/native codecs, processes long videos, and requires retries.

Requirements: cut server costs, protect credentials, keep API p95 under internal SLO, and never lose jobs if execution environments are reclaimed.

**Exercises:**

1. Choose built-in Java, custom runtime, or custom container for each service; explain the difference between **function type** and **runtime**.
2. Why does Service A not need `java -jar` or an HTTP port?
3. Provide the exact Handler string and describe Maven shaded JAR packaging for Service A.
4. Why can Service B not run Spring Boot 3 by default on built-in Java 11?
5. Sketch both deployment paths for B: ZIP + Java 17 runtime with bootstrap, and Java 17 Docker image from ACR.
6. Explain the roles of `/code/bootstrap`, `customRuntimeConfig.command`, and `CAPort`.
7. Distinguish `-jar` and `-cp` when wanting to use a library layer in a custom runtime.
8. Design execution roles for A reading an OSS prefix, B accessing DB via VPC, and C writing outputs, without granting `oss:*` everywhere.
9. Design a load test for B at concurrency 1, 5, 20; track latency/heap and total DB connections.
10. For C, how do you offload jobs to a queue/Task Function and persist checkpoints instead of running threads after HTTP 202?
11. Design a pipeline with immutable artifacts, checksums, SBOMs, staging, versions/aliases, and rollback.
12. Write a runbook for `UnsupportedClassVersionError`, `FunctionNotStarted`, and `NoClassDefFoundError`.
13. Estimate the cost of keeping minimum instances >0 vs. on-demand; which components must be measured?
14. List lab cleanup actions: FC functions, triggers, versions, layers, ACR images, OSS artifacts, logs, databases, and billable networking.

### 14.2. Self-Check Questions

1. Which versions are listed as supported for FC built-in Java runtime in 2026 docs?
2. What is the string format of a Java handler?
3. How does `StreamRequestHandler` differ from `PojoRequestHandler`?
4. Does uploading `.java` files to FC make the service compile them like Maven?
5. Why can a regular JAR throw `NoClassDefFoundError` even if local builds succeed?
6. How does a Spring Boot executable JAR differ from a shaded handler JAR?
7. Does a custom runtime require an HTTP server for a Web Function?
8. Why does binding a listener only to `127.0.0.1:9000` fail?
9. Why does Spring Boot port 8080 fail automatically if FC is configured for CAPort 9000?
10. Is a chosen Debian custom runtime guaranteed to have Java 17 preinstalled?
11. What distinguishes a custom runtime from a custom container?
12. When using a Java layer with custom runtime, does `java -jar` honor `-cp`?
13. Why must job state never be stored solely in `/tmp` or static variables?
14. Is instance concurrency 200 always better than 1?
15. What problem do provisioned/minimum instances solve, and at what cost?
16. How are credentials supplied to Java handler code to read OSS securely?
17. What does `UnsupportedClassVersionError` usually indicate?
18. Why does a successful `curl` not prove an OSS event trigger works?
19. Why does an HTTP 202 response not guarantee a background thread will keep running afterward?
20. When code rolls back, does data already written to RDS/OSS roll back automatically?

**Answer pointers:** (1) Java 8/11; (2) `package.Class::method`; (3) byte streams vs. JSON POJOs; (4) no; (5) missing runtime dependencies; (6) FC handler classpath vs. Boot launcher/`java -jar`; (7) yes; (8) FC must connect via `0.0.0.0`; (9) port mismatch; (10) no; (11) ZIP + runtime env vs. OCI image in ACR; (12) no, `-jar` ignores classpath; (13) instances can freeze/recycle; (14) no, memory/DB limits; (15) reduces cold starts at the cost of holding capacity; (16) RAM role/temporary credentials; (17) class bytecode compiled for newer Java than JVM; (18) only proves HTTP code path; (19) instance can freeze after invocation; (20) no, requires compatibility/migration/compensating actions.

## 15. Summary and Official Documentation

**Serverless Java on Alibaba Cloud must be designed from the runtime contract.** For small Java event handlers, built-in runtime supports writing `StreamRequestHandler`/`PojoRequestHandler`, building a JAR with Maven, and configuring `Class::method`. For Spring Boot Web APIs, custom runtime launches an HTTP server from ZIP/bootstrap or custom container runs an ACR image; both must bind `0.0.0.0` and the right listening port. Newer Java versions require an **actual compatible JRE**, independent of the JVM installed on a developer's laptop.

In production, prioritize **immutable artifacts, least-privilege RAM, durable state outside instances, cold-start observability, benchmark-driven concurrency, versioning/rollback**, and billing checks based on invocations/resource usage rather than JAR size alone.

### Alibaba Cloud Function Compute Documentation for Current Version Verification

- [Function Compute 3.0 — Technology selection (function types and runtimes)](https://www.alibabacloud.com/help/en/functioncompute/selection-of-method-to-create-functions)
- [Function Compute — Java runtime versions](https://www.alibabacloud.com/help/en/functioncompute/java/)
- [Function Compute — Java handlers, Stream/POJO contracts](https://www.alibabacloud.com/help/en/functioncompute/handlers-in-a-java-runtime)
- [Function Compute — Compile and deploy Java ZIP/JAR packages](https://www.alibabacloud.com/help/en/functioncompute/compile-and-deploy-code-packages)
- [Function Compute — Create an event-triggered function](https://www.alibabacloud.com/help/en/functioncompute/creating-an-event-function)
- [Function Compute — Create a web function](https://www.alibabacloud.com/help/en/functioncompute/creating-a-web-function)
- [Function Compute — Custom runtimes](https://www.alibabacloud.com/help/en/functioncompute/custom-runtime/)
- [Function Compute — Custom runtime HTTP server/startup principles](https://www.alibabacloud.com/help/en/functioncompute/principles-1)
- [Function Compute — Custom runtime configuration fields](https://www.alibabacloud.com/help/en/functioncompute/api-fc-2023-03-30-struct-customruntimeconfig)
- [Function Compute — Custom container runtime](https://www.alibabacloud.com/help/en/functioncompute/custom-container/)
- [Function Compute — Create custom container function](https://www.alibabacloud.com/help/en/functioncompute/create-a-custom-container-function-in-a-container-runtime)
- [Function Compute — Create a custom layer](https://www.alibabacloud.com/help/en/functioncompute/create-a-custom-layer-1)
- [Function Compute — Reference Java dependencies from custom-runtime layer](https://www.alibabacloud.com/help/en/functioncompute/how-to-reference-dependencies-in-a-layer-in-a-custom-runtime)
- [Function Compute — Cold start optimization](https://www.alibabacloud.com/help/en/functioncompute/best-practice-for-reducing-cold-start-latencies)
- [Function Compute — Instance concurrency](https://www.alibabacloud.com/help/en/functioncompute/configure-the-concurrency-of-a-single-instance)
- [Function Compute — Lifecycle hooks](https://www.alibabacloud.com/help/en/functioncompute/function-instance-lifecycle)
- [Function Compute — Quotas and limits](https://www.alibabacloud.com/help/en/functioncompute/limits-of-usage)
- [Function Compute — User responsibilities and execution environment reuse](https://www.alibabacloud.com/help/en/functioncompute/shared-responsibilities-1)
