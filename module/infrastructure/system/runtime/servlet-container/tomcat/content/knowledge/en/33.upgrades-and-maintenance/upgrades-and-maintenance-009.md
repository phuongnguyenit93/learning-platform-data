# Changing Embedded Tomcat Versions Within Framework Compatibility Limits

Embedded Tomcat is typically pulled into an application through framework dependencies. When upgrading the Tomcat version, development teams must maintain simultaneous compatibility across the Java runtime, framework, Servlet API, Tomcat modules, and active configuration. Changing the version number of a single JAR may still allow the application to compile yet fail during startup, request handling, session upgrades, or production operation.

This lesson explains how to identify which Tomcat version a framework manages, define compatibility boundaries, select an appropriate patch, override dependencies safely, verify the dependency graph, and test before release. Examples focus on Java applications using Spring Boot with embedded Tomcat while showing how the same principles apply to other frameworks.

## 1. Objectives and Scope

After this lesson, learners will be able to:

- Explain the relationship between frameworks, dependency management, and embedded Tomcat.
- Determine the actual Tomcat version resolved across compile, test, and runtime classpaths.
- Evaluate compatibility across Java, Servlet/Jakarta namespaces, frameworks, integration libraries, and container configurations.
- Upgrade a Tomcat patch within the same compatible line without arbitrarily upgrading the entire framework.
- Configure Maven or Gradle to manage embedded Tomcat modules consistently.
- Detect dependency conflicts, duplicate JARs, incompatible APIs, and test-vs-production discrepancies.
- Design testing, rollout, observability, and rollback for the upgrade.

This lesson does not mandate a single Tomcat version for every application. Permitted versions must be verified against the exact framework version, Java runtime, Servlet API, and vendor support matrix at deployment time.

## 2. How Embedded Tomcat Works in a Java Application

In traditional WAR deployment, Tomcat runs as a standalone container process: the application is packaged as a WAR and deployed into an installed Tomcat. In the embedded model, the application is usually packaged as an executable JAR; the framework creates and manages Tomcat inside the same JVM process as the application.

With Spring Boot, the high-level startup flow is:

~~~~mermaid
flowchart TD
    A[Java launches main] --> B[SpringApplication]
    B --> C[Load config and create ApplicationContext]
    C --> D[Web server auto-configuration]
    D --> E[TomcatServletWebServerFactory]
    E --> F[Create embedded Tomcat]
    F --> G[Connector and Service]
    G --> H[Context and Servlets]
    H --> I[Application ready for requests]
~~~~

Components to distinguish:

- **Spring Boot starter:** dependency group bringing in required web components. The starter version is not the Tomcat version.
- **Spring Boot dependency management/BOM:** manages versions for many libraries, including embedded Tomcat modules.
- **`tomcat-embed-core`:** core embedded Tomcat, containing container components and Connectors.
- **`tomcat-embed-el`:** provides Expression Language used in Servlet/Jakarta environments.
- **`tomcat-embed-websocket`:** supports WebSocket in embedded Tomcat.
- **`tomcat-embed-jasper`:** can be used when the application needs JSP; it is an optional dependency not needed by every application.
- **Framework integration:** the framework initializes the server, registers Servlets, Filters, and Listeners, configures Connectors, and manages server lifecycle.

When upgrading, treat Tomcat as a coordinated set of modules from the same release line. Upgrading `tomcat-embed-core` alone while leaving `tomcat-embed-websocket` or `tomcat-embed-el` on another version can cause linkage errors or inconsistent behavior.

## 3. Identifying Compatibility Boundaries Before Selecting a Version

Before editing build files, record the actual versions of all components:

| Component | What to Verify | Impact |
|---|---|---|
| Java | JDK used to compile and JRE/JDK running production | Tomcat and the framework each have minimum Java requirements |
| Framework | Spring Boot/Spring Framework or other framework version | The framework may be tested only with certain Tomcat lines |
| Servlet API | `javax.servlet` vs. `jakarta.servlet` and specification level | Namespaces and APIs are binary-incompatible across major generations |
| Embedded Tomcat | Versions of core, EL, WebSocket, and add-on modules | Determines container APIs, bug fixes, and security patches |
| Integration libraries | Spring Security, WebSocket, JSP, agents, Valves, extensions | May depend on internal APIs or changed APIs |
| Configuration | Connectors, Valves, Realms, TLS, sessions, JNDI, access logs | Settings valid in old versions may change behavior or be removed |
| Infrastructure | Base image, OS, OpenSSL/native libraries, container limits | Affects TLS, native integration, and startup capability |

Record separately the version declared in the build file, the version chosen by the dependency manager, and the version actually loaded at runtime. These three values can differ due to BOMs, transitive dependencies, dependency resolution, fat JARs, or classloaders.

A compatibility table needs at least four columns: current framework version, current Tomcat version, target Tomcat version, and evidence that the target combination is supported. Evidence may include official compatibility docs, framework BOMs, release notes, project integration tests, and test results on the exact Java runtime.

## 4. Critical Compatibility Constraints

### 4.1. Java Runtime

Each Tomcat line has a minimum Java level. Frameworks also have their own minimum Java level. An application can run only when the deployed Java version satisfies both simultaneously.

Check:

- JDK version used by CI to compile.
- Toolchain or source/target/release settings in Maven/Gradle.
- JVM version inside the production image.
- Java versions used across test, staging, and production environments.
- Agents, native libraries, and other libraries with their own Java requirements.

A successful build on a newer JDK does not prove the application runs on an older JRE. Conversely, upgrading Tomcat may require raising the Java runtime; this must be evaluated as a separate platform change.

### 4.2. `javax.servlet` and `jakarta.servlet`

This is a major boundary to identify before upgrading. Tomcat 9 belongs to the Servlet 4.0 generation and uses the `javax.servlet` namespace. Tomcat 10 and later use the `jakarta.servlet` namespace; Servlet packages moved to `jakarta.*`.

Therefore, an application compiled against `javax.servlet.Filter` cannot simply switch its Tomcat dependency to Tomcat 10/11 and expect to run unchanged. Related APIs, annotations, Filters, Listeners, security libraries, and extensions must be compatible with the Jakarta namespace.

High-level milestones for orientation, not a replacement for the framework's support matrix:

| Tomcat Line | Servlet/Jakarta Generation | Typical Minimum Java for Line | Primary Migration Risk |
|---|---|---|---|
| Tomcat 9.0 | Servlet 4.0, `javax` namespace | Java 8 | Legacy apps and `javax` library ecosystem |
| Tomcat 10.1 | Jakarta Servlet 6.0 | Java 11 | Application and dependencies must use `jakarta` |
| Tomcat 11.0 | Jakarta Servlet 6.1 | Java 17 | Requires new-generation compatible framework and libraries |

Always check the system requirements page and migration guide for the exact target Tomcat release. Do not use this table to infer that every Spring Boot version supports every Tomcat line.

If an application is on Spring Boot 2 and uses `javax.servlet`, a major Tomcat upgrade to Jakarta usually entails a broader framework and dependency upgrade roadmap. With Spring Boot 3, applications move to Jakarta; you still must verify which Tomcat line a specific Spring Boot version manages. Do not infer compatibility solely from the framework's major version digit.

### 4.3. Framework and BOM

Frameworks can depend on specific Tomcat APIs, behaviors, or internals. Spring Boot manages embedded Tomcat versions via dependency management. A newer Tomcat version may be compatible with the Servlet API yet fall outside the combinations tested by your current Spring Boot version.

Read:

- Spring Boot system requirements and supported versions.
- Spring Boot dependency versions or BOM for your exact release.
- Spring Boot and Spring Framework release notes.
- Tomcat migration guide and changelog between running and target versions.
- Documentation of extensions or libraries that access Tomcat directly.

If the framework does not yet support the target version, forcing the dependency makes your team own integration and debugging. In that case, prefer upgrading the framework to an officially supported version or keeping Tomcat within framework-managed bounds.

### 4.4. Auxiliary APIs and Modules

Check the following components if used by the application:

- JSP/Jasper and tag libraries.
- Expression Language.
- WebSocket.
- Servlet async and non-blocking I/O.
- Authentication Realms, JAAS, or custom authenticators.
- Valves, `LifecycleListener`, JMX, and Tomcat management APIs.
- JNDI resource factories and DataSources.
- Session persistence, replication, and serialization.
- TLS, SNI, ALPN, HTTP/2, and native OpenSSL integration.

An application using only basic Spring MVC may be far less exposed than one with custom Valves or direct imports of `org.apache.catalina.*` classes. Search source code and the dependency graph to measure actual coupling.

## 5. Choosing the Right Upgrade Type

Three kinds of changes are often lumped together as "upgrading Tomcat":

| Type | Example | Test Scope |
|---|---|---|
| Patch upgrade within same line | 10.1.a to 10.1.b | Security fixes, bug fixes, regression, and active config |
| Minor or next compatible line upgrade | Moving to another Tomcat minor/line in the same API generation | Release notes, default changes, APIs, and integrations |
| Major or namespace-changing upgrade | Tomcat 9 to 10.1, or 10.1 to 11 | Framework, Java, Servlet API, libraries, source, and config |

Prefer the latest supported patch within the line permitted by the framework. Do not select a release solely because its version number is higher. Check support status, maintenance dates, fixed CVEs, and framework vendor requirements.

If the goal is to remediate a CVE, read the advisory to identify affected modules, exploitation conditions, fixed releases, and workarounds. A patch release can deliver the security fix without a major change. Avoid expanding scope to framework or Java upgrades unnecessarily unless the compatibility matrix requires it.

## 6. Determining the Current Tomcat Version from Build and Runtime

### 6.1. Inspect Declared Dependencies

Locate the starter or container dependency in `pom.xml`/`build.gradle`. With Spring Boot, typical patterns include:

- `spring-boot-starter-web` pulls in `spring-boot-starter-tomcat` by default.
- `spring-boot-starter-tomcat` pulls in embedded Tomcat modules.
- Applications may exclude the Tomcat starter to use Jetty, Undertow, or another container.

Do not confuse the version of `spring-boot-starter-tomcat` with the version of `tomcat-embed-core`. The starter belongs to the Spring Boot ecosystem; `org.apache.tomcat.embed` artifacts have their own version managed by the BOM.

### 6.2. Inspect Dependency Tree with Maven

~~~~bash
mvn dependency:tree -Dincludes=org.apache.tomcat.embed,org.apache.tomcat
~~~~

To inspect the resolved versions in the effective POM:

~~~~bash
mvn help:effective-pom
~~~~

You can export the dependency tree to files to preserve before-and-after baselines:

~~~~bash
mvn dependency:tree -Dverbose -DoutputFile=target/dependency-tree-before.txt
~~~~

Look for every Tomcat module, the selected version, and the dependency path bringing it in. Depending on configuration, modules may appear as direct, transitive, test-scoped, or omitted due to conflict resolution.

### 6.3. Inspect Dependency Graph with Gradle

~~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency tomcat-embed-core \
  --configuration runtimeClasspath
~~~~

Repeat for `tomcat-embed-el`, `tomcat-embed-websocket`, and any additional modules in use. Check `testRuntimeClasspath` as well if tests boot an embedded server.

### 6.4. Verify Actual Version at Runtime

Tomcat startup logs usually print the server version. You can also inspect manifests or JAR metadata inside the packaged artifact. For executable JARs, inspect `BOOT-INF/lib`; for container images, verify the exact deployed image digest.

Do not rely on a developer machine's dependency tree to conclude production runs that version. Build caches, profiles, packaging steps, stale images, or different pipelines can make runtime differ from local results.

## 7. Controlled Upgrades with Maven and Spring Boot

When using the Spring Boot parent, Spring Boot's BOM manages the Tomcat version. On Spring Boot releases that support overriding the `tomcat.version` property, you can specify the target version in the POM:

~~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>SELECTED_SPRING_BOOT_VERSION</version>
    <relativePath/>
</parent>

<properties>
    <!-- Choose a specific Tomcat patch verified as compatible. -->
    <tomcat.version>APPROVED_TOMCAT_VERSION</tomcat.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~~

Both illustrative placeholders must be replaced with your project's actual versions; never place literal placeholder strings in production builds. Property overrides work only when the BOM/parent for that exact Spring Boot version supports the property. Check the effective POM to confirm the property actually updates the managed Tomcat artifacts.

If the project imports the `spring-boot-dependencies` BOM instead of inheriting from `spring-boot-starter-parent`, property override behavior may differ because Maven evaluates properties inside the imported POM. In that case, use explicit `dependencyManagement` or your project's standardized version-management mechanism, and verify with the dependency tree and effective POM.

Do not put Tomcat's version onto `spring-boot-starter-tomcat` by copying the `tomcat-embed-core` version. Those two artifacts belong to different version schemes. Do not bump the Spring Boot starter version just to force a newer Tomcat without evaluating all framework changes.

If you must manage embedded Tomcat modules directly, lock the exact same version across every module in use. A `dependencyManagement` block can express this clearly:

~~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-core</artifactId>
            <version>${tomcat.version}</version>
        </dependency>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-el</artifactId>
            <version>${tomcat.version}</version>
        </dependency>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-websocket</artifactId>
            <version>${tomcat.version}</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~~

Declare only the modules the application actually needs. With Spring Boot, consider the override mechanism supported by your BOM before writing manual `dependencyManagement`. Direct management can undermine alignment with related dependencies expected by the framework.

## 8. Controlled Upgrades with Gradle

When using the Spring Boot Gradle plugin with the dependency management plugin, projects can override properties used by the BOM. Exact syntax depends on plugin versions and build layout. Illustrative example:

~~~~groovy
ext['tomcat.version'] = 'APPROVED_TOMCAT_VERSION'

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
~~~~

Verify that the property override takes effect in the dependency report. If the project uses native Gradle platforms/BOMs or does not use property overrides, declare dependency constraints. Example:

~~~~groovy
def approvedTomcatVersion = providers.gradleProperty('approvedTomcatVersion').get()

dependencies {
    implementation platform(
        "org.springframework.boot:spring-boot-dependencies:${springBootVersion}"
    )

    implementation 'org.springframework.boot:spring-boot-starter-web'

    constraints {
        implementation('org.apache.tomcat.embed:tomcat-embed-core') {
            version {
                strictly(approvedTomcatVersion)
            }
            because('Tomcat version approved by the framework compatibility review')
        }
        implementation('org.apache.tomcat.embed:tomcat-embed-el') {
            version {
                strictly(approvedTomcatVersion)
            }
            because('Keep embedded Tomcat modules aligned')
        }
        implementation('org.apache.tomcat.embed:tomcat-embed-websocket') {
            version {
                strictly(approvedTomcatVersion)
            }
            because('Keep embedded Tomcat modules aligned')
        }
    }
}
~~~~

Set `approvedTomcatVersion` in `gradle.properties` to a specific approved version. This example assumes `springBootVersion` is declared and the corresponding BOM is used. If the application does not use WebSocket, do not add the WebSocket module just to match a three-line list.

A `strictly` constraint intentionally fails the build if a conflicting version requirement exists. That signal prompts a compatibility matrix review rather than letting Gradle silently pick a higher unexpected version.

After modifying the build, run `dependencyInsight` for each module and save the output. If the dependency graph still selects an older version, look for other plugins, platforms, version catalogs, or constraints taking precedence.

## 9. Keeping Tomcat Modules Synchronized

Embedded Tomcat modules are released from the same line and generally must share the same patch version. Check at minimum:

- `tomcat-embed-core`
- `tomcat-embed-el`
- `tomcat-embed-websocket` if WebSocket is used
- `tomcat-embed-jasper` if JSP is used
- Any other Tomcat artifacts used directly by the application or libraries

Do not mix Tomcat modules from different major lines. Also do not pair a new `tomcat-embed-core` with older auxiliary modules unless the publisher documents support for that combination.

Check for duplicate dependencies and classpaths containing both `javax.servlet-api` and `jakarta.servlet-api`. A legacy library may pull in the `javax` API after the application migrated to Jakarta. Seeing a dependency in the tree does not guarantee it is loaded directly, but it is a signal to investigate. Do not resolve it by arbitrarily excluding an API that another framework or library still requires.

## 10. Upgrade Practices Likely to Break

Avoid the following actions:

1. Changing only the version of `tomcat-embed-core` while leaving other embedded modules on old versions.
2. Overriding all versions in the dependency graph with uncontrolled resolution strategies.
3. Upgrading Tomcat major versions without migrating `javax.*` to `jakarta.*`.
4. Running a Tomcat outside the framework's supported range merely because compilation passes.
5. Manually adding Tomcat JARs into an executable JAR's lib folder or container image without updating the build graph.
6. Packaging both embedded Tomcat and another Tomcat distribution on the same runtime classpath.
7. Running only unit tests without booting the real server.
8. Skipping JSP, WebSocket, session serialization, custom Valves, or Connectors because basic HTTP endpoints respond.
9. Testing only locally without verifying the exact production Java runtime and container image.
10. Disabling TLS verification or lowering security settings to work around compatibility errors.

If a build must use `force`, `resolutionStrategy.force`, or complex exclusions, document the reason, scope, affected modules, and protective tests. Blanket version forcing can mask conflicts introduced by new dependencies.

## 11. Auditing Tomcat APIs and Configurations Used by the Application

Search source code and configuration for direct Tomcat dependencies:

- Imports of `org.apache.catalina.*`, `org.apache.coyote.*`, or `org.apache.tomcat.*`.
- Direct instantiation of Connectors, ProtocolHandlers, Valves, Realms, or `LifecycleListener`s.
- Calls to management/JMX APIs or reads of Tomcat internal properties.
- `TomcatServletWebServerFactory` customizers.
- Servlet, Filter, Listener registrations and multipart configuration.
- Cookie processor, session manager, access log, or error report valve setup.
- TLS, HTTP/2, ALPN, compression, proxy address, and forwarded-header settings.
- JSP/Jasper or WebSocket endpoints.

Prefer documented public APIs. Internal APIs can change across minor/major versions without the same compatibility guarantees as standard Servlet APIs.

After upgrading, check startup logs for warnings about ignored config properties, deprecated APIs, missing classes, or invalid values. A configuration that parses cleanly does not guarantee the expected runtime effect; verify runtime behavior.

## 12. Multi-Layer Compatibility Testing

### 12.1. Build and Dependency Checks

- Clean build on the target JDK.
- Verify the dependency tree contains no Tomcat modules outside the approved version.
- Inspect the final artifact to confirm it holds the expected JARs.
- Verify no duplicate classes or unwanted Servlet API namespaces exist.
- Run static analysis, vulnerability scans, and license scans per project policy.

### 12.2. Startup and Server Lifecycle Tests

Boot the application from the actual executable JAR or container image. Verify:

- Tomcat initializes cleanly and binds to the expected port.
- Context path, Servlets, Filters, and Listeners register properly.
- Readiness transitions to healthy only after the application is ready.
- Graceful shutdown completes within the timeout limit.
- No new exceptions or warnings appear in startup/shutdown logs.

### 12.3. HTTP and Servlet Tests

At a minimum, verify:

- GET/POST, headers, cookies, redirects, and status codes.
- UTF-8, request bodies, multipart uploads, and size limits.
- Sessions, timeouts, invalidation, and cookie flags.
- Filter ordering, error pages, exception mappings, and async requests.
- Compression, keep-alive, connection timeouts, and request timeouts.
- Forwarded headers when behind a reverse proxy.

Test both valid requests and malformed, oversized, or unauthenticated requests.

### 12.4. WebSocket, JSP, and Special Feature Tests

If the application uses WebSocket, verify handshake, Origin, authentication, close codes, idle timeout, reconnect, and graceful shutdown. If using JSP, verify JSP compilation, EL, tag libraries, and classloading. If using custom Valves/Realms, run integration tests specifically targeting those components.

Do not enable an unused module solely for testing; explicitly document which modules are out of scope.

### 12.5. Load and Stability Tests

Compare before and after using identical datasets, JVM settings, resources, and load profiles. Track throughput, p50/p95/p99 latency, error rate, active connections, busy threads, CPU, heap, GC pauses, and file descriptors.

Do not draw performance conclusions from a short run. Run long enough to expose memory leaks, thread leaks, connection leaks, and GC shifts. Ensure test load cannot affect other production services.

## 13. Sessions and Compatibility During Rolling Deployments

A Tomcat upgrade can affect session serialization or objects stored in sessions. When multiple instances serve traffic concurrently during a rolling deployment, requests may bounce between instances running old and new versions.

Check:

- Whether sessions store custom Java objects.
- Whether those objects have compatible `serialVersionUID` and schemas.
- Whether session persistence or replication requires a specific format.
- Whether cookie name, domain, path, `Secure`, `HttpOnly`, or `SameSite` changed.
- Whether a single user can be routed across both versions during rollout.

Do not assume a session serialized on one version will always deserialize safely on another. For incompatible changes, choose draining, session invalidation, payload versioning, or forced re-login per product policy. Test rolling deployment in staging using real sessions created on the old version.

## 14. TLS, Connectors, and Reverse Proxies

A new Tomcat patch may alter or fix behavior in TLS, HTTP/2, ALPN, ciphers, certificate parsing, or connectors. Even when TLS terminates at a reverse proxy, you still must verify proxy-to-Tomcat communication and forwarded headers.

Test scenarios:

- Direct HTTPS to embedded Tomcat if permitted by architecture.
- TLS termination at ingress/reverse proxy.
- `Host` header, SNI, and certificate chain.
- Which hops have HTTP/2 enabled.
- Keep-alive, connection reuse, and timeouts between hops.
- Client IP and scheme after forwarded-header processing.
- WebSocket upgrades through the proxy.
- Certificate rotation and reload if supported by the application.

Do not infer upstream TLS correctness just because a browser reaches the public endpoint. Each hop can use different protocols, hostnames, truststores, and certificates.

## 15. Runtime Observability After Upgrade

Establish a baseline before rollout and track the same metric set afterward:

| Group | Metrics | Anomaly Signals |
|---|---|---|
| JVM | Heap, non-heap, GC pauses, thread count | Continuous memory growth, longer pauses, abnormal thread growth |
| Tomcat | Busy threads, current/max connections, request processing time | Threads or connections hitting limits, rising latency |
| HTTP | Request rate, 4xx/5xx, p95/p99, response size | Spike in 5xx, latency shift, or unexpected responses |
| Network | Resets, timeouts, TLS handshake errors, socket states | Rising connection resets or timeouts |
| Application | Exceptions, queue depth, dependency latency | New errors or slower dependencies |
| Deploy | Startup duration, readiness, restart count | Slow startup, probe failures, restarts |

Use request IDs/trace IDs to investigate failing requests. Distinguish Tomcat bugs from application or dependency bugs; do not blame every latency shift on the new container solely because it was upgraded at the same time.

If helpful, include the Tomcat version in startup logs and metric resource metadata to compare old vs. new instances. Avoid putting versions into high-cardinality labels or exposing unnecessary sensitive details.

## 16. Packaging and Verifying Production Artifacts

Upgrading a dependency in source code is not enough. The pipeline must build a fresh artifact and deploy that exact artifact.

For executable JARs, inspect libraries inside `BOOT-INF/lib`. For container images, verify image digest, base image, Java runtime, and JARs copied into the image. Do not treat mutable tags as sole proof that production runs the right version.

Checks should include:

- Artifact has checksums and build metadata.
- SBOM reflects the updated Tomcat modules.
- Vulnerability scans run against the final artifact or image.
- No stale Tomcat JARs remain from layer caches or manual copy steps.
- Image is rebuilt from locked source and dependencies.
- Staging runs the exact same image digest destined for production.
- Runtime logs provide evidence of the actual server version.

If the pipeline caches dependencies, ensure caching cannot cause resolution to diverge from approved lockfiles/BOMs. Gradle dependency locking and Maven reproducible builds improve repeatability.

## 17. Safe Rollout Process

An upgrade workflow can be structured as follows:

~~~~mermaid
flowchart TD
    A[Capture dependency and runtime baseline] --> B[Cross-reference compatibility matrix]
    B --> C[Select supported Tomcat patch]
    C --> D[Override dependencies in a controlled way]
    D --> E[Build and inspect dependency graph]
    E --> F[Unit + integration + security tests]
    F --> G[Staging and load testing]
    G --> H[Canary or partial rollout]
    H --> I{Metrics and health pass?}
    I -->|Yes| J[Complete rollout]
    I -->|No| K[Roll back artifact]
    K --> L[Investigate and document]
~~~~

Before rollout:

1. Record dependency tree, image digest, JVM flags, and metric baselines.
2. Confirm the old artifact is available for rollback.
3. Confirm database schemas and session data will not undergo unexpected changes.
4. Define rollout stop thresholds and assigned owners.
5. Verify readiness, graceful shutdown, and drain durations.

During rollout:

- Deploy a canary or small batch of instances.
- Compare error rate, latency, CPU, heap, GC, connections, and restarts against baseline.
- Verify requests pass through critical endpoints.
- Expand traffic incrementally while metrics remain stable.
- Halt rollout if new errors correlate with the version.

After rollout:

- Verify all instances run the right image/artifact.
- Check startup logs and metrics.
- Monitor long enough to catch issues that surface only under load or periodic schedules.
- Update the SBOM, operational docs, and version records.

## 18. Rollback and Its Limits

Rollback usually means redeploying a known-good artifact/image. Do not change dependency versions on production hosts by manually copying JARs; that leaves an unreproducible, hard-to-audit state.

Before rolling back, verify:

- The old artifact is retained and deployable.
- Old configuration remains managed.
- Database schema has no incompatible changes.
- Sessions created by the new version can be read by the old version, or a session-handling plan exists.
- Traffic and connections drain per procedure.

If only an embedded Tomcat patch changed without schema or application data changes, rollback is usually straightforward. Even so, session serialization, cache entries, message payloads, or protocol shifts can still create compatibility boundaries. Container rollback does not automatically reverse application side effects.

After rollback, preserve logs, traces, dependency trees, and the failing artifact for root-cause analysis. Do not wipe evidence or retry rollout until you have a hypothesis and a reproducing test.

## 19. Troubleshooting Common Post-Upgrade Failures

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `NoClassDefFoundError: javax/servlet/...` | App or library still uses `javax` while runtime moved to Jakarta | Dependency tree, source imports, framework version, and library namespace |
| `NoClassDefFoundError: jakarta/servlet/...` | Runtime or dependency does not supply needed Jakarta Servlet API | Verify Tomcat line and Servlet API dependency |
| `NoSuchMethodError` | Tomcat modules or integration libraries have mismatched versions; API changed | Inspect actual JARs, `dependencyInsight`, stack trace, and calling module |
| `ClassNotFoundException` | Missing module, classloader, or packaging layout changed | Inspect executable JAR, JSP/WebSocket modules, and classloader |
| Connector startup error | Invalid config property, port in use, or API changed | Startup log, server customizer, Connector, and port binding |
| TLS handshake failure | Changes in TLS, SNI, truststore, ciphers, or certificates | Handshake logs and per-hop inspection with TLS tools |
| WebSocket handshake failure | Missing module, misconfigured proxy upgrade, or incompatible endpoint API | Dependency graph, handshake response, Origin, and proxy config |
| JSP fails to compile | Jasper, EL, or tag libraries out of sync | Check JSP modules and compile JSPs on exact runtime |
| Sessions lost after rollout | Incompatible serialization, cookies, or session manager | Check session objects, persistence, cookies, and routing |
| Latency/5xx spike | Changes in connector, threads, timeouts, GC, or dependencies | Compare metrics, traces, thread dumps, and before/after logs |

When hitting linkage errors, do not throw random JARs onto the classpath. Find which JAR loaded the class, its version, and which dependency pulled it in. A `NoSuchMethodError` usually indicates compile-time and runtime see two different class definitions, or a library calls an API absent from the running version.

## 20. Example Investigation of a Failed Upgrade

Suppose a Spring Boot application runs steadily with BOM-managed embedded Tomcat. The team wants to upgrade Tomcat for a security patch. After overriding, the application boots, yet WebSocket endpoints fail their handshake.

Investigation steps:

1. Save startup logs, dependency tree, and actual Tomcat version.
2. Verify `tomcat-embed-core`, `tomcat-embed-websocket`, and related modules share the same patch version.
3. Check whether the application's WebSocket API uses `javax` or `jakarta` namespaces.
4. Confirm the proxy forwards `Upgrade`/`Connection` headers without altering the route.
5. Run a handshake test directly against embedded Tomcat to separate proxy bugs from container bugs.
6. Check Tomcat and framework release notes for relevant changes.
7. If the framework does not support that combination or the bug lies in the integration module, roll back the artifact and select a patch inside the supported matrix.
8. Add an integration test reproducing the handshake to protect future upgrades.

Crucially, do not conclude "the new Tomcat is buggy" from the symptom alone. Mismatched dependencies, incompatible namespaces, or proxy settings can produce identical symptoms.

## 21. Staging Hands-On Exercises

### Exercise 1: Establish a Baseline

1. Select a Spring Boot application using embedded Tomcat.
2. Record Java, Spring Boot, and Tomcat core/EL/WebSocket versions.
3. Export the dependency tree and record the image digest.
4. Boot the application, saving startup logs and baseline metrics.
5. Run a representative request set and record latency/error rates.

The deliverable is a baseline table sufficient for post-upgrade comparison.

### Exercise 2: Upgrade a Patch Within the Supported Line

1. Read the BOM, framework support docs, and Tomcat changelog.
2. Choose a specific patch verified as compatible.
3. Override the version using your project's dependency management mechanism.
4. Build and confirm all embedded Tomcat modules share the same version.
5. Run HTTP, session, TLS, and real application feature tests.
6. Package the new image and verify runtime logs.

Do not upgrade major versions or switch namespaces in this exercise; the goal is practicing a tightly scoped change.

### Exercise 3: Test Rollback

1. Deploy the new artifact to staging.
2. Create several sessions and perform stateful requests.
3. Redeploy the old artifact per the rollback procedure.
4. Verify sessions, cookies, health, and connections.
5. Document compatibility boundaries if sessions or data cannot cross versions.

### Exercise 4: Reproduce a Dependency Conflict

1. On a test branch, add an out-of-sync version constraint for one Tomcat module.
2. Run `dependencyInsight`/`dependency:tree`.
3. Observe whether the build catches the conflict.
4. Restore synchronized configuration and verify the runtime classpath.
5. Never promote the broken configuration into a release artifact.

## 22. Pre-Release Checklist

- [ ] Recorded current Java, framework, Servlet API, and Tomcat versions.
- [ ] Verified target version lies within framework compatibility boundaries.
- [ ] Read relevant release notes, migration guides, and security advisories.
- [ ] Evaluated `javax`/`jakarta` namespace alignment.
- [ ] Audited custom Valves, Realms, Connectors, JSP, WebSocket, and direct Tomcat API usage.
- [ ] Applied override via controlled dependency management or constraints.
- [ ] All required embedded Tomcat modules share the exact same version.
- [ ] Dependency graph contains no stale JARs or unexplained conflicts.
- [ ] Build, integration, security, and load tests pass.
- [ ] Tested sessions and rolling deployment.
- [ ] Production artifact/image scanned and SBOM generated.
- [ ] Canary, rollout stop thresholds, and rollback artifact in place.
- [ ] Runtime logs confirm the actual Tomcat version post-deployment.

## 23. Decision Principles

When a framework manages the Tomcat version, treat that version as part of a tested framework bundle. Override only for a clear reason—such as a security patch, required bug fix, or operational requirement—and only with compatibility evidence. If the target falls outside supported scope, evaluate upgrading the framework or picking another patch inside the supported matrix.

Patch upgrades within the same API line typically have smaller blast radius than major or namespace upgrades. Even so, you must verify the dependency graph, runtime artifact, and real behavior. A green build verifies compilation and packaging only; it does not prove every Connector, session, WebSocket, TLS, or extension works as before.

## 24. References

- [Apache Tomcat — Which Version?](https://tomcat.apache.org/whichversion.html): Java requirements and Servlet/Jakarta specs for Tomcat lines.
- [Apache Tomcat — Migration Guide](https://tomcat.apache.org/migration.html): changes when moving across Tomcat versions.
- [Apache Tomcat 10.1 — Changelog](https://tomcat.apache.org/tomcat-10.1-doc/changelog.html): bug fixes and changes per release.
- [Apache Tomcat 11.0 — Changelog](https://tomcat.apache.org/tomcat-11.0-doc/changelog.html): changes in the Tomcat 11 line.
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html): Java and compatibility requirements for Spring Boot.
- [Spring Boot — Dependency Versions](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html): dependencies managed by Spring Boot.
- [Spring Boot — Build Systems](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html): managing dependencies with the Gradle plugin and BOM.
- [Spring Boot — Maven Plugin](https://docs.spring.io/spring-boot/maven-plugin/): application build and packaging integration.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): Jakarta Servlet specification.
- [Apache Tomcat — Embedded](https://tomcat.apache.org/tomcat-10.1-doc/embedding.html): using Tomcat inside Java applications.
