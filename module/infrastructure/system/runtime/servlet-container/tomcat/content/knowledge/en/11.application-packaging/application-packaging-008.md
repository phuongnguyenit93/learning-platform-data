# Dependency Scan, Annotation Scan, and Startup Time

## 1. Three Distinct Yet Related Activities

When packaging and deploying a Java application to Tomcat, three activities are commonly lumped together as "scanning":

- **Dependency scan (SCA):** analyzes direct and transitive libraries used by the application to detect known vulnerabilities, incompatible licenses, outdated libraries, or software supply-chain risks. This activity normally runs in CI/CD before release.
- **Runtime JAR scanning:** Tomcat scans JARs and metadata in the application or classpath to find `ServletContainerInitializer`, `web-fragment.xml`, annotations, tag library descriptors (TLDs), and components needed for web deployment.
- **Application startup:** Tomcat initializes the JVM and container, deploys WARs, creates classloaders, processes descriptors/annotations, invokes listeners, and initializes Servlets or frameworks. Scanning can account for a significant portion of this time.

All three activities may inspect the artifact and library list, yet their goals differ. SCA finds security and license risks; runtime scanning finds metadata so the container knows how to deploy the application; startup is the entire process of bringing the instance and application into a serving state.

Do not disable runtime scanning as a substitute for dependency scanning. Turning off scanning can deprive the application of Servlets, Filters, Listeners, taglibs, or integration libraries while neither detecting nor mitigating CVEs in dependencies. Conversely, passing SCA does not prove an application will deploy properly on Tomcat.

## 2. Dependency Scan (SCA) Before Release

A WAR application typically holds its own libraries in `WEB-INF/lib`, classes in `WEB-INF/classes`, and deployment metadata in `WEB-INF`. Libraries can pull in transitive dependencies: library A depends on B, which depends on C. Thus, reading only the directly declared dependencies in `pom.xml` or `build.gradle` is insufficient.

SCA (Software Composition Analysis) builds or reads the dependency graph and checks library versions against vulnerability and license databases. A workflow can inspect:

- CVEs and security advisories applicable to dependency versions.
- Transitive dependencies, unexpectedly pulled-in dependencies, and duplicate versions.
- Whether licenses satisfy the organization's distribution policy.
- Whether libraries are end-of-life, have newer patches, or originate from trusted publishers.
- Whether the final artifact contains libraries outside the declared dependency graph.

For example, an application may declare a recent JSON library version whose transitive dependency pulls in an old logging version carrying a CVE. Reviewing only direct dependencies misses this issue.

SCA should run at multiple points: when a pull request changes dependencies, in the build pipeline, and against the packaged artifact before release. Scanning both the dependency graph and final WAR catches discrepancies between build configuration and what is actually deployed.

## 3. Inspecting Dependencies in Maven and Gradle

With Maven, `dependency:tree` displays dependency structure and the path by which a library is pulled in. Example:

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.example:example-library
```

These commands display the dependency graph; they do not perform a vulnerability scan themselves. You can integrate an SCA plugin, such as OWASP Dependency-Check, into a Maven pipeline:

```bash
mvn org.owasp:dependency-check-maven:check
```

With Gradle, inspect dependencies by configuration:

```bash
./gradlew dependencies
./gradlew dependencyInsight --dependency example-library --configuration runtimeClasspath
```

These commands help trace dependency versions and origins. To scan for CVEs, the project must integrate an appropriate SCA plugin or scanner, such as the `dependencyCheckAnalyze` task once the Dependency-Check plugin is declared and configured.

Example dependency declaration in Maven:

```xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>example-library</artifactId>
    <version>2.4.1</version>
</dependency>
```

With Gradle:

```groovy
dependencies {
    implementation 'org.example:example-library:2.4.1'
}
```

Names and versions in examples are illustrative. Use versions tested for compatibility with your target Java, framework, and Tomcat releases. Do not blindly bulk-upgrade based only on highest version numbers; run tests and review API/behavior changes.

## 4. Scanning the Final WAR and Generating an SBOM

The released artifact can diverge from the source dependency graph due to shading, packaging plugins, dependency scopes, build profiles, or manual file-copy steps. Therefore, scan the final WAR alongside scanning the source/build graph.

You can inspect WAR structure with:

```bash
jar tf target/orders.war
```

Application libraries usually reside in `WEB-INF/lib/`. Verify the WAR does not mistakenly contain the Servlet API, JSP API, or container libraries that Tomcat should supply. With Maven, container-provided API dependencies are typically declared with `provided` scope; with Gradle, configurations like `providedCompile`/`compileOnly` can be used depending on plugins and WAR build setup.

An SBOM (*Software Bill of Materials*) is an inventory of software components inside an artifact, usually containing names, versions, package identifiers, and dependency relationships. An SBOM in CycloneDX or SPDX format helps operations teams identify which applications are impacted when a library discloses a new CVE.

The release pipeline should store the SBOM tied to the exact digest of the deployed WAR/container image. Rebuilding from the same source when dependency repositories shift can yield a different artifact and SBOM. Use dependency locking or suitable version pinning workflows to improve reproducibility.

SCA tools may report false positives or lack details on internal packages. When triaging findings, record the package, version, dependency path, advisory, impact severity, and remediation decision. Suppress findings only with a reviewed justification and an expiration date; never dismiss alerts merely to turn the pipeline green.

## 5. Dependency Scope and Container-Provided Libraries

Not every library needed at compile time should be packaged into the WAR. The Servlet container already provides the APIs applications build against, such as the Servlet API. Packaging an extra `servlet-api.jar` inside `WEB-INF/lib` can trigger classloader conflicts or type mismatches between container-supplied and app-bundled APIs.

For applications on Tomcat 10 or later, the Servlet namespace is `jakarta.servlet`; Tomcat 9 uses the `javax.servlet` namespace. This is an important compatibility change. You cannot simply change a dependency version and expect a `javax.*` application to run unmodified on a `jakarta.*` container; source code, libraries, and descriptors must be migrated for the target version.

Distinguish three library locations:

| Location | Visibility Scope | Usage |
|---|---|---|
| `$CATALINA_HOME/lib` | Shared by Tomcat instances using that installation. | Container or server-level integration libraries; changes can affect multiple apps. |
| `$CATALINA_BASE/lib` | Additional instance libraries loaded per Tomcat's common class loader. | Drivers or libraries intentionally shared across apps in the instance. |
| `WEB-INF/lib` | Libraries of a single web application. | WAR-specific dependencies; typically isolated by the application classloader. |

Putting a library on a shared classpath makes multiple applications share one version, but widens blast radius during upgrades or CVE responses. Placing libraries in `WEB-INF/lib` lets each application manage its own versions while increasing artifact size and JAR scan count. Decide based on ownership and compatibility boundaries rather than file count alone.

## 6. What Does Tomcat Runtime JAR Scanning Do?

Tomcat needs to inspect JARs and metadata to construct the web application configuration. Key scan targets:

| Scan Type | Metadata or Component | Purpose |
|---|---|---|
| Pluggability scan | `ServletContainerInitializer`, `@HandlesTypes`, `web-fragment.xml` | Discovers Servlet integration libraries, fragments, and components to register in the app. |
| Annotation scan | `@WebServlet`, `@WebFilter`, `@WebListener`, and related annotations | Finds Servlet component declarations in application classes. |
| TLD scan | `META-INF/*.tld` files in JARs or web app locations | Locates tag library descriptors used by JSPs. |
| Classpath/manifest scan | JARs referenced via classpath or manifest | Discovers related JARs according to scanner policy. |

A JAR might need pluggability scanning without needing TLD scanning, or vice versa. Tomcat therefore distinguishes scan types and supports per-purpose filtering. Do not treat "skipping a JAR" as harmless: if the JAR holds a required `ServletContainerInitializer`, web fragment, or TLD, skipping it alters application behavior.

Runtime scanning is not a CVE analyzer. Tomcat does not use annotation or TLD discovery to determine whether a dependency has security vulnerabilities. Vulnerability scanning must be handled by SCA and patch management processes.

## 7. Annotation Scanning in Servlet Applications

The Servlet API supports declaring components with annotations. Example:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet(urlPatterns = "/health", loadOnStartup = 1)
public class HealthServlet extends HttpServlet {
    // Handle health request
}
```

Common annotations include:

- `@WebServlet`: declares a Servlet and URL mappings.
- `@WebFilter`: declares a Filter and URL mappings/dispatcher types.
- `@WebListener`: declares listeners for ServletContext, session, or request.
- `@MultipartConfig`: configures multipart handling for a Servlet.
- `@ServletSecurity`: declares certain security constraints for a Servlet.

Tomcat must discover these classes in the application to construct the deployment configuration. If annotation scanning is skipped or metadata is marked complete, components declared solely via annotations may not be registered as expected.

The same component types can be declared in `WEB-INF/web.xml`. When a component appears across multiple sources, understand merging and naming rules to avoid duplicate mappings or conflicting settings. In large applications, explicit descriptors aid centralized control, while annotations keep configuration close to source code. Teams should pick a clear convention.

## 8. ServletContainerInitializer and web-fragment.xml

Servlet integration libraries can provide a `ServletContainerInitializer` (SCI). The container discovers SCIs via the service provider mechanism, typically declared in:

```text
META-INF/services/jakarta.servlet.ServletContainerInitializer
```

For older APIs, the service provider filename uses the `javax.servlet.ServletContainerInitializer` namespace. An SCI can register Servlets, Filters, Listeners, or process classes specified via `@HandlesTypes`.

Example service provider declaration containing the implementation class name:

```text
com.example.integration.ExampleInitializer
```

A library may also package `META-INF/web-fragment.xml` to add web configuration such as Servlets, Filters, Listeners, or mappings. Tomcat must locate and process fragments according to Servlet rules and configured ordering.

When an SCI or web fragment is not discovered, integration frameworks may fail to initialize, security filters may fail to register, or servlet mappings may go missing. Before skipping a JAR to optimize startup, inspect that library's integration components first.

## 9. TLD Scanning and JSP

JSP tag libraries are described by TLDs (*Tag Library Descriptors*). Tag libraries typically place descriptors at `META-INF/*.tld` inside the JAR. Tomcat scans descriptors to learn taglib URIs and matching tags/validators.

If an application uses JSPs and taglibs from a library, skipping TLD scans on that JAR can prevent JSPs from finding the tag library or trigger compile/render errors. If the application uses no JSPs/taglibs at all, narrowing TLD scan scope can be evaluated after inspecting dependencies.

Do not equate TLD scanning with annotation scanning. A JAR may contain no TLDs yet still hold an SCI or web fragment; conversely, a JAR supplying only a taglib may need TLD scanning without needing pluggability scanning. Filters should reflect the exact metadata each library supplies.

## 10. metadata-complete and absolute-ordering

`metadata-complete` in `WEB-INF/web.xml` indicates whether the descriptor is considered complete for the application's deployment metadata. When set to `metadata-complete="true"`, the container skips normal Servlet deployment processing of annotation declarations and web fragments. This can trim some scan work, but also prevents annotation-only or fragment-only components from appearing.

Example descriptor:

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0"
         metadata-complete="true">
    <!-- Explicitly declare Servlets, Filters, and Listeners here. -->
</web-app>
```

The example uses Servlet 6.0 / Jakarta namespace. For Tomcat 9, use descriptors and schemas matching `javax`/earlier Servlet versions.

Do not treat `metadata-complete` as a master switch disabling all Tomcat JAR scanning. Mechanisms like SCIs or TLDs have their own purposes and rules; exact behavior depends on scan type, descriptors, version, and configuration. Before using this attribute for optimization, audit frameworks, taglibs, listeners, and integration libraries.

`absolute-ordering` in `web.xml` allows the application to define the order or subset of `web-fragment.xml` files considered. Omitting a fragment required by a library can drop configuration contributed by that library. When unlisted fragments must be included, the `<others/>` element plays a role in ordering rules. Verify descriptor structure against the corresponding Servlet schema.

## 11. Tomcat's JarScanner and JarScanFilter

Tomcat uses `JarScanner` to locate JARs to inspect and `JarScanFilter` to decide which JARs are scanned for each purpose. Filter settings can reside in Context or via system properties/Tomcat configuration depending on version.

Example configuration in a Context descriptor:

```xml
<Context>
    <JarScanner>
        <JarScanFilter
            defaultTldScan="true"
            defaultPluggabilityScan="true"
            tldSkip="some-unneeded-library-*.jar"
            pluggabilitySkip="some-unneeded-library-*.jar" />
    </JarScanner>
</Context>
```

The example illustrates filter structure and attributes; verify exact attribute names, wildcard behavior, and defaults for your Tomcat version. Skip/scan lists can be configured separately for TLD and pluggability. Add a JAR to a skip list only after verifying it holds no metadata required by the application.

Tomcat also provides properties in `conf/catalina.properties` related to `StandardJarScanFilter`, for example:

```properties
tomcat.util.scan.StandardJarScanFilter.jarsToSkip=...
tomcat.util.scan.StandardJarScanFilter.jarsToScan=...
```

These properties carry instance-wide scope, so changes can affect multiple applications. Before modifying them, read the current configuration and version documentation; do not overwrite the entire default list with a short list that accidentally drops required exceptions.

## 12. Causes of Slow Startup

Startup time of a Tomcat application typically spans multiple phases:

1. JVM boots, loads core classes, and processes runtime flags.
2. Tomcat bootstraps and creates Server, Service, Connector, Engine, Host.
3. HostConfig detects and deploys WARs/application directories.
4. WARs are unpacked if `unpackWARs` is enabled.
5. Web application classloaders are created and libraries loaded.
6. JARs, annotations, SCIs, web fragments, and TLDs are scanned.
7. `web.xml`, Context descriptors, security config, and resources are parsed.
8. ServletContextListeners, SCIs, framework bootstrap, and application initialization run.
9. Servlets with `load-on-startup`, connection pools, caches, or warm-up tasks initialize.

Common reasons for prolonged startup:

- Large WARs, many JARs, or many classes to inspect.
- Many dependencies containing SCIs, `@HandlesTypes`, web fragments, or TLDs.
- Annotation scanning traversing numerous classes in the application and libraries.
- Frameworks initializing many beans, performing broad package scans, or generating proxies.
- Listeners making synchronous database/external API calls during Context startup.
- Slow database connections, DNS lookups, secret stores, or remote configuration timeouts.
- Unpacking WARs onto slow disks, antivirus scanning, or storage experiencing high I/O.
- Multiple applications deploying concurrently when Tomcat starts.
- JVM cold start, class verification, JIT warm-up, or CPU/memory starvation.

Not every slow startup is caused by JarScanner. If most of the duration lies in database connections or framework bootstrap, skipping JARs will not fix the bottleneck.

## 13. Measuring Startup Time Layer by Layer

Before optimizing, establish a baseline under repeatable conditions. Record at least:

- Time from service invocation until the JVM process starts.
- Time for Tomcat to finish startup; Catalina logs typically record server startup time.
- Time for each Context to deploy/initialize, if application or framework logs include timestamps.
- Time for the health endpoint to transition from `STARTING` to `READY`.
- First-request warm-up latency and subsequent request latency.

These milestones differ. Tomcat reporting server startup complete does not automatically mean every business feature is warmed up. An application may finish Context startup while still loading caches asynchronously; readiness should succeed only when ready per service contract.

To investigate:

1. Collect timestamped startup logs and enable appropriate detail logging for HostConfig/JarScanner when needed.
2. Compare deploy durations across Contexts and identify the phase consuming the most time.
3. Use Java Flight Recorder (JFR) or a profiler in a test environment to inspect CPU, class loading, I/O, locks, and GC.
4. Inspect DNS, database connections, secret managers, and APIs called in listeners/bootstrap.
5. Compare cold start and warm start while holding the artifact, JVM options, and machine load constant.

Do not leave overly verbose scan logging enabled continuously in production if it causes excessive I/O or exposes internal paths. Enable it only during an investigation window and turn it off after gathering sufficient data.

## 14. Optimizing Dependencies and JAR Count

Trimming unnecessary dependencies improves security, WAR size, class loading, and scan duration. Before removing a library:

- Inspect the dependency graph to see which library pulls it in.
- Verify whether the application invokes classes/APIs from the library directly or via reflection.
- Check whether frameworks discover the library via SCI, annotations, service loaders, or resource files.
- Check whether the library contains TLDs, web fragments, or auto-loaded configs.
- Run integration tests and deploy on the exact target Tomcat version.

Do not delete a JAR simply because no imports appear in source code. Frameworks can load classes via reflection, `ServiceLoader`, dependency injection, or resources in `META-INF`. A dependency absent from imports can still be essential at runtime.

With Maven, use `dependency:tree` and `dependency:analyze` as supporting signals, but their output does not replace runtime tests because static analysis may miss reflection and framework scanning. With Gradle, use `dependencyInsight` to trace dependency origins and dependency locking to stabilize versions.

## 15. Safely Optimizing JarScanner

Tomcat can skip scanning certain JARs that do not require scanning for a specific target. Optimization should be evidence-driven:

1. Record the baseline startup time and list of scanned JARs.
2. Identify which JARs actually contain metadata needed by the application: SCIs, web fragments, annotations, or TLDs.
3. Determine which scan types need to be retained; a JAR might need only TLD scanning or only pluggability scanning.
4. Add verified JARs individually to the proper skip list; avoid broad wildcards before understanding matched files.
5. Restart and verify deploy logs, Servlet/Filter/Listener mappings, JSP taglibs, framework bootstrap, and business endpoints.
6. Run integration tests, compare startup times, and retain rollback capability.

Do not put all JARs into `pluggabilitySkip` or `tldSkip` just to shave a few seconds off startup. Doing so can break security integrations, listeners, filters, taglibs, or framework features in ways that surface only in rare flows.

If the application can use `metadata-complete="true"` because all metadata is explicitly declared, check SCIs and integration libraries carefully. Do not enable this attribute solely on the assumption that application source avoids annotations; third-party libraries can also rely on annotations or fragments.

## 16. Optimizing Deployment and Application Initialization

The following measures typically shorten startup with minimal impact on deployment semantics:

- Remove unused dependencies and avoid redundantly packaging container libraries.
- Narrow framework package scanning to application packages instead of scanning the entire classpath if supported by the framework.
- Avoid unnecessary remote calls inside `ServletContextListener` or SCIs.
- Set finite timeouts for database, DNS, secret store, and bootstrap APIs.
- Load caches with a clear strategy; separate data mandatory for READY from data that can warm up later.
- Use `load-on-startup` only for Servlets that must initialize prior to the first request.
- Limit unnecessary applications running in the same Tomcat instance.
- Evaluate `unpackWARs` and storage speed for your deployment approach; check I/O and write permissions.
- When running multiple applications, evaluate parallel deploy/start policies against version behavior and resource capacity.

Parallel initialization can shorten total duration if tasks are independent and CPU/I/O headroom exists. However, if all applications simultaneously connect to databases or load caches, parallel startup can create dependency bursts and prolong completion. Measure load and bound concurrency before making changes.

Do not defer every initialization step solely to make startup logs look shorter. If the application serves failing requests while essential dependencies are unready, startup time looks good while the service is not actually operational. Use readiness to represent serving state and measure that timestamp separately.

## 17. Tomcat and Jakarta EE Version Compatibility

Runtime scanning and startup depend on Tomcat, Servlet API, and Java runtime versions. When upgrading:

- Check the minimum Java version required by the new Tomcat release.
- Check whether the namespace is `javax.servlet` or `jakarta.servlet`.
- Check `web.xml`, `web-fragment.xml`, and schema versions.
- Check whether library SCIs use the right service provider namespace.
- Check whether framework libraries support the container's Servlet/Jakarta version.
- Check default changes in JarScanner, CookieProcessor, classloaders, and security.

Tomcat 10 shifted to the Jakarta namespace; Tomcat 9 belongs to the `javax` generation. A WAR compiled against `jakarta.servlet` cannot run directly on Tomcat 9 as a regular `javax` WAR. Use compatible dependency/framework versions or perform a tested migration.

Do not take `catalina.properties` or skip lists from an older Tomcat version and apply them verbatim to a new version. Scan defaults and bundled libraries can change; old configs may miss new metadata or become obsolete.

## 18. Troubleshooting Dependency Scanning and Runtime Scanning

| Symptom | Possible Cause | Investigation Approach |
|---|---|---|
| SCA reports CVE in transitive dependency | A direct library pulls in a vulnerable indirect version. | Check dependency path, upgrade parent dependency, or override version with testing. |
| Source scanner misses library present in WAR | Artifact copied/shaded manually or dependency absent from build graph. | Scan final WAR, generate SBOM from artifact, and audit `WEB-INF/lib`. |
| Annotation-declared Servlet/Filter does not work | Annotation scan disabled/affected by metadata-complete or class outside app scope. | Check `web.xml`, metadata-complete, class packaging, and deploy logs. |
| Framework fails to initialize on deploy | SCI not discovered, missing service provider, or JAR skipped by pluggability scan. | Check `META-INF/services`, JAR filters, and JarScanner/Context logs. |
| JSP reports taglib not found | TLD sits in a JAR skipped from TLD scan or invalid descriptor. | Check `META-INF/*.tld`, TLD URI, and `tldSkip`/`tldScan`. |
| Context startup takes long due to scanning | WAR has many JARs/classes or scan filters are too broad. | Enable controlled scan logging, measure durations, and tune verified JARs individually. |
| Startup is slow though scan finishes fast | Framework bootstrap, database, DNS, I/O, or listener is the bottleneck. | Use timestamps/JFR and profile each initialization step. |
| App runs on Tomcat 9 but fails on Tomcat 10 | `javax`/`jakarta` incompatibility or library lacks Jakarta support. | Inspect bytecode, dependencies, descriptors, and SCI namespaces. |
| Startup is fast but first request is very slow | Lazy initialization, JIT, or cache warm-up happens upon receiving traffic. | Measure cold requests, design bounded warm-up, and align readiness. |

When investigating, do not clear entire skip lists or toggle all scanning simultaneously. Change one setting at a time, read specific Context logs, and verify which components are no longer registered.

## 19. CI/CD and Production Checklist

**Before release**

- Run SCA across direct and transitive dependencies.
- Scan the final WAR/container image artifact.
- Audit CVEs, licenses, unused dependencies, and outdated versions.
- Generate an SBOM tied to the exact artifact digest.
- Confirm Tomcat-provided Servlet/JSP APIs are not packaged.
- Verify Java, Tomcat, Servlet namespace, and framework compatibility.

**During deployment**

- Identify which JARs require pluggability scan, annotation scan, and TLD scan.
- Keep `JarScanner`/`JarScanFilter` at defaults until measurement data justifies tuning.
- Use `metadata-complete` or skip lists only after auditing application and dependency metadata.
- Measure JVM, Tomcat startup, Context deploy, readiness, and first-request times separately.
- Set finite timeouts for network-dependent bootstrap steps.

**After deployment**

- Verify deploy logs show no unexpected scan warnings or SCI/fragment/TLD errors.
- Confirm Servlets, Filters, Listeners, JSP taglibs, and framework bootstrap operate properly.
- Verify readiness succeeds only when mandatory dependencies are ready.
- Monitor startup time, deployment failures, class loading, CPU, I/O, and GC.
- Retain verified scan configurations and rollback procedures.

Dependency scanning protects the software supply chain; runtime JAR/annotation scanning lets Tomcat discover metadata to deploy the application; startup time reflects the full process of bringing container and application into service. By separating the three activities, scanning the right artifacts, preserving required metadata, and measuring each stage, operations teams can improve security and startup times without breaking application functionality.
