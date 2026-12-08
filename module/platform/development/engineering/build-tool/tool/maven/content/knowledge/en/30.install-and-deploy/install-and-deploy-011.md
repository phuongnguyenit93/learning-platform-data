# Distinguishing Maven `deploy` from Deploying an Application to a Server

## 1. Two meanings of “deploy” easily confused

In Java development, the phrase **“deploy an application”** typically means pushing a software release to a runtime environment (VM, server, container, Kubernetes, application server…), starting or updating a process, checking health, and managing rollbacks.

However, **`mvn deploy` in the Maven default lifecycle means something different**: publishing **Maven project artifacts** (usually JAR/WAR/POM and attached artifacts) to a configured **Maven repository**. A repository is where other builds **download and resolve dependencies or releases**; it is not the running application process serving end users.

For example:

~~~bash
mvn -B -ntp clean deploy
~~~

is by default a **build + publication** command. It can compile, run tests, package, locally install, and upload artifacts to a remote Maven repository. It **does not automatically** SSH into a server, copy a JAR to `/opt/app`, start `java -jar`, update Docker/Kubernetes, or probe an HTTP endpoint.

Conversely, a CD pipeline can deploy an application by downloading a published artifact, verifying checksums/provenance, building a container image, updating workloads, and running smoke tests and rollbacks. Those steps **are not default behaviors of the Maven Deploy Plugin**.

After this lesson, you will:

1. Distinguish **Maven artifact publication** from **application deployment**.
2. Explain `install`, `deploy`, and the Maven Deploy Plugin in the default lifecycle.
3. Configure `distributionManagement`, `settings.xml`, and select release/SNAPSHOT repositories.
4. Understand version 3.x `altDeploymentRepository=id::url` and `deploy:deploy-file`.
5. Build a **Java 17 HTTP application using only the JDK**, running the actual JAR via `java -jar`.
6. Publish that same JAR/POM to an **experimental Maven file repository** without touching production environments.
7. Simulate **deploying the JAR to a server directory** and running a separate health check.
8. Know how to design CI/CD with artifact promotion, credentials, approvals, health checks, and rollbacks.
9. Diagnose “`mvn deploy` succeeded yet the website is still running the old version.”

The lesson uses **JDK 17+**, **Maven 3.9.x**, and Maven Deploy Plugin **3.1.4** (pinned to reproduce examples). Plugin version 3.1.4 is not necessarily the latest at the time you study; consult the documentation for the exact version in your project.

## 2. Quick comparison table

| Criterion | Maven `deploy` | Application deployment |
| --- | --- | --- |
| Purpose | Publish artifacts so builds/consumers can download them | Run a software version in a target environment |
| Destination | Maven artifact repository | VM, host, container runtime, Kubernetes, application server, serverless… |
| Subject | JAR, WAR, POM, source/javadoc JARs, metadata… | Running JAR, image, process/service, configuration, traffic |
| Tooling | Maven Deploy Plugin, repository transport | CI/CD, SSH, systemd, Docker, Kubernetes, Helm, cloud deploy services… |
| Illustrative command | `mvn deploy` | `java -jar app.jar`, `systemctl restart service`, `kubectl rollout…` |
| Success verification | Repository stores artifact and POM at exact GAV | Process/endpoint healthy, traffic working, metrics and smoke tests pass |
| Required credentials | Permission to publish to the Maven repository | Access to the runtime environment/app infrastructure |
| Changes running version immediately? | No, **by default** | Yes, upon successful rollout |
| Rollback mechanism | Publish a new version/repository policy; never arbitrarily delete old releases | Switch back to previous artifact/image version, roll back workload |
| Involves local Maven repo? | Default lifecycle normally runs `install` before `deploy` | Does not necessarily use a local Maven repo |
| Needs a POM? | Maven publish normally sends POM alongside artifact | Java runtime normally needs no POM to execute a complete JAR |

**Exception note:** Maven is a plugin-goal runner. If you intentionally bind an SSH/container/deployment plugin to the `deploy` lifecycle phase, `mvn deploy` **can** cause server side effects per that custom config. Saying “`mvn deploy` does not deploy an application” here refers to the **default behavior of Maven Deploy Plugin**, not arbitrary custom plugins bound to that phase.

## 3. Visualize the two separate paths

~~~text
                    Java Source Code + POM
                              |
                              v
                     Maven clean verify
                              |
                              v
                  JAR/WAR + POM + tests
                              |
               +--------------+--------------+
               |                             |
               v                             v
      Maven deploy phase           Application delivery
               |                             |
               v                             v
     Maven artifact repository      Download/copy immutable artifact
       releases / snapshots                  |
               |                             v
               |                     Prepare config/secrets
               |                             |
               v                             v
        Other builds resolve          Start/update process
        groupId:artifactId:version            |
                                             v
                                      Health / smoke / metrics
                                             |
                                             v
                                       Traffic / rollback
~~~

The two flows **can connect**:

~~~text
Build + Maven deploy → Repository stores artifact → CD fetches that artifact → Server runs artifact
~~~

Yet **publication** and **rollout** remain two separate responsibilities. A CI pipeline may report `mvn deploy BUILD SUCCESS` and stop at the repository; there is no automatic reason for production workloads to change.

## 4. Maven default lifecycle: `deploy` comes after `install`

Maven has a default lifecycle with many phases. Key milestones:

~~~text
validate
   |
compile
   |
test
   |
package
   |
verify
   |
install
   |
deploy
~~~

The diagram is simplified and omits intermediate phases. When running:

~~~bash
mvn deploy
~~~

Maven executes required phases prior to `deploy` per lifecycle/packaging bindings, including checks configured in the POM, and then performs deploy.

For a typical `<packaging>jar</packaging>` project:

1. Compile Java sources.
2. Run tests per configured plugins.
3. Create the JAR in `target/`.
4. Execute quality checks bound to appropriate phases.
5. `install` the artifact and POM into the **local Maven repository**.
6. `deploy` the artifact and POM to the selected **Maven deployment repository**.

Not every command runs the same plugins/tests: that depends on the POM, inherited configuration, and active profiles. To ensure quality gates, inspect actual plugin executions rather than merely typing `mvn deploy`.

### `package`, `verify`, `install`, `deploy`

| Command | Primary proof |
| --- | --- |
| `mvn package` | Can produce packaged artifact in `target/` |
| `mvn verify` | Runs configured checks through `verify` |
| `mvn install` | Builds and installs artifact and POM into local repository |
| `mvn deploy` | Builds/installs and publishes artifact/POM to Maven deployment repository |

**`deploy` does not mean “install onto a Linux server.”** “Install” in Maven also means installing into the local Maven repository, **not installing an application as a system service**.

## 5. What is a Maven artifact repository?

A Maven repository organizes artifacts by coordinates, for example:

~~~text
groupId:    dev.learning.release
artifactId: hello-service
version:    1.0.0
packaging:  jar
~~~

Release artifact path under Maven repository layout:

~~~text
dev/learning/release/hello-service/1.0.0/
├── hello-service-1.0.0.jar
└── hello-service-1.0.0.pom
~~~

Depending on repository/transport, checksum files, metadata, and attached artifacts may also appear. Only the two core files are shown to highlight responsibilities.

- **JAR** contains Java classes/resources.
- **POM** describes project coordinates and metadata/dependency declarations for Maven consumers to resolve.
- **Repository** stores versions by GAV and serves multiple build jobs/consumers.
- **Application server** runs code and handles requests/jobs; it does not necessarily understand Maven coordinates or POMs.

An artifact repository can be Maven Central, an organization's private Nexus/Artifactory, a cloud repository service, or a local-file repository used **strictly for labs**.

Do not conflate the **local Maven repository** (typically `~/.m2/repository`, used by Maven Resolver) with a **remote/deployment repository** (team publication point). A deployment repository can use a `file://` URL during testing, yet its lifecycle role remains the **publish target**, distinct from the local resolver cache.

## 6. What does the Maven Deploy Plugin do?

The Apache Maven Deploy Plugin provides two primary goals:

- **`deploy:deploy`**: publishes artifacts of the **current Maven project** along with POM, attached artifacts, and metadata per plugin/repository mechanics.
- **`deploy:deploy-file`**: publishes an existing artifact file when built outside a Maven project or needing standalone publishing.

For a JAR project and Maven default lifecycle, `deploy:deploy` is bound to the `deploy` phase. Thus you normally run:

~~~bash
mvn -B -ntp clean deploy
~~~

rather than typing `mvn deploy:deploy` on a clean project; calling the goal directly without an artifact from `package` can fail reporting no main artifact to deploy.

### What the Deploy Plugin itself does NOT do

- Does not log into an application server to run `java -jar`.
- Does not create or upgrade a Kubernetes `Deployment` object.
- Does not provision or revoke secrets for runtime processes.
- Does not verify an HTTP endpoint returns 200.
- Does not shift traffic or perform blue/green/canary rollouts.
- Does not roll back a service if latency spikes.
- Does not imply publication has been tested in production.

Those are responsibilities of **application deployment/CD** or specialized plugins explicitly configured additionally.

## 7. Selecting the target repository with `distributionManagement`

In a Maven POM, `<distributionManagement>` specifies **where to publish project artifacts**.

Production-like example (URLs use an **illustrative** domain, not real servers):

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <name>Company Maven Releases</name>
        <url>https://repo.example.org/maven-releases</url>
    </repository>

    <snapshotRepository>
        <id>company-snapshots</id>
        <name>Company Maven Snapshots</name>
        <url>https://repo.example.org/maven-snapshots</url>
    </snapshotRepository>
</distributionManagement>
~~~

Meaning:

- `<repository>` is where **release** versions such as `1.0.0` are published.
- `<snapshotRepository>` is where **SNAPSHOT** versions such as `1.1.0-SNAPSHOT` are published.
- `<id>` is the repository identifier linking credentials in Maven `settings.xml`.
- `<url>` is the **artifact repository** endpoint, not an application endpoint like `https://app.example.org/health`.
- `distributionManagement` can be inherited from a parent POM so every module need not duplicate it.

**Do not confuse `<repositories>` with `<distributionManagement>`:**

- `<repositories>` primarily tells Maven where to **download/resolve project dependencies**.
- `<pluginRepositories>` serves **downloading/resolving Maven plugins**.
- `<distributionManagement>` tells Maven where to **publish the current project's artifacts**.

One repository can support both download and publish if config/permissions allow, yet declarations in these sections serve **different purposes**.

## 8. Credentials live in `settings.xml`, never hard-coded in the POM

If a repository requires authentication, never place passwords/tokens directly into a POM committed to Git.

In user Maven settings, e.g., `~/.m2/settings.xml`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>company-releases</id>
            <username>ci-publisher</username>
            <password>${env.MAVEN_RELEASE_TOKEN}</password>
        </server>
        <server>
            <id>company-snapshots</id>
            <username>ci-publisher</username>
            <password>${env.MAVEN_SNAPSHOT_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

This is a **configuration template**, not real credentials. Environment variable values must be supplied by CI's secret manager or a secure environment.

Key point: ***the server ID in settings must match the repository ID in `distributionManagement`***. If the POM uses `company-releases` while settings declares `company-release` (missing the `s`), Maven will not apply the wrong credentials automatically.

### Publisher security checklist

- Use **least-privilege credentials**: write access only to the repository needing publication.
- Store tokens in a secret store, never inline in source/POM.
- Never print `settings.xml` containing secrets into logs or issue trackers.
- Use HTTPS/TLS when publishing over a network.
- Separate SNAPSHOT and release tokens if supported by the repository system.
- Verify repository ID and corresponding URL before using alternate deployment targets; never pair an ID holding credentials for one URL with an untrusted URL.
- Combine approvals/protected branches with version locking before release.

**Trap:** Maven can resolve credentials by `server.id`. With alternate URLs or custom repository managers, verify that credentials are not sent to another host. Never treat a repository ID string as proof of a safe endpoint.

## 9. Release vs. SNAPSHOT during Maven `deploy`

Two common version types:

~~~xml
<version>1.0.0</version>
~~~

and:

~~~xml
<version>1.1.0-SNAPSHOT</version>
~~~

### Release `1.0.0`

Used as a stable version. An organization should treat a published release artifact as **immutable**: a given GAV must represent one controlled binary. Many repository managers enforce policies blocking redeployment of the same release version.

If release `1.0.0` has a bug, normally publish **`1.0.1`** rather than silently replacing `1.0.0`'s files in the remote repository.

### SNAPSHOT

Maven snapshots can be published repeatedly under the same logical SNAPSHOT version; a remote repository may use timestamped unique snapshots and `maven-metadata.xml` so Maven Resolver picks the corresponding build.

**Points to remember:**

- `mvn deploy` with a SNAPSHOT version normally selects `snapshotRepository` when configured.
- Filename structure may differ from a release JAR due to timestamps/build numbers.
- SNAPSHOT does not represent an immutable release build.
- Consumers using SNAPSHOT may resolve a different build depending on update policies/caching.
- CI/CD should not treat the word “SNAPSHOT” as proof of deploying the right source revision: record artifact coordinates, checksums, and provenance.

**Never** implicitly grab the latest SNAPSHOT for production deployment when reproducibility and rollback are required.

## 10. A CI/CD pipeline typically has two independent stages

Simple policy example:

~~~text
Commit
  |
  v
CI build: mvn clean verify
  |
  +-- tests / static checks / artifact validation
  |
  v
Publish: mvn deploy
  |
  v
Artifact repository: hello-service:1.0.0
  |
  v
Approval / release decision
  |
  v
CD: fetch exact hello-service:1.0.0 + checksum
  |
  v
Prepare runtime config / secrets
  |
  v
VM / Container / Kubernetes rollout
  |
  v
Health check / smoke test / observability
  |
  +-- healthy -> continue traffic
  |
  +-- unhealthy -> rollback
~~~

This is a **sample flow**; not every team must use two separate systems. Some places integrate CI/CD in one continuous workflow, yet separating **publication and rollout responsibilities** remains essential.

CI publish success = consumers can fetch the artifact from the Maven repository. CD deploy success = software is actually deployed into the environment and **verified running**.

## 11. Java 17 lab: a JAR with an HTTP health endpoint

To distinguish the two concepts, we create **a real runnable Java 17 project**. It uses `com.sun.net.httpserver.HttpServer` from JDK module `jdk.httpserver`, requiring no Spring Boot or external runtime libraries beyond the JDK.

Outcome:

- Maven builds an executable **plain JAR** with manifest `Main-Class`.
- `java -jar` starts an HTTP server on `127.0.0.1:18080`.
- `GET /health` returns `OK`.
- `GET /hello` returns a message string with the version.
- Maven Deploy Plugin can publish the JAR/POM to a test repository without **starting the server**.
- The application deployment step simulates copying the JAR to another directory and running `java -jar`.

Project:

~~~text
deploy-distinction-lab/
├── pom.xml
└── src/
    ├── main/
    │   └── java/dev/learning/release/HelloService.java
    └── test/
        └── java/dev/learning/release/HelloServiceTest.java
~~~

While studying, run from the `deploy-distinction-lab` directory containing `pom.xml` unless a command specifies another path.

### 11.1. Complete `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning.release</groupId>
    <artifactId>hello-service</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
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
                <version>3.2.5</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>dev.learning.release.HelloService</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.1.4</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Why does the lab POM omit `distributionManagement`?**

Because we want **to prevent accidentally publishing to an enterprise/production repository**. The lab passes `-DaltDeploymentRepository=lab::file:///...` directly when running Maven `deploy`. This keeps the target explicit and controllable.

The `distributionManagement` snippets in section 7 are examples for building real pipelines; **do not** copy them into the lab and run `deploy` against a URL you are not authorized to write to.

**This POM creates a plain executable JAR**:

- Maven JAR Plugin sets manifest `Main-Class`.
- Application runtime uses only the JDK, needing no fat JAR/nested dependencies.
- JUnit Jupiter has `test` scope and does not belong in the runtime JAR.
- `maven-deploy-plugin` has a pinned version, yet only publishes when reaching the `deploy` phase with a repository target.

### 11.2. `HelloService.java`

File `src/main/java/dev/learning/release/HelloService.java`:

~~~java
package dev.learning.release;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class HelloService {

    private HelloService() {
    }

    public static String message() {
        return "hello-service version=1.0.0";
    }

    public static String health() {
        return "OK";
    }

    private static void respond(
            HttpExchange exchange,
            int status,
            String body) throws IOException {

        byte[] data = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(status, data.length);

        try (OutputStream output = exchange.getResponseBody()) {
            output.write(data);
        }
    }

    public static void main(String[] args) throws IOException {
        String host = System.getProperty("app.host", "127.0.0.1");
        int port = Integer.parseInt(
                System.getProperty("app.port", "18080"));

        HttpServer server = HttpServer.create(
                new InetSocketAddress(host, port), 0);

        server.createContext("/health", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                respond(exchange, 405, "Method Not Allowed\n");
                return;
            }
            respond(exchange, 200, health() + "\n");
        });

        server.createContext("/hello", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                respond(exchange, 405, "Method Not Allowed\n");
                return;
            }
            respond(exchange, 200, message() + "\n");
        });

        server.start();

        System.out.println(
                "LISTENING http://" + host + ":" + port);
    }
}
~~~

**Explanation:**

1. `HttpServer` is an API included in JDK 17; when compiling/running with a suitable full JDK, no external dependency is needed.
2. Default host is `127.0.0.1`, allowing connections only from the local machine. This is a safe default for the lab.
3. Default port is `18080`, overridable via system property `-Dapp.port=...`.
4. `GET /health` returns body `OK\n`; `GET /hello` returns `hello-service version=1.0.0\n`.
5. Other HTTP methods receive status 405. This behavior is intentional for verifiability.
6. `respond` writes UTF-8 responses and closes the response body cleanly.
7. `server.start()` starts the HTTP server and the program stays running to serve requests.
8. `LISTENING ...` is printed when the HTTP server starts; it **is not** proof that load balancers or external clients can connect.
9. `app.host=0.0.0.0` can be used when a container needs to accept connections from outside its namespace, yet requires appropriate firewall/network and authentication controls. Never expose a service broadly in production just because it works.
10. If the port is busy or bind permission is denied, startup can fail. That is a runtime issue, **distinct from Maven repository publication**.

### 11.3. `HelloServiceTest.java`

File `src/test/java/dev/learning/release/HelloServiceTest.java`:

~~~java
package dev.learning.release;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class HelloServiceTest {

    @Test
    void exposesVersionMessage() {
        assertEquals(
                "hello-service version=1.0.0",
                HelloService.message());
    }

    @Test
    void exposesHealthyPayload() {
        assertEquals("OK", HelloService.health());
    }
}
~~~

These two tests verify business strings **without starting an HTTP server** or opening a network port. They illustrate unit tests in Maven's `test` phase. The `curl` step below acts as a smoke/integration test of the actual application process.

**Key distinction:** JUnit PASSING **does not guarantee** Maven repository publication succeeded, nor does it guarantee the deployed process is healthy.

## 12. Build + inspect the artifact before publishing

From the project root:

~~~bash
mvn -version
java -version
mvn -B -ntp clean verify
~~~

With JDK 17+ and working Maven/artifact repositories:

- Java sources compile.
- Two JUnit tests PASS.
- Maven creates `target/hello-service-1.0.0.jar`.
- Since JAR Plugin configured `Main-Class`, the JAR can run via `java -jar`.
- Maven finishes with `BUILD SUCCESS`.

Inspect classes:

~~~bash
jar tf target/hello-service-1.0.0.jar
~~~

Key entries:

~~~text
dev/learning/release/HelloService.class
META-INF/MANIFEST.MF
~~~

The lines above are **two entries to look for**, not the complete listing.

### Inspecting the manifest

In a separate inspection directory, using the JDK:

~~~bash
mkdir inspect
cd inspect
jar --extract --file ../target/hello-service-1.0.0.jar META-INF/MANIFEST.MF
~~~

Read `inspect/META-INF/MANIFEST.MF` (working directory is currently `inspect`) to see:

~~~text
Main-Class: dev.learning.release.HelloService
~~~

The manifest may contain other attributes in non-fixed order. Do not confuse an executable JAR here with a Spring Boot executable JAR: this demo has no `BOOT-INF/lib` or Spring Boot Loader.

Return to the project root before running subsequent commands:

~~~bash
cd ..
~~~

The step above is a Unix-like shell example. On Windows PowerShell, `mkdir inspect` and `cd inspect` normally also work, though shell file-reading commands vary by OS; JDK `jar --extract` is the primary tool.

## 13. Running the app locally first: this is not Maven `deploy` yet

Command:

~~~bash
java -jar target/hello-service-1.0.0.jar
~~~

starts the HTTP server. Line printed by Java `main` (assuming the default port is free):

~~~text
LISTENING http://127.0.0.1:18080
~~~

The process **keeps running** and does not exit immediately after printing this line. In another terminal, call:

~~~bash
curl --fail --silent http://127.0.0.1:18080/health
curl --fail --silent http://127.0.0.1:18080/hello
~~~

Corresponding HTTP bodies, each ending with a newline:

~~~text
OK
hello-service version=1.0.0
~~~

`curl --fail` returns a nonzero exit code on many HTTP error statuses; however, a production health check also needs timeouts, TLS, DNS/reachability, and dependency readiness checks.

To stop the lab process, press `Ctrl+C` in the terminal running Java. **No artifact has been published to a Maven deployment repository** just because you ran `java -jar`.

## 14. Maven `deploy` into a test file repository

This is a **publication** exercise, not a server rollout. Use `file://` to avoid needing company repository credentials.

### 14.1. Preparing on Linux/macOS

Create a separate directory outside the Maven local repository:

~~~bash
mkdir -p /tmp/maven-publication-lab
~~~

From the Maven project root:

~~~bash
mvn -B -ntp clean deploy \
  -DaltDeploymentRepository=lab-repo::file:///tmp/maven-publication-lab
~~~

The lines above use Unix shell `\` continuation; it can be written on one line:

~~~bash
mvn -B -ntp clean deploy -DaltDeploymentRepository=lab-repo::file:///tmp/maven-publication-lab
~~~

In Maven Deploy Plugin **3.x**, the format is:

~~~text
id::url
~~~

Not the legacy `id::layout::url` format from Deploy Plugin 2.x.

### 14.2. Preparing on Windows PowerShell

Create the directory:

~~~powershell
New-Item -ItemType Directory -Force -Path "C:\maven-publication-lab"
~~~

Run inside the project directory:

~~~powershell
mvn -B -ntp clean deploy "-DaltDeploymentRepository=lab-repo::file:///C:/maven-publication-lab"
~~~

Use an absolute file URI of the form `file:///C:/...`, rather than arbitrarily piecing together `file://C:\...`. When paths contain spaces, ensure proper URI encoding/quoting.

### What the Maven command executes

With the lab POM using Maven Deploy Plugin 3.1.4:

1. Maven runs the full default lifecycle up to `deploy`.
2. Compiler/JUnit/JAR Plugin build the tested artifact.
3. The `install` phase places the artifact/POM into the **local Maven repository**.
4. Deploy Plugin publishes the artifact/POM to `file:///tmp/maven-publication-lab` or the specified Windows path.
5. No Java web server is launched or restarted by Deploy Plugin in this POM.

**Important:** although the target is on the local filesystem, here it is designated as the **deploy repository**, serving a different role from default `~/.m2/repository`. This file repository merely simulates a remote Maven artifact repository, not a production application server.

## 15. Inspecting Maven publication results

On Linux/macOS, after publishing:

~~~bash
ls -l /tmp/maven-publication-lab/dev/learning/release/hello-service/1.0.0/
~~~

On Windows PowerShell:

~~~powershell
Get-ChildItem "C:\maven-publication-lab\dev\learning\release\hello-service\1.0.0"
~~~

Main files:

~~~text
hello-service-1.0.0.jar
hello-service-1.0.0.pom
~~~

Checksums/metadata generated by Maven repository transport/plugins may also exist. Never assert “only two files are allowed.”

**At this point, the Java HTTP service does not magically appear on port 18080.** The Maven repository holds files. You still need **an application deployment process** to run the file in the target environment.

### Distinguishing two “deploy succeeded” statements

- “Maven deploy succeeded”: artifact/POM at exact GAV exist in the Maven publication repository.
- “Application deploy succeeded”: the right versioned JAR/image is placed in runtime and process/health/traffic are verified.

If Maven logs report `BUILD SUCCESS` and `Uploading ...`, that is evidence of publication. If you need to prove the application is running, check the runtime/process, not just Maven output.

## 16. Simulating application deployment without a real server

After building, simulate an application server using an **independent directory**.

Linux/macOS:

~~~bash
mkdir -p /tmp/hello-server/releases/1.0.0
cp target/hello-service-1.0.0.jar \
   /tmp/hello-server/releases/1.0.0/hello-service.jar
~~~

Run the version in the “server folder” in the first terminal:

~~~bash
java -Dapp.port=18080 \
     -jar /tmp/hello-server/releases/1.0.0/hello-service.jar
~~~

Expected stdout line from the app:

~~~text
LISTENING http://127.0.0.1:18080
~~~

In the second terminal:

~~~bash
curl --fail --silent http://127.0.0.1:18080/health
curl --fail --silent http://127.0.0.1:18080/hello
~~~

Responses:

~~~text
OK
hello-service version=1.0.0
~~~

**Now** we have steps resembling application deployment: copying the binary to a runtime location, starting the process, and probing endpoints. Because it uses `/tmp` on **the same machine**, this is only a **simulation**, not a production application deployed on another host.

### Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force -Path "C:\hello-server\releases\1.0.0"
Copy-Item "target\hello-service-1.0.0.jar" "C:\hello-server\releases\1.0.0\hello-service.jar"
java -Dapp.port=18080 -jar "C:\hello-server\releases\1.0.0\hello-service.jar"
~~~

Run `curl.exe http://127.0.0.1:18080/health` in another terminal. When PowerShell aliases `curl` to its own cmdlet, `curl.exe` is unambiguous.

**Do not run two applications listening on port 18080 on the same host.** Stop the old process with `Ctrl+C` before starting another version, or intentionally pick a different port.

## 17. Simulating the difference with two verification questions

### Case A: Maven publish only

~~~bash
mvn -B -ntp clean deploy -DaltDeploymentRepository=lab-repo::file:///tmp/maven-publication-lab
~~~

Check:

~~~bash
ls /tmp/maven-publication-lab/dev/learning/release/hello-service/1.0.0/
~~~

Answer: **JAR/POM exist in the repository**, yet **this is insufficient proof** that a service is running.

### Case B: running the application only

~~~bash
java -jar target/hello-service-1.0.0.jar
~~~

Check:

~~~bash
curl --fail http://127.0.0.1:18080/health
~~~

Answer: **the service process is running**; this command **does not publish the JAR/POM** to a Maven repository.

### Case C: combining into CI/CD

~~~text
mvn clean verify
      |
      v
mvn deploy (publish artifact)
      |
      v
CD fetches exact versioned artifact
      |
      v
Copy / image / rollout
      |
      v
Health check + traffic + rollback
~~~

This is controlled composition, rather than assuming a default Maven command does everything.

## 18. What does a real server usually need beyond a JAR file?

When deploying an application onto a VM/Linux server, additional steps may include:

1. **Select the tested artifact**: version, checksum, provenance, and signatures when available.
2. **Download the artifact** from the Maven repository or CI artifact store per policy.
3. **Place the binary** into a release-specific location without messy overwrites.
4. **Configure runtime**: compatible JDK/JRE, environment variables, JVM args, config files, and secrets.
5. **Configure permissions**: service user/group, file ownership, directories.
6. **Configure process supervision**: `systemd`, container runtime, or appropriate process manager.
7. **Control ports/networking**: firewall, reverse proxy, TLS, authentication, service discovery.
8. **Graceful restart/rollout**: avoid downtime when high availability is required.
9. **Health/readiness**: verify HTTP, database connectivity, or relevant business tasks.
10. **Post-deploy observability**: logs, metrics, traces, alerts, error rates.
11. **Rollback**: keep the previous release and switch traffic back if the new release fails.

A Maven repository **handles none of these tasks**. A properly stored release artifact is only the input material for the rollout step.

## 19. `systemd` example: launching an app on a VM

This is a **conceptual template for a Linux server with systemd**, not a script to run directly on a study machine. Before real use, provision user/app directories, install the JDK, and configure permissions.

Suppose CD placed the binary at:

~~~text
/opt/hello-service/releases/1.0.0/hello-service.jar
~~~

Sample systemd unit:

~~~ini
[Unit]
Description=Hello Service Java 17
After=network.target

[Service]
Type=simple
User=helloapp
Group=helloapp
WorkingDirectory=/opt/hello-service
ExecStart=/usr/bin/java -Dapp.host=127.0.0.1 -Dapp.port=18080 -jar /opt/hello-service/releases/1.0.0/hello-service.jar
Restart=on-failure
RestartSec=5
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
~~~

Key points:

- `User`/`Group` must exist and hold least-privilege permissions.
- `ExecStart` points to the **JAR transferred to the runtime environment**, not a remote Maven repository URL.
- The demo app binds loopback; exposing it off-host requires a reverse proxy/network policy or intentional binding.
- `Restart=on-failure` is process management, not Maven Deploy Plugin behavior.
- `SuccessExitStatus=143` is an option when the Java process exits with this code; verify how your actual JVM/process wrapper handles SIGTERM.
- The systemd unit has no awareness of GAVs; CD must resolve the exact release path.

When configuring on an administered server, operations may include:

~~~bash
sudo systemctl daemon-reload
sudo systemctl enable --now hello-service
sudo systemctl status hello-service
curl --fail http://127.0.0.1:18080/health
~~~

**Do not treat the commands above as a lab to run** unless you own/administer that service. Learners should practice safely with `/tmp/hello-server` first.

### Rollback via release paths

In practice, maintain:

~~~text
/opt/hello-service/releases/
├── 1.0.0/hello-service.jar
└── 1.0.1/hello-service.jar
~~~

A rollback pipeline can switch the systemd unit/symlink or release pointer back to the prior version and restart/health-check. Deleting version `1.0.1` from the Maven repository **does not** replace rolling back the running process.

## 20. Container/Kubernetes is application deployment, not Maven repository deploy

Another pipeline might do:

~~~text
Maven build → executable JAR → Docker image → Container registry
                                                |
                                                v
                                           Kubernetes rollout
                                                |
                                                v
                                           Health/readiness
~~~

Maven Deploy Plugin **publishes JAR/POM to a Maven repository**. Meanwhile:

- `docker build` creates an OCI/container image.
- `docker push` publishes the image to a **container registry**, not a Maven artifact repository.
- `kubectl apply`/`kubectl set image`/Helm/GitOps modifies resources in the cluster.
- `kubectl rollout status` evaluates workload rollout status; add application smoke/functional checks if required.

### Illustrative Dockerfile for the lab's Java 17 JAR

~~~dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY target/hello-service-1.0.0.jar /app/hello-service.jar
EXPOSE 18080
ENTRYPOINT ["java", "-Dapp.host=0.0.0.0", "-Dapp.port=18080", "-jar", "/app/hello-service.jar"]
~~~

This is an **illustrative Dockerfile**, not a file pre-existing in the default lab project. Use after the project passes `mvn clean package`, with `target/` inside the Docker build context.

Local build/run example:

~~~bash
docker build -t hello-service:1.0.0 .
docker run --rm -p 18080:18080 hello-service:1.0.0
~~~

In another terminal:

~~~bash
curl --fail http://127.0.0.1:18080/health
~~~

Because the app binds `0.0.0.0` inside the container, Docker port mapping forwards requests from the host. **`EXPOSE`** is metadata and does not automatically publish a port; `-p` creates the port mapping in the Docker demo.

**Security:** `0.0.0.0` makes the server listen on all interfaces inside the container. Production requires network policies, reverse proxies, TLS, and authentication tailored to the application. Image tag `17-jre` is mutable; strict releases should pin by digest and scan images.

**You cannot claim** `mvn deploy` handles Docker steps just because a Maven project produces a JAR used to build an image.

## 21. `distributionManagement` is not where you specify the app runtime server

A conceptual configuration error:

~~~xml
<distributionManagement>
    <repository>
        <id>prod-web</id>
        <url>https://app.example.org/health</url>
    </repository>
</distributionManagement>
~~~

This is an **anti-example**. The `/health` URL is the application's HTTP endpoint, not a Maven repository transport endpoint for uploading artifacts and metadata per repository layout. Deploy Plugin will never interpret that as a location to execute code.

Properly:

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.org/maven-releases</url>
    </repository>
</distributionManagement>
~~~

and the production application uses **separate deployment configuration**, such as Kubernetes manifests, VM release scripts, or a managed deployment service.

Two URLs may belong to the same organization yet serve completely different purposes.

## 22. `altDeploymentRepository`: well-suited for labs and CI

In Deploy Plugin 3.x, you can change the publication destination without editing the POM:

~~~bash
mvn deploy -DaltDeploymentRepository=lab-repo::file:///tmp/maven-publication-lab
~~~

Format:

~~~text
<repository-id>::<repository-url>
~~~

Meaning:

- ID is the repository name used to identify and (if applicable) map to Maven settings server credentials.
- URL is the artifact publication destination.
- There is no `layout` segment as in Deploy Plugin 2.x.

The plugin has dedicated user properties:

- `altDeploymentRepository`: general alternative repository.
- `altReleaseDeploymentRepository`: alternative repository for releases.
- `altSnapshotDeploymentRepository`: alternative repository for snapshots.

When multiple types exist, understand the precedence order documented for your plugin version. A CI policy can use separate release/snapshot URLs to keep snapshots from polluting release repositories.

**Safety note:** Never pass a server ID holding production credentials together with an untrusted URL. Beyond accurate syntax, restrict where CI is allowed to publish.

## 23. `deploy:deploy-file` differs from `deploy:deploy`

A JAR built outside Maven, such as:

~~~text
third-party/vendor-tool-1.0.jar
~~~

can be published via the goal:

~~~bash
mvn org.apache.maven.plugins:maven-deploy-plugin:3.1.4:deploy-file \
    -Dfile=third-party/vendor-tool-1.0.jar \
    -DgroupId=dev.vendor \
    -DartifactId=vendor-tool \
    -Dversion=1.0.0 \
    -Dpackaging=jar \
    -DrepositoryId=lab-repo \
    -Durl=file:///tmp/maven-publication-lab
~~~

This is a **Unix-like illustrative command** that runs only if the vendor JAR file actually exists. It is not part of the main Java 17 lab.

Behavior:

- Publishes one artifact file using specified coordinates/URL.
- If the vendor supplies an accurate POM, pass `-DpomFile=...` to preserve true dependency metadata.
- Without a POM, the plugin can generate a minimal POM per appropriate option/default; it **cannot automatically infer** all transitive dependencies of the binary.
- `deploy-file` **still does not start the application on a VM**.

**Do not invoke `deploy-file` for a regular Maven project when `mvn deploy` already handles main artifact, POM, and attached artifacts consistently.**

## 24. Deploy Plugin supports many parameters, yet does not replace CD

| Parameter | Practical meaning |
| --- | --- |
| `altDeploymentRepository` | Overrides Maven publication target |
| `altReleaseDeploymentRepository` | Overrides target for releases |
| `altSnapshotDeploymentRepository` | Overrides target for SNAPSHOTs |
| `maven.deploy.skip` | Skips publication goal per supported mode |
| `deployAtEnd` | Defers publication in multi-module builds to reduce partial deploys |
| `retryFailedDeploymentCount` | Retry count on repository transfer errors, within plugin limits |
| `allowIncompleteProjects` | Permits certain projects lacking a main artifact (use only when packaging is understood) |

In plugin 3.x, `skip` can accept:

~~~text
true
releases
snapshots
false
~~~

Depending on the exact version, invalid values can fail the build; never write `-Dmaven.deploy.skip=something` assuming it safely evaluates to false.

### Example checking without publishing

~~~bash
mvn -B -ntp deploy -Dmaven.deploy.skip=true
~~~

Build/test/install steps prior to `deploy` may still run, yet the artifact upload goal is skipped. **`BUILD SUCCESS` here does not prove a new artifact exists in the repository**.

Therefore, release CI should never silently leave `skip=true` or `skip=releases` when the goal is publishing a release.

## 25. `deployAtEnd` is not a transaction

In a multi-module Maven reactor, if each module deploys immediately upon reaching the `deploy` phase, a later module failure can leave **some artifacts already published**.

Maven Deploy Plugin supports:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-deploy-plugin</artifactId>
    <version>3.1.4</version>
    <configuration>
        <deployAtEnd>true</deployAtEnd>
    </configuration>
</plugin>
~~~

This is a **POM fragment** placed inside `<build><plugins>` or an appropriate inherited configuration of a multi-module project.

Idea: defer publication until the end of the reactor to reduce the chance that only a few modules uploaded while others failed.

**However:** `deployAtEnd=true` does not make publication a database transaction with atomic commit/rollback. If uploading multiple artifacts/repositories fails midway, some remote uploads may already exist. Exact behavior depends on plugin version, reactor modules, and repository manager.

Production releases may require staging repositories, release promotion, and immutable coordinate controls, not just a single Maven flag.

## 26. Maven local repo, Maven remote repo, and server runtime

Three distinct places:

~~~text
1. Local Maven repository:
   ~/.m2/repository/...
   Used to resolve/install artifacts in the build environment.

2. Maven remote/deployment repository:
   https://repo.example.org/maven-releases/...
   Used to publish/share artifacts for consumer builds.

3. Application runtime:
   /opt/hello-service/releases/1.0.0/hello-service.jar
   or a container image running in a cluster.
   Used to serve requests/jobs to end users.
~~~

This separation also explains why:

- A developer running `mvn install` on a laptop does not change production.
- CI running `mvn deploy` and uploading cleanly does not automatically start a server process.
- An SRE running `systemctl restart` does not publish a Maven artifact.
- A Kubernetes image rollout does not necessarily use the Maven Deploy Plugin.
- A consumer Maven downloading a dependency from a remote repository does not equal **deploying an application**.

## 27. “Deploy succeeded” must have separate acceptance criteria

### Maven artifact publication checks

- Does the repository endpoint have the exact GAV path?
- Are JAR/WAR/POM complete?
- Does the version match release/SNAPSHOT type?
- Are attached source/javadoc artifacts (if required by policy) published?
- Does the checksum/digest match the built artifact?
- Did the Maven log show successful upload?
- Can a consumer build from a clean environment resolve those coordinates?
- Are repository policies (immutability, signatures, provenance, retention) respected?

### Application deployment checks

- Was the exact tested **artifact/image version/digest** placed into runtime?
- Is the process/container actually running?
- Are environment configs/secrets right?
- Are ports, DNS, TLS, and routing working?
- Do HTTP health/readiness endpoints pass?
- Do smoke tests and critical workflows pass?
- Are post-rollout error rates/latency/resource usage normal?
- Is the previous artifact/image retained and ready for rollback?
- Are deployment events/metrics recorded for traceability?

A Maven build report cannot substitute for production health/readiness reports.

## 28. Why use the same artifact across environments?

A common anti-pattern:

~~~text
Build 1.0.0 on developer machine → publish
Rebuild same GAV 1.0.0 in CI staging → deploy staging
Rebuild same GAV 1.0.0 in CI production → deploy production
~~~

If the three builds produce different bytecode/dependency graphs, the shared version label `1.0.0` is no longer enough to prove “the tested build is what is running.”

Better strategy:

~~~text
Build once → test → record checksum/digest
     |
     v
Publish immutable artifact
     |
     +-- deploy staging from that exact binary
     |
     +-- promote/deliver production from that exact binary
     |
     +-- roll back using a known artifact/version
~~~

This is **artifact promotion**. For container images, use digests rather than mutable tags alone when immutability is required.

Maven Deploy Plugin contributes to the **publish Maven artifact** branch, yet does not single-handedly complete full deployment governance.

## 29. Maven coordinates are insufficient to identify a running process

Maven dependency coordinates:

~~~text
dev.learning.release:hello-service:1.0.0
~~~

identify the requested Maven artifact. Yet when a service runs on a host, you also need:

- Digest of the executed JAR/image.
- Runtime Java version.
- Startup flags and environment configuration.
- Instance/host/pod identity.
- Deployment timestamp and release commit/build provenance.
- Health checks, traffic, and runtime metrics.

If the version text in code says `1.0.0` while the running process still uses an older JAR, `GET /hello` can print stale output. That is why the demo checks **both the file repository** and **the HTTP endpoint** in two separate steps.

In production deployments, expose a read-only endpoint with safe release metadata and reconcile it against the artifact manifest/digest chosen by CD. **Never expose secrets or sensitive internal details** via the endpoint.

## 30. Maven Deploy Plugin does not replace Docker/Helm/Cargo/Jib goals

Several tools use the word “deploy” for different actions:

- Maven Cargo Plugin can manipulate containers/application servers per its own goals/config.
- Some plugins offer goals that upload to or restart servers.
- Maven Jib Plugin builds/pushes container images per config.
- Spring Boot Maven Plugin can build OCI images via buildpacks.
- Docker CLI has `docker push` to publish images to a registry.
- Kubernetes controllers execute rollouts when desired state changes.

These operations **are not identical** to Maven Deploy Plugin `deploy:deploy`. Each plugin has its own goals, lifecycle bindings, permissions, and outputs.

**Read the exact goal name in Maven logs**, such as `maven-deploy-plugin:3.1.4:deploy`, rather than merely searching for the word “deploy.”

## 31. Explaining common Maven messages

A successful build may print lines representing:

~~~text
... compiler:compile ...
... surefire:test ...
... jar:jar ...
... install:install ...
... deploy:deploy ...
BUILD SUCCESS
~~~

This is a **simplified goal diagram**, not literal output from one run. Exact versions/goal execution IDs and detailed log order depend on Maven configuration.

In Deploy Plugin, logs may show:

~~~text
Uploading to lab-repo: file:///tmp/maven-publication-lab/...
Uploaded to lab-repo: file:///tmp/maven-publication-lab/...
~~~

That is evidence of publication, **not a log from the Java HTTP process**.

Conversely, the line:

~~~text
LISTENING http://127.0.0.1:18080
~~~

is printed by `HelloService.main` when the process starts, not a sign the POM was published to a Maven repository.

## 32. Common error table and troubleshooting

| Symptom | Likely cause | Verification method |
| --- | --- | --- |
| `mvn deploy` reports missing repository | Missing `distributionManagement`/`altDeploymentRepository` | Inspect effective POM model and CLI properties |
| Repository returns 401/403 | Wrong credentials or publish permissions | Compare server ID, token scopes, and real URL |
| Maven picks wrong release/snapshot repository | Wrong POM version or `distributionManagement` | Check `version` and `snapshotRepository` |
| `altDeploymentRepository` syntax error | Used plugin 2.x `id::layout::url` syntax | For plugin 3.x use `id::url` |
| Maven deploy succeeds yet service stays on old version | Artifact published without rollout | Check CD job, process/image digest, and endpoint |
| Server runs a different JAR than published | CD picked wrong file/tag/cache | Compare checksums/digests and release path |
| Tests PASS, server fails to start | Port busy, missing runtime/config, permission error | Run artifact in target environment; read process logs |
| Docker port mapping unreachable | App bound loopback inside container | Use appropriate host binding and control networking |
| Artifact in local `.m2` yet absent remotely | Only ran `install`, not `deploy`, or skipped deploy | Inspect Deploy Plugin log and remote repository listing |
| Remote JAR/POM right yet consumer cannot resolve | Different `repositories`/mirror/credentials/metadata | Inspect effective settings, Maven Resolver diagnostics |
| File repo deploy works yet HTTPS repo fails | URL/auth/TLS/network/policy differs | Investigate actual remote transport and server credentials |
| 409 or repository rejects release | Immutable/version redeploy policy | Use a new version per release process |
| SNAPSHOT published yet runtime stale | Missing CD trigger or incomplete rollout | Inspect deployment events and image/JAR digest |
| CI `BUILD SUCCESS` yet nothing uploaded | `maven.deploy.skip=true` or goal didn't run as expected | Inspect actual execution logs |
| Some modules published, another failed | Multi-module partial deployment | Consider `deployAtEnd`/staging and repository governance |
| `deploy-file` fails to run | Vendor file path missing or incomplete metadata | Check file path/`pomFile` and goal arguments |
| `Main-Class` not found on `java -jar` | JAR not executable or wrong manifest | Inspect JAR manifest |
| Application returns 503 after rollout | Runtime dependency not ready | Check readiness/dependencies and rollback policy |
| Health check returns 200 yet business logic fails | Health check too shallow, smoke tests missing | Check critical endpoints and metrics |
| Rolled back yet process remains old | Deployment pointer/restart/traffic didn't switch | Verify release path, instance/image, and load balancer |

**Do not guess** that an `HTTP 403` error is an application server permission error: if it occurs at the Maven Upload step, it likely relates to **Maven repository** permissions; if it occurs calling `/health`, it is a **runtime endpoint** issue. Inspect where it originated and which HTTP host returned it.

## 33. Debug workflow: Maven `deploy` green yet app not updated

If an operator says “we ran `mvn deploy` yet production hasn't changed,” proceed as follows:

1. Read actual Maven logs: did the Maven Deploy Plugin goal run or was it skipped?
2. Identify the repository URL receiving artifacts, GAV, and timestamp/version.
3. Verify the JAR/POM artifacts actually exist on the repository.
4. Check the CI/CD trigger: did publication trigger the application deployment pipeline?
5. If triggered, check which artifact and digest/checksum CD downloaded.
6. Compare the published artifact's digest against the running binary/image.
7. Check target environment/namespace/host; you may have deployed to staging instead of production.
8. Inspect rollout events, systemd logs, or Kubernetes deployment/pod status.
9. Call health/readiness and a safe version/feature endpoint.
10. Read logs/metrics for startup/permission/port/secret failures.
11. If unhealthy, roll back per policy; never blindly re-run Maven deploy.
12. Record root cause: publication error, pipeline handoff, artifact selection, or runtime rollout.

By separating these concerns, “app didn't come up” does not immediately trigger editing `distributionManagement` in the POM when the fault lies purely in CD runtime configuration.

## 34. Security and release governance

### 34.1. Artifact repository

- Dedicated publish tokens; never use admin credentials.
- Protect release repos to prevent overwriting releases.
- Run dependency/SBOM scans and malware/vulnerability checks appropriately.
- Sign/record provenance if the release pipeline requires supply-chain assurance.
- Ensure only protected branches/tags can publish releases.
- Never use snapshots in production when policy demands immutable artifacts.
- Maintain appropriate retention and read permissions for consumers.
- Whenever alternate repository URLs change, review endpoints and credential bindings.

### 34.2. Application runtime

- Use a dedicated service account; do not run Java processes as root unnecessarily.
- Deliver secrets via vault/secret manager; never package passwords in JARs/POMs.
- Pin/update JDK/JRE versions safely.
- Apply proper network policies, firewalls, TLS, and authentication for workloads.
- Liveness differs from readiness: a live process is not necessarily ready for traffic.
- Logs/metrics must never contain tokens, personal data, or full environments.
- Rolling/canary/blue-green deployments must have smoke tests and rollback plans.
- Restrict who/what has permission to deploy to production.

**Maven deploy to a repo requires no application server admin rights.** Conversely, someone deploying the application does not necessarily need permission to publish Maven artifacts. Separating permissions limits blast radius if a credential is compromised.

## 35. How do web apps and WAR deploys to Tomcat differ?

Distinguish three cases:

1. **`mvn deploy`**: publishes `my-app.war` and `my-app.pom` to a Maven artifact repository via Maven Deploy Plugin.
2. **Deploying a WAR to Tomcat**: copying/uploading the WAR to a Tomcat instance or using a Tomcat/Cargo plugin/API so the server loads the app; this is **application deployment**.
3. **Spring Boot executable JAR**: building an executable JAR and running `java -jar` on a VM/container or image; this is also **application deployment**.

Same word “deploy,” yet **destination and success criteria differ**.

A Spring Boot JAR may be published to a Maven repository and rolled out by CD hours later. A WAR may be installed into Tomcat by a pipeline without ever being published to a Maven repository (though retaining controlled release artifacts is still generally advisable).

Do not define concepts purely by `.jar` vs. `.war` extension.

## 36. Self-check after each lab step

| Step | Command | Success indicator | What it does NOT prove |
| --- | --- | --- | --- |
| Build/test | `mvn clean verify` | Tests PASS, JAR in `target` | Not published to repository |
| Run locally | `java -jar target/...jar` | `/health` returns `OK` | No remote publication |
| Maven publish | `mvn clean deploy -DaltDeploymentRepository=...` | Repository has JAR/POM | Runtime service not started |
| Simulated deploy | Copy JAR to server folder and `java -jar` | Process runs from release folder | Does not verify repository auth |
| Runtime smoke | `curl /health` and `curl /hello` | Endpoints respond | Does not prove all business logic |
| Production release | CD selects artifact/digest then rolls out | Health/traffic/metrics and policy PASS | Cannot be inferred from Maven `BUILD SUCCESS` alone |

Lab outcomes depend on environment: port 18080 must be free; JDK and Maven must be runnable; plugins/JUnit are resolved by Maven from a valid repository. Do not claim to have run these commands on the reader's machine; sample outputs are **expected results given the provided code and configuration**.

## 37. Exercises with answers

1. **Where does `mvn deploy` send artifacts by default?**  
   **Answer:** The configured Maven deployment repository, not an application VM.

2. **Does Maven `deploy` automatically start a JVM on a server?**  
   **Answer:** Not under default Maven Deploy Plugin behavior.

3. **When invoking Maven `deploy`, does the `install` phase run before `deploy`?**  
   **Answer:** Yes, in the default lifecycle.

4. **What is the purpose of `distributionManagement`?**  
   **Answer:** Specifies artifact publication targets, including release/snapshot repositories.

5. **Where should repository credentials live?**  
   **Answer:** Maven settings `<servers>` / secret manager, never hard-coded in the POM.

6. **What value must a settings Server ID match?**  
   **Answer:** The repository ID of the publish target.

7. **How does `<repositories>` differ from `<distributionManagement>`?**  
   **Answer:** `repositories` primarily downloads dependencies; `distributionManagement` publishes project artifacts.

8. **Can Maven `deploy` succeed while the production app stays on an old version?**  
   **Answer:** Yes; CD rollout is a separate step.

9. **Should a release repository allow overwriting an existing GAV?**  
   **Answer:** Normally no; immutable release policy is required.

10. **Can a SNAPSHOT artifact change content under the same logical version?**  
    **Answer:** Yes, per snapshot publishing/resolution policies.

11. **What is the main Maven Deploy Plugin goal for a Maven project?**  
    **Answer:** `deploy:deploy`.

12. **Which goal handles a binary built outside Maven?**  
    **Answer:** `deploy:deploy-file`.

13. **Why might `deploy-file` with a generated minimal POM miss information?**  
    **Answer:** It does not automatically infer transitive dependencies.

14. **What is the `altDeploymentRepository` syntax in plugin 3.x?**  
    **Answer:** `id::url`.

15. **Is using the 2.x format `id::layout::url` valid in plugin 3.x?**  
    **Answer:** No; the format changed.

16. **Is a `file://` repository an application server?**  
    **Answer:** No; it simulates a Maven artifact publication target.

17. **In the lab, what does the `/health` endpoint return?**  
    **Answer:** HTTP body `OK\n` with status 200 for GET.

18. **What does the `/hello` endpoint return?**  
    **Answer:** `hello-service version=1.0.0\n`.

19. **What command runs the JAR after building in the lab?**  
    **Answer:** `java -jar target/hello-service-1.0.0.jar`.

20. **Does `java -jar` publish a Maven POM?**  
    **Answer:** No.

21. **Why does the lab POM configure `Main-Class`?**  
    **Answer:** So the plain JAR can run with `java -jar` without fat packaging.

22. **Does the demo JAR need Spring Boot at runtime?**  
    **Answer:** No; it uses JDK `HttpServer`.

23. **In a container, why does the example use `app.host=0.0.0.0`?**  
    **Answer:** So the app listens on container interfaces, allowing port mapping to reach it.

24. **Does Docker `EXPOSE` automatically open a host port?**  
    **Answer:** No; `docker run -p` creates the port mapping in the example.

25. **Where does `docker push` publish?**  
    **Answer:** A container registry, not a Maven repository.

26. **What does `kubectl rollout` relate to?**  
    **Answer:** Workload change status inside a Kubernetes cluster.

27. **Can `maven.deploy.skip=true` prevent publication from happening?**  
    **Answer:** Yes; `BUILD SUCCESS` does not guarantee artifacts uploaded.

28. **Does `deployAtEnd=true` guarantee an atomic transaction across all artifacts?**  
    **Answer:** No.

29. **If runtime health fails, should you simply re-run `mvn deploy`?**  
    **Answer:** No; investigate CD/runtime and roll back per policy.

30. **What is needed to prove an artifact was published?**  
    **Answer:** Repository contains exact JAR/POM/GAV and transfer succeeded.

31. **What is needed to prove an app was deployed?**  
    **Answer:** Right runtime version/digest, running process, and passing health/smoke checks.

32. **Why is artifact promotion needed?**  
    **Answer:** Ensures the exact tested binary moves through staging/production.

33. **Is the same GAV enough to prove the runtime binary is right?**  
    **Answer:** No; reconcile checksums/digests and deployment metadata.

34. **Is a Maven Repo 401/403 necessarily an app HTTP endpoint error?**  
    **Answer:** No; inspect the host and which step raised the error.

35. **What happens if an application deployment plugin is bound to Maven's `deploy` phase?**  
    **Answer:** It may cause custom server side effects due to that plugin; that is not default Maven Deploy Plugin behavior.

36. **When should a release repository be used instead of a snapshot repository?**  
    **Answer:** When publishing a stable/immutable release version.

37. **Does Maven `deploy` manage `systemd` services?**  
    **Answer:** Not under default plugins.

38. **Does a `/health` endpoint returning 200 prove all business functionality works?**  
    **Answer:** No; appropriate smoke/integration tests and metrics are needed.

39. **How should you investigate an app that hasn't updated after Maven publication?**  
    **Answer:** Check CD trigger, artifact digest, environment, rollout, and health.

40. **What is the core takeaway of the lesson?**  
    **Answer:** Maven `deploy` = **publish artifact**; application deployment = **deliver the runnable release to an environment and verify it works**.

## 38. Verification checklist before releasing

### Maven publication side

- [ ] Run project-approved Maven/JDK/Plugin versions.
- [ ] Run full tests/quality gates before publication.
- [ ] Know artifact coordinates: `groupId`/`artifactId`/`version`/`packaging`/`classifier`.
- [ ] Verify `distributionManagement` or alternate repository URL matches the environment.
- [ ] Releases go to releases repo, SNAPSHOTs go to snapshots repo per policy.
- [ ] Settings server IDs match repository IDs.
- [ ] Never commit tokens/passwords to Git or print secrets to logs.
- [ ] Avoid accidental `maven.deploy.skip=true`.
- [ ] Never confuse local `install` with remote `deploy`.
- [ ] Verify JAR/WAR/POM and attached artifacts in the repository.
- [ ] Verify checksums/digests/signatures/provenance when required by release policy.
- [ ] Never overwrite an already-published release version.
- [ ] For multi-module builds, manage partial deploy and understand `deployAtEnd` limits.
- [ ] When using an alternate repo, review ID/URL/credential binding.
- [ ] Retain Maven build logs and publication metadata.

### Application rollout side

- [ ] CD selects the exact tested artifact/image version/digest.
- [ ] JDK/JRE/runtime version fits the target environment.
- [ ] Runtime binary/image path is exact.
- [ ] Config/secrets/service accounts follow least privilege.
- [ ] Startup command, port, and network binding are right.
- [ ] Health/readiness/smoke tests pass.
- [ ] Logs/metrics/error rates are monitored.
- [ ] Deployment history and rollback plan exist.
- [ ] Separate staging and production endpoints/credentials.
- [ ] Never treat Maven `BUILD SUCCESS` as a substitute for health checks.
- [ ] With Docker, record image digests, not tags alone.
- [ ] With VM/systemd, keep rollback-capable release directories.
- [ ] When a rollout fails, distinguish publication errors from runtime errors.
- [ ] Grant production environment access only to authorized automation/personnel.
- [ ] Document binary source and target environment in the deployment report.

## 39. Official sources for further study

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): ordering of `package`, `verify`, `install`, `deploy`.
- [Apache Maven — Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/): purpose of artifact publication.
- [Apache Maven — Deploy Plugin Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html): `deploy:deploy`, `deploy:deploy-file`, `distributionManagement`.
- [Apache Maven — deploy:deploy Goal](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html): `altDeploymentRepository`, skip, `deployAtEnd`, retries. Note this page may describe a plugin version newer than 3.1.4 pinned in the lab.
- [Apache Maven — deploy:deploy-file Goal](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-file-mojo.html): publishing third-party artifacts/POMs.
- [Apache Maven — Deploying Using Alternative Repository](https://maven.apache.org/plugins/maven-deploy-plugin/examples/deploying-with-alt-deployment-repository.html): `id::url` in plugin 3.x.
- [Apache Maven — Guide to Deployment and Security Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html): `distributionManagement` and `settings.xml/servers`.
- [Apache Maven — Deploying over HTTP, FTP and SSH](https://maven.apache.org/guides/mini/guide-deployment-transports.html): repository transports and file staging.
- [Apache Maven — Maven Settings Reference](https://maven.apache.org/settings.html): configuring server credentials and mirrors.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local/remote repository roles.
- [Apache Maven — Maven JAR Plugin](https://maven.apache.org/plugins/maven-jar-plugin/): creating executable JAR manifests in the lab.
- [Oracle Java 17 — HttpServer API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): HTTP server running with the JDK.
- [Oracle Java 17 — jar Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jar.html): inspecting entries/manifests to verify artifacts.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rolling out applications in a cluster.
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): liveness/readiness/startup checks.

**Remember:** When you see `mvn deploy`, ask **“Which Maven repository was the artifact published to?”** When you see “deploy an application,” ask **“Which runnable release reached which environment, how did it start, how was health verified, and how is rollback handled?”** Both answers may live in the same pipeline, yet neither can replace the other.
