# Building a Support Matrix for Tomcat, Java, and Jakarta Servlet

## 1. Why Do We Need a Compatibility Matrix?

In the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, we learn how to operate Apache Tomcat as a servlet container for Java web applications, from connectors, servlet lifecycle, classloaders, and WAR deployment to sessions, JNDI, TLS, logging, monitoring, performance, and production troubleshooting. During upgrades or maintenance, a wrong decision about the Tomcat, Java, or Servlet API version can prevent an application from compiling, prevent it from starting, or allow it to run while triggering failures in a rarely tested feature.

For example, the operations team wants to upgrade Tomcat from 9 to 11 to keep up with the new Jakarta EE platform. If they only check whether the JVM can start Tomcat 11, the team may overlook that the WAR still uses `javax.servlet.*`, the framework does not yet support Servlet 6.1, or an internal library still depends on the old API. Tomcat can run normally while the application cannot deploy.

A **compatibility matrix** specifies which component versions must work together, the minimum bounds, and the support status. The matrix serves as the basis for choosing an upgrade target, building pipelines, planning the transition from Java EE to Jakarta EE, and determining which combinations must be tested.

After this lesson, you will be able to:

- Read the Tomcat, Java, and Servlet API version matrix from official documentation.
- Distinguish the Java used for building from the Java that actually runs Tomcat.
- Identify the boundary between the `javax.servlet` and `jakarta.servlet` namespaces.
- Choose a Tomcat line that satisfies both application requirements and support lifecycle.
- Build a per-environment matrix and identify the combinations that need testing.
- Plan a Tomcat upgrade together with frameworks, libraries, configuration, and infrastructure.

## 2. Three Compatibility Axes to Cross-Reference

### 2.1. Which Servlet API Does Tomcat Provide?

Tomcat is a servlet container and implements a subset of Jakarta EE/Java EE technologies. The Tomcat version determines the versions of Servlet, JSP/Pages, Expression Language, WebSocket, and several related web APIs that the container provides.

An application compiled against a specific Servlet API must be compatible with the API provided by the container. The Servlet API is the contract between the application and the container; Tomcat does not automatically convert every legacy Java EE application to Jakarta EE just because a WAR is copied into `webapps`.

### 2.2. Which Java Can Run Tomcat?

Each Tomcat line sets a minimum Java version. The runtime JVM must meet that requirement. In addition, the application's bytecode and libraries must be compatible with the selected Java runtime.

Record separately:

- **Build JDK:** the JDK and toolchain used to compile and package the WAR.
- **Java target/release:** the bytecode level and Java SE API required by the application.
- **Runtime JRE/JDK:** the JVM actually used by the Tomcat process in the deployment environment.

These three values can differ. For example, building with JDK 21 while setting `--release 17` can produce bytecode/API targeting Java 17; however, the application may still fail to run if a packaged dependency only supports Java 21 or if source code calls a Java API newer than the target.

### 2.3. Java EE and Jakarta EE Namespaces

Servlet 4.0 belongs to Java EE 8 and uses the `javax.servlet.*` namespace. Starting with Jakarta Servlet 5.0, the namespace moved to `jakarta.servlet.*`. This is a binary-incompatible change at the package/class name level.

| API Line | Servlet Package | Specification Family |
| --- | --- | --- |
| Servlet 3.1 and 4.0 | `javax.servlet.*` | Java EE |
| Servlet 5.0, 6.0, and 6.1 | `jakarta.servlet.*` | Jakarta EE |

Therefore, a WAR compiled against `javax.servlet.Servlet` cannot be treated as a Jakarta WAR simply by running it on a newer Tomcat. Frameworks, filters, listeners, tag libraries, integration libraries, and deployment descriptors may also need to be upgraded.

Do not mechanically replace every `javax.` string with `jakarta.`. Several `javax.*` packages belong to Java SE and remain unchanged, such as `javax.sql`, `javax.naming`, `javax.crypto`, `javax.net.ssl`, `javax.management`, and `javax.xml`. Only convert the APIs whose namespaces were actually moved by Jakarta EE, based on package inventories and library versions.

## 3. Tomcat, Java, and Servlet Matrix as of November 28, 2026

The table below records the Tomcat lines currently marked as supported by Apache along with several older lines that must be identified during inventory. The latest versions are a **snapshot as of November 28, 2026**, not a fixed list for all time.

| Tomcat | Latest release in snapshot | Minimum Java per Apache | Servlet | Namespace | Status |
| --- | --- | --- | --- | --- | --- |
| 11.0.x | 11.0.29 | Java 17+ | Jakarta Servlet 6.1 | `jakarta.servlet.*` | Supported |
| 10.1.x | 10.1.62 | Java 11+ | Jakarta Servlet 6.0 | `jakarta.servlet.*` | Supported |
| 9.0.x | 9.0.124 | Java 8+ | Servlet 4.0 | `javax.servlet.*` | Supported; end of support March 31, 2027 |
| 10.0.x | 10.0.27 | Java 8+ | Jakarta Servlet 5.0 | `jakarta.servlet.*` | EOL since October 31, 2022 |
| 8.5.x | 8.5.100 | Java 7+ | Servlet 3.1 | `javax.servlet.*` | EOL since March 31, 2024 |

Apache states that Tomcat 11.0.x implements Servlet 6.1, Pages 4.0, EL 6.0, WebSocket 2.2, and Authentication 3.1; Tomcat 10.1.x implements Servlet 6.0, Pages 3.1, EL 5.0, WebSocket 2.1, and Authentication 3.0. Tomcat 9.0.x implements Servlet 4.0, JSP 2.3, EL 3.0, WebSocket 1.1, and JASPIC 1.1. The 10.0.x and 8.5.x lines have reached end of life. Refer to the version table and support information at [Apache Tomcat — Which Version Do I Want?](https://tomcat.apache.org/whichversion).

### 3.1. How to Read the Java Column

The values `Java 17+`, `Java 11+`, and `Java 8+` are the minimum Java version thresholds published in the Tomcat table for the corresponding line. Do not interpret them as a guarantee that every JDK combination, vendor, operating system, native library, and application has been tested in your environment.

Apache also notes that the currently supported Tomcat lines (9.0.x, 10.1.x, and 11.0.x) have been verified to run properly on a Java 17 JVM. When choosing a newer Java release, check the release notes, JDK vendor documentation, Tomcat Native/APR if used, and application libraries. Verify the exact JVM of the Tomcat process; `java -version` in a terminal may point to a different JDK.

### 3.2. Support Lifecycle Is a Mandatory Column

As of November 28, 2026, Tomcat 9.0.x is still supported, but Apache has announced an end-of-support date of **March 31, 2027**. After that milestone, bug fixes and security vulnerability checks for the 9.0.x branch will no longer be performed under the announced policy. Tomcat 10.0.x and 8.5.x are no longer supported, although their final releases remain downloadable from the archives.

Apache plans to release the Tomcat 9.1.x branch before support for 9.0.x ends. The current announcement notes a major difference: the APR/native HTTP, HTTPS, and AJP connectors will no longer be available in 9.1.x; users relying on them should evaluate migrating to the NIO connector. This is an announced plan; check the actual release status before scheduling.

If a system is running Tomcat 9, the matrix must include a completion date for migrating to a supported line. If it is running 8.5 or 10.0, treat this as lifecycle debt to address early, and do not introduce an EOL line into new architecture just because a legacy WAR still runs.

## 4. Detailed Web Specification Matrix

Beyond the Servlet API, other web components can make an application incompatible when upgrading Tomcat. The table below helps identify related requirements:

| Tomcat | Servlet | JSP/Pages | EL | WebSocket | Authentication |
| --- | --- | --- | --- | --- | --- |
| 11.0.x | 6.1 | Pages 4.0 | 6.0 | 2.2 | Jakarta Authentication 3.1 |
| 10.1.x | 6.0 | Pages 3.1 | 5.0 | 2.1 | Jakarta Authentication 3.0 |
| 9.0.x | 4.0 | JSP 2.3 | 3.0 | 1.1 | JASPIC 1.1 |
| 10.0.x (EOL) | 5.0 | Pages 3.0 | 4.0 | 2.0 | Jakarta Authentication 2.0 |
| 8.5.x (EOL) | 3.1 | JSP 2.3 | 3.0 | 1.1 | No JASPIC included in this version table |

Do not infer that Tomcat provides all of Jakarta EE just because a version implements the Servlet/Pages/EL/WebSocket specifications. Tomcat is not a full Jakarta EE application server. If the application requires Persistence, Messaging, JTA, or other platform APIs, identify the implementation/provider and how dependencies are supplied separately; check their compatibility with Java, the framework, and the container.

## 5. Building a Matrix for Your Own Application

The public version table is only a starting point. A practical matrix must describe the application and all of its runtime components. An inventory template:

| Component | Version / Requirement to Record | Evidence |
| --- | --- | --- |
| Apache Tomcat | Branch, patch release, EOL date | Banner/version, installation package, inventory |
| Java runtime | Vendor, major, update/build, architecture | JVM information from PID/container |
| Build JDK | Toolchain vendor and version | Maven/Gradle toolchain, CI logs |
| Java target | `--release`, bytecode target, minimum Java SE API | Build config, `javap`/`jdeps` |
| Servlet API | Version and `javax`/`jakarta` namespace | Dependency tree, imports, WAR |
| JSP/EL/WebSocket | Version and features actually used | Framework, descriptors, integration tests |
| Web framework | Spring/JSF/Struts or other framework | Vendor compatibility documentation |
| Integration libraries | Security, JSON, logging, JDBC, metrics, tracing | SBOM, dependency tree |
| Infrastructure | OS, container image, reverse proxy, TLS provider | Deployment manifest, configuration |
| Native components | Tomcat Native, APR, connector, agent | Loaded libraries and configuration |
| Results | Build, deploy, smoke, regression, load, rollback | CI/staging reports |

Each row must have a verifiable status: `SUPPORTED`, `TESTED`, `BLOCKED`, `EOL`, or `UNKNOWN`. Only mark `SUPPORTED` when there is official documentation or a support commitment from the vendor; only mark `TESTED` when that combination has passed your organization's testing. Do not infer `SUPPORTED` from a successful build.

### 5.1. Distinguishing Build JDK and Runtime JDK

Suppose a team builds a WAR using JDK 21 but needs to run on Java 17. Maven can declare the compiler release:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Gradle can declare the corresponding toolchain and release:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

In the Gradle example, the compiler runs on JDK 21 but produces bytecode and restricts Java SE APIs to release 17. Verify that all dependencies, annotation processors, plugins, and build tasks also match. If the Tomcat runtime only has Java 17, do not package dependencies that require Java 21.

The following commands inspect the Java version of the running JVM process if you have permissions and matching JDK tools:

~~~bash
jcmd <PID_TOMCAT> VM.version
jcmd <PID_TOMCAT> VM.system_properties
~~~

Do not paste full system properties into public tickets because they may contain sensitive paths or configuration values. In containers, run the tools in the right PID namespace and environment. Compare against the Java used by the build pipeline; do not use output from an arbitrary terminal as evidence.

### 5.2. Setting the Right Dependency Scope for Servlet API

The container provides the Servlet API at runtime. Applications usually need the API dependency at compile time, but should not package a separate Servlet API JAR into `WEB-INF/lib`.

Example for an application targeting Tomcat 11 / Servlet 6.1:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.1.0</version>
    <scope>provided</scope>
</dependency>
~~~

An application targeting Tomcat 10.1 / Servlet 6.0 uses `jakarta.servlet:jakarta.servlet-api:6.0.0` with scope `provided`. An application targeting Tomcat 9 / Servlet 4.0 uses `javax.servlet:javax.servlet-api:4.0.1` with scope `provided`.

With Gradle, a compile-only dependency can be declared as follows:

~~~kotlin
dependencies {
    compileOnly("jakarta.servlet:jakarta.servlet-api:6.1.0")
}
~~~

Choose the right API version for the target container and framework. Inspect the dependency tree to catch libraries that transitively pull in Servlet APIs, then inspect the WAR contents. Do not package `servlet-api.jar` into the web application to "fix" missing-class errors; doing so can cause classloader conflicts and unpredictable behavior.

### 5.3. Inspecting Dependencies and Namespaces

You can run the following commands on the built artifact in a development environment:

~~~bash
# View the Maven dependency tree.
mvn dependency:tree

# List WAR contents.
jar tf target/orders.war

# Inspect class-level dependency references at the bytecode level.
jdeps --recursive --verbose:class target/orders.war
~~~

`jdeps` does not replace runtime testing and may require handling WAR/JAR structures appropriately. Search for `javax.servlet`/`jakarta.servlet` imports in source code, and check the `web.xml` descriptor, TLDs, annotations, string-based reflection, service loaders, scripts, and framework configuration. An old binary dependency can contain references to `javax.servlet` even if application source code has already migrated to Jakarta.

## 6. Choosing a Tomcat Line from Application Requirements

Do not start with the question "What is the newest Tomcat?" Instead, start with the constraints:

- Is the application required to use the `javax.servlet` namespace or has it migrated to `jakarta.servlet`?
- Is the minimum required Servlet API 4.0, 6.0, or 6.1?
- Do the framework and libraries support that API line?
- What is the application's minimum Java runtime?
- Will the planned Tomcat line remain supported throughout the operational lifespan?
- Are connectors/native libraries, reverse proxy, TLS, JNDI, monitoring agents, and deployment procedures compatible?

Some initial selection directions:

| Application Condition | Direction to Consider |
| --- | --- |
| Java EE 8 app using `javax.servlet`, Java 8+ | Tomcat 9.0.x may serve as a temporary compatibility target; must plan to leave this branch before March 31, 2027. |
| Jakarta Servlet 6.0 app, framework and dependencies requiring Java 11+ | Evaluate Tomcat 10.1.x. |
| Jakarta Servlet 6.1 app, framework and dependencies requiring Java 17+ | Evaluate Tomcat 11.0.x. |
| App still on Tomcat 8.5 or 10.0 | Prioritize a plan to exit the EOL line; evaluate both API and Java changes. |
| App requiring full Java EE/Jakarta EE beyond Tomcat's scope | Evaluate additional implementations/providers or a suitable Jakarta EE application server. |

These are screening directions, not automatic certification. Frameworks may require Servlet API, Java, and container versions different from Tomcat's own minimums. Latest patch versions also change; check release notes and support lists before each release cycle.

## 7. Understanding Risks When Migrating from Java EE to Jakarta EE

### 7.1. Changing Namespaces Is a Code and Dependency Change

Example legacy servlet:

~~~java
import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
~~~

With Jakarta Servlet:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
~~~

Changing imports in source code only solves part of the problem. Frameworks and integration libraries must be upgraded to Jakarta-released versions; inspect annotations, listeners, filters, JSP tag libraries, TLDs, descriptors, reflection, serialization, and test code. Legacy libraries may load successfully yet fail to interoperate with the `jakarta.servlet.*` types expected by the container.

Java SE classes such as `javax.sql.DataSource` and `javax.naming.InitialContext` do not change namespaces just because the application moves to Jakarta Servlet. Do not run find/replace across all occurrences of `javax` in the repository.

### 7.2. Migration Tool Helps Convert but Does Not Replace Testing

Apache provides the **Tomcat Migration Tool for Jakarta EE** to help convert Java EE artifacts to Jakarta EE. Tomcat 10.1 also provides a conversion mechanism when legacy Java EE applications are placed in `webapps-javaee` (the default `legacyAppBase` in the corresponding configuration); the migration tool generates the Jakarta version in `appBase`.

This tool is useful when evaluating migration or handling artifacts without a new source build. However, you must verify the converted output, frameworks, third-party libraries, configuration, and actual runtime behavior. Whenever possible, prefer upgrading source and dependencies and building a reproducible Jakarta artifact from the pipeline. Do not overwrite the original WAR; keep pre- and post-conversion artifacts and checksums for comparison.

Official documentation and releases: [Apache Tomcat Migration Tool for Jakarta EE](https://tomcat.apache.org/download-migration.cgi). Verify the OpenPGP signature or SHA-512 checksum of the downloaded package per Apache guidelines before using it in a pipeline.

### 7.3. Tomcat Is Not a Full Jakarta EE Server

Switching the Servlet package does not automatically provide every platform API. For example, an application using JPA needs a suitable persistence provider; an application needing a transaction manager or messaging must have the corresponding implementation. Clearly identify which components are provided by Tomcat, which are packaged in the WAR, and which are provided by external infrastructure.

This also affects dependency management: an API library can be marked `provided` when the container actually provides it; provider/implementation libraries may need to be packaged or configured separately. Do not mark all Jakarta APIs as `provided` out of habit if Tomcat does not provide that API.

## 8. Process for Building and Maintaining the Matrix

### Step 1 — Inventory the Current State

Collect the Tomcat patch release, actual Java runtime, Servlet API compiled against by the WAR, frameworks, libraries, native connectors, JDBC drivers, monitoring agents, JNDI configuration, and environmental requirements. Use SBOM/dependency trees and build manifests so artifacts remain traceable.

### Step 2 — Identify the Supported Target

Cross-reference the official version tables, EOL dates, minimum Java, and Servlet specifications. Choose a supported line and an approved patch release. Document the rationale if forced to remain on an older branch during a transition period, along with an owner and completion deadline.

### Step 3 — Define Combinations to Test

Example staging test matrix:

| ID | Java Runtime | Tomcat | WAR Servlet API | Purpose |
| --- | --- | --- | --- | --- |
| M1 | 8 | 9.0.x | `javax.servlet` 4.0 | Baseline for legacy Java EE app (only while within current support window). |
| M2 | 11 | 10.1.x | `jakarta.servlet` 6.0 | Jakarta EE 10 target. |
| M3 | 17 | 11.0.x | `jakarta.servlet` 6.1 | Jakarta EE 11 target. |
| M4 | 17 | 10.1.x | `jakarta.servlet` 6.0 | Verify application on Java 17 runtime with a Servlet 6.0 container. |

These examples are grounded in minimum Java thresholds; they do not imply that every framework/dependency in production supports every row. Add combinations for actual Java vendor/update, OS, image, connector, and framework.

### Step 4 — Verify the Build Before Deployment

- Compile with a reproducible toolchain; explicitly set `--release`.
- Inspect the dependency tree and SBOM.
- Verify the Servlet API has the right namespace and scope.
- Inspect the WAR, descriptors, JSP/TLDs, and resources.
- Run unit tests and integration tests against the exact container version, not just a mocked Servlet API.
- Check build plugins, annotation processors, agents, and native libraries.

### Step 5 — Verify Functionality on Target Tomcat

Deploy to a clean staging instance. Verify startup logs, context path, servlets/filters/listeners, JSP/EL, WebSocket if used, authentication, sessions, JNDI datasources, TLS, access logs, reverse proxy, and shutdown/restart. Also test rarely used features such as multipart upload, async requests, cookies, and URL encoding if the application relies on them.

### Step 6 — Update Configuration Deliberately

When moving between Tomcat **major versions**, Apache recommends starting from the default configuration of the new version and reapplying required customizations; do not copy old major version configuration files verbatim into the new major version. For **minor/patch** upgrades within the same major version, configuration may be kept, but default changes and new elements must still be checked.

Perform controlled diffs of `server.xml`, `context.xml`, `web.xml`, `logging.properties`, `setenv`, and context descriptors. Verify connector, TLS, proxy, resource/JNDI, cookie, session manager, access log, thread pool, and request limit attributes. Do not delete the old configuration before the new one is verified and a rollback plan is in place.

### Step 7 — Release Incrementally and Update the Matrix

Deploy a canary or a single node first, verify health/readiness and logs, and then expand. Monitor error rates, latency, CPU, heap, GC, connection pools, sessions, and TLS errors. Retain the previous version's artifacts, images, configuration, and rollback procedure. Once complete, update the matrix with actual versions and test evidence; do not merely update an "upgraded" column.

## 9. Example: Building a Matrix for an Orders Application

Suppose an application currently has:

- Tomcat 9.0.x and Java 11.
- A WAR using `javax.servlet.*` 4.0.
- Legacy framework and security library without an approved Jakarta release yet.
- JDBC driver and JNDI DataSource configured in Tomcat.
- Goal: migrate to Tomcat 10.1.x or 11.0.x.

Evaluation matrix:

| Component | Current | Target 10.1.x | Target 11.0.x | Items to Verify |
| --- | --- | --- | --- | --- |
| Tomcat | 9.0.x | 10.1.x | 11.0.x | Patch release, EOL, and release notes |
| Java runtime | 11 | Minimum 11 | Minimum 17 | Vendor/update, agents, and libraries |
| Servlet | 4.0 | 6.0 | 6.1 | Migrate `javax` to `jakarta`, recompile |
| Framework | Legacy release | Jakarta/Servlet 6.0 compatible | Jakarta/Servlet 6.1 compatible | Framework compatibility matrix |
| Security | Legacy adapter | Jakarta adapter | 6.1-compatible Jakarta adapter | Filters, authentication, session, CSRF |
| JDBC/JNDI | Current resource | Re-test | Re-test | Driver, pool, JNDI name, DB TLS |
| Proxy/TLS | Current config | Regression | Regression | Connector, forwarded headers, cookies, certs |
| Deployment | Current WAR | Newly built WAR | Newly built WAR | Smoke test, canary, rollback |

**Reasonable decision:** do not pick Tomcat 11 just because it is the newer branch. First upgrade the framework and libraries to Jakarta, check Servlet 6.1 and Java 17; if some new dependencies only support Servlet 6.0, Tomcat 10.1 may be the better target. If dependencies are still locked to `javax.servlet`, a separate migration project is needed before selecting Tomcat 10.1/11.

The roadmap can be split into two independent changes: (1) upgrade patches/runtime within the current branch to maintain security during the transition; (2) migrate the namespace and upgrade the container in a dedicated migration project with full testing. With Tomcat 9's March 31, 2027 support deadline, step (2) needs a clear deadline and owner.

## 10. Common Mistakes When Building a Matrix

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Recording only the Tomcat version and skipping Servlet API | WAR has incompatible namespace or specification | Record Servlet version and package namespace. |
| Checking only `java -version` in the shell | Service JVM runs a different Java | Check PID, service unit, or container. |
| Treating build JDK as runtime target | Bytecode/dependencies require newer Java than production | Record toolchain, `--release`, and runtime JVM separately. |
| Concluding WAR is compatible because Tomcat starts | Context fails to start or endpoints error | Deploy the WAR and run integration tests on target Tomcat. |
| Choosing an EOL branch because the old app still works | No more security patches | Add EOL and migration deadline to the matrix. |
| Replacing all `javax` with `jakarta` | Breaks Java SE packages and non-Jakarta dependencies | Only migrate packages in specifications that changed namespaces. |
| Packaging Servlet API in the WAR | Classloader/API conflicts | Use `provided` or `compileOnly` matching the container. |
| Copying the entire `conf` across major versions | Carries over incompatible settings/old defaults | Start from new config and merge selectively. |
| Running only unit tests with mocks | Misses classloader, JSP, JNDI, and connector bugs | Run integration tests against real Tomcat. |
| Not saving evidence | Unclear which combination was actually verified | Link test reports to checksums, images, and versions. |

## 11. Compatibility Matrix Acceptance Checklist

Before approving a new Tomcat target, confirm:

- [ ] The Tomcat branch is supported at deployment time; EOL date is recorded.
- [ ] A specific patch release is chosen from official release sources.
- [ ] Tomcat's minimum Java and the application's Java runtime both match.
- [ ] Build JDK, `--release`, and Java runtime are recorded separately.
- [ ] The WAR's Servlet API version and namespace match the container.
- [ ] Frameworks, security adapters, and all dependencies support the target API.
- [ ] JSP/EL/WebSocket/authentication are tested if used by the application.
- [ ] JNDI, JDBC, native connectors, monitoring agents, and reverse proxy are verified.
- [ ] New major version configuration is built from defaults and deliberately merged.
- [ ] The WAR has been built, deployed, and run through integration/regression tests on target Tomcat.
- [ ] Startup, health, sessions, TLS, logging, performance, and shutdown have been checked.
- [ ] Old artifacts/configs are preserved, rollback has been tested, and an owner is assigned.
- [ ] The matrix records `SUPPORTED`/`TESTED` status along with evidence and test date.

## 12. Hands-On Exercises

### Exercise A — Selecting Tomcat from Requirements

An application has the following constraints:

1. The framework requires `jakarta.servlet` 6.0.
2. The framework's minimum Java runtime is 17.
3. The application uses JSP and a JDBC DataSource via JNDI.
4. The system needs a Tomcat branch that is still supported.

Create a matrix with at least two options, comparing Servlet API, minimum Java, JSP/Pages, support dates, and dependencies. Explain why choosing between Tomcat 10.1 and 11 must be based on the framework and APIs the application supports, even though both can run on Java 17.

### Exercise B — Planning a Migration from `javax` to `jakarta`

A WAR uses Servlet 4.0, `javax.servlet.*`, and a filter library without a Jakarta release yet. Perform the following:

1. List direct and transitive dependencies using the Servlet API.
2. Determine whether Jakarta-compatible versions exist for the framework/filter.
3. Choose a specific target Servlet API and Java runtime.
4. Build a test artifact, and inspect bytecode and the WAR.
5. Deploy to target Tomcat and test filters, authentication, sessions, JSP, and key endpoints.
6. Record errors, mitigations, and rollback conditions in the matrix.

Do not mark `TESTED` just because the migration tool converted the WAR successfully; prove the application works in the target container.

### Exercise C — Creating Your Team's Matrix

Create a table per application and environment (development, staging, production) with at least these columns: artifact/version, Tomcat patch, Java build/runtime, Servlet API/namespace, framework, critical dependencies, support status, test results, test date, and owner. Flag any EOL or UNKNOWN combinations for remediation planning.

**Completion criteria:** learners can explain the relationship between Tomcat, Java, and Servlet/Jakarta APIs; create a matrix with support status and evidence; select a target based on application requirements; and build an upgrade plan covering testing, deployment, and rollback.

## 13. Official References

Version tables and lifecycles can change after each release. When making a real plan, open the official documentation to re-verify instead of treating the numbers in this snapshot as constants.

1. [Apache Tomcat — Which Version Do I Want?](https://tomcat.apache.org/whichversion): Tomcat, Servlet, minimum Java table, and supported branches.
2. [Apache Tomcat — Migration Guide](https://tomcat.apache.org/migration): upgrade principles, JVM compatibility, and configuration across major/minor versions.
3. [Tomcat 10.1 Migration Guide](https://tomcat.apache.org/migration-10.1.html): Java 11 minimum, Jakarta Servlet 6.0, and API changes.
4. [Tomcat 11 Migration Guide](https://tomcat.apache.org/migration-11.0.html): Java 17 minimum, Jakarta Servlet 6.1, and changes when moving from 10.1.
5. [Apache Tomcat 9.0 End of Support](https://tomcat.apache.org/tomcat-9.0.x-eos): March 31, 2027 support deadline and 9.1.x transition information.
6. [Tomcat Migration Tool for Jakarta EE](https://tomcat.apache.org/download-migration.cgi): tooling and release integrity verification procedures.

*The version snapshot in this lesson was verified on November 28, 2026. Update your matrix against Apache, JDK vendor, and framework vendor documentation in every maintenance cycle.*
