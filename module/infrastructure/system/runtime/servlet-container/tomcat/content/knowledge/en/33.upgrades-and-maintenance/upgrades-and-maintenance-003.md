# javax.servlet and jakarta.servlet in Application Compatibility

A Java web application can compile cleanly on a developer workstation yet fail to start after moving from **Tomcat 9 to Tomcat 10**, even though the WAR file, URLs, and Connector configuration remain virtually unchanged. One common error is `NoClassDefFoundError: javax/servlet/Servlet`; in another application, Servlet Filters never register, JSP/tag libraries fail to load, or a security library throws `ClassCastException`. The root cause usually is not a Tomcat property, but the **compatibility boundary between Java EE and Jakarta EE**: many APIs changed packages from `javax.*` to `jakarta.*`, leaving old bytecode incompatible with the new container.

This lesson belongs to the **Upgrades and Maintenance** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module. The module covers Apache Tomcat architecture and operations as a servlet container for Java applications, including Connectors, Servlet lifecycle, classloaders, WARs, sessions, JNDI, TLS, logging, monitoring, and production troubleshooting. This lesson focuses on evaluating and migrating applications between **javax.servlet and jakarta.servlet**, choosing Tomcat/framework/dependency versions, identifying binary linkage errors, and executing controlled upgrades.

## 1. Why Did the Namespace Change?

In Java EE, web APIs were distributed under packages such as `javax.servlet`, `javax.persistence`, `javax.validation`, and `javax.ws.rs`. After governance of Java EE transferred to the Eclipse Foundation, the platform was renamed **Jakarta EE**. Starting in Jakarta EE 9, platform APIs moved from the `javax.*` namespace to `jakarta.*`.

This change impacts binary compatibility. A class compiled with a method accepting `javax.servlet.ServletRequest` is not equivalent to a method accepting `jakarta.servlet.ServletRequest`. Two package names produce two distinct Java types, even if those types share nearly identical structures or purposes.

~~~java
// Legacy Java EE / Servlet
import javax.servlet.Filter;
import javax.servlet.FilterChain;
import javax.servlet.ServletRequest;
import javax.servlet.ServletResponse;

// Jakarta Servlet
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
~~~

Changing imports in one file is insufficient if compiled dependencies, XML descriptors, service providers, annotation scanners, JSP tag libraries, or reflection strings still reference the old namespace.

### This Is Not a Rename of All Java

**Not every package starting with `javax` moves to `jakarta`.** `javax.sql`, `javax.naming`, `javax.crypto`, `javax.net`, `javax.management`, `javax.xml`, and many Java SE APIs still use the `javax` namespace. You must determine whether a package belongs to Java SE or Java EE/Jakarta EE before replacing it.

Examples:

| Package | Scope | During Migration |
|---|---|---|
| `javax.servlet` | Java EE Servlet API | Change to `jakarta.servlet` |
| `javax.persistence` | Java EE Persistence API | Change to `jakarta.persistence` |
| `javax.validation` | Bean Validation | Change to `jakarta.validation` |
| `javax.ws.rs` | Jakarta RESTful Web Services before namespace change | Change to `jakarta.ws.rs` |
| `javax.transaction` | JTA API | Change to `jakarta.transaction` |
| `javax.naming` | Java SE JNDI | Keep `javax.naming` |
| `javax.sql` | Java SE JDBC extension APIs | Keep `javax.sql` |
| `javax.crypto` | Java SE cryptography | Keep `javax.crypto` |
| `javax.xml.parsers` | Java SE XML | Keep `javax.xml.parsers` |
| `javax.transaction.xa` | Java SE XA/JDBC APIs | Keep `javax.transaction.xa` |

This list shows representative examples only. Having a `javax` package name does not prove an API belongs to Java EE. Check module/JDK documentation and actual dependencies; **never run replace-all `javax.` to `jakarta.` across the entire repository**.

In particular, `javax.annotation` requires careful classification: certain Java EE annotations moved to `jakarta.annotation`, while `javax.annotation.processing` belongs to Java SE and remains unchanged. Similarly, `javax.transaction.xa` is still used for Java SE XA APIs; do not mechanically replace everything starting with `javax.transaction`.

## 2. Namespaces Are Part of the Binary Contract

The Java compiler writes fully qualified type names into bytecode. For instance, a method compiled with a `javax.servlet.ServletRequest` parameter references that exact class in its constant pool and method descriptor. When only `jakarta.servlet.ServletRequest` exists at runtime, the JVM does not treat the two classes as interchangeable.

~~~text
Bytecode of legacy library:
  method doFilter(
    javax.servlet.ServletRequest,
    javax.servlet.ServletResponse,
    javax.servlet.FilterChain
  )

New container:
  jakarta.servlet.ServletRequest
  jakarta.servlet.ServletResponse
  jakarta.servlet.FilterChain

Result:
  The two signatures are binary-incompatible.
~~~

An application can contain both old and new classes if multiple dependencies package them, yet that **does not make them interchangeable**. A Jakarta container invokes a Jakarta interface; an old filter implementing only the Java EE interface is not an instance of the new interface.

### Four Compatibility Layers to Check

1. **Source compatibility:** does source code compile against the new APIs/imports?
2. **Binary compatibility:** do bytecode and method descriptors reference the right packages/versions?
3. **Runtime/container compatibility:** are the framework, servlet container, and SPI on the same API generation?
4. **Behavioral compatibility:** are semantics, defaults, validation, security, serialization, and deployment behavior preserved?

A project passing compilation does not prove the remaining three layers.

## 3. Which Servlet APIs Do Tomcat 9, 10.0, 10.1, and 11 Pair With?

When selecting Tomcat, start from the **major version and Servlet specification** supported by your application and framework.

| Tomcat Major | Servlet API | Primary Namespace | Compatibility Direction |
|---|---:|---|---|
| Tomcat 9 | Servlet 4.0 | `javax.servlet` | Legacy Java EE 8 applications |
| Tomcat 10.0 | Servlet 5.0 | `jakarta.servlet` | Jakarta EE 9 generation |
| Tomcat 10.1 | Servlet 6.0 | `jakarta.servlet` | Jakarta EE 10 generation |
| Tomcat 11 | Servlet 6.1 | `jakarta.servlet` | Newer Jakarta EE generation |

**Tomcat 10 is the critical namespace boundary**: a `javax.servlet` application cannot run its old bytecode unchanged on Tomcat 10 just by changing a Connector or Context path. Both Tomcat 10.0 and 10.1 use `jakarta.servlet`, yet they differ in specification version, Java baseline, and API/implementation changes; do not treat the two minor lines as identical.

Tomcat is a **Servlet/JSP container**, not a server supplying the entire Jakarta EE platform. For instance, an application relying on Jakarta Enterprise Beans, CDI, or container-managed Jakarta Persistence will not automatically obtain a full runtime merely by running on Tomcat. APIs outside Tomcat's scope need matching implementations/libraries or an appropriate application server.

### Choosing the Container from Application Requirements

Never upgrade Tomcat in isolation before knowing the WAR's framework and minimum APIs:

- WAR using `javax.servlet` and Java EE 8 frameworks: Tomcat 9 is usually the matching generation.
- WAR migrated to `jakarta.servlet`: requires Tomcat 10+ matching the Servlet API version required by the WAR.
- WAR using Jakarta EE 10 APIs: choose a container supporting Servlet 6.0 and verify other APIs.
- WAR using Servlet 6.1 APIs: requires a compatible Tomcat 11 while also verifying Java runtime and frameworks.

Version tables provide orientation only. **Finalize exact versions using the support matrices of Spring/frameworks, JDK, libraries, and your chosen Tomcat release**, rather than package imports alone.

## 4. Where Do Spring Framework and Spring Boot Fit in the Matrix?

Web frameworks are usually where applications interact most heavily with the Servlet API. When the namespace changes, the framework generation must change too.

| Ecosystem Branch | Typical Namespace | Notes |
|---|---|---|
| Spring Framework 5.x / Spring Boot 2.x | `javax.servlet` | Legacy Java EE ecosystem |
| Spring Framework 6.x / Spring Boot 3.x | `jakarta.servlet` | Transitioned to Jakarta EE 9+ |
| Spring Framework 6.x / Boot 3.x on Tomcat 10.1 | Jakarta Servlet 6.0 | Common configuration for the Boot 3 generation |
| Newer Spring Framework/Boot generations | Jakarta | Check exact JDK and Tomcat baselines |

**Do not swap only a `servlet-api` dependency to move Spring Boot 2 onto Tomcat 10.** The framework, Spring Security, validation, persistence provider, JSON integration, JSP/tag libraries, APM agents, and starters must belong to the same compatible generation.

Some libraries publish separate artifacts or release lines: old releases provide `javax.*` classes, while newer ones provide `jakarta.*` classes. Picking the wrong version can let compilation pass via a transitively present API while loading the wrong package at runtime.

## 5. Servlet API Dependencies Must Come from the Right Container

A typical WAR declares the Servlet API with **`provided`** scope (Maven) or **`compileOnly`** (Gradle), because Tomcat provides the API at runtime. Avoid packaging another version of the Servlet API into `WEB-INF/lib` and expecting the classloader to pick the right one.

### Maven with Java EE Servlet API

~~~xml
<dependency>
    <groupId>javax.servlet</groupId>
    <artifactId>javax.servlet-api</artifactId>
    <version>4.0.1</version>
    <scope>provided</scope>
</dependency>
~~~

### Maven with Jakarta Servlet API

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Versions here illustrate a matching Servlet API branch, not a blanket recommendation to use that exact version on every Tomcat. Match the API version to your target container and framework.

### Gradle

~~~kotlin
// javax.servlet project
dependencies {
    compileOnly("javax.servlet:javax.servlet-api:4.0.1")
}

// jakarta.servlet project (used in the corresponding build/artifact)
dependencies {
    compileOnly("jakarta.servlet:jakarta.servlet-api:6.0.0")
}
~~~

These two declarations are **two alternatives for two artifact generations**, not advice to put both into the same WAR. Avoid packaging both `javax.servlet-api` and `jakarta.servlet-api` in `WEB-INF/lib`; doing so increases the risk of duplicate APIs and masks dependency bugs.

### Checking Scopes and Actual WAR Contents

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=javax.servlet:*,jakarta.servlet:*

# Inspect built WAR structure
jar tf target/orders.war
~~~

In Maven, read the dependency tree alongside scopes and dependency mediation. If the WAR contains `WEB-INF/lib/javax.servlet-api-*.jar` or `jakarta.servlet-api-*.jar`, find out why the container API was packaged. Never delete files manually from the final WAR; fix the build dependencies and rebuild a reproducible artifact.

## 6. Tomcat's Classloader Does Not Translate Namespaces for You

Tomcat uses a dedicated classloader hierarchy for bootstrap/common/server/shared/web application depending on configuration. The web application classloader loads classes in `WEB-INF/classes` and libraries in `WEB-INF/lib`; the container provides the Servlet API and container classes at the appropriate tier.

**Parent delegation and classloader isolation do not turn `javax.servlet.Filter` into `jakarta.servlet.Filter`.** They only govern where classes are searched and loaded from. A library bundling an old Servlet API may be blocked by the container or create incompatible types; the fix is choosing an artifact with the right namespace, not arbitrarily altering classloader order.

Common classloader symptoms:

- `NoClassDefFoundError`: bytecode references a package/class missing at runtime.
- `ClassNotFoundException`: a code path attempts to load a class by name and the classloader cannot find it.
- `ClassCastException`: two classes share the same visible name yet belong to different classloaders, or an object implements a different namespace interface.
- `LinkageError` / `NoSuchMethodError`: the class loads, yet binary/API versions mismatch.
- `ServiceConfigurationError`: a provider declared in `META-INF/services` does not exist or does not implement the expected SPI.

When reporting errors, record the **full class name and classloader**, not an abbreviated package name. For example, `javax.servlet.ServletException` and `jakarta.servlet.ServletException` are two separate types.

## 7. Migrating Source Code Within the Right Scope

For applications whose source is controlled by your development team, the most durable approach is **upgrading dependencies and recompiling** against the appropriate Jakarta API. Before changing packages, inventory all imports and the modules depending on them.

~~~java
// Before: Java EE Servlet
import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;

public final class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, java.io.IOException {
        response.setContentType("text/plain");
        response.getWriter().println("ok");
    }
}
~~~

After migrating to Jakarta Servlet:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

public final class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, java.io.IOException {
        response.setContentType("text/plain");
        response.getWriter().println("ok");
    }
}
~~~

The example illustrates identical Servlet behavior. In a real migration, upgrade the API dependency and every library used in method signatures together. Do not mix both classes into one source set via wildcard imports or fake adapters just to silence compiler errors.

### Packages to Inventory Across Dependencies

Common groups beyond Servlet:

| API Group | Typical Legacy Namespace | Jakarta Namespace |
|---|---|---|
| Servlet | `javax.servlet` | `jakarta.servlet` |
| Persistence | `javax.persistence` | `jakarta.persistence` |
| Bean Validation | `javax.validation` | `jakarta.validation` |
| JAX-RS | `javax.ws.rs` | `jakarta.ws.rs` |
| CDI | `javax.enterprise.*` / `javax.inject` | `jakarta.enterprise.*` / `jakarta.inject` |
| JTA | `javax.transaction` | `jakarta.transaction` |
| WebSocket | `javax.websocket` | `jakarta.websocket` |
| JAXB | `javax.xml.bind` | `jakarta.xml.bind` |
| Mail | `javax.mail` | `jakarta.mail` |
| Java EE Annotation API | `javax.annotation.*` (corresponding APIs) | `jakarta.annotation.*` |

This is not a replace-all lookup table: Java SE `javax.annotation` packages like annotation processing stay unchanged; `javax.inject` is a distinct API requiring the right dependency. Identify the **specific artifact, specification, and package** rather than guessing from prefixes.

## 8. `web.xml`, `web-fragment.xml`, and Descriptor Schemas

Namespace changes do not occur solely in Java source. Deployment descriptors declare Servlet versions, listeners, filters, servlet mappings, security constraints, and `metadata-complete`. An older `web.xml` might still parse in some situations, but **do not rely on the container to automatically upgrade semantics**.

Example Servlet 4.0 / Java EE descriptor:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="http://xmlns.jcp.org/xml/ns/javaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://xmlns.jcp.org/xml/ns/javaee
           http://xmlns.jcp.org/xml/ns/javaee/web-app_4_0.xsd"
         version="4.0">
    <display-name>Orders</display-name>
</web-app>
~~~

Example Jakarta Servlet 6.0 descriptor:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
           https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <display-name>Orders</display-name>
</web-app>
~~~

These are minimal descriptors for comparison, not complete production files with filters/security/session settings. Use the schema matching the Servlet API supported by target Tomcat. **Never change the XML version number without upgrading the API and verifying semantics.**

### Other Descriptors and Metadata

Check the entire WAR and its dependencies:

- `WEB-INF/web.xml`.
- `WEB-INF/lib/*/META-INF/web-fragment.xml`.
- `META-INF/services/*`.
- TLDs (Tag Library Descriptors), JSP tag files, and tag handlers.
- Persistence/validation/JAX-RS/CDI descriptors if used by the application.
- XML configurations for Spring Security, JPA providers, ORMs, messaging, and integration libraries.

A `web-fragment` inside an old dependency may declare a listener/filter using `javax.servlet`. Even if the main `web.xml` moved to Jakarta, the old fragment can still cause deployment failure or be skipped.

## 9. Annotation Scanning and Servlet Registration

Annotations such as `WebServlet`, `WebFilter`, and `WebListener` belong to the Servlet API. When the namespace changes, imports and bytecode of annotated classes must change too. Tomcat scans classes for annotations and web fragments per container rules; an old class does not automatically become a Jakarta component.

~~~java
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.ServletException;
import java.io.IOException;

@WebFilter(urlPatterns = "/*")
public final class RequestMarkerFilter implements Filter {
    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        chain.doFilter(request, response);
    }
}
~~~

If the application uses Spring Boot, the framework may register Filters/Servlets via beans or `ServletContextInitializer` instead of direct annotation scanning. Check the **actual registration mechanism**: was the class component-scanned, is filter ordering right, do dispatcher types match before, and do URL patterns align with the context path?

### Why Does Deployment Succeed Yet a Filter Never Runs?

- `metadata-complete` or fragment ordering altered annotation scanning.
- The Filter class still implements `javax.servlet.Filter`, not `jakarta.servlet.Filter`.
- A dependency holding a legacy `web-fragment` was skipped or failed to parse.
- Spring Security filter chains were built from an old or incompatible version.
- URL patterns, dispatcher types, or registration ordering shifted when upgrading the framework.

Do not verify only that Tomcat logs `Context started`. Send actual requests through every dispatcher path (`REQUEST`, `FORWARD`, `ERROR`, `ASYNC` if used) and verify filters/listeners actually execute.

## 10. `ServletContainerInitializer` and Service Provider Interfaces

Many frameworks and libraries integrate with Servlet containers via **`ServletContainerInitializer` (SCI)**. The container discovers providers via SPI, usually through files under `META-INF/services`. Because the interface namespace changed, both service filenames and provider implementations must change.

Legacy Java EE may declare:

~~~text
META-INF/services/javax.servlet.ServletContainerInitializer
~~~

Jakarta Servlet uses:

~~~text
META-INF/services/jakarta.servlet.ServletContainerInitializer
~~~

The service file contains the fully qualified name of the implementation class. If the file still carries the old name or the implementation only implements `javax.servlet.ServletContainerInitializer`, Jakarta Tomcat will not recognize it as a provider of the new SPI.

### Other SPIs to Check

- Listeners, initializers, and framework pluggability scanning.
- `ServiceLoader` providers in `META-INF/services`.
- Class names configured as strings in XML/properties.
- Reflection via `Class.forName`, `loadClass`, and method signature strings.
- Agent/instrumentation hooks and framework auto-configuration.
- JSP tag handlers and integrated EL libraries.

Do not grep imports alone. **Package names can reside in text files, binary constant pools, service descriptors, XML, TLDs, or build-generated configuration.**

## 11. JSP, EL, and Tag Libraries

Applications using JSP carry additional linkage points beyond Servlet classes:

- The JSP compiler/Jasper must match Tomcat's Servlet API and JSP specification.
- Tag handler classes in TLDs must be compiled with the right namespace.
- EL resolvers, functions, and listeners may depend on API versions.
- JSTL or tag libraries may require separate Jakarta artifacts.
- Custom JSP tag classes, validators, and listeners must update imports/packages properly.

A REST-only application without JSP avoids these issues. For WARs with JSP, however, check both **runtime JSP compilation** and the first real request to every critical JSP. JSPs compiling cleanly in an older environment do not prove the new Tomcat uses the right tag libraries.

If precompiling JSPs during the build, ensure the Jasper/compiler plugin and target Servlet/JSP version match the container runtime. Never copy generated classes from Tomcat 9 to Tomcat 10 assuming the bytecode remains valid.

## 12. Reflection Strings, Configuration, and Generated Metadata

Automated import-refactoring tools commonly miss package names inside string literals:

~~~java
// Examples like these are not checked by the compiler like an import:
Class<?> filterType = Class.forName("javax.servlet.Filter");
String apiName = "javax.servlet.http.HttpServletRequest";
~~~

When moving to Jakarta, strings belonging to corresponding Jakarta APIs must be updated. However, never replace `javax` names belonging to Java SE or an unmigrated dependency. Reflection may appear in:

- XML bean definitions and class-name properties.
- JSON/YAML plugin/extension configs.
- Startup scripts, build plugins, or test harnesses.
- Service registries, plugin manifests, and OSGi metadata.
- Bytecode instrumentation, APM agents, or generated code.

Inspect the **final artifact** too, not just the source tree. Builds can generate descriptors from templates, annotation processors, or plugins, causing files inside the WAR to differ from edited repository files.

## 13. When to Use the Apache Tomcat Jakarta EE Migration Tool

Apache Tomcat provides the **Jakarta EE Migration Tool** to assist transitioning Java EE applications to Jakarta EE by transforming artifacts. The tool is useful when converting a legacy WAR or a dependency without source, though it should not be treated as a guarantee that the whole application works properly.

A migration tool can transform namespace references in class files and eligible resources such as descriptors/configuration, JSPs, or service metadata depending on tool version. The typical goal is converting Java EE 8 applications to the Jakarta EE 9 namespace. Read the README/release notes of the **exact tool version**, as processed file lists and transformation scope can vary.

### Controlled Workflow for Using the Tool

1. Archive the original WAR artifact, checksum, dependency manifest, and deployment configs.
2. Run the tool on a **copy** of the WAR in an isolated build pipeline.
3. Output the converted WAR as a new artifact without overwriting the source file.
4. Inspect transformed diffs/contents and check service descriptors/XML/TLDs/JSPs.
5. Deploy to target Jakarta Tomcat in staging.
6. Test all application flows—especially authentication, filters, listeners, persistence, transactions, and sessions.
7. Record tool version, options, logs, and input/output checksums for reproducibility.

Conceptual command-line example:

~~~bash
# Exact JAR name and syntax must come from the chosen tool release.
java -jar jakartaee-migration-tool.jar \
  orders-javaee.war \
  orders-jakarta.war
~~~

Do not treat the example filename as a fixed release name. Tool artifacts usually include specific versions/suffixes; download from official sources, pin the version, and verify checksums.

### What the Tool Does Not Do

- It does not automatically upgrade Spring, Hibernate, Security, logging, or third-party libraries to Jakarta-compatible releases.
- It does not fix business logic or adapt to specification-level behavioral changes in upgraded APIs.
- It does not guarantee custom reflection strings, encrypted/binary configs, or proprietary formats are transformed properly.
- It does not turn Tomcat into a Jakarta EE application server with full CDI, EJB, server-managed JPA, or messaging runtimes.
- It does not replace compilation, integration tests, security reviews, or performance tests.
- It does not guarantee serialized sessions, cache entries, or data exchanged between two application generations remain mutually readable.

**Prefer source migration and rebuilding** whenever source is under your control. The migration tool fits best as a controlled transition step for artifacts or to reduce manual churn during migration. Never run the tool repeatedly against an already converted WAR; namespaces may be mangled or artifacts may become untraceable.

## 14. Upgrading Third-Party Dependencies by Namespace

A WAR often contains dozens of libraries. Servlet API namespace changes are only one part of migration; other dependencies may require separate Jakarta release lines.

| Component | What to Check |
|---|---|
| Spring Framework / Spring Boot | Pick a branch supporting `jakarta.servlet` and target JDK/container |
| Spring Security | Filter chain, servlet integration, OAuth/SAML adapters, config API |
| Persistence provider | `javax.persistence` vs. `jakarta.persistence`; mapping/DDL/runtime behavior |
| Bean Validation provider | Annotation namespace and compatible provider |
| JAX-RS implementation | API namespace, servlet integration, and provider discovery |
| JSON/XML binding | Jackson modules, JAXB API/runtime, and generated classes |
| JSP/JSTL/taglibs | Jakarta artifacts, tag handlers, TLDs, and EL compatibility |
| Logging/APM/monitoring agents | Servlet instrumentation, bytecode transformation, and supported Tomcat |
| Authentication/SSO SDKs | Filters/listeners, session integration, container APIs |
| Custom shared libraries | Method signatures, service descriptors, reflection, and classloading |

Do not check only which libraries compile. An APM agent may attach at runtime and instrument `javax.servlet` APIs; if the agent does not yet support Jakarta, the app may run yet lose tracing or fail on startup. Likewise, an old authentication filter library may be rejected by the container due to an interface namespace mismatch.

### Dependency Trees Alone Cannot Catch Every Reference

Maven:

~~~bash
mvn dependency:tree -Dverbose
mvn dependency:tree -Dincludes=javax.servlet:*,jakarta.servlet:*
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency servlet-api --configuration runtimeClasspath
~~~

Inspect **compileClasspath, runtimeClasspath, and WAR contents**. Dependencies can be injected by plugins, profiles, shaded JARs, or custom build tasks.

### Using `jdeps` and `javap` to Inspect Bytecode

~~~bash
# Analyze class dependencies of a library/JAR.
jdeps --recursive --verbose:class path/to/legacy-library.jar

# View method descriptors and constant pool of a compiled class.
javap -classpath path/to/legacy-library.jar -verbose \
  com.example.LegacyServletFilter
~~~

`jdeps` helps reveal class-level dependencies it can parse; `javap` displays class descriptors and constant pools. **Neither command guarantees discovering all reflection strings, XML configs, service descriptors, or generated files.** Combine them with source/resource grepping, unzipping the WAR, and runtime integration tests.

## 15. Scanning Artifacts and Repositories Before Migration

Build an inventory by evidence type:

| Where to Look | Trace | Tool/Check |
|---|---|---|
| Java/Kotlin source | Imports and fully qualified names | IDE search, grep/ripgrep |
| Build descriptors | Maven/Gradle coordinates, plugin versions | `dependency:tree`, `dependencyInsight` |
| WAR libraries | Packaged legacy APIs/frameworks | `jar tf`, dependency analysis |
| Class files | Constant pool/method descriptors | `jdeps`, `javap` |
| `META-INF/services` | SPI interfaces and providers | `unzip`/`jar tf`, file inspection |
| XML/TLD/JSP | Namespaces/schemas/class names | XML inspection, text search |
| Properties/YAML | Reflection class names, package strings | Search and config review |
| Runtime agents | Servlet API instrumentation | Vendor compatibility matrix |
| External integrations | API contracts/session/cache/serialized objects | Integration inventory and tests |

Illustrative repository source search command:

~~~bash
rg -n "javax\\.servlet|javax\\.persistence|javax\\.validation|javax\\.ws\\.rs" \
  src pom.xml build.gradle settings.gradle
~~~

This is an initial search, not a migration script. Packages may still exist in subprojects, generated sources, `buildSrc`, plugins, XML files, or class names embedded in binaries. Conversely, some `javax.persistence` matches in historical docs or test fixtures may not belong to runtime. **Classify every match before modifying it.**

### Keeping a Compatibility Manifest

Create an internal table per artifact:

| Artifact | Current Version | API Namespace | Target Version | Owner |
|---|---|---|---|---|
| `orders.war` | 4.8.x | `javax.servlet` | Jakarta Servlet 6.0 | Orders Team |
| security adapter | 2.x | `javax.servlet` | Compatible Jakarta release | IAM |
| custom taglib | 1.x | Legacy `javax.servlet`/JSP | Jakarta taglib build | Web Platform |
| APM agent | 1.x | Vendor-specific | Target Tomcat supported release | SRE |

Values are examples for inventorying, not version recommendations. Do not upgrade every library simultaneously without knowing which dependency alters APIs or behavior.

## 16. Is One WAR for Both Tomcat 9 and Tomcat 10 Feasible?

Normally, **a single binary WAR cannot deploy directly as-is on both containers** if it uses specific Servlet APIs: Tomcat 9 expects `javax.servlet` while Tomcat 10 expects `jakarta.servlet`. Bundling both APIs into the WAR solves nothing because a Filter/Servlet must implement the exact interface invoked by the container.

There are three architectural options:

### A. Two Artifacts from Shared Source

Separate business logic and domain/service code from web adapters:

~~~text
orders-domain/
orders-service/
orders-web-javax/       -> WAR for Tomcat 9
orders-web-jakarta/     -> WAR for Tomcat 10+
~~~

Both web modules can share domain/service JARs free of Servlet API dependencies. Adapters/controllers/filters/Servlet-specific code build separately per namespace. This increases build/test overhead yet enforces clean boundaries manageable during transition.

### B. One Source Tree, Two Build Profiles/Source Sets

Use Maven profiles or Gradle source sets to pick dependencies and adapter sources. Ensure each profile yields an independent, reproducible artifact and never puts both APIs onto the runtime classpath together. Avoid complex runtime reflection conditionals trying to auto-detect `javax` vs. `jakarta` in every class.

### C. Transforming the WAR in the Pipeline

Build the Java EE WAR, run the migration tool to produce a Jakarta WAR, and test/deploy them separately. This can be a useful bridge when source cannot change immediately; you still must verify dependencies and runtime behavior. Retain the original WAR as its own versioned artifact.

### What Not to Do

- Bundle both Servlet APIs in `WEB-INF/lib` hoping the classloader picks the right one.
- Apply arbitrary shading/relocation across all dependencies without understanding SPIs and reflection.
- Let two app generations share serialized cache/session data when class names differ.
- Use a migrated WAR to roll back to Tomcat 9 without retaining the original `javax` artifact.

## 17. Sessions and Serialized Data During Rolling Upgrades

This is an easily overlooked risk. An `HttpSession` can contain serialized objects, cache entries, distributed session records, or message payloads carrying exact class names and `serialVersionUID`s. When the old app uses the `javax` ecosystem and the new app uses the `jakarta` ecosystem, **API types and certain object graphs may be incompatible**.

For example, a session attribute holds an authentication or framework object whose fields/types reference `javax.servlet`. The new version cannot deserialize that object as a Jakarta class simply because the package looks similar. An external Redis session store does not solve this automatically if it merely stores serialized Java objects.

### Safe Strategies

1. **Drain sessions:** let users re-login or wait for old sessions to expire per policy before cutover.
2. **Versioned session schema:** store only simple/stable business data, avoiding container-specific objects.
3. **Explicit migration:** translate data via neutral DTOs/schemas instead of blindly deserializing old classes in the new app.
4. **Isolated session namespace/store:** use separate namespaces/cache keys between releases during rollout.
5. **Rollback policy:** if rolling back to the `javax` app, ensure sessions created by the Jakarta app do not break reads in the old app.

Do not wipe all production sessions just to simplify rollout without evaluating user impact. Choosing between forced re-login, dual stores, and draining should balance session criticality, security, and recovery capability.

### Inspect State Beyond `HttpSession`

- Distributed caches holding serialized DTOs/entities.
- Message queue payloads embedding Java class names.
- Scheduled jobs/checkpoints storing Java objects.
- HTTP session replication across Tomcat nodes.
- SSO/security contexts and remember-me tokens.
- JNDI resource bindings and custom factories.

Prefer versioned payloads/schemas, JSON/Avro/Protobuf, or neutral formats with compatibility rules whenever application versions must communicate during rollout.

## 18. Cross-Node Compatibility in Rolling Deployments

A rolling deployment may temporarily run **Tomcat 9 + `javax` WAR** alongside **Tomcat 10 + Jakarta WAR**. That is safe only when nodes do not rely on directly sharing Servlet objects, serialized session classes, or container-specific caches.

Never assume a load balancer turns two WAR variants into one compatible application. A load balancer only routes requests; it does not translate Java objects, servlet filters, session classes, or dependency namespaces.

### What Can Be Shared Between Two Generations

| Resource | Shareable? | Conditions |
|---|---|---|
| Stateless REST API | Usually yes | Compatible contracts, authentication, and response semantics |
| Database schema | Possibly | Expand/contract migration; old and new apps both read/write safely during transition |
| Object storage | Possibly | Object keys, metadata, and ACLs independent of container |
| Message queue | Possibly | Versioned payload schemas; backward/forward-compatible consumers |
| Redis key/value JSON | Possibly | Stable schema, clear versioning and TTL |
| Java-serialized `HttpSession` | High risk | Identical class graph/`serialVersionUID`; usually unsafe to assume |
| Tomcat internal session manager state | Unsafe to share arbitrarily | Tied to container/version/config |
| Compiled JSP/`work` directory | No | Work files belong to specific container and webapp |
| WAR/webapp directory | Never use as shared mutable area | Immutable deployment artifact |

### Rolling Out with Expand/Contract

1. Expand API/database contracts so both old and new apps operate together.
2. Deploy the Jakarta version to a canary group with isolated session/work namespaces.
3. Verify downstream integrations and message payload compatibility.
4. Shift traffic incrementally, draining sessions or forcing re-login per plan.
5. Only after the old app retires, remove legacy compatibility code/schemas in a later release.

If rollback is needed, database/message contracts must remain compatible with the old version. **Rolling back a WAR does not roll back schemas or external session data.**

## 19. Phased Migration Strategy

A large migration should be broken into control gates to pinpoint where failures occur.

~~~mermaid
flowchart TD
    A["1. Inventory WAR, JDK, Tomcat, dependencies"] --> B["2. Choose target Servlet/Jakarta versions"]
    B --> C["3. Upgrade frameworks and third-party libraries"]
    C --> D["4. Migrate source, descriptors, SPI, JSP"]
    D --> E["5. Build Jakarta WAR and inspect artifact"]
    E --> F["6. Unit + integration tests on target Tomcat"]
    F --> G{"Gates pass?"}
    G -->|No| C
    G -->|Yes| H["7. Canary and traffic/session strategy"]
    H --> I["8. Monitor, shift traffic"]
    I --> J["9. Retire Java EE nodes, keep rollback window"]
    J --> K["10. Remove compatibility code in later release"]
~~~

### Phase 1 — Baseline and Inventory

Record JDK, Tomcat, Servlet/JSP specs, frameworks, dependency trees, build plugins, runtime agents, WAR checksums, startup options, context descriptors, and external stores. Capture baselines for startup time, memory, request latency, error rate, and throughput for post-migration comparison.

### Phase 2 — Synchronized Target Selection

Select JDK/Tomcat/Servlet/framework/API versions from compatibility matrices. Avoid upgrading JDK major, Tomcat major, Spring major, database drivers, and logging stacks simultaneously unless test coverage can isolate faults. When forced to upgrade multiple layers, establish independent release gates.

### Phase 3 — Dependencies First, Source Second

Upgrade frameworks and libraries to Jakarta-compatible releases; then migrate imports, annotations, descriptors, SPIs, reflection strings, and JSP/TLDs. Recompile all modules and integration adapters. Do not retain the old API as a hidden runtime dependency.

### Phase 4 — Artifact and Runtime Validation

Inspect the WAR, verify bytecode, service descriptors, dependency scopes, and startup logs. Deploy onto the exact target Tomcat/JDK with production-like configuration. Run smoke tests, authentication, sessions, databases, file uploads, JSP, JNDI, TLS, and monitoring.

### Phase 5 — Canary and Rollout

Deploy a small group with isolated routing, watching 5xx, classloading, memory, GC, latency, thread pools, session failures, message lag, and external dependency behavior. Increase traffic only when gates pass. Keep the original rollback artifact and an owner-assigned runbook.

## 20. Build Pipeline for Reproducible Jakarta Artifacts

Builds must pin versions of the JDK, compiler, frameworks, target Tomcat APIs, plugins, and migration tool if used. Output artifacts must clearly distinguish namespaces so the wrong WAR is never deployed.

Maven WAR example:

~~~xml
<packaging>war</packaging>

<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <jakarta.servlet.version>6.0.0</jakarta.servlet.version>
</properties>

<dependencies>
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <version>${jakarta.servlet.version}</version>
        <scope>provided</scope>
    </dependency>
</dependencies>
~~~

This is an illustrative build fragment for a Servlet 6.0-compatible target; compiler release 17 and API version must match your actual JDK/framework/container. **Do not treat this as a complete `pom.xml`**: WAR plugins, Spring/frameworks, tests, and dependency constraints depend on the application.

### Checks Before Publishing Internal Artifacts

~~~bash
mvn clean verify
jar tf target/orders.war
sha256sum target/orders.war
~~~

On Windows, use the matching checksum utility. The goal is building from clean source, inspecting the WAR, and storing checksums/manifests; do not substitute these commands for deployment testing. If pipelines run both Java EE and Jakarta profiles, **give outputs distinct filenames** and check metadata on each artifact.

### Required Build Gates

- Dependency tree contains no mis-scoped Servlet API packaged at runtime.
- No mixed Jakarta/Java EE source imports remain in the target runtime module.
- SPI service descriptors use interface names in the right namespace.
- XML/TLD/JSP schemas and provider versions are valid.
- Static analysis/dependency scanning finds no unapproved legacy dependencies.
- Integration tests run through the corresponding embedded/external Tomcat, not only `MockMvc`.
- WAR starts and undeploys cleanly without leaking threads/classloaders.

## 21. What Tests Prove Migration Succeeded?

Do not stop at unit tests. Namespace migration touches the **container boundary**, so tests must execute against the real target Tomcat runtime and built WAR.

| Test Group | Checks | Passing Signals |
|---|---|---|
| Deployment | WAR deploy/start/stop | Context starts with zero class/SPI errors |
| Servlet | Servlets, Filters, Listeners, async | Registered and executed in expected mapping/order |
| Security | Authentication/authorization/CSRF | Login, logout, sessions, and denied access behave properly |
| Session | Create, invalidate, expiry, serialization | No unintended session loss or misreads |
| JSP/EL | JSP compile, taglibs, expressions | No missing tag handlers/EL classes |
| Persistence | ORM, transactions, validation | CRUD/commit/rollback behave properly |
| JNDI | DataSource/resource lookup | Names, factories, and connection pools work |
| REST/API | JSON/XML, validation, exception mapping | Contracts and status codes match expectations |
| File handling | Multipart, upload/download | Sizes, charsets, and temp cleanup succeed |
| TLS/proxy | HTTPS, forwarded headers, redirects | Schemes/hosts/security headers accurate |
| Observability | Logs, metrics, traces | APM agent supports Jakarta without dropping spans |
| Lifecycle | Redeploy, undeploy, shutdown | No leaked threads, executors, or classloaders |
| Performance | Load/soak tests | Latency/throughput/resources within SLO |

### Testing Through a Real Container

`MockMvc` or unit tests help verify controllers, yet may bypass the Coyote parser, Tomcat annotation scanning, JSP compiler, Connectors, or container classloader. Stand up an integration environment with **target Tomcat and the final WAR**. For embedded Tomcat, boot the actual Spring Boot artifact and verify the actual embedded version.

### Negative Testing

- Call protected endpoints as an anonymous user.
- Test unauthorized roles and CSRF policies.
- Send malformed multipart/JSON, oversized files, and Unicode.
- Verify no legacy servlet/filter is silently ignored.
- Verify sessions from the old release follow migration policy.
- Confirm startup fails fast if a mandatory dependency is incompatible rather than deploying half-broken.

## 22. Common Runtime Errors When `javax`/`jakarta` Mismatch

| Symptom | Possible Cause | Remediation Direction |
|---|---|---|
| `NoClassDefFoundError: javax/servlet/...` | Legacy WAR/dependency running on Jakarta Tomcat | Upgrade/rebuild dependency or verified migration tool |
| `NoClassDefFoundError: jakarta/servlet/...` | Jakarta artifact running on Tomcat 9 or missing runtime API | Pick compatible Jakarta Tomcat, check scope |
| `ClassCastException` between `javax` and `jakarta` | Mixed namespaces or duplicate classloader | Inspect full interfaces, WAR libs, and dependency tree |
| `NoSuchMethodError` / `AbstractMethodError` | API/implementation version mismatch | Align versions, inspect method descriptors |
| `ServletContainerInitializer` does not run | `META-INF/services` uses old name/old provider | Update SPI and provider implementation |
| Filter/listener not invoked | Old annotation, fragment, registration, or namespace | Check `web.xml`, scanning, and startup logs |
| JSP/tag handler class not found | Legacy JSP/JSTL/taglib | Use Jakarta-compatible taglib and recompile |
| Bean Validation inactive | `javax.validation`/`jakarta.validation` mismatch | Upgrade API and provider together |
| Persistence provider fails on bootstrap | JPA API/ORM namespace mismatch | Pick ORM/provider supporting Jakarta |
| APM drops servlet spans | Agent does not support target Servlet/Jakarta | Upgrade agent and test instrumentation |
| Session deserialization failure | Old serialized object graph incompatible | Drain/migrate/expire per policy |
| Deploy succeeds yet route returns 404 | Registration/annotation/context mapping shifted | Test actual mappings and startup diagnostics |

Never fix by dumping every API JAR into `WEB-INF/lib`. That can mask one `NoClassDefFoundError` while causing harder classloader bugs and making the runtime unsafe.

## 23. Distinguishing Namespace Errors from Java/JDK or Servlet Specification Errors

Post-migration startup failures are not always caused by `javax`/`jakarta`. A new Tomcat major may also raise **minimum Java version**, Servlet specification, JSP/EL behavior, TLS defaults, and internal libraries. A dependency might require a newer JDK, a Servlet method may have changed, or an API may have been deprecated/removed.

When troubleshooting, categorize errors:

| Error | Clues | Verification Direction |
|---|---|---|
| Namespace mismatch | `ClassNotFound`/`NoClassDefFound` with `javax` or `jakarta` | Dependency tree, bytecode, Tomcat API |
| Java baseline mismatch | `UnsupportedClassVersionError` or missing JDK API | Java runtime version, compiler release |
| Servlet spec mismatch | `NoSuchMethodError`, missing method/API | Target Servlet API and Tomcat specification |
| Third-party binary mismatch | `AbstractMethodError`/`LinkageError` | Framework/provider versions |
| Descriptor schema mismatch | Parse/deploy warning or deployment failure | `web.xml` schema/version |
| Runtime behavior change | Altered request/security/encoding behavior | Spec release notes and regression tests |
| TLS/default security change | Handshake or client compatibility failure | JDK/Tomcat TLS configuration |

### Do Not Change Only the Namespace While Leaving the JDK Stale

For example, building for Java 17 target while production JVM remains Java 11 causes class version errors even if all Jakarta imports are valid. Conversely, bumping the JDK without bumping compatible Tomcat/frameworks can cause other errors. Record compiler release, runtime JDK, Tomcat release, and framework baseline in deployment manifests.

### Reading Release Notes and Migration Guides

When changing Tomcat major versions, read migration guides for changes to Connectors, Host/Context, logging, classloaders, TLS, and defaults. When changing Servlet specifications, inspect API additions/removals/deprecations and behavioral changes. **Namespace migration is one part of a platform upgrade, not the entire upgrade.**

## 24. Can `javax` and `jakarta` APIs Coexist in One JVM?

At the JVM level, the two packages are distinct sets of classes and can appear together if pulled in by dependencies. That does not create an automatic bridge:

~~~java
// Two distinct interfaces:
javax.servlet.Filter legacyFilter = ...;
jakarta.servlet.Filter jakartaFilter = ...;

// Cannot assign directly:
// jakartaFilter = legacyFilter;
~~~

An adapter can bridge only when **boundaries are explicitly defined and semantics are translated**. Servlet requests/responses carry complex lifecycle rules, async behavior, dispatch types, stream ownership, and security attributes; writing a generic wrapper easily misses behavior or introduces vulnerabilities. Do not build a general-purpose adapter by simply wrapping similarly named methods.

### When Coexistence Is Acceptable

- One process hosts two independent web applications, each with a clearly designed and tested runtime/bridge.
- A migration tool converts one WAR into a Jakarta artifact while the legacy WAR stays deployed on a separate Tomcat 9.
- A system separates services/processes so two API generations communicate over neutral HTTP/message contracts.

### When You Should Not Attempt It

- Expecting a legacy Servlet Filter to register directly on Tomcat 10.
- Calling a library using `javax.servlet` in its method signatures from a Jakarta framework without a compatible adapter.
- Sharing serialized session objects across class namespaces between two apps.
- Packaging both Servlet APIs in one WAR and hoping the container picks one.

**Process/API contract boundaries are usually far easier to control than classloader boundaries mixing two Servlet generations.**

## 25. JNDI, DataSources, and Resource Factories

Core JNDI lives in Java SE and `javax.naming` stays unchanged. However, **resource factories or JNDI-integrated frameworks may depend on Java EE/Jakarta APIs**. Never rename all `javax.naming` to `jakarta.naming`; the Jakarta Naming API is not a replacement for the JDK's JNDI.

Check:

- Resource factory classes in `server.xml`/Context descriptors.
- DataSource implementation and JDBC driver version.
- Transaction manager/JTA integration if used.
- Naming references in `web.xml` and annotations.
- Custom `ObjectFactory`/`InitialContextFactory`.
- Whether the framework creates resource bindings or only looks them up via JNDI.

Tomcat provides JNDI naming for web applications and manages certain resources like DataSources, but does not become a full Jakarta EE transaction server. If the application relies on JTA or container-managed services beyond Tomcat's scope, pick the right implementation and lifecycle.

Example core JNDI lookup still using `javax.naming`:

~~~java
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

public DataSource lookupDataSource() throws NamingException {
    InitialContext context = new InitialContext();
    return (DataSource) context.lookup("java:comp/env/jdbc/Orders");
}
~~~

This snippet uses Java SE JNDI/JDBC, so `javax.naming` and `javax.sql` remain right even after the Servlet app moves to Jakarta. DataSource implementations, transaction integration, and descriptors still need separate compatibility checks.

## 26. JAX-RS, JPA, and Validation: Packages Move, Semantics Need Testing Too

An application may migrate Servlet cleanly yet still fail initializing its ORM or REST framework. Other APIs have their own namespaces and require compatible providers.

### Persistence

- Update imports/entity annotations from `javax.persistence` to `jakarta.persistence` if using Jakarta Persistence.
- Upgrade the provider (e.g., ORM) to a release supporting the target Jakarta API.
- Check `persistence.xml` schema/version, converters, listeners, custom types, and enhancement plugins.
- Test schema validation, migrations, transaction boundaries, lazy loading, and query behavior.
- Never run destructive database schema migrations alongside a namespace rollout without a rollback strategy.

### Bean Validation

- Check `javax.validation` annotations in DTOs/entities and their `jakarta.validation` counterparts.
- Upgrade the provider and integration modules together.
- Test message interpolation, custom `ConstraintValidator`s, and dependency injection.
- Test both request validation and entity persistence validation.

### JAX-RS

- Upgrade API and implementation on the same namespace.
- Verify Servlet integration/filters/initializers.
- Verify provider discovery, `MessageBodyReader`/`Writer`, and exception mappers.
- Test media types, multipart, JSON/XML, and authentication filters.

### JAXB and Other APIs

Several APIs once bundled in Java EE are absent from modern JDKs and must be declared as separate API/runtime dependencies. Verify artifacts use the right namespace rather than relying on a developer's JDK accidentally carrying legacy modules.

## 27. Controlling Security Changes When Upgrading Frameworks

Upgrading Spring Security or authentication libraries alongside a namespace migration can alter filter chains, default CSRF, request matchers, cookie/session behavior, and method authorization. An application returning 200 on health checks **does not prove security behavior stayed intact**.

Test:

1. Anonymous users hitting protected endpoints must be denied per policy.
2. Authenticated users lacking required roles/scopes cannot access restricted resources.
3. Session fixation protection, logout, and cookie flags still function.
4. CSRF policy for browser/session-based endpoints is not accidentally disabled.
5. CORS preflight and allowed origins/methods/headers preserve contract.
6. TLS termination/forwarded headers do not let the app trust untrusted proxies.
7. Error pages do not expose stack traces, package paths, or dependency versions.
8. APM/security agents support Jakarta without mis-instrumenting classloaders.

Never convert migration errors into "permit all" just to pass tests. In particular, an old security filter might silently fail to register after changing namespaces; **verify the actual active filter chain** via logs/tests rather than checking config files alone.

## 28. Rollback: Keeping Artifacts, Sessions, and Data Contracts Compatible

Rolling back from Jakarta/Tomcat 10+ to Java EE/Tomcat 9 is not always just swapping an image tag. The new app may have written sessions, caches, or message payloads unreadable by the old app; database schemas may also have been expanded or modified.

### Pre-Rollout Preparation

- Retain the original `javax` WAR, image digest, dependency manifest, and old Tomcat/JDK config.
- Verify the old artifact can still be built/redeployed during the rollback window.
- Keep database schemas backward-compatible via expand/contract.
- Isolate session namespaces/stores or define a forced re-login strategy.
- Keep message payloads versioned with compatible consumers.
- Document external side effects requiring reconciliation.

### When Rollback Is Needed

1. Stop increasing traffic to Jakarta nodes.
2. Preserve failing logs/metrics/traces and artifacts for analysis.
3. Route traffic back to Java EE nodes if database/API contracts remain compatible.
4. Prevent the old app from reading new sessions/caches if serialized schemas are incompatible.
5. Reconcile jobs/messages/transactions created during rollout.
6. Verify health, authentication, error rate, and database behavior post-rollback.
7. Preserve namespaces and build metadata so wrong artifacts are never deployed later.

If migration executed an irreversible data change, use a **forward fix or planned data migration** instead of blindly restoring the old binary.

## 29. Post-Migration Diagnostic Runbook on Jakarta Tomcat

When an application fails to deploy or loses functionality, investigate in order:

### Step 1 — Identify Target Runtime

Record JDK version, Tomcat version, Servlet specification, Spring/framework version, WAR checksum, classloader config, and startup command. Confirm the right instance/container received the request.

### Step 2 — Classify the First Exception

| Exception/Symptom | First Investigation Direction |
|---|---|
| `NoClassDefFoundError` `javax/servlet` | Legacy dependency on Jakarta Tomcat |
| `NoClassDefFoundError` `jakarta/servlet` | Jakarta WAR on Tomcat 9 or missing API scope |
| `ClassCastException` | Namespace or classloader duplication |
| `NoSuchMethodError` | Servlet/framework/provider version skew |
| `ServiceConfigurationError` | `META-INF/services` and provider classes |
| XML parse/schema error | `web.xml`, `web-fragment`, TLD, persistence descriptor |
| JSP compile error | Jasper/JSP/taglib compatibility |
| `UnsupportedClassVersionError` | Runtime JDK lower than build target |
| Session deserialization error | Object graph/session schema mismatch across releases |

Find the **first exception** in the cause chain. Downstream errors may merely be side effects of framework initialization failing.

### Step 3 — Inspect WAR and Dependencies

~~~bash
jar tf target/orders.war
mvn dependency:tree -Dverbose
jdeps --recursive --verbose:class target/orders.war
~~~

`jdeps` may require analyzing extracted JARs/adding appropriate classpaths; these commands are initial checks and do not guarantee inspecting every nested dependency in all WARs. Individually inspect `WEB-INF/lib`, `META-INF/services`, `web.xml`, TLDs/JSPs, and bytecode.

### Step 4 — Confirm SPI/Registration

- Do Filters/Servlets/Listeners use the right Jakarta namespace?
- Does the `ServletContainerInitializer` service file carry the Jakarta name?
- Are web fragments and annotation scanning affected by `metadata-complete`/ordering?
- Are Spring Security and framework initializers invoked?
- Do JNDI resources and factories load properly?

### Step 5 — Reproduce on Isolated Runtime

Deploy the final WAR onto the exact target Tomcat/JDK in staging. Test startup, endpoints, JSP, security, sessions, database, multipart, TLS, redeploy, and shutdown. Compare against the old baseline rather than verifying HTTP 200 alone.

### Step 6 — Fix at the Right Layer

- Old source imports/bytecode: upgrade/recompile or convert artifact.
- Old third-party dependency: upgrade to a Jakarta-compatible release or replace.
- Old descriptor/SPI: fix metadata and rebuild.
- Old JDK: upgrade runtime/build baseline synchronously.
- Session incompatibility: drain/expire/migrate per policy.
- Unsupported agent: upgrade agent or temporarily disable instrumentation under an assessed change—never bypass security controls.

## 30. Checklist for Completing `javax.servlet` -> `jakarta.servlet` Migration

1. Identify current and target Tomcat/JDK/Servlet/JSP versions.
2. Confirm frameworks and all dependencies support the target Jakarta namespace.
3. Inventory all Java EE `javax` packages; distinguish them from Java SE `javax` packages.
4. Inspect Maven/Gradle dependency trees in both compile and runtime scopes.
5. Ensure Servlet APIs use `provided`/`compileOnly` scope and are not mispackaged in the WAR.
6. Upgrade Spring Framework/Boot, Security, ORM, Validation, JAX-RS, and related libraries.
7. Migrate source imports and annotations to Jakarta.
8. Check `web.xml`, `web-fragment.xml`, and schema versions.
9. Check `ServletContainerInitializer` and `META-INF/services`.
10. Check JSP/JSTL/TLD/tag handlers/EL if the application uses JSP.
11. Check reflection strings, XML/properties, generated code, and plugin metadata.
12. Check JNDI factories, DataSources, and transaction integration.
13. Check APM/security agents and vendor support matrices.
14. Use the migration tool only on artifact copies, pin its version, and inspect outputs.
15. Clean-build the new WAR; save checksums and dependency manifests.
16. Run `jdeps`/`javap` and inspect the WAR for remaining binary references.
17. Deploy onto the exact target Tomcat/JDK in staging.
18. Test Servlets/Filters/Listeners/async/JSP/REST and mappings.
19. Test authentication, authorization, CSRF, CORS, and cookies.
20. Test JPA/transactions/validation/JNDI and downstream integrations.
21. Test session serialization, caches, queue payloads, and rollback compatibility.
22. Test TLS, forwarded headers, logs, metrics, and tracing.
23. Test redeploy/undeploy/shutdown to catch thread/classloader leaks.
24. Run performance/soak tests and compare with baseline.
25. Canary with isolated session/work namespaces and sufficient rollback capacity.
26. Monitor startup exceptions, 4xx/5xx, latency, memory, GC, and business errors.
27. Shift traffic incrementally while maintaining compatible API/database contracts.
28. Keep a rollback runbook handling sessions, messages, and cache data.
29. Retire Tomcat 9/Java EE nodes after confirming zero legacy consumers remain.
30. Remove compatibility adapters/migration workarounds in a subsequent release once unneeded.

## 31. References

- Apache Tomcat 10 Migration Guide: https://tomcat.apache.org/migration-10.html
- Apache Tomcat 10.1 Migration Guide: https://tomcat.apache.org/migration-10.1.html
- Apache Tomcat 11 Migration Guide: https://tomcat.apache.org/migration-11.html
- Apache Tomcat 10.1 Servlet API documentation: https://tomcat.apache.org/tomcat-10.1-doc/servletapi/
- Apache Tomcat 10.1 Class Loader HOW-TO: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Apache Tomcat 10.1 Application Developer's Guide: https://tomcat.apache.org/tomcat-10.1-doc/appdev/
- Apache Tomcat Jakarta EE Migration Tool: https://github.com/apache/tomcat-jakartaee-migration
- Jakarta Servlet specifications: https://jakarta.ee/specifications/servlet/
- Jakarta EE specifications and platform releases: https://jakarta.ee/specifications/
- Spring Boot Reference Documentation: https://docs.spring.io/spring-boot/reference/
- Spring Framework Reference Documentation: https://docs.spring.io/spring-framework/reference/
- Maven Dependency Plugin — `dependency:tree`: https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html
- Java `jdeps` tool: https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html
- Java `javap` tool: https://docs.oracle.com/en/java/javase/21/docs/specs/man/javap.html

These documents must be checked for the **exact release being deployed**. Tomcat 9, 10.0, 10.1, and 11 differ in Java baselines, Servlet/JSP specifications, defaults, and migration notes. Spring Boot/Spring Framework also maintain separate JDK/container matrices. Never infer every Tomcat 10.0 or 11 behavior from Tomcat 10.1 docs.

## Conclusion

**`javax.servlet` and `jakarta.servlet` are two distinct API namespaces that are not binary-interchangeable.** This boundary emerged when Java EE transitioned to Jakarta EE, becoming the decisive divide when upgrading Tomcat from branch 9 to 10 or higher. Tomcat 9 serves `javax` Servlet APIs; Tomcat 10+ uses Jakarta Servlet, with specification versions varying across branches.

A safe migration must synchronize **Tomcat, JDK, Servlet specification, frameworks, dependencies, and build artifacts**. Check source imports while also inspecting bytecode, dependency trees, `web.xml`/web fragments, SPIs, JSP/TLDs, reflection strings, agents, and serialized session data. Migration tools can assist in transforming legacy WARs, yet they cannot upgrade third-party libraries or guarantee business behavior. Keep Servlet APIs in `provided`/`compileOnly` scope, avoid packaging both namespaces in one WAR, and never replace-all Java SE `javax` packages.

Before production rollout, rebuild Jakarta artifacts, deploy to the exact target Tomcat/JDK, test against a real container, assess session/cache/message compatibility, deploy via canary, and preserve rollback paths for both binaries and data. **Success is not merely the WAR starting up**, but Servlets, filters, security, JSP, JNDI, and business flows running accurately without unintended session loss, overlooked legacy dependencies, or exceeding agreed recovery limits on rollback.
