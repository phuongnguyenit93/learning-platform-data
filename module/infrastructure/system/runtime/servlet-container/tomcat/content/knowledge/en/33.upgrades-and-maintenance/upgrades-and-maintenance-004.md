# Verifying JSP, WebSocket, Libraries, and Related APIs

## 1. Lesson Objectives and Scope

An Apache Tomcat upgrade may not break an application immediately at startup. The WAR may deploy and the login page may return HTTP 200, yet a legacy JSP fails only when a user opens a page with a custom tag; WebSocket completes its handshake yet drops connections after an idle period; an incompatible authentication library or filter throws errors only on secured flows; or a deprecated API removed in a newer Servlet/JSP/EL version breaks compilation or runtime.

Post-upgrade verification must therefore cover **JSP/Jasper, WebSocket, application libraries, and related platform APIs**. This lesson belongs to the **Upgrades and Maintenance** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. It focuses on building a compatibility matrix, inventorying dependencies, testing specialized features, and catching defects before shifting production traffic.

After this lesson, readers will be able to:

- Cross-reference Tomcat versions against Java, Servlet, Jakarta Pages/JSP, Expression Language, WebSocket, and related APIs.
- Identify namespace changes from `javax.*` to `jakarta.*` when moving from Tomcat 9 to Tomcat 10+.
- Distinguish container-provided APIs from implementations/application libraries that must be packaged in the WAR.
- Verify JSP using Jasper, precompilation, taglibs/TLDs, JSTL, custom tags, EL, and classpath.
- Test WebSocket handshakes, endpoint lifecycles, messages, close behavior, timeouts, proxy upgrades, TLS, authentication, and reconnects.
- Inventory servlet filter, listener, security, JSON, validation, logging, JDBC, and custom container integration libraries.
- Detect duplicate API JARs, `javax`/`jakarta` mixing, faulty dependency mediation, and classloader errors.
- Use dependency trees, archive inspection, bytecode scanning, and integration tests to gather compatibility evidence.
- Design pre/post-upgrade regression suites and rollouts with canary, observability, and rollback.
- Write runbooks classifying JSP compilation, TLD scanning, WebSocket 404/400/502/close, `ClassNotFoundException`, and `NoSuchMethodError` failures.

Primary examples use Tomcat 10.1 and Tomcat 11 per current documentation. Where illustrating legacy applications, Tomcat 9.0 is referenced. Tomcat 10.0 is superseded/end-of-life; do not choose it for new deployments. Always verify actual Tomcat patches, JDK, frameworks, and dependencies before locking your support matrix.

## 2. Start with a Version Compatibility Matrix

Tomcat is not a full Java EE/Jakarta EE application server. It provides Servlet container capabilities alongside JSP/Jakarta Pages, EL, WebSocket, and several related APIs. Upgrading Tomcat can therefore alter the contract seen by the WAR even when application source code does not change.

### 2.1. Matrix of Key Tomcat Branches

| Tomcat | Minimum Java | Servlet | JSP / Jakarta Pages | EL | WebSocket | Core Namespace |
|---|---:|---|---|---|---|---|
| 9.0.x | 8 | Servlet 4.0 | JSP 2.3 | EL 3.0 | WebSocket 1.1 | `javax.*` |
| 10.0.x | 8 | Servlet 5.0 | Pages 3.0 | EL 4.0 | WebSocket 2.0 | `jakarta.*` |
| 10.1.x | 11 | Servlet 6.0 | Pages 3.1 | EL 5.0 | WebSocket 2.1 | `jakarta.*` |
| 11.0.x | 17 | Servlet 6.1 | Pages 4.0 | EL 6.0 | WebSocket 2.2 | `jakarta.*` |

Tomcat 10.0 is a transitional branch that has reached end of support; the table retains it to explain differences encountered in dependencies or older migration notes. For new projects, prefer a supported Tomcat branch compatible with your framework.

### 2.2. Why Comparing Only Major Versions Is Not Enough

Tomcat 10.0 and 10.1 both start with 10, yet provide different Servlet/JSP/EL/WebSocket versions. Tomcat 10.1 also raises the minimum to Java 11, whereas Tomcat 10.0 accepted Java 8. Tomcat 11 raises the baseline to Java 17 and newer APIs.

A library that compiles on Java 17 is not guaranteed to support Servlet 6.1; an application using `jakarta.servlet` can still fail on Tomcat 11 if a library calls a method removed from the JSP/EL API. You must check **both Java runtime and specification APIs**.

### 2.3. An Illustrative Test Target Combination

~~~text
Target container: Apache Tomcat 10.1.x
JDK runtime:      Java 17 or 21
Servlet API:      6.0
Pages/JSP:        3.1
Expression Lang:  5.0
WebSocket API:    2.1
Application:      WAR built under Jakarta namespace
JSTL:             Jakarta Tags 3.0 API + compatible implementation
~~~

This is an example target matrix, not a requirement that every application use JSTL or WebSocket. Even if an app has no JSP or WebSocket, you still must verify the libraries and APIs it actually uses.

### 2.4. Verify the Java Actually Running Tomcat

Running `java -version` in a terminal may not match the JVM used by Windows Services, systemd, or containers. Inspect actual process arguments, service configurations, or startup logs. Verify:

- Java vendor and version.
- JVM options and module/classpath flags.
- Bytecode target of the WAR and dependency JARs.
- Compiler/JDK used when precompiling JSPs.
- JNI/Tomcat Native libraries if relied upon by the application.

If a WAR is built targeting newer Java bytecode than Tomcat's JVM, failures may appear as `UnsupportedClassVersionError` before ever reaching JSP/WebSocket logic.

## 3. Understanding API vs. Implementation Boundaries

Tomcat provides implementations for APIs within the Servlet container's scope. Applications usually must supply business libraries, JSTL, frameworks, and third-party libraries inside `WEB-INF/lib`.

### 3.1. Dependency Classification

| Group | Example | Provided by When Running WAR on Tomcat? | Checks |
|---|---|---|---|
| Servlet API | `jakarta.servlet` | Tomcat | Appropriate compile scope; do not package duplicate APIs/impls |
| JSP API | `jakarta.servlet.jsp` | Tomcat | Matching Pages version |
| EL API | `jakarta.el` | Tomcat | Do not package conflicting EL JARs |
| WebSocket server API | `jakarta.websocket.server` | Tomcat | Matching WebSocket spec |
| Jasper/JSP engine | `org.apache.jasper` | Tomcat | Do not embed another Jasper version in the WAR |
| JSTL API + implementation | `jakarta.servlet.jsp.jstl` | Typically carried by application | Both compatible API and implementation present |
| Spring MVC/Security or framework | `org.springframework.*` | Carried by application | BOM/framework support matrix |
| JSON/validation/ORM | Jackson, Hibernate, Validator | Carried by application | Inspect dependency graph and runtime |
| JDBC driver | PostgreSQL/MySQL driver | App or Tomcat JNDI layer, per architecture | Identify classloader owning DataSource |
| Custom filters/tags/endpoints | Application code | Carried by application | Compilation and integration tests |

### 3.2. `provided` Does Not Apply to Every Web Library

In Maven, Servlet/JSP/EL/WebSocket APIs supplied by external Tomcat typically use `provided` scope. In Gradle, `compileOnly`/`provided` settings depend on test runtime requirements. Spring MVC, JSTL implementations, JSON libraries, and application dependencies are not automatically supplied by Tomcat.

Packaging a mismatched `jakarta.servlet-api` version into `WEB-INF/lib` can cause classloading `LinkageError`, `ClassCastException`, or `NoSuchMethodError`. Conversely, mistakenly marking Spring or JSTL implementation as `provided` leaves the application missing classes at runtime.

### 3.3. `WEB-INF/lib` and `CATALINA_BASE/lib`

- `WEB-INF/lib`: libraries private to a single WAR, usually the default choice to preserve version isolation.
- `CATALINA_BASE/lib` or `CATALINA_HOME/lib`: common/server classloader libraries visible to multiple WARs and Tomcat components.
- JDK modules: APIs built into the Java runtime, not packaged inside the WAR like ordinary libraries.

Do not copy JSTL, `servlet-api`, Jasper, or a Spring JAR into `CATALINA_BASE/lib` to patch a `ClassNotFoundException` without knowing which classloader owns it. Shared libraries can lock multiple WARs onto a single version.

### 3.4. Tomcat Internal APIs Are Not Stable Application Contracts

Application code or plugins accessing `org.apache.catalina.*`, `org.apache.coyote.*`, or `org.apache.jasper.*` internals carry high risk during Tomcat upgrades. These packages are not all portable Jakarta EE APIs. If you have custom Valves, Realms, `LifecycleListener`s, Loaders, or integrations touching internals, consult the migration guide/Javadoc/changelog and recompile against the target version.

## 4. `javax` and `jakarta` Namespaces: The Major Breakpoint

Tomcat 9 is the last branch in this group using Java EE package names like `javax.servlet`, `javax.servlet.jsp`, `javax.el`, and `javax.websocket`. Starting in Tomcat 10, corresponding APIs moved to `jakarta.*`.

### 4.1. Packages Commonly Requiring Migration

| Tomcat 9 / Java EE | Tomcat 10+ / Jakarta EE |
|---|---|
| `javax.servlet.*` | `jakarta.servlet.*` |
| `javax.servlet.jsp.*` | `jakarta.servlet.jsp.*` |
| `javax.el.*` | `jakarta.el.*` |
| `javax.websocket.*` | `jakarta.websocket.*` |
| `javax.security.auth.message.*` | `jakarta.security.auth.message.*` |
| `javax.annotation.*` (corresponding Jakarta APIs) | `jakarta.annotation.*` |

### 4.2. Not Every `javax.*` Package Changes

Java SE packages retain the `javax` namespace, such as:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;
import javax.crypto.Cipher;
import javax.net.ssl.SSLContext;
~~~

Never change these imports to `jakarta.naming` or `jakarta.sql`. Migration must follow the specification packages that actually moved to Jakarta, never a blanket search/replace of `javax`.

### 4.3. Servlet Filter Example

Legacy Tomcat 9:

~~~java
import javax.servlet.Filter;
import javax.servlet.FilterChain;
import javax.servlet.ServletRequest;
import javax.servlet.ServletResponse;
~~~

Tomcat 10.1:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
~~~

Class and method names may look identical, yet the JVM treats the two interfaces as distinct binary types. A filter compiled against `javax.servlet.Filter` cannot be registered by Tomcat 10.1 as a `jakarta.servlet.Filter` simply by renaming the WAR.

### 4.4. JSP Imports and Custom Tag Handlers

JSP sources may contain:

~~~jsp
<%@ page import="javax.servlet.http.HttpServletRequest" %>
~~~

On Tomcat 10.1, they must use the Jakarta package:

~~~jsp
<%@ page import="jakarta.servlet.http.HttpServletRequest" %>
~~~

Custom tag handlers, tag files, EL functions, and TLD metadata must also be checked. A JSP that does not directly import the Servlet API may still rely on a custom tag library compiled against `javax.servlet.jsp.tagext`.

### 4.5. WebSocket Imports

Legacy:

~~~java
import javax.websocket.OnMessage;
import javax.websocket.server.ServerEndpoint;
~~~

Jakarta:

~~~java
import jakarta.websocket.OnMessage;
import jakarta.websocket.server.ServerEndpoint;
~~~

Check endpoint annotations, `Configurator`, `Encoder`/`Decoder`, `Session`, `RemoteEndpoint`, the client API, and WebSocket framework libraries.

### 4.6. XML Descriptors and Schemas

Inspect `WEB-INF/web.xml`, JSP tag files, TLDs, `web-fragment.xml`, validation descriptors, and XML namespaces/schemas. An old descriptor may still partially parse, yet outdated schemas/versions or wrong namespaces can stop metadata from being processed as expected.

Do not merely find/replace schema URLs. Read the target Servlet/JSP schema versions and migration guides, then validate descriptors inside the actual target Tomcat.

## 5. Building a Dependency Inventory Before Upgrading

A WAR typically carries direct and transitive dependencies. JSP, WebSocket, and APIs can be pulled in transitively by frameworks rather than appearing as top-level dependencies visible to developers.

### 5.1. Gathering Evidence

With Maven:

~~~sh
./mvnw dependency:tree
./mvnw help:effective-pom
~~~

With Gradle:

~~~sh
./gradlew dependencies
./gradlew dependencyInsight --dependency jakarta.servlet
~~~

Inspect WAR:

~~~sh
jar tf target/orders.war
~~~

Look for JARs in `WEB-INF/lib`, classes, and descriptors. Never rely on artifact names alone; inspect dependency metadata and actual packaged classes.

### 5.2. Inspecting Critical Dependency Groups

- Servlet/JSP/EL/WebSocket APIs.
- JSTL API and implementation.
- Spring MVC, Spring Security, Spring Framework, and framework adapters.
- JSF or other view-technology libraries if used.
- Custom tags, tag handlers, EL functions, and TLDs.
- JSON/XML serialization and validation.
- Logging bridges/bindings.
- JDBC drivers, transaction managers, JNDI integration.
- Authentication libraries, SSO/OIDC/SAML adapters.
- HTTP clients, WebSocket clients, reverse-proxy integrations.
- Custom Tomcat Valves/Realms/Listeners and monitoring agents.

### 5.3. Detecting Duplicate APIs

Examples of files that should not have conflicting versions inside `WEB-INF/lib`:

~~~text
javax.servlet-api-*.jar
jakarta.servlet-api-*.jar
servlet-api-*.jar
tomcat-embed-core-*.jar
jakarta.websocket-api-*.jar
jakarta.servlet.jsp-api-*.jar
~~~

This list highlights warning signs to inspect, not a rule that every matching filename is wrong. An executable Spring Boot WAR may place embedded Tomcat inside `WEB-INF/lib-provided`; a WAR deployed to standalone Tomcat has a different classpath. Inspect the exact archive layout and runtime mode.

### 5.4. Scan Bytecode Instead of Only Grepping Source

Legacy code can hide in third-party JARs, generated classes, precompiled JSP servlets, or shaded artifacts. Use dependency trees, JAR listings, and bytecode tools such as `jdeps`/ASM-based scanners to detect references to `javax.servlet`, `javax.servlet.jsp`, `javax.el`, `javax.websocket`, and Tomcat internal APIs.

Example with the JDK:

~~~sh
jdeps --recursive --ignore-missing-deps target/dependency/example-library.jar
~~~

`jdeps` reveals parsable package dependencies, yet does not replace runtime integration tests and cannot reliably detect class names built dynamically via reflection, strings, XML descriptors, or service metadata.

### 5.5. Assigning Ownership to Every Dependency

Each dependency should track:

| Field | Question |
|---|---|
| Artifact/version | Which version is packaged in the WAR? |
| Direct/transitive | What pulls it in? |
| Namespace | `javax` or `jakarta`? Java SE or Jakarta API? |
| Runtime owner | Tomcat, JDK, WAR, or common classloader? |
| Usage | JSP, WebSocket, Servlet, security, or business? |
| Compatibility evidence | Vendor support matrix, release notes, tests? |
| Replacement plan | If incompatible, upgrade or replace? |

An unmaintained library that works only by binary accident should not be marked compatible just because deployment succeeded without errors.
## 6. JSP and Jasper: Verify Both Compile Time and Request Time

Tomcat 10.1 uses Jasper 2 to execute Jakarta Pages 3.1. JSP is not merely an HTML file served directly: Jasper translates JSP/tag files into Java servlet sources, compiles them into classes, and the container loads those classes to handle requests.

~~~mermaid
flowchart TD
    A["Browser requests JSP"]
    B["Tomcat JspServlet / Jasper"]
    C["Parse JSP directives, EL, taglibs, includes"]
    D["Generate Java servlet source"]
    E["Compile JSP servlet"]
    F["Load class via webapp classloader"]
    G["Execute service() and return HTML"]
    A --> B --> C --> D --> E --> F --> G
~~~

If a JSP has not been compiled yet, errors may surface only on the first request. Consequently, a smoke test calling only the home page or JSON APIs will not prove all JSPs are compatible.

### 6.1. What Changes When Upgrading Tomcat?

- JSP specification and Jasper compiler change.
- EL API and semantics of certain expressions change.
- Tag library descriptors and custom tag handlers may be namespace-incompatible.
- JSP compiler classpath may differ due to dependency scopes or classloaders.
- Java compiler/JDK target of generated JSP servlets must match the JVM.
- Old JSP cache/`work` directories may hold classes generated by a prior Jasper/Tomcat version.

### 6.2. Inspecting All JSP Page Types

Inventory standard JSP pages, fragments, static/dynamic includes, tag files under `WEB-INF/tags`, custom tag handlers/TLDs, scriptlets, EL expressions, implicit objects, and custom functions. An included JSP may never compile until its parent page is requested; test every route and role capable of reaching those pages.

### 6.3. Precompiling JSPs Before Release

Precompilation catches syntax, import, EL, and tag errors in CI rather than letting the first user trigger compilation. Tomcat Jasper includes JSPC; Tomcat docs describe the Ant task via `catalina-tasks.xml`.

Example build structure:

~~~xml
<project name="JSP precompile" default="all">
    <import file="/opt/tomcat/bin/catalina-tasks.xml"/>
    <target name="jspc">
        <jasper validateXml="true"
                uriroot="/workspace/orders"
                webXmlInclude="/workspace/orders/WEB-INF/generated_web.xml"
                outputDir="/workspace/orders/WEB-INF/src"
                addWebXmlMappings="true"/>
    </target>
    <target name="compile">
        <!-- Compile generated servlet sources with the target JDK
             and the exact WAR/Tomcat API classpath. -->
    </target>
    <target name="all" depends="jspc,compile"/>
</project>
~~~

This illustrates using the Jasper Ant task; actual compilation must derive its classpath from the exact WAR and target container. Do not copy a `generated_web.xml` from an old build and assume mappings stay valid. If running JSPC in CI, package generated classes/mappings properly and test deploying the precompiled artifact.

### 6.4. Do Not Reuse JSP Generated Classes Across Major/Minor Upgrades

Jasper docs recommend regenerating and recompiling JSPs when changing Tomcat releases. Files under `CATALINA_BASE/work` are runtime cache/output, not stable source artifacts. During upgrades:

1. Stop/undeploy per procedure.
2. Rebuild/precompile JSPs using the target Tomcat's toolchain.
3. Deploy the generated artifact with matching mappings.
4. In a test sandbox, clear the `work` cache of that specific Context if needed to verify clean compilation.
5. Verify real requests and startup logs.

Do not wipe all of `CATALINA_BASE/work` on a live production server just to "clean JSPs"; doing so can disrupt multiple webapps and trigger a compilation storm.

### 6.5. JSP Compiler Target Must Match Runtime JDK

Jasper exposes `compilerSourceVM`/`compilerTargetVM` parameters whose defaults depend on the Tomcat release. If JSPs compile to class files newer than the running JVM, `UnsupportedClassVersionError` occurs. Pin Java toolchain and target in build/test rather than relying only on shell `JAVA_HOME`.

### 6.6. Production Jasper Settings

| Parameter | Meaning | What to Check on Upgrade |
|---|---|---|
| `development` | Check JSP modifications per request | Typically disabled in production unless dynamic dev is needed |
| `checkInterval` | Background recompile interval when `development=false` | Fits deployment model? |
| `modificationTestInterval` | Source check frequency in development mode | Avoid overly frequent checks/compiles |
| `keepgenerated` | Retain generated Java sources | Aids debugging; weigh disk/source exposure |
| `scratchdir` | Where Jasper writes output | Write permissions, disk capacity, isolation |
| `compilerSourceVM`/`TargetVM` | JSP Java source/bytecode | Matches target JDK/runtime |
| `xpoweredBy` | Header identifying generated servlet | Keep disabled unless needed |
| `maxLoadedJsps`/`jspIdleTimeout` | Bounds on loaded/unloaded JSPs | Check memory behavior and workload |

Do not change all Jasper settings at once during an upgrade. Verify compile/functional correctness first, then benchmark performance tuning options in staging.

### 6.7. Automated JSP Testing Without Manual Browsers

Build a list of JSP URLs/roles, asserting status, content type, expected fragments, and sanitized outputs. A page returning 200 while rendering raw unprocessed EL expressions signals a tag/EL processing failure; assert rendered content or DOM semantics rather than status codes alone.

### 6.8. Encoding and Output

Check `pageEncoding`, response charset, request encoding, JSTL formatting locales, timezones, number/date formats, and non-ASCII content. An upgrade can surface latent encoding bugs, especially in JSPs containing Vietnamese text or data ingested from legacy systems.

## 7. JSTL, TLD, Custom Tags, and EL

Tomcat provides Jasper, the JSP API, and an EL implementation matching its specification. **Tomcat does not ship a default JSTL implementation for every application.** Applications needing Jakarta Tags must declare compatible API and implementation dependencies.

### 7.1. JSTL 3.0 on Tomcat 10.1

Tomcat 10.1 implements Jakarta Pages 3.1/EL 5.0. A Jakarta Tags 3.0 application can declare compatible API and implementation artifacts as illustrated below:

~~~xml
<dependencies>
    <dependency>
        <groupId>jakarta.servlet.jsp.jstl</groupId>
        <artifactId>jakarta.servlet.jsp.jstl-api</artifactId>
        <version>3.0.2</version>
    </dependency>
    <dependency>
        <groupId>org.glassfish.web</groupId>
        <artifactId>jakarta.servlet.jsp.jstl</artifactId>
        <version>3.0.1</version>
    </dependency>
</dependencies>
~~~

These versions represent one published example combination, not a claim that they are always the newest or approved by your organization's security standards. Check dependency advisories, Maven metadata, and release notes before locking versions. For standalone Tomcat, application JSTL libraries generally belong in `WEB-INF/lib`.

### 7.2. Taglib URIs

Jakarta Tags 3.0 uses these URNs:

~~~jsp
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<%@ taglib prefix="fmt" uri="jakarta.tags.fmt" %>
<%@ taglib prefix="fn" uri="jakarta.tags.functions" %>
~~~

The Jakarta Tags 3.0 specification still permits certain legacy `java.sun.com` URIs for compatibility. However, new migrations should adopt standard Jakarta Tags URNs, checking both TLDs and generated/templating code.

### 7.3. JSTL API Missing Its Implementation

If JSP compilation reports an unresolved taglib, or runtime throws `NoClassDefFoundError` for `jakarta.servlet.jsp.jstl.*`, inspect both API and implementation. Having only the API JAR may not supply tag handlers/TLDs. Conversely, an old implementation targeting `javax.servlet.jsp.jstl` is incompatible with the Jakarta namespace.

### 7.4. JarScanner and TLD Scanning

Tomcat's `JarScanner` inspects JARs/resources to discover TLDs, `web-fragment.xml`, and metadata needed for webapp initialization. If `tldSkip`/`pluggabilitySkip` filters are overly broad, a tag library or `ServletContainerInitializer` may be skipped. Startup may become faster while features silently disappear.

Confirm JSTL/custom tag JARs reside in `WEB-INF/lib`; TLDs live inside the expected JARs/resources; taglib URIs match TLD declarations; `catalina.properties` or Context `JarScanner` does not skip needed JARs; and no JAR holding `web-fragment`/SCI metadata is skipped.

Do not wildcard-skip all JARs to speed up startup without profiling and test coverage.

### 7.5. EL Behavior

Verify property resolution, nested bean properties, null/missing properties, method expressions, function mappings, coercion across String/number/enum/boolean/date, attribute quoting, escaping, and unknown identifiers. Test EL expressions inside custom tags and tag files as well.

Tomcat 10.1 EL 5.0 introduces changes over EL 4.0, including generics and removed deprecated APIs. Tomcat 11 EL 6.0 removes APIs deprecated in EL 5.0. Check both source imports and compiled EL function libraries.

### 7.6. Custom Tag Lifecycle and Pooling

Jasper may pool custom tag handler instances. If a tag handler stores state in instance fields without resetting it in the proper lifecycle method, pooling can leak data across requests. Regression tests should invoke the same JSP sequentially across different users/values and assert zero stale state appears.

### 7.7. Scriptlets and Legacy JSP

Scriptlet code couples directly to Servlet/JSP APIs and is highly exposed to namespace/API removals. Prefer moving business logic into controllers/services and using EL/taglibs in views. Where refactoring is not yet feasible, compile all JSPs and test every import/method after upgrading.

## 8. WebSocket: Testing from Handshake to Session Lifecycle

Tomcat 10.1 implements Jakarta WebSocket 2.1 per RFC 6455. WebSocket is more than an HTTP endpoint returning 101: it upgrades from an HTTP handshake into a long-lived bidirectional connection with state, buffers, timeouts, close semantics, and load balancer implications.

~~~mermaid
sequenceDiagram
    participant B as Browser / Client
    participant P as Reverse Proxy
    participant T as Tomcat Connector
    participant E as WebSocket Endpoint
    B->>P: HTTP Upgrade request
    P->>T: Forward Upgrade + Connection headers
    T->>E: Resolve endpoint and handshake
    E-->>T: Handshake accepted
    T-->>P: HTTP 101 Switching Protocols
    P-->>B: HTTP 101
    loop WebSocket session
        B->>E: Text / binary message
        E-->>B: Response / event
    end
    B->>E: Close frame
    E-->>B: Close response
~~~

### 8.1. Server Endpoint Annotation

~~~java
package com.example.orders.websocket;

import jakarta.websocket.OnClose;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;
import java.io.IOException;

@ServerEndpoint("/ws/notifications")
public class NotificationEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        // Register session with application-owned connection registry.
    }

    @OnMessage
    public void onMessage(String message, Session session)
            throws IOException {
        session.getBasicRemote().sendText("received");
    }

    @OnClose
    public void onClose(Session session) {
        // Remove session and release application-owned resources.
    }
}
~~~

This is an API illustration, not a complete production implementation. Real systems need authentication/authorization, validation, message size limits, backpressure, concurrency policy, session registry cleanup, and per-message permission checks.

### 8.2. Handshake Test

A valid handshake includes an HTTP request with `Upgrade: websocket` and `Connection: Upgrade`; valid `Sec-WebSocket-Key` and `Sec-WebSocket-Version`; server acceptance with `HTTP 101 Switching Protocols`; valid `Sec-WebSocket-Accept`; and subsequent frame exchange per protocol.

HTTP 101 proves only that the handshake was accepted. Send text/binary messages, verify responses, ping/pong, close codes, and reconnects.

### 8.3. Reverse Proxies Must Support Upgrade

Nginx/Apache HTTPD/LB/Ingress must properly forward `Upgrade`/`Connection` headers and keep connections open long enough. If a proxy handles only short HTTP request/response cycles, WebSocket may downgrade, return 400/426/502, or close immediately after handshaking.

Check HTTP/1.1 Upgrade paths or proxy-specific WebSocket mechanisms; proxy and Tomcat idle/read/send timeouts; TLS termination (`ws://` vs. `wss://`) per public URL; `Host`/`Origin`/Context path rewrites; and LB stickiness if session/state lives on a single node.

### 8.4. WSS and TLS

If clients connect via `wss://`, check certificates, hostname verification, trust chains, SNI, and proxy TLS termination. A working `ws://` HTTP endpoint does not prove `wss://` works. Never disable certificate verification in tests.

### 8.5. Origin, Authentication, and Authorization

WebSocket handshakes can carry cookies or auth headers depending on the client. Check `Origin` allowlists and cross-origin policy; session cookie `Secure`/`HttpOnly`/`SameSite`/`Path`; authentication at handshake; authorization per message/topic/channel; token expiration; and avoid logging sensitive tokens/cookies or message payloads.

Never rely on the `Origin` header as sole authentication; non-browser clients can forge headers arbitrarily.

### 8.6. Session Timeouts, Buffers, and Write Timeouts

Tomcat 10.1 defines WebSocket-specific defaults for blocking send timeout, session close timeout, read/write idle timeout, and message buffers. Key defaults in Tomcat 10.1 documentation:

| Setting | Default in Tomcat 10.1 Docs | What to Check |
|---|---:|---|
| Blocking send timeout | 20,000 ms | Slow clients, congested networks, blocked sends |
| Session close wait | 30,000 ms | Whether peers send close frames |
| Abnormal close write timeout | 50 ms | Shutdown/error cleanup |
| Whole text/binary message buffer | 8 KiB | Large messages, memory pressure |
| Client connect IO timeout | 5,000 ms | Handshake/network latency |

Do not inflate buffers massively to fix truncated messages without evaluating memory impact. `MessageHandler.Whole` may buffer entire messages; `Partial` handlers suit large/streaming flows better if the app safely handles chunks.

### 8.7. Lifecycle and Resource Cleanup

Test `@OnOpen`, `@OnMessage`, `@OnError`, `@OnClose`, or matching endpoint lifecycles. After close/redeploy, confirm session registries retain no references to old endpoints; app executors/async tasks stop; user/session subscriptions unregister; queues stop sending to closed sessions; and reconnects do not create duplicate subscriptions.

### 8.8. Load and Unstable Network Testing

Test many concurrent connections, reconnect bursts, abrupt client disconnects, slow readers, large messages, idle timeouts, and node restarts. Monitor open sessions, active connections, send queues, thread usage, heap/buffers, and close codes. Never benchmark one client sending one message and declare WebSocket compatible.

## 9. Verifying WebSocket APIs and Dependencies

### 9.1. WebSocket Server API vs. Client API

An application may expose server endpoints while also calling external WebSocket servers via the client API. Inspect both dependency sets:

- Server API and container implementation supplied by Tomcat.
- Client API/implementation if the app opens outbound WebSockets.
- Framework adapters and JSON codecs.
- WebSocket client TLS/truststore configuration.

Tomcat 10.1 WebSocket 2.1 changed API JAR packaging to eliminate duplicate classes between the server API and client API. If a WAR or common lib holds an old API JAR, class duplication or linkage errors can occur.

### 9.2. Do Not Package Server API in the WAR When Container-Provided

For WARs deployed on Tomcat 10.1, Tomcat supplies the Jakarta WebSocket server API. Bundling an incompatible `jakarta.websocket-api` into `WEB-INF/lib` can trigger `ClassCastException`, `NoSuchMethodError`, or SCI/annotation discovery failures.

If the application needs a WebSocket client API for outbound calls, identify the exact client API and implementation artifacts required rather than adding an aggregate server API bundle arbitrarily.

### 9.3. Testing Outbound WebSocket Clients

If the WAR initiates outbound WebSockets:

1. Test DNS and TCP connectivity to the remote host.
2. Test TLS trust/hostname verification for `wss://`.
3. Test handshake/authentication.
4. Test connect timeouts and redirect behavior.
5. Test message serialization, reconnect/backoff, and closing.
6. Test resource cleanup on WAR undeploy or Tomcat shutdown.

A WebSocket client can keep threads/sockets alive after Context undeploy if the application fails to close sessions and executors properly on lifecycle events.

### 9.4. Timeout Is Not a Single Value Across All Layers

Distinguish:

- Client connect timeout to server.
- Proxy upstream connect timeout.
- HTTP upgrade/handshake timeout.
- WebSocket blocking send timeout.
- Read idle timeout.
- Write idle timeout.
- Session max idle timeout.
- Load balancer idle timeout.
- Application heartbeat interval.

If the LB closes idle sockets after 60 seconds while Tomcat allows 30-minute sessions, clients see disconnects before the container timeout fires. Align heartbeat/idle policies across every hop without causing heartbeat storms.

### 9.5. Backpressure and Message Size

Test:

- Small and maximum-allowed large messages.
- Oversized messages rejected/closed per policy.
- Slow-reading clients.
- Server burst sends.
- Concurrent messages on the same session.
- Binary payloads, UTF-8, fragmentation, and malformed frames.

Never use unbounded memory buffers. Cap payload sizes, queue depths, per-user connections, and concurrent sessions based on capacity.

### 9.6. Close Codes and Reconnects

Test normal close, abnormal close, server shutdown, client network drop, idle timeout, authentication expiry, and deployment restarts. Clients must distinguish reconnectable from permanent failures, apply exponential backoff with jitter, and avoid reconnect storms when a cluster restarts.

### 9.7. Session Affinity and Clustering

A WebSocket connection is a long-lived connection pinned to one node. The LB usually picks a node at handshake; once upgraded, that socket stays on that node. If session or application state resides in node heap, reconnecting to another node loses state. Test sticky sessions, external session stores, cluster broadcasts, and node failures against the real architecture.

## 10. Verifying Servlet, Security, and Framework Libraries

Many Tomcat upgrade bugs appear not in JSP or WebSocket APIs directly, but inside libraries depending on them.

### 10.1. Servlet Filters, Listeners, and Initializers

Audit every class implementing `Filter`, `ServletContextListener`, `HttpSessionListener`, `ServletContainerInitializer`, and `WebApplicationInitializer`:

- Do imports use the right `javax`/`jakarta` namespace?
- Are method signatures compatible with the Servlet version?
- Are annotation scanning and `web.xml` registrations duplicated?
- Did filter ordering or dispatcher types change?
- Do startup/shutdown hooks work across redeploys?

A Filter that compiles cleanly yet fails to scan/register can silently drop security enforcement while the app still returns 200.

### 10.2. Security Frameworks

Check Spring Security or matching frameworks against target Tomcat's Servlet baseline. Test login/logout, session fixation protection, CSRF, CORS, forwarded headers, authentication entry points, authorization matchers, and async dispatches.

If a security filter depends on an old Servlet API, upgrade the framework/dependency per the support matrix; never bundle both `javax.servlet-api` and `jakarta.servlet-api` in the WAR "just in case."

### 10.3. Authentication, SSO, and Container-Managed Security

If the app uses FORM/BASIC auth, JASPIC, custom Realms, SSO valves, or identity integrations, check API versions and vendor support. Tomcat 10.1 implements Jakarta Authentication 3.0; Tomcat 11 upgrades to 3.1. Custom auth modules may depend on changed namespaces or APIs.

### 10.4. JSON, Validation, and Serialization

Test:

- JSON requests/responses with Unicode, dates, enums, and nulls.
- Validation annotations and message bundles.
- Java records/generics/reflection if used by frameworks.
- Session state or WebSocket payload serialization.
- Backward compatibility of message schemas across nodes.

A Jackson/validation bug is not a Tomcat core bug, yet can surface when frameworks upgrade for a new Servlet API.

### 10.5. JDBC, JNDI, and Transaction Integrations

If Tomcat JNDI manages DataSources, verify JDBC driver and pool classloaders. If the app manages its own pool, inspect drivers inside the WAR. Verify transaction managers, connection lifecycles, and undeploy cleanup. Avoid placing multiple driver versions in both common lib and `WEB-INF/lib` without explicit reason.

### 10.6. Logging Bridges and Bindings

Check SLF4J API/implementations, JULI bridges, Log4j2/Logback, and version alignment. Duplicate bindings can drop logs or route them to unexpected sinks; log classloader conflicts can break startup. Confirm logs from JSP compilation and WebSocket lifecycles reach the right destination.

### 10.7. Framework Support Matrix

Before changing Tomcat, confirm:

| Component | Required Evidence |
|---|---|
| Spring Boot / Spring Framework | Version supporting target Servlet/JDK |
| Spring Security | Namespace and servlet baseline support |
| Hibernate/JPA provider | JDK/framework/Jakarta namespace support |
| JSF/CDI/JAX-RS if used | Container integration and spec level |
| JSTL/tag libraries | Jakarta Tags 3.0 or matching version |
| WebSocket framework | Matching Jakarta WebSocket 2.1/2.2 |
| JDBC driver | JDK/TLS/DB support |
| Agents/monitoring | Tomcat/JDK bytecode instrumentation support |

Never infer compatibility from a single library compiling. Check vendor release notes, test matrices, and runtime integration.

## 11. Automating WAR Checks Before Deployment

### 11.1. Inspecting WAR Contents

~~~sh
jar tf target/orders.war
~~~

Check:

~~~text
WEB-INF/classes/
WEB-INF/lib/
WEB-INF/web.xml (if present)
WEB-INF/tags/
WEB-INF/*.tld (if the app uses TLDs)
META-INF/
~~~

Look for JSTL API/implementation, custom tag libraries, framework JARs, and duplicate-risk APIs.

### 11.2. Detecting Legacy Packages

Extract the WAR into a temporary build directory and scan bytecode/resources:

~~~sh
jdeps --recursive --ignore-missing-deps extracted/WEB-INF/lib/example.jar
~~~

Do not grep `javax` strings in a binary archive and fail immediately; `javax.sql`, `javax.naming`, and `javax.crypto` remain Java SE. Scanner rules should allowlist Java SE packages and target Jakarta specifications that changed namespaces.

### 11.3. Checking API Classes Are Not Mispackaged

In a WAR targeting Tomcat 10.1, inspect `WEB-INF/lib` for:

- `javax.servlet-api` or legacy `servlet-api`.
- `jakarta.servlet-api` mismatched with the container version.
- Mismatched `jakarta.servlet.jsp-api` / `jakarta.el-api`.
- Duplicate `jakarta.websocket` server API.
- `tomcat-embed-core`, `tomcat-embed-jasper`, or different Jasper versions unless using an intentionally supported executable WAR layout.

For executable WARs, handle `WEB-INF/lib-provided` distinctly. Do not flag embedded container JARs inside `lib-provided` of an executable archive as errors; verify the deployment mode.

### 11.4. Dependency Convergence

With Maven:

~~~sh
./mvnw dependency:tree -Dverbose
./mvnw dependency:analyze
~~~

With Gradle:

~~~sh
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jakarta.websocket --configuration runtimeClasspath
~~~

Inspect version mediation and dependency exclusions. One module might compile against API 6.1 while the runtime WAR resolves API 6.0 or vice versa.

### 11.5. Scanning Descriptors and TLDs

Inspect `web.xml`, `web-fragment.xml`, TLDs, and JSP imports. Confirm schema versions, namespaces, listener/filter mappings, taglib URIs, and Servlet version metadata. If Tomcat `JarScanner` uses custom `tldSkip`/`pluggabilitySkip`, test whether skipped JARs hold TLDs/SCIs.

### 11.6. Checking Licenses and Provenance

Upgrading libraries can introduce new implementations or transitive dependencies. Check license obligations, SBOMs, vulnerability advisories, artifact provenance, and checksums. Never drop manually downloaded JARs lacking provenance into `WEB-INF/lib` to bypass dependency resolution.

### 11.7. Recommended Inventory Output

~~~text
target-tomcat: 10.1.x
target-jdk: 17+
servlet: 6.0
pages: 3.1
el: 5.0
websocket: 2.1
war-sha256: <recorded by CI>
javax-legacy-references: <reviewed count>
duplicate-container-apis: <none or approved exceptions>
jstl-api-and-impl: <present if used>
custom-tomcat-integrations: <reviewed list>
~~~

Angle-bracket values are CI report placeholders, not static strings to commit as real results.

## 12. Designing Regression Tests for JSP and WebSocket

Tests that only compile Java classes are insufficient. JSPs are compiled separately by Jasper; WebSockets require handshakes and bidirectional connections; TLDs and `ServletContainerInitializer`s are discovered during scanning/deployment.

### 12.1. Test Matrix

| Test Layer | JSP | WebSocket | Libraries/APIs |
|---|---|---|---|
| Compile/build | JSPC, tag handlers, EL functions | Endpoint/client imports | Source compilation and dependency resolution |
| Archive inspection | TLDs, tag JARs, generated classes | API/server/client artifacts | `WEB-INF/lib` and duplicate APIs |
| Container startup | Jasper initializer/TLD scan | WebSocket SCI/endpoint scan | Servlet filters/listeners/SCIs |
| Functional | Render pages, includes, forms | 101, send/receive, ping/pong | Auth, serialization, JNDI, logging |
| Negative | Missing tag, malformed EL in tests | Bad Origin, auth fail, oversized frame | Wrong classpath/version |
| Load/soak | JSP compilation/warm cache | Concurrent sessions/reconnects | Heap, classloader, threads/pools |
| Redeploy | Recompile and cache cleanup | Session close/resource cleanup | Listener/filter lifecycles |

### 12.2. Comparing Baseline and Target

Maintain a baseline environment on the current Tomcat and a target environment on the new Tomcat. Use the exact same WAR/dependency set unless migration requires application changes; if namespace or framework updates are required, record which artifact version corresponds to each test run.

Compare:

- Compile/test results.
- JSP compile duration and first-request latency.
- HTTP status/body and rendered DOM snapshots.
- WebSocket handshake success, message round-trip, close codes.
- Session counts, connection counts, CPU, heap, GC, and thread usage.
- Startup/deploy/redeploy duration.
- Logs/errors/warnings and security behavior.

Never compare just a home page screenshot; maintain a repeatable catalog of routes and data fixtures.

### 12.3. JSP Regression Catalog

Build a catalog covering:

1. Every JSP page routed from navigation or controllers.
2. Every tag file/custom tag/TLD in use.
3. Static and dynamic includes.
4. JSPs with complex EL expressions or custom functions.
5. Pages using JSTL core, formatting, functions, XML, or SQL tags if present.
6. Pages dependent on role, locale, timezone, or session state.
7. Error pages and JSP fragments reached only in rare branches.

For each page, record URL, auth role, test fixture, expected status/content type, and key rendered assertions.

### 12.4. WebSocket Regression Catalog

| Scenario | What to Verify |
|---|---|
| Normal connect | 101 handshake and right endpoint |
| Send text | Server receives and replies per schema |
| Send binary | Buffers/decoders and payload integrity |
| Ping/pong | Connection stays alive per protocol |
| Normal close | Close code/reason and cleanup |
| Client disconnect | Session registry cleaned up |
| Unauthorized | Handshake or message rejected |
| Wrong Origin | Origin policy enforced |
| Large message | Limits and close behavior accurate |
| Slow consumer | Backpressure/timeouts prevent OOM |
| Reconnect | No duplicate subscriptions |
| Rolling restart | Client reconnect and state recovery per design |
| Proxy/WSS | Upgrade, TLS, Host, and timeouts accurate |

### 12.5. Testing Auth at Both Handshake and Message Level

An endpoint may authenticate during handshake yet still need per-channel/per-message authorization. Test token expiration while connections stay open, disabled users, role changes, and messages targeting unauthorized resources. Do not test connect success alone.

### 12.6. Testing Multiple Browser/Client Stacks

WebSocket client behaviors vary across cookies, Origin, subprotocols, compression, and reconnects. Test real browsers, backend client libraries, and proxy paths if multiple client classes are supported.

## 13. Migrating from Tomcat 9 to Tomcat 10+

Upgrading Tomcat 9 to 10 is not merely swapping distributions. The biggest shift is moving API namespaces from `javax` to `jakarta`; JARs compiled against Java EE 8 are generally binary-incompatible with Jakarta APIs.

### 13.1. Split Migration into Two Workstreams

1. **Platform migration:** Tomcat, JDK, Servlet/JSP/EL/WebSocket APIs, server configuration, connectors, and deployment model.
2. **Application migration:** source code, third-party libraries, JSP/taglibs, WebSocket endpoints, descriptors, and framework versions.

Keep both change tracks distinct in plans, commits, and test results so bugs can be isolated to platform vs. application.

### 13.2. Using Tomcat Migration Tool as an Aid

Apache provides the Tomcat Migration Tool for Jakarta EE to convert certain Java EE application artifacts to the Jakarta namespace. Tomcat also supports the `legacyAppBase` deployment flow in matching configurations. The tool can help with supported class files, descriptors, and resources.

However, the migration tool does not replace:

- Upgrading frameworks/dependencies to Jakarta-compatible releases.
- Fixing reflection strings, external configs, custom scripts, and dynamic code.
- Replacing unmaintained libraries.
- Verifying JSP/TLD/JSTL and WebSocket.
- Checking removed API methods or behavioral changes.
- Functional/security/load tests.

Always store the original artifact and converted output separately; never overwrite the sole source WAR.

### 13.3. Recommended Migration Workflow

1. Inventory all WARs, JSPs, tag libraries, WebSocket endpoints, and dependencies.
2. Select target Tomcat/JDK and build the specification matrix.
3. Upgrade frameworks and libraries that publish Jakarta-compatible releases.
4. Migrate source imports, descriptors, annotations, TLDs, and JSP tag handlers.
5. Rebuild WARs against target APIs rather than relying on old binaries.
6. Run static scans and dependency convergence.
7. Precompile JSPs with target Tomcat's Jasper.
8. Deploy to sandbox and run Servlet/JSP/WebSocket regression suites.
9. Test JNDI/security/proxy/TLS/sessions/monitoring.
10. Canary, track SLOs, retain rollback artifacts/configs, and roll out in batches.

### 13.4. Do Not Mechanically Copy `server.xml` Across Major Versions

Tomcat migration guides recommend starting from the new Tomcat's default configuration on major version transitions, then reapplying needed customizations. Connector attributes, Host/Context defaults, TLS options, and deprecated settings can change.

This belongs to container configuration upgrading alongside JSP/WebSocket/library checks. Never use an old `server.xml` as proof that all defaults remain compatible.

## 14. Migrating from Tomcat 10.1 to Tomcat 11

Tomcat 11 uses Servlet 6.1, Pages 4.0, EL 6.0, and WebSocket 2.2, requiring Java 17 or later. This is a specification API upgrade even though the namespace stays `jakarta.*`.

### 14.1. No Namespace Change, Yet Binary Breaks Still Exist

An application already using `jakarta.*` is not automatically compatible with Tomcat 11. Migration guides document that APIs deprecated in Servlet 6.0/JSP 3.1/EL 5.0 were removed in the next versions. Libraries calling those methods can fail compilation or throw `NoSuchMethodError`.

### 14.2. Notable Changes to Verify

- Java 17 is the baseline.
- Servlet 6.1 alters/clarifies several request, header, and parameter parsing behaviors.
- Pages 4.0 removes APIs deprecated in 3.1.
- EL 6.0 removes APIs deprecated in 5.0.
- WebSocket 2.2 introduces API/security integration changes.
- Tomcat internal APIs are not fully binary-compatible.
- `SecurityManager` support was removed from Tomcat 11.

### 14.3. Recompile and Test All JSPs and Custom Tags

JSPs precompiled on Tomcat 10.1 should not be treated as portable artifacts for Tomcat 11. Run JSPC/precompile using target Jasper, compile generated classes, deploy the new WAR, and re-test every JSP route.

### 14.4. Verify WebSocket Client Configuration

Tomcat 10.1 WebSocket 2.1 altered API packaging and client `SSLContext` configuration. Older TLS setup approaches via user properties were deprecated and removed in Tomcat 11. If the app creates outbound WebSocket clients, verify `ClientEndpointConfig.getSSLContext`, hostname verification, truststores, and authentication.

### 14.5. Custom Tomcat Components

If you have custom Valves, Realms, `LifecycleListener`s, protocol handlers, WebSocket extensions, or code importing Catalina internals, compile and test them separately on Tomcat 11. Never infer custom server extension compatibility from WAR regression results.

## 15. Testing Tomcat in CI and Staging

### 15.1. Suggested Pipeline

~~~mermaid
flowchart LR
    A["Inventory + target matrix"]
    B["Dependency scan + compile"]
    C["JSP precompile"]
    D["Package WAR + inspect"]
    E["Deploy target Tomcat"]
    F["JSP/WebSocket/API regression"]
    G["Security + load + redeploy"]
    H["Canary + rollback"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

### 15.2. Test Containers Must Match the Exact Version

CI should run the planned target Tomcat version and JDK matching staging/production. Where production uses external `CATALINA_BASE` configs, JNDI resources, reverse proxies, and custom libraries, integration tests must emulate those key components.

An embedded Tomcat test in Spring Boot does not replace standalone Tomcat deployment tests if production runs an external container.

### 15.3. Test JSP Cold Start and Warm Requests

Measure:

- First request after deployment before JSPs are compiled.
- Subsequent requests once servlet classes are loaded.
- First request after clearing the `work` cache in a sandbox.
- JSPs with complex includes/custom tags/JSTL.
- How compilation errors are returned/logged.

Never rely on warm requests alone to conclude Jasper compilation is healthy post-upgrade.

### 15.4. Test WebSocket Through a Real Proxy

Run test clients over a path resembling real browsers/clients through load balancers/Ingress/reverse proxies. Measure handshake success, message latency, disconnect reasons, idle timeouts, and reconnects. Direct-to-Tomcat tests cover only one layer.

### 15.5. Test Redeploy and Shutdown

Execute multiple undeploy/redeploy cycles in staging:

- Generated JSP classes recreate cleanly.
- WebSocket sessions close per policy.
- Endpoint resources/executors are released.
- Old classloaders are not retained by static references/common libraries.
- Thread counts, heap/metaspace, and open sockets do not grow unbounded.

### 15.6. Test Mixed-Version Rolling Deployments

When two WAR versions run concurrently during a window:

- JSON/REST contracts across versions must be compatible.
- WebSocket message schemas and close/reconnect behaviors must be compatible.
- Session serialization must not depend on incompatible classes.
- Shared database schema migrations must remain backward-compatible.
- Clients can reconnect to new nodes without unintended state loss.

### 15.7. Do Not Run Tests Just Once

JSP compilation, WebSocket reconnects, and classloader leaks can be timing-sensitive. Run repeat and soak tests long enough to surface lifecycle and idle-timeout issues. Match frequency to the environment without overloading shared staging systems.

## 16. JSP and Jasper Troubleshooting Matrix

| Symptom | Top Causes | Evidence/Inspection Direction |
|---|---|---|
| JSP returns 500 on first hit | Jasper compile error, missing import/API | Catalina/Jasper stack trace, generated source |
| JSP worked before upgrade, fails after | JSP/Pages/EL API change | Recompile all JSPs on target |
| Unable to find taglib / URI cannot be resolved | TLD not scanned, JSTL missing API/impl | `WEB-INF/lib`, TLD, `JarScanner` filters |
| `NoClassDefFoundError` `jakarta.servlet.jsp.jstl` | Missing JSTL API or impl | Dependency tree and archive |
| `ClassCastException` between `javax`/`jakarta` | Mixed namespace libraries | Scan bytecode, replace dependency |
| EL expression fails to resolve | EL version/unknown identifier/property mismatch | Compile + render assertions |
| JSP throws `UnsupportedClassVersionError` | Generated servlet bytecode newer than JVM | Jasper compiler target/JDK runtime |
| Slow JSP compile after deploy | Cold compilation, heavy TLD/JAR scan | Startup/first-request metrics, precompile |
| JSP 404 | Wrong context path/mapping or deployed file | Host/Context routes, WAR contents |
| Custom tag state leaks across requests | Tag handler pooling/unreset state | Concurrent/repeated user tests |
| JSP source fragment exposed in error | Debug/source display settings | Jasper error config and security review |
| Old generated JSP classes after upgrade | `work` cache reused | Clean test BASE, regenerate |

### 16.1. Distinguishing Compile Errors from Classloader Errors

JSP compile errors usually report source line numbers and JSP/tag filenames. Classloader errors can appear after JSPs compile when the generated servlet loads a missing or mismatched dependency. Preserve the full cause chain and inspect generated sources/classpaths.

### 16.2. Inspecting TLD Scanning

If JSP reports a missing taglib:

1. Confirm both API and implementation JARs of the tag library exist in `WEB-INF/lib`.
2. Confirm the TLD actually resides inside the JAR or `WEB-INF`.
3. Confirm the URI in the JSP matches the URI declared in the TLD.
4. Check `JarScanner` `tldSkip`/`tldScan` and `catalina.properties`.
5. Check startup logs to see if the TLD scanner hit XML parse errors or skipped the JAR.

Never edit the taglib URI before knowing which TLD supplies it.

### 16.3. Scoping `work` Directory Cleanup Safely

In sandboxes, deleting a Context's `work` cache forces Jasper to recompile. In production, undeploy/drain per procedure and identify the exact Context/`work` directory. Never wipe shared `CATALINA_BASE/work` when multiple applications are running.

## 17. WebSocket Troubleshooting Matrix

| Symptom | Top Causes | Checks |
|---|---|---|
| HTTP 404 opening `ws` URL | Endpoint not scanned, wrong path/context | Endpoint mapping, SCI, Context path |
| HTTP 400/426 | Upgrade headers/version/proxy config | Raw handshake headers |
| HTTP 401/403 | Auth, Origin, CSRF/security filter | Handshake security policy |
| HTTP 502/504 | Proxy lacks Upgrade support or upstream timeout | Proxy logs/upstream path |
| 101 handshake succeeds yet messages fail | Endpoint/message handler/serialization | Client-server frame test |
| Text works, binary fails | Decoder/buffer/partial handler | Payload type/size/config |
| Socket closes after 30/60s | LB/proxy idle timeout | Timeout alignment/heartbeat |
| Disconnect after redeploy | Context lifecycle and session close | Close codes, endpoint cleanup |
| WSS fails while WS passes | TLS/SNI/trust/hostname | Certificate verification |
| Reconnect creates duplicate subscriptions | Cleanup/idempotency | Session registry and listener logic |
| High load triggers OOM | Message buffers/queues/connections | Heap, buffer limits, backpressure |
| One node works, another fails | Differing node config/cert/version/state | Per-node config and deployment |

### 17.1. Reading Close Codes

Record close codes, reasons, initiator, and timestamps. Distinguish normal closure, going away, protocol error, policy violation, message too big, and abnormal closure. Never log merely "WebSocket disconnected"; automatic client reconnects can mask persistent server errors.

### 17.2. Proxy and Tomcat Timeouts

Compare proxy upstream read/send timeouts, LB idle timeout, Tomcat WebSocket read/write idle timeouts, and application heartbeat intervals. If the heartbeat interval exceeds the LB idle timeout, connections can close even before Tomcat's session timeout expires. Tune values against traffic, capacity, and network behavior.

### 17.3. Testing the Real Protocol Path

Never send a plain HTTP GET to a WebSocket endpoint to conclude WebSocket is broken. Use a WebSocket client sending a proper Upgrade handshake, verify 101, then exchange frames. When proxied, test the exact public URL/proxy route.

## 18. Common Post-Upgrade Library and API Errors

| Exception/Symptom | Common Cause | Resolution |
|---|---|---|
| `ClassNotFoundException` `javax.servlet.*` | Unmigrated legacy library | Upgrade/replace with Jakarta-compatible library |
| `ClassNotFoundException` `jakarta.*` | WAR missing dependency or wrong API version | Dependency tree and archive inspection |
| `NoSuchMethodError` | Compile/runtime API versions mismatch | Converge dependencies, rebuild |
| `AbstractMethodError` | Old implementation lacks new method | Upgrade implementation |
| `LinkageError` | Duplicate APIs/classes or classloader mismatch | Remove duplicate JARs, check common lib |
| `ClassCastException` with identical class names | Two classloaders or distinct `javax`/`jakarta` types | Inspect source/classloader owners |
| `ServletContainerInitializer` does not run | JAR scan/SCI metadata skipped | `JarScanner`, service metadata |
| Filter/Listener unregistered | Annotation/descriptor/SCI mismatch | `web.xml`, fragments, scan logs |
| JSTL `LoopTag`/`TagSupport` missing | Incompatible API/implementation | Use matching Jakarta Tags version |
| Deprecated JSP method removed | Target Tomcat removed legacy API | Update code or upgrade library |
| WebSocket Endpoint undiscovered | API namespace/SCI/annotation scan | Check endpoint imports and startup logs |
| Duplicate JSON provider | Multiple implementations on classpath | Dependency convergence |
| Logging binding conflict | Overlapping bridge/binding versions | Keep only intended logging configuration |
| Custom Valve/Realm fails to load | Uses legacy Tomcat internal APIs | Port/recompile against target Tomcat |

### 18.1. `NoSuchMethodError` vs. `ClassNotFoundException`

`ClassNotFoundException` typically means the required class is absent from the classloader. `NoSuchMethodError` means the class loaded, yet the runtime class lacks a method expected at compile time. Both require inspecting dependency graphs and classloaders, though they should not be treated as identical failures.

### 18.2. `ClassCastException` Despite Identical Class Names

In Java, type identity consists of the class name plus its defining classloader. Two identically named classes loaded separately by the webapp loader and common loader are incompatible. Additionally, `javax.servlet.Filter` and `jakarta.servlet.Filter` are distinct types despite similar method signatures.

### 18.3. Finding Transitively Pulled JARs

Dependency trees typically reveal which library pulls an old API into the WAR. Remove a dependency via exclusions only when you know what replaces it and have full test coverage. Indiscriminate exclusions can break service providers, JSON providers, tag handlers, or `ServletContainerInitializer`s.

## 19. Anti-Patterns in JSP/WebSocket/API Upgrades

### 19.1. Deploying the WAR and Checking Only the Home Page

The home page might not exercise JSP/JSTL/WebSocket. Test specialized feature routes and endpoints.

### 19.2. Search/Replacing Every `javax` with `jakarta`

This breaks Java SE packages like `javax.sql` and `javax.naming` while leaving binary dependencies stale. Migrate namespaces by specification, then upgrade libraries and rebuild.

### 19.3. Putting Every API JAR into `WEB-INF/lib`

The container already supplies Servlet/JSP/EL/WebSocket APIs. Bundling duplicate APIs in the WAR causes classloader conflicts. Determine runtime ownership before setting scopes.

### 19.4. Including Only the JSTL API Without an Implementation

APIs define contracts; implementations provide tag handlers/TLD behavior. When the container does not supply JSTL, package both compatible components.

### 19.5. Skipping TLD Scans to Speed Up Startup

Skipping JARs can speed up boot while silently dropping needed TLDs/SCIs/web fragments. Profile first, adjust scan lists deliberately, and test every library.

### 19.6. Testing Only the WebSocket Handshake

HTTP 101 does not prove messages, timeouts, closes, reconnects, and proxy paths work. Test the entire session lifecycle.

### 19.7. Increasing Buffers/Timeouts Without Bounds

Raising WebSocket buffers or session timeouts can spike memory usage and hold dead connections longer. Set explicit limits and test slow clients.

### 19.8. Treating the Tomcat Migration Tool as a Guarantee

The tool assists with converting some artifacts, not upgrading frameworks or fixing logic. Compilation and regression tests remain mandatory.

### 19.9. Retaining Pre-Upgrade Generated JSP Classes

Generated servlets depend on target Jasper/APIs. Regenerate/recompile when changing Tomcat versions.

### 19.10. Copying All Tomcat Libs into the WAR

This breaks container/app boundaries, creates duplicate implementations, and complicates security patching. Package only libraries needed by the application.

## 20. Runbook When JSP or WebSocket Fails Post-Upgrade

### Step 1. Identify Actual Versions

Record Tomcat version, JDK runtime, `CATALINA_BASE`, WAR checksum, framework/dependency versions, and failing node. Confirm logs come from the right instance.

### Step 2. Classify the Failing Layer

- JSP compile/render.
- TLD/JSTL/EL resolution.
- WebSocket handshake/proxy.
- WebSocket message/lifecycle.
- Dependency/classloader/API.
- Authentication/security.
- External resources like JNDI/JDBC.

### Step 3. Capture Root Cause

Read Catalina logs, localhost/context logs, and application logs. Keep the exception cause chain, JSP page/line, WebSocket close code, and request correlation ID. Never log sensitive tokens/cookies/message payloads.

### Step 4. Inspect the WAR

Check `WEB-INF/lib`, `WEB-INF/classes`, TLDs, descriptors, JSTL API/implementation, and duplicate APIs. Confirm the exact artifact deployed rather than an old file or stale node.

### Step 5. Recompile JSPs on Target

Run JSPC/precompile using target Tomcat/JDK Jasper. If compilation fails, fix source/imports/TLDs/EL before investigating performance.

### Step 6. Test WebSocket Direct and Through Proxy

Test directly against Tomcat first, then through LB/Ingress. Compare handshake status, headers, TLS, message round-trips, timeouts, and close behavior to isolate the layer.

### Step 7. Inspect Dependency Graph and Classloaders

Look for `javax`/`jakarta` references, duplicate APIs, `NoSuchMethodError`, and stale transitive dependencies. Determine whether a JAR lives in the WAR or common classloader.

### Step 8. Compare Against Baseline

Run the identical test against old Tomcat in a sandbox. If only target fails, diff specification/API changes, generated JSP classes, `JarScanner` filters, and dependency versions. Never roll back dependencies or Tomcat randomly.

### Step 9. Recover with Minimal Blast Radius

If the fault is isolated to one WAR/feature, isolate the route/traffic or roll back the artifact per procedure. If it affects a shared Tomcat library, assess every WAR sharing the common classloader. Preserve clean session/connection draining.

### Step 10. Re-Test and Record Regression

After fixing, rerun JSP compilation, WebSocket lifecycle, API/security tests, and redeploys. Document exact root cause, add automated tests, and archive artifact/config revisions.

## 21. Incident Scenarios for Diagnostic Practice

### 21.1. Case A: JSP 500 After Upgrading Tomcat 9 to 10.1

**Context:** Application deploys and REST APIs work, yet a JSP page with a custom tag throws `ClassNotFoundException`.

**Symptom:** Stack trace mentions `javax.servlet.jsp.tagext.TagSupport` or an old JSTL class.

**Cause:** The WAR still bundles custom tag/JSTL libraries compiled against the Java EE namespace. Tomcat 10.1 uses `jakarta.servlet.jsp.tagext`.

**Resolution:**

1. Inspect dependency tree and `WEB-INF/lib`.
2. Identify the JAR owning the custom tag handler.
3. Upgrade the implementation to Jakarta-compatible or migrate source.
4. Precompile JSPs using target Jasper.
5. Test pages, includes, tag lifecycles, and user isolation.

### 21.2. Case B: Taglib URI Fails to Resolve

**Context:** After swapping Tomcat, JSP reports it cannot locate the JSTL core tag library.

**Symptom:** The API JAR is in the WAR without an implementation, or the TLD is skipped by `JarScanner`; or the JSP still declares a legacy URI lacking the expected mapping in the new library.

**Resolution:** verify API + implementation, TLD contents, URI, `JarScanner` filters, and startup logs. Never drop a loose TLD file into `WEB-INF/lib` to mask packaging issues.

### 21.3. Case C: JSP Compiles Cleanly Yet EL Output Is Wrong

**Context:** Page returns 200 yet certain properties fail to render, or null/enum/date values differ from before.

**Possible causes:** EL version change, bean getter visibility, type coercion, custom function signatures, or changed property names.

**Resolution:** create deterministic fixtures, assert rendered output/DOM, and test EL expressions and custom functions on the target runtime.

### 21.4. Case D: WebSocket Returns 101 Yet Closes After One Minute

**Context:** Connection succeeds through the LB, yet idle clients close after ~60 seconds.

**Cause:** LB/proxy idle timeout is shorter than the application heartbeat or Tomcat WebSocket idle timeout.

**Resolution:** capture close code/reason, compare client, LB, proxy, and Tomcat timeouts; set a heartbeat interval below the idle limit while avoiding heartbeat storms; re-verify through the public path.

### 21.5. Case E: WebSocket Endpoint Not Scanned

**Context:** WAR starts normally, yet the WebSocket path returns 404.

**Cause:** Endpoint class uses `javax.websocket`, API JAR has wrong scope/version, SCI metadata is skipped, or endpoint mapping is unregistered.

**Resolution:** scan bytecode/imports, check dependency tree, `JarScanner`/`pluggabilityScan`, startup logs, and Context path. Test a minimal endpoint inside the target WAR before investigating the proxy.

### 21.6. Case F: Tomcat 11 Throws `NoSuchMethodError`

**Context:** Jakarta WAR runs on Tomcat 10.1 yet fails on Tomcat 11.

**Cause:** A framework or custom library calls a deprecated API removed in Servlet/JSP/EL 6.1/4.0/6.0 or uses a legacy Tomcat internal method.

**Resolution:** read the migration guide, recompile against target APIs, upgrade libraries, and replace custom internal integrations. Never add Tomcat 10.1 JARs into Tomcat 11's common lib to restore removed methods.

### 21.7. Case G: WebSocket Fails on One Node Only

**Context:** One node accepts connections while another returns 500/502 or closes immediately.

**Cause:** Differing WAR/checksum, differing certificate/truststore, differing reverse proxy path, dependency drift, memory limits, or per-node JNDI/config.

**Resolution:** compare artifact checksums, Tomcat/JDK versions, Context configs, certificates, WebSocket settings, and logs. Never patch client retries to hide node drift.

## 22. Guided Hands-On Exercises

Run these exercises in sandbox/staging with test WARs and test data without touching production.

### Exercise 1. Build a Compatibility Matrix

1. Pick a WAR running on Tomcat 9 or 10.1.
2. Identify JDK, Servlet, JSP, EL, WebSocket, and framework versions.
3. List direct/transitive dependencies and namespaces.
4. Select target Tomcat and cross-reference API levels.
5. Record which libraries need upgrading, migrating, replacing, or removing.

**Criterion:** a clear matrix per API plus compatibility evidence for every critical dependency.

### Exercise 2. Verify JSP/JSTL

1. Pick JSPs with JSTL, custom tags, includes, and EL expressions.
2. Confirm API/implementation JARs inside the WAR.
3. Run Jasper JSPC on target Tomcat.
4. Deploy the WAR and request every page/role.
5. Assert rendered output, locale/encoding, and tag state.

**Criterion:** zero compile errors, taglib resolution errors, or output mismatches vs. baseline.

### Exercise 3. WebSocket Handshake and Lifecycle

1. Deploy a Jakarta WebSocket endpoint on target Tomcat.
2. Use a WebSocket client to test handshake and HTTP 101.
3. Exchange text/binary, ping/pong, and close.
4. Test unauthorized Origin/auth, oversized messages, and client disconnects.
5. Redeploy the WAR and verify session/resource cleanup.

**Criterion:** handshake, messages, authorization, close, and reconnect satisfy the contract.

### Exercise 4. Test Through a Reverse Proxy

1. Place staging Tomcat behind a reverse proxy/Ingress.
2. Configure the proxy to forward `Upgrade`/`Connection`.
3. Test WS and WSS over the public URL.
4. Tune idle timeouts/heartbeats.
5. Test node drain and reconnect.

**Criterion:** not only direct connections, but the real proxy path passes.

### Exercise 5. Hunt Duplicate APIs and Legacy Namespaces

1. Run `dependency:tree`/`effective-pom`.
2. Inspect `WEB-INF/lib` and common lib.
3. Scan bytecode/descriptors for `javax.servlet`/`jsp`/`el`/`websocket`.
4. Separate Java SE `javax` from Jakarta specification APIs.
5. Eliminate duplicates/migrate dependencies and rerun tests.

**Criterion:** no unapproved duplicate container APIs; all legacy references have owners and migration plans.

### Exercise 6. Trial Migration from Tomcat 10.1 to 11

1. Use a staging branch, JDK 17+, and Tomcat 11.
2. Build a new WAR targeting Servlet 6.1/Pages 4.0/EL 6.0/WebSocket 2.2.
3. Precompile JSPs and test taglibs and WebSocket.
4. Run dependency/security tests and custom components.
5. Document API removals and fix libraries before canary.

**Criterion:** WAR runs on exact target without relying on old Tomcat internal JARs.

## 23. Pre-Upgrade Tomcat Checklist

1. Record exact current and target Tomcat versions, not just major numbers.
2. Verify minimum JDK and the actual JVM running the service.
3. Maintain a Servlet/JSP/EL/WebSocket specification matrix.
4. Verify the Tomcat branch remains supported.
5. Check framework support matrices and release notes.
6. Inventory all WARs, JSPs, tag files, TLDs, and WebSocket endpoints.
7. Inventory Servlet filters/listeners/initializers and custom Tomcat components.
8. Generate a dependency tree and record owners/versions for every critical API.
9. Scan `javax`/`jakarta` references without search/replacing all `javax`.
10. Check for duplicate Servlet/JSP/EL/WebSocket API JARs.
11. Confirm JSTL API and implementation are both present and on the right namespace.
12. Verify TLD scanning and `JarScanner` skip lists.
13. Precompile JSPs using target Tomcat's Jasper.
14. Recompile custom tags, EL functions, and generated JSP servlets.
15. Test JSP routes, roles, locales, encodings, and rendered outputs.
16. Test WebSocket 101 handshake and message round-trips.
17. Test WebSocket auth, Origin, close, idle timeout, and reconnect.
18. Test WebSocket through reverse proxy/LB and WSS/TLS.
19. Test large messages, slow readers, backpressure, and connection limits.
20. Test outbound WebSocket clients if used by the application.
21. Verify JDBC/JNDI classloaders and dependency placement.
22. Verify security frameworks, SSO, filters, and authorization.
23. Verify logging bridges, JSON/validation/serialization libraries.
24. Audit custom Valves/Realms/Listeners using Tomcat internal APIs.
25. Inspect WAR layout and artifact checksum.
26. Deploy on exact target Tomcat/JDK in staging.
27. Test cold starts, warm requests, redeploys, and shutdowns.
28. Test multi-node/rolling deployment/session compatibility.
29. Monitor heap, metaspace, threads, open WebSocket sessions, and errors.
30. Keep canary, SLO gates, rollback WAR/config, and DB compatibility plans ready.

## 24. Self-Review Questions

**Q1.** Why can a WAR running on Tomcat 9 not simply switch servers to Tomcat 10 while keeping every JAR unchanged?

**Hint:** Servlet/JSP/EL/WebSocket APIs moved from `javax` to `jakarta`; binary types differ and old libraries must be migrated/upgraded.

**Q2.** Which APIs does Tomcat 10.1 provide that generally should not be packaged in `WEB-INF/lib`?

**Hint:** Servlet 6.0, JSP 3.1, EL 5.0, WebSocket 2.1 APIs/implementations. JSTL implementations and application frameworks are not automatically provided by Tomcat.

**Q3.** Why can having only the JSTL API JAR still cause taglib errors?

**Hint:** The API defines types; the implementation provides required tag handlers/TLD behavior. Both are needed unless the target container supplies the implementation.

**Q4.** Which problems does Jasper precompilation help catch?

**Hint:** JSP syntax, imports, taglibs, EL, and compiler/classpath issues before the first user request executes.

**Q5.** Why should you avoid reusing generated JSP classes from an old Tomcat after an upgrade?

**Hint:** Generated servlets depend on Jasper and target APIs; regenerate/recompile using target Tomcat.

**Q6.** Does HTTP 101 prove a WebSocket feature works completely?

**Hint:** No. You must test messages, ping/pong, close, timeouts, proxy, TLS, authentication, and reconnects.

**Q7.** Why might WebSocket work directly against Tomcat yet fail through an LB?

**Hint:** The proxy may drop `Upgrade`/`Connection` headers, have too short a timeout, misroute Host/path/TLS, or mishandle sticky routing.

**Q8.** What does a `NoSuchMethodError` after upgrading to Tomcat 11 usually suggest?

**Hint:** Runtime API/library version differs from compile time, or a deprecated method was removed in the target API.

**Q9.** Why should you not skip all JARs in TLD scanning?

**Hint:** Essential TLDs, web fragments, or `ServletContainerInitializer`s needed by the application could be skipped.

**Q10.** Tomcat 11 still uses `jakarta.*`; why are migration tests from Tomcat 10.1 still necessary?

**Hint:** Specification versions increase; deprecated APIs are removed, Java baseline rises, and internal APIs change.

## 25. Conclusion

Verifying JSP, WebSocket, libraries, and related APIs is a mandatory part of upgrading Tomcat. Successful WAR deployment proves only that the container accepted the artifact and partially initialized the application; it does not prove Jasper can compile every JSP, JSTL/TLDs are discovered, WebSocket holds connections through proxies, or the entire dependency graph is compatible.

A reliable workflow starts with a Tomcat/JDK/Servlet/Pages/EL/WebSocket matrix, then inventories dependencies and namespaces, compiles/precompiles JSPs, tests WebSocket across its lifecycle, audits APIs/classloaders, runs a regression suite on the exact target Tomcat, and rolls out with canary monitoring. Major version transitions require auditing both application libraries and Tomcat internal integrations.

Tomcat 9 to 10+ crosses the `javax` to `jakarta` namespace transition. Tomcat 10.1 to 11 keeps the namespace while upgrading Servlet, Pages, EL, and WebSocket specifications and removing many deprecated APIs. No server version swap can substitute for rebuilding, functional testing, and observing real behavior.

## 26. Official References

- Apache Tomcat — Which Version Do I Want?: https://tomcat.apache.org/whichversion
- Apache Tomcat — General Migration Guide: https://tomcat.apache.org/migration
- Apache Tomcat 10.1 — Migration Guide: https://tomcat.apache.org/migration-10.1.html
- Apache Tomcat 11 — Migration Guide: https://tomcat.apache.org/migration-11.0.html
- Apache Tomcat 10.1 — Jasper 2 JSP Engine How-To: https://tomcat.apache.org/tomcat-10.1-doc/jasper-howto.html
- Apache Tomcat 10.1 — WebSocket How-To: https://tomcat.apache.org/tomcat-10.1-doc/web-socket-howto.html
- Apache Tomcat 10.1 — Jar Scanner Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/jar-scanner.html
- Apache Tomcat 10.1 — Class Loader How-To: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Apache Tomcat 10.1 — Application Developer's Guide / Deployment: https://tomcat.apache.org/tomcat-10.1-doc/appdev/deployment.html
- Jakarta Standard Tag Library 3.0: https://jakarta.ee/specifications/tags/3.0/
- Jakarta Servlet Specifications: https://jakarta.ee/specifications/servlet/
- Jakarta Server Pages Specifications: https://jakarta.ee/specifications/pages/
- Jakarta Expression Language Specifications: https://jakarta.ee/specifications/expression-language/
- Jakarta WebSocket Specifications: https://jakarta.ee/specifications/websocket/
- Apache Tomcat Migration Tool for Jakarta EE: https://tomcat.apache.org/migration-tool.html
