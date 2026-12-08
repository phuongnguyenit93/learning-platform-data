# Reading Migration Guides Between Version Branches

Upgrading Apache Tomcat is not merely replacing a ZIP file or changing an image tag. A new Tomcat branch may require a different Java runtime, implement a different Jakarta Servlet API, change packages from `javax.*` to `jakarta.*`, remove old APIs, or change Connector settings, TLS mechanisms, classloading, session serialization, or default behaviors. An application that starts cleanly on a developer workstation can still fail in the new container because dependencies, WAR descriptors, JNDI, or integration points have changed.

The essential step before upgrading is **reading and properly interpreting the migration guide for your source-and-target version pair**. Migration docs are typically organized by release line; changelogs list per-patch changes; configuration references describe attributes of the target branch; and Servlet/Jakarta specs define the underlying contract. If you only read a "What's new" page or a single patch changelog, you can miss breaking changes from earlier branches.

This lesson belongs to the **Upgrades and Maintenance** chapter of the module covering Apache Tomcat architecture and operations as a servlet container for Java web applications. Its goal is to help operators identify the right docs, build a compatibility matrix, classify changes, trace impacts across code/config/deployment/state, design a phased migration, test, and prepare rollback.

Examples focus on the Tomcat 9.0, 10.0, 10.1, and 11.0 branches alongside Java Servlet/Jakarta Servlet applications. Specific API names and JDK requirements must be verified against the **migration guide of your exact target release**; do not substitute illustrative version numbers for real release checks.

> **Principle:** Always explicitly identify the **currently running version**, **target version**, **Java runtime**, **Servlet/Jakarta API**, and **integration points**. A migration guide is a map of changes; it does not by itself prove your application is compatible.
## 1. What Questions Does a Migration Guide Answer?

A migration guide describes what Tomcat users must consider when moving from one release line to another. It typically covers:

- Minimum Java requirements or supported runtimes.
- Public API, class/package, method, or behavior changes.
- Configuration changes in `server.xml`, `context.xml`, `web.xml`, and properties.
- Servlet/JSP/EL/WebSocket specification changes.
- Classloader, deployment, Context lifecycle, or default changes.
- Security, TLS, cipher, Realm, Valve, and Connector changes.
- Session persistence/serialization and clustering changes.
- Deprecated, removed, or replaced components.
- Special migration steps, such as namespace migration or new configuration patterns.

A migration guide does **not** automatically inventory your application, detect every incompatible dependency, prove session data can deserialize, or verify your production topology works. Those require an inventory, source review, and integration tests.

### 1.1. Distinguishing Documentation Types

| Document | Primary Question | How to Use |
|---|---|---|
| Migration Guide | What needs attention when moving from an old branch to a new branch? | Read along the version path |
| Changelog | What did a specific release fix or change? | Look up patch fixes, regressions, and behavior changes |
| Configuration Reference | What names, meanings, and defaults do current attributes have? | Cross-reference target settings |
| API/Javadoc | Do APIs/classes/methods still exist and what are their semantics? | Check compile/runtime compatibility |
| Servlet/Jakarta specification | Which contract must the container satisfy? | Verify application behavior |
| Security How-To/Advisories | How have security defaults and requirements changed? | Audit hardening/certificates/secrets |
| Framework/library release notes | Which Tomcat/Servlet/JDK versions does the framework support? | Check dependency compatibility |

**Do not replace the migration guide with a changelog.** A patch changelog can be very long yet omit required steps carried over from a previous major branch.

## 2. Identifying the Exact Source and Target Pair

Before opening the documentation, write a version tuple:

~~~text
Current:
  Tomcat: 9.0.x
  Java: 11
  Servlet API: 4.0 (javax.servlet)
  Framework: Spring Framework 5.x
  Packaging: WAR on standalone Tomcat
  Session: local memory / external store (identify actual mode)

Target:
  Tomcat: 10.1.x
  Java: 17+
  Servlet API: 6.0 (jakarta.servlet)
  Framework: version supporting Jakarta Servlet 6
  Packaging: same or intentionally changed
  Session: same persistence contract or tested migration
~~~

Numbers in this example illustrate one upgrade path; verify exact minimum Java and framework support in the documentation of your chosen target release.

### 2.1. Source and Target Are More Than Two Tomcat Numbers

Record completely:

- Full Tomcat versions (e.g., 9.0.x -> 10.1.x).
- Java vendor, major version, build, and JVM flags.
- Servlet/JSP/EL/WebSocket specification levels.
- Frameworks: Spring, Spring Security, Hibernate, JSF, or others.
- Direct and transitive libraries that use Servlet APIs.
- WAR/EAR layout, shared libraries, classloader policy.
- `server.xml`, `context.xml`, `web.xml`, and custom listeners/Valves.
- JNDI resources, Realms, session stores, cluster topology.
- OS/container base image, native libraries, TLS trust stores.

### 2.2. Do Not Skip Intermediate Branches in the Documentation

If upgrading from Tomcat 8.5 to 10.1, read all necessary migration guides to cover changes between both endpoints. Never assume the 10.1 migration guide repeats every breaking change from 8.5.

~~~text
8.5.x -> 9.0.x -> 10.0.x -> 10.1.x
                    |
                    +-- namespace transition javax -> jakarta
~~~

This is a planning diagram, **not an assertion that every system must run production through every intermediate branch**. You may need intermediate compatibility builds/tests in CI without deploying every hop to production.

## 3. Reading Official Documentation in Order

A repeatable reading process:

1. Open the migration guide of the **target branch**.
2. Identify JDK requirements, Servlet/Jakarta specifications, and breaking changes.
3. Open the migration guide of each intermediate branch between source and target if any exist.
4. Read the changelogs of the source patch, target patch, and relevant intervening patches.
5. Read the target Configuration Reference for components your system uses.
6. Read API/Javadoc for custom classes or integration points.
7. Read the Security How-To and advisories if TLS/auth/Realm/Connectors are affected.
8. Read release notes for frameworks and dependencies.
9. Map every documentation change to one or more inventory components.
10. Convert each finding into an action with an owner, test evidence, and rollback condition.

### 3.1. Prioritizing Documentation by Question

| Question | Priority Document |
|---|---|
| Which Java does target Tomcat require? | Release migration guide/system requirements |
| Which Servlet namespace applies? | Migration guide + Servlet specification |
| Does a Connector attribute still exist? | Target HTTP Connector reference |
| Was an API method removed? | Javadoc/deprecation notes |
| Which security fixes are in the target patch? | Changelog + security advisories |
| Which Spring version is supported? | Spring compatibility/support docs |
| What are the default TLS ciphers? | Target SSL/TLS docs and JDK provider docs |
| Will sessions deserialize? | Manager/persistence docs and data tests |

### 3.2. Recording Sources and Versions

In the migration record, save URLs/document names, the exact release read, and access date. Web docs can be updated; avoid recording conclusions like "Tomcat 10.1 requires Java X" without tying them to the release line and documentation checked.

## 4. Classifying Changes Before Deciding Actions

Not every line in a migration guide is a breaking change. Classification helps assign the right tests and owners.

| Category | Clues in the Guide | Action |
|---|---|---|
| Required | "Requires", "must", startup constraints | Block migration until satisfied |
| Removed | API/attribute/class deleted | Update code/config/dependencies |
| Deprecated | Still exists but discouraged | Plan replacement, check removal path |
| Changed default | Default behavior/value altered | Compare effective config and behavior |
| Changed semantics | Same name, different meaning/ordering | Write behavioral tests |
| Security hardening | TLS/cookie/secret/access policies tightened | Evaluate client/proxy/security compatibility |
| Bug fix | Old bug fixed | Verify app did not rely on buggy behavior |
| Optional feature | New component/setting introduced | Enable only if needed and tested |
| Internal implementation | Not part of public contract | Measure regression/performance, avoid coupling to internals |

### 4.1. Separating Deprecated from Removed

- **Deprecated:** API still exists with warnings; builds may still succeed.
- **Removed:** API is gone from binaries; compile or runtime can fail.
- **Unsupported:** may still run yet falls outside compatibility/support contracts.
- **Changed default:** requires no source changes, yet behavior can shift.

Do not delete every deprecated setting in one sweep before knowing how they are used. First locate usages, review replacements, and test equivalence.

## 5. Breaking Changes, Behavior Changes, and Bug Fixes

These three concepts carry different impacts.

### 5.1. Breaking Changes

Examples:

- Package/class no longer exists in the new API.
- Java baseline is unmet.
- Configuration attribute was removed or is rejected.
- Dependency is incompatible with the Servlet namespace.
- Method signature/contract changed, causing compile or runtime failure.

### 5.2. Behavior Changes

Examples:

- Same config yields different default timeout or security policy.
- Stricter request parsing/validation.
- Cookie, session, or classloader behavior changes.
- Logging/rotation/cleanup behavior changes.
- Fixed bug alters timing or lifecycle ordering.

Behavior changes can break integration tests even when the application compiles and deploys cleanly.

### 5.3. Bug Fixes Can Expose Wrong Assumptions

If an application relied on buggy behavior in the old container, fixing that bug in the new version can stop the app from working as before. Do not try to restore the old bug by weakening security or using undocumented settings; identify the proper contract and fix the application.

### 5.4. Impact Assessment Matrix

| Change | Compile Test | Startup/Deploy Test | Behavior Test | Security Test |
|---|---:|---:|---:|---:|
| Removed Java API | Mandatory | Yes | Yes | Optional |
| Servlet namespace | Mandatory | Mandatory | Mandatory | Yes |
| Connector default | Insufficient | Yes | Mandatory | Yes if TLS |
| Cookie/session semantics | Insufficient | Yes | Mandatory | Mandatory |
| TLS/cipher defaults | No | Yes | Client compatibility | Mandatory |
| Logging change | No | Yes | Log assertions/ops | Redaction/access |
| Performance internals | No | Yes | Load/soak | Optional |

## 6. Namespace Transition: `javax.servlet` to `jakarta.servlet`

A particularly critical change when moving from Tomcat 9 to Tomcat 10 is the Jakarta EE namespace. Tomcat 9 implements Servlet APIs under `javax.servlet`; Tomcat 10 moves to `jakarta.servlet`.

~~~java
// Old API:
import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;

// New API:
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
~~~

This is not a single-file package edit. It affects Servlets, Filters, Listeners, wrappers, `@WebServlet`/`@WebFilter`/`@WebListener` annotations, `web.xml` namespace/version, frameworks, security libraries, validation, JSP tags, dependencies, reflection, service loading, build plugins, test utilities, and mocks.

### 6.1. Do Not Mix Two Servlet APIs in One Application

A class implementing `javax.servlet.Filter` does not become `jakarta.servlet.Filter` just by deploying to Tomcat 10+. They are two distinct Java types. If a dependency compiles against `javax.servlet-api`, a Jakarta container will not automatically adapt its interface.

### 6.2. Inspecting the Dependency Graph

1. Identify direct and transitive dependencies bringing `javax.servlet-api` onto the classpath.
2. Identify framework releases built specifically for Jakarta.
3. Verify test libraries use the matching namespace.
4. Inspect shaded/relocated JARs and shared libraries.
5. Build the WAR and inspect `WEB-INF/lib`.
6. Deploy to the target container and inspect startup errors.
7. Check reflection, service loaders, and custom extensions.

### 6.3. Migration Tools Do Not Replace Compatibility Review

Tomcat provides migration tooling for certain namespace transitions. The tool can transform supported source/binary/config files within scope, but it does not upgrade frameworks, validate semantic changes, or guarantee security behavior. After transformation, you still need builds, diff reviews, and integration tests.

## 7. Java Runtime and Specification Baseline

The Tomcat release line defines supported Java baselines and implemented specifications. Migration must satisfy the compatibility intersection of all components:

~~~text
JDK version
   intersect Tomcat target requirements
   intersect Servlet/Jakarta APIs
   intersect Spring/framework support
   intersect third-party library support
   intersect OS/container image/native library support
~~~

If a framework requires a newer Java than Tomcat's minimum, use the higher requirement. Do not ask only "Can Tomcat run on Java 17?"—also ask "Do the entire application and all dependencies run properly on Java 17?"

### 7.1. Checking Build Target and Runtime Target

Record Maven/Gradle Java toolchains, `--release`/source-target bytecode, build agent and runtime Java versions, vendor/distribution, patch updates, JVM options, Tomcat Native/OpenSSL compatibility, TLS providers, truststores, and keystore formats.

### 7.2. Compile Success Does Not Prove Runtime Support

Code can compile on a newer JDK yet fail on an older runtime with `UnsupportedClassVersionError`. Conversely, old bytecode can still call APIs existing only on newer JDKs and fail at runtime. Check both compile API surfaces and runtime execution.

## 8. Reading Configuration Changes: Schema, Semantics, and Defaults

After reading the migration guide, inventory actual Tomcat configurations:

- `server.xml`: Server, Service, Connector, Executor, Engine, Host.
- `context.xml`: Context, Resources, Manager, Loader, naming.
- `web.xml`: Servlet, Filter, Listener, security constraints, session config.
- Service/container JVM startup options.
- `logging.properties` and `AccessLogValve`.
- Realms, JNDI resources, ResourceLinks, environment entries.
- TLS keystore/truststore and proxy/forwarded-header settings.

For every attribute, ask three questions:

1. **Is the name still valid?** Was it renamed, moved to another component, deprecated, or removed?
2. **Did semantics change?** Units, defaults, precedence, lifecycle, or scope?
3. **What is the effective value?** Is the setting parsed and applied at runtime or overridden?

### 8.1. Connector and Timeout Example

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           connectionTimeout="20000"
           maxThreads="200"
           acceptCount="100" />
~~~

Do not conclude a configuration is compatible merely because the XML parser accepts it. Cross-reference the target HTTP Connector reference for protocol handler, timeout units, thread model, Executor association, and changed defaults. `connectionTimeout` in Tomcat XML uses milliseconds; do not copy a string like `20s` into an attribute expecting integer milliseconds.

### 8.2. Nonexistent Attributes Can Fail Startup or Silently Do Nothing

Depending on the component, property, and release, invalid values may emit startup warnings/errors or have no intended effect. Do not rely on Tomcat still running to conclude every attribute is active. Read startup logs and inspect MBeans/runtime state.

### 8.3. Comparing Defaults

| Group | Questions |
|---|---|
| Connector | Keep-alive, request/header/body limits, URI parsing? |
| Executor | Thread counts, queue behavior, rejection? |
| TLS | Protocol/cipher/provider/certificate defaults? |
| Session | Cookie tracking, timeout, persistence? |
| Context | Reload, resource caching, classloader behavior? |
| Logging | Rotation, path, pattern, buffering? |
| Security | Default access restrictions, manager apps, headers? |

**Do not only diff two config files.** A changed default may not appear in either file.

## 9. Configuration Precedence and Finding Effective Values

A Tomcat system can receive configuration from:

- `$CATALINA_HOME/conf` and `$CATALINA_BASE/conf`.
- Service/container command line and JVM options.
- Environment variables or container-mounted configs.
- `server.xml`, Context descriptors, and WAR `web.xml`.
- Java code/customizers and framework auto-configuration.
- JNDI resources or external secret/config managers.
- External reverse proxy/LB/ingress settings outside Tomcat.

Know which files the process actually reads. With multiple instances, each instance can have a distinct `CATALINA_BASE` while sharing one `CATALINA_HOME`.

### 9.1. Distinguishing `CATALINA_HOME` and `CATALINA_BASE`

- `CATALINA_HOME` usually holds the Tomcat installation and binaries.
- `CATALINA_BASE` holds configuration, logs, temp, webapps, and instance-specific state.
- Multiple instances can share one HOME while using separate BASEs.
- Editing a file in HOME does not guarantee an instance reads that file.

### 9.2. Verifying Target Configuration

1. Record effective config paths per process/service definition.
2. Read startup logs for parse warnings and component startup.
3. Check ports/listeners with OS tools.
4. Inspect Connector/Executor/Manager/Valve via JMX if securely exposed.
5. Compare runtime values against target docs.
6. Save secret-redacted config diffs with versions/hashes for reproducibility.

### 9.3. Avoid Carrying Over Old `server.xml` Verbatim

Do not copy the entire old file and edit a few lines. Build target configuration from the new schema/reference, port each managed component, and migrate verified values. Old files may contain unsupported attributes or outdated security settings.

## 10. API, Custom Components, and Classloader Compatibility

Migration does not affect the Servlet API alone. Tomcat provides extension points such as:

- Custom Valves.
- Realms.
- `LifecycleListener`s.
- JNDI `ObjectFactory`.
- Custom Resource implementations.
- Session Manager/Store.
- Authentication valves/filters.
- Custom ClassLoaders or shared libraries.
- Monitoring/JMX integrations.

### 10.1. Checking Deprecated/Removed APIs

For each custom component:

1. Identify which Tomcat APIs the class extends/implements.
2. Check target release Javadoc.
3. Look up deprecations and replacements.
4. Recompile against target libraries rather than running old bytecode as-is.
5. Run integration tests instantiating the component in a real container.
6. Verify start/stop/reload lifecycles and resource cleanup.

### 10.2. Binary Compatibility Does Not Guarantee Behavioral Compatibility

A class may load while its behavior shifts due to lifecycle ordering, threading, callback semantics, or defaults. Custom Valves/Realms/Listeners require positive/negative and concurrency tests.

### 10.3. Classloaders and Shared Libraries

Tomcat's webapp classloader follows delegation rules different from a standalone Java application's classpath. Upgrades can expose conflicts across:

- JARs in `WEB-INF/lib`.
- `$CATALINA_BASE/lib` or `$CATALINA_HOME/lib`.
- JDK modules.
- Container-provided APIs.
- Duplicate packaged framework libraries.
- Shared libraries used across multiple WARs.

Do not place the Servlet API in `WEB-INF/lib` in ways that cause a WAR to carry incompatible container APIs. Verify `provided` scope/packaging per build tool and target container.

### 10.4. Common Classloader Symptoms

| Symptom | Investigation Direction |
|---|---|
| `ClassNotFoundException` | Missing JAR, wrong scope, classloader visibility |
| `NoClassDefFoundError` | Class init failure or missing runtime dependency |
| `ClassCastException` despite identical class name | Same class loaded by two different classloaders |
| `LinkageError`/method mismatch | Incompatible binary versions |
| `ServiceConfigurationError` | Service provider file/class visibility |
| Leak after redeploy | Thread/static references retaining webapp classloader |

## 11. Dependency and Framework Compatibility Matrix

Do not check only Tomcat against the JDK. Frameworks, security libraries, persistence providers, logging, metrics, tracing, JDBC drivers, and test libraries also have their own baselines.

~~~text
Application
  ├── Spring / Jakarta EE integration
  ├── Security / validation / serialization
  ├── ORM / JDBC driver / connection pool
  ├── Logging / metrics / tracing
  ├── JNDI / custom Realm / Valve
  └── Build/test plugins
           |
           v
Tomcat target + Servlet/JSP/EL/WebSocket APIs
           |
           v
JDK + OS + native libraries + container image
~~~

### 11.1. Sample Compatibility Matrix

| Component | Source | Target | Required Evidence |
|---|---|---|---|
| Tomcat | 9.0.x | 10.1.x | Migration guides/changelog |
| Java | 11 | 17 | JDK support + build/run tests |
| Servlet API | 4.0 `javax` | 6.0 `jakarta` | Recompile + deployment |
| Spring Framework | 5.x | Jakarta-compatible line | Framework release notes |
| Spring Security | Existing | Compatible release | Login/CSRF/session tests |
| JDBC driver | Existing | Supported JDK/DB line | Connection/query tests |
| Logging | Existing | Compatible APIs | Startup/logging tests |
| Monitoring agent | Existing | Target JDK/Tomcat | Agent startup/JMX tests |
| Native library | Existing | Target JDK/OS | TLS/connector startup tests |

Versions in these columns are illustrative. Fill in your application's real versions and verify each vendor/project's support policy.

### 11.2. Using Dependency Convergence and SBOM

- Export dependency tree and SBOM for the current artifact.
- Compare dependency versions before/after.
- Detect duplicate classes, Servlet APIs, and vulnerable components.
- Check which JARs are container-provided vs. packaged in the WAR.
- Pin versions in a BOM/lockfile.
- Rebuild from clean source; do not simply copy old runtime libraries into a new image.

### 11.3. Never Use `latest` in Migration Records

Record exact versions—such as target Tomcat patch, JDK build, framework patch, and image digest. Mutable tags like `latest` let the same migration pipeline run against different binaries at different times.

## 12. Checking Deployment Configuration and WAR Packaging

A Tomcat upgrade may require no Servlet source edits yet still alter how a WAR deploys or how the container locates resources.

Verify:

- WAR has proper `WEB-INF/classes` and `WEB-INF/lib` structure.
- `web.xml` version/namespace and metadata completeness.
- Whether Servlet/Filter/Listener annotations are scanned.
- Whether `ServletContainerInitializer` and `META-INF/services` providers are discovered.
- Context path and parallel deployment naming.
- External Context descriptors and per-host resources.
- `DefaultServlet`, welcome files, and static resource caching.
- JSP/Jasper compiler/runtime compatibility.
- File permissions for temp, work, uploads, and logs.
- WAR expansion, deployment scanning, and `autoDeploy` policy.

### 12.1. Build Artifact Once, Promote the Same Artifact

A reproducible migration should:

1. Build the WAR/JAR from a pinned source commit.
2. Save checksum and SBOM.
3. Test that exact artifact on target Tomcat.
4. Promote the exact same artifact across staging/production.
5. Never rebuild with different dependency versions between environments.
6. Record image digests and Tomcat distribution checksums.

If you rebuild between staging and production, staging tests no longer prove the production binary is identical.

### 12.2. Successful WAR Deployment Is Not Enough

Startup success only proves the container can deploy the Context. Test real requests, mappings, Filter chains, security, JNDI, sessions, error pages, JSP/static resources if used, and undeploy/redeploy lifecycles.

## 13. Sessions, Persistence, and Serialization During Migration

A Tomcat upgrade can change the JDK, class definitions, session Manager, serialization behavior, or clustering protocol. Session state is runtime data; never assume it is compatible between two branches.

Questions to answer:

- Are sessions stored in local memory, a persistent Manager, a database, Redis, or Tomcat Cluster?
- Must active sessions survive a rolling upgrade?
- Are session attributes `Serializable` and do they have class-version dependencies?
- Which classes are serialized by the application, framework, or security context?
- Are internal framework implementation objects stored in sessions?
- Is session replication between nodes running two different Tomcat versions supported?
- Do cookie name/path/domain/route suffix change?
- Does failover/restart require preserving login/cart state?

### 13.1. Do Not Assume Rolling Upgrade Session Compatibility

If old/new nodes use different classes or serialization formats, one node may fail to deserialize a session written by the other. For clusters, check Manager/cluster docs and run interoperability tests with the **exact version pair**. Without a compatibility guarantee, pick a maintenance window, drain sessions, externalize state, or accept re-authentication per policy.

### 13.2. Reducing Session Coupling

Prefer storing compact, versioned, serializable session data; avoid storing large object graphs or framework implementation classes. Important business data should live in a durable transactional store rather than relying solely on `HttpSession`.

### 13.3. Session Migration Testing

- Create a test session on a source node.
- Write a non-sensitive marker and safely identify the session ID/cookie.
- Route requests to a target node per your failover design.
- Verify deserialization, attributes, auth state, timeout, and invalidation.
- Also test sessions newly created on the target node.
- Never write raw session IDs or serialized session dumps into logs.

## 14. Connector, TLS, and Reverse Proxy Compatibility

After changing Tomcat/JDK, re-verify every HTTP/AJP Connector and proxy hop. Do not compare `server.xml` alone; TLS defaults also depend on the JDK provider, native libraries, and proxies.

### 14.1. HTTP Connector

Check protocol handler (NIO, NIO2, or APR/native path), address/port/bind interface, firewall rules, `maxThreads`/shared Executor/`maxConnections`/`acceptCount`, `connectionTimeout`/`keepAliveTimeout`, request body/header limits, URI parsing, HTTP/2/ALPN, and AJP secret/address binding if AJP exists.

### 14.2. TLS and Certificates

- Does the JDK version/provider support required protocols/ciphers?
- Is the Tomcat Native/OpenSSL version compatible with target JDK/OS?
- Are certificate chain, SANs, expiry, and keystore format valid?
- Did TLS protocol/cipher defaults change?
- Do SNI virtual hosts and multiple certificates work?
- Do legacy clients still rely on removed protocols/ciphers?
- Does proxy->Tomcat use HTTP or HTTPS, and is the backend certificate verified?

**Do not weaken TLS security to bypass incompatibility** without identifying which client and why. Replace legacy clients or adjust certificate/proxy policies safely; any exception needs an expiration date and owner.

### 14.3. Reverse Proxy and Forwarded Headers

Upgrading Tomcat can alter behavior or configuration around `RemoteIpValve`, access logging, and request scheme/client address. Check trusted proxy ranges, header normalization, `X-Forwarded-For`/`Proto`, public Host/path rewrites, redirect `Location`, cookie `Path`, LB health paths, keep-alive timeouts, body limits, and client IP in `AccessLogValve`.

### 14.4. Test Across Both Hops

Testing directly against Tomcat does not prove public TLS/proxy behavior. Test separately:

1. Client -> public LB HTTPS.
2. LB -> Tomcat upstream.
3. Tomcat -> external dependencies.

If production terminates TLS at the LB, verify public certificates at the LB and backend protocol/certificates on the internal hop per topology.

## 15. Security Changes and Hardening

Migration guides/changelogs may tighten security defaults, drop weak ciphers/protocols, change access restrictions, or patch vulnerabilities. Treat security as a dedicated workstream.

### 15.1. Reviewing the Security Surface

- Tomcat Manager/Host Manager apps, roles, and remote access.
- Shutdown port, remote JMX, and monitoring endpoints.
- AJP/HTTP Connector bind addresses and secrets.
- Default `web.xml`, directory listings, error reports, and server banners.
- TLS versions/ciphers, certificate validation, trust stores.
- Realms/authentication, password digests, and role mappings.
- `AccessLogValve` patterns and PII/session data.
- File permissions on configs, secrets, webapps, logs, temp.
- Tomcat runtime user, process capabilities, and container permissions.
- Native library supply chain and vulnerability status.

### 15.2. Do Not Copy Old Security Exceptions

If the source branch permitted protocols/ciphers/attributes removed in the target, do not turn on compatibility flags just to make tests pass. Identify the old dependency/client, plan remediation, and verify against policy. Use exceptions only when target docs explicitly support them, risk is approved, and an expiry is set.

### 15.3. Security Regression Tests

- Anonymous vs. authenticated endpoints.
- Role/authorization boundaries.
- CSRF, session fixation, and logout.
- Cookie `Secure`/`HttpOnly`/`SameSite`.
- TLS certificate/hostname verification.
- Request parsing/body limits and proxy trust.
- Manager/JMX/AJP not publicly exposed.
- Access logs not recording tokens/session IDs.
- Default error pages not leaking stack traces/configuration.

## 16. Logging, Monitoring, and Operational Integrations

Upgrades can change JULI logging, logging APIs, JMX object names/attributes, metric exporters, or monitoring agent compatibility.

### 16.1. Checking Logging

- File paths and owner/permissions.
- Rotation, retention, timezone, and log format.
- Console/stdout behavior in containers.
- JULI handlers and application logging bridges.
- `AccessLogValve` pattern, request attributes, and remote IP.
- Error logs when startup/deploy/Connector fails.
- Redaction and privacy policies.
- Disk usage/inodes and log shipper parsing.

### 16.2. Checking Monitoring

- Did JMX MBeans change `ObjectName`/attributes?
- Do exporters/agents support the target JDK/Tomcat?
- Did metric units/names/labels change?
- Are alert thresholds still reasonable with new defaults?
- Did thread/Executor/connection metrics change semantics?
- Are session Manager/cluster metrics still collected?
- Do health/readiness endpoints depend on different dependencies post-upgrade?

Do not check only whether dashboards still show data; compare actual values against JMX/runtime and ensure alerts still trigger on new failures.

### 16.3. Before-and-After Baselines

Capture baselines under identical workloads and time windows:

- Request rate, p50/p95/p99 latency, 4xx/5xx.
- Busy threads/Executor queue/connections.
- CPU, RSS, heap, GC pauses.
- DB pool active/idle/waiters and query latency.
- Session count, login errors, replication errors.
- TLS handshake failures and upstream resets.
- Startup/redeploy duration, log volume, and disk.

## 17. Performance Compatibility: Look Beyond Average Benchmarks

A new Tomcat branch can alter protocol handling, TLS, classloading, garbage collection interactions, or thread models. Performance results must be compared under controlled conditions.

### 17.1. Designing a Fair Benchmark

- Use identical hardware/container limits and appropriate JDK policy.
- Pin exact Tomcat, JDK, application artifact, and dependencies.
- Use identical datasets, DB snapshots, and network topology.
- Warm up before measuring.
- Run identical concurrency, request mix, and duration.
- Compare p50/p95/p99, goodput, errors, and saturation.
- Repeat runs to understand variance; avoid conclusions from a single run.
- Inspect GC/CPU/threads/DB waits whenever results diverge.

### 17.2. Signals That Require Explanation

| Observation | Investigation Direction |
|---|---|
| p99 rises, throughput unchanged | Queueing, GC, locks, downstream latency |
| CPU spikes sharply | TLS/serialization/GC/code path |
| Busy threads rise | Downstream blocking or worker saturation |
| Connections rise | Keepalive/pool reuse/client behavior |
| Slower startup | Class scanning, JSP compilation, resource loading |
| RSS rises while heap stays similar | Native/direct buffers, metaspace, thread stacks |
| 4xx errors rise | Request parsing/default/security behavior |
| TLS handshake failures | Client compatibility, certs, providers |

### 17.3. Do Not Tune Before Knowing Which Change Caused the Regression

If an upgrade increases p99, first compare configs/defaults, JDK/GC, DB/queries, and request mix. Do not tune `maxThreads`, heap, keep-alive, and TLS ciphers all at once and lose track of which factor caused the effect.

## 18. Clustering, Replication, and Mixed-Version Operation

Rolling upgrades across multiple Tomcat nodes are harder than upgrading a single server. Check Tribes channel protocol/membership, Session Manager replication semantics, serialization compatibility between old/new nodes, cluster transport/TLS PSK/native libraries, member IDs/secure ports/network policies, LB sticky routes/health/drain, and version-skew support.

### 18.1. Do Not Assume Mixed-Version Clusters Are Supported

If docs do not confirm old/new nodes can exchange cluster messages or session state compatibly, do not rolling-upgrade directly within the same cluster. Choose one of these strategies:

- Maintenance window upgrading the entire cluster together.
- Stand up a new cluster and shift traffic via blue/green.
- Externalize session state out of Tomcat replication if architecture permits.
- Require users to re-authenticate when acceptable.
- Run interoperability tests on the exact version pair before production.

### 18.2. Draining Nodes Before Replacing Versions

1. Stop routing new requests to the node per LB drain policy.
2. Wait for in-flight requests to complete within the deadline.
3. Evaluate sticky/in-memory sessions and background jobs.
4. Confirm session persistence/replication behaves per design.
5. Stop Tomcat cleanly and check processes/ports.
6. Replace with verified binaries/configs/deployed artifacts.
7. Start the node, wait for readiness and smoke tests.
8. Return the node to the LB only when health and capacity pass.
9. Watch cluster member view/session continuity when clustered.
10. Repeat per approved rollout plan.

## 19. Data Compatibility and Rollback Are More Than Swapping Binaries

A migration may alter database schemas, serialized sessions, persistent Stores, JNDI resources, or runtime file formats. Binary rollback does not automatically undo data changes.

### 19.1. Checking Stateful Components

- Are database schema migrations backward-compatible?
- Are older application releases still running concurrently?
- Can the old version read session data formats written by the new version?
- Does the target alter file upload/cache/index formats?
- Did JNDI resource names/types change?
- Does TLS certificate/secret rotation affect old nodes?
- Do log/metric schemas break consumers?
- Do scheduled jobs run twice during blue/green?

### 19.2. Expand-Contract for Databases

1. **Expand:** add schemas/columns/indexes compatible with old code.
2. Deploy new code capable of reading both old and new schemas.
3. Backfill data in a controlled manner.
4. Shift traffic and observe.
5. **Contract:** drop old columns/APIs only after the rollback window closes.

Never run destructive schema migrations before verifying whether old binaries can still roll back.

### 19.3. Rollback Plans Must Define Data Boundaries

Answer beforehand:

- Can old binaries run on the current JDK/container image?
- Are old configs compatible with target Tomcat after rollback?
- Can old versions read sessions/cached state written by the new release?
- Is the database schema still compatible?
- Are certificates/PSKs still valid?
- Is snapshot restoration required, or only redeploying old artifacts?
- Who decides rollback and what are the trigger thresholds?

## 20. Phased Migration Process

A solid migration has phases with clear entry/exit criteria. Do not turn reading the guide into an ownerless checklist.

~~~mermaid
flowchart TD
    I["Inventory source environment"] --> G["Read migration guides"]
    G --> A["Assess impact and compatibility"]
    A --> B["Build target image/runtime"]
    B --> T["Compile and automated tests"]
    T --> D["Deploy to isolated target"]
    D --> V["Integration/security/performance validation"]
    V --> P["Canary or blue-green rollout"]
    P --> M["Monitor and decide"]
    M --> R["Complete migration"]
    M --> X["Rollback / remediation"]
~~~

### 20.1. Phase 1 — Inventory and Baseline

- Capture exact Tomcat/JDK/framework versions and image digests.
- Record `CATALINA_HOME`/`BASE`, Connector/Host/Context, JVM flags.
- Export dependency tree/SBOM and artifact checksums.
- List custom Valves/Realms/Listeners/Factories.
- Record JNDI, sessions, clustering, TLS, and proxy architecture.
- Capture baseline traffic, errors, p95/p99, CPU/GC/DB/session metrics.
- Identify data owners, application owners, and change authority.

**Exit criteria:** a source-of-truth exists for runtime, config, artifacts, and stateful dependencies.

### 20.2. Phase 2 — Impact Assessment

Create a change register. Every migration guide item maps to a citation/document name and release section, change category, affected components, severity, owner/remediation, test evidence, and rollback condition.

**Exit criteria:** no breaking changes lack an owner/plan; all high risks have explicit decisions.

### 20.3. Phase 3 — Build Target Environment

- Pin target Tomcat distribution and JDK image.
- Render configuration against the target reference.
- Rebuild application/dependencies for target namespace/spec.
- Update custom extensions/agents/native libraries.
- Provision secrets/certificates per lifecycle policy.
- Use the same checksummed artifact across environments.
- Keep the source environment recoverable.

**Exit criteria:** clean build, dependency scans, and target Tomcat startup pass.

### 20.4. Phase 4 — Test Compatibility

Run compile/unit, WAR deployment, Servlet integration, JNDI/session/security, Connector/proxy, cluster, load/soak, and rollback tests per scope. Do not skip tests just because the home page opens.

**Exit criteria:** acceptance criteria pass, critical errors equal 0, performance/security regressions are acceptable or have approved mitigations.

### 20.5. Phase 5 — Rollout and Observe

Select maintenance window, canary, blue/green, or rolling based on state compatibility. Drain old nodes, deploy target, run readiness/smoke, ramp traffic incrementally, and observe representative workloads.

**Exit criteria:** SLOs, business flows, sessions, dependencies, and security signals remain stable across the observation window.

### 20.6. Phase 6 — Close and Decommission

Finalize the migration record and exact target versions, update runbooks/monitoring/CMDB/SBOM, revoke old credentials/unused endpoints, decommission old nodes after the rollback window, and archive evidence per retention rules with follow-up owners assigned.

## 21. Test Strategy: Each Change Needs Matching Evidence

| Test Layer | Goal | Examples |
|---|---|---|
| Compile/static | API/source/dependency compatibility | Recompile WAR, dependency convergence |
| Startup | JVM/container/config parse | Tomcat starts, Connector binds |
| Deployment | WAR/context/lifecycle | Context starts, Servlets/Filters/SCIs loaded |
| Functional | User-facing contract | Login, forms, uploads, redirects |
| Protocol | HTTP/TLS/Connector | TLS, headers, URIs, keep-alive |
| Security | Hardening and access control | AuthZ, CSRF, cookies, certificates |
| Stateful | Session/data | Session continuity, JNDI, database |
| Cluster | Multi-node behavior | Membership, replication, failover |
| Performance | Capacity and latency | Load, soak, p95/p99, GC |
| Recovery | Rollback and restart | Old binary/config/data compatibility |

### 21.1. Smoke Tests Do Not Replace Acceptance Tests

An endpoint returning 200 proves only one request path. Acceptance must cover critical business flows and negative cases. For example, successful login must also test role mismatches, session expiry, logout, CSRF, and failover if clustered.

### 21.2. Test the Exact Target Topology

If production uses external Tomcat with custom Realms, JNDI, TLS, shared Executors, and reverse proxies, a Spring Boot embedded Tomcat test does not prove those external components are compatible. Stand up a staging topology as close to production as possible, or explicitly note unverified differences.

### 21.3. Test Upgrading from Real State

Fresh installs test only target startup. Upgrades must test old configs, deployed WARs, persisted files, session state, certificates/secrets, and existing data. Prepare a sanitized snapshot/clone to test the migration path.

## 22. Migration Test Matrix by Component

| Component | Before/After Checks | PASS Condition |
|---|---|---|
| JDK | Version, flags, GC, native | JVM starts, no unsupported options |
| Tomcat | Binary, startup, shutdown | No startup errors; clean stop |
| Connector | Ports, protocol, timeouts, limits | Runtime values match and HTTP tests pass |
| Host/Context | Host/path/deployment | WAR deploys at expected Context |
| Servlet/JSP | APIs, mappings, JSP compile | Routes/rendering work properly |
| Filters/Listeners | Registration/order/lifecycle | Auth/encoding/cleanup work properly |
| JNDI/Realm | Resource lookup/auth | Lookup/login/authorization pass |
| TLS/proxy | Cert, SNI, forwarded headers | Public and upstream hops pass |
| Session | Cookie/timeout/persistence | Continuity meets policy |
| Cluster | Membership/replication | Mixed-version support proven or not mixed |
| Logging | JULI/access/app logs | Rotation, fields, redaction pass |
| JMX/metrics | MBeans/exporters | Metrics populated and alerts accurate |
| OS/container | UID, memory, ports, disk | Resource/security policies pass |
| Rollback | Old binary/config/data | Rollback rehearsed successfully |

## 23. Canary, Rolling, and Blue-Green: Choosing by State

### 23.1. Canary

Shift a portion of traffic to the new node/version for observation. Suitable when session/state can be shared or does not require risky interoperability, the LB routes by node/version, metrics are granular, and rollback is fast.

Canary is unsafe if old/new nodes cannot share session/cluster messages while requests alternate between them.

### 23.2. Rolling

Replace nodes one by one within the same pool. Choose only when version skew is supported, session/cluster protocols are compatible, LB drain/readiness works, N-1 capacity exists, data schemas are backward-compatible, and old/new nodes serve the same user/session contract.

### 23.3. Blue-Green

Build an isolated new pool, test it, then cut traffic over. Ideal for isolating binaries/configs, though stateful data may still be shared and require compatibility. Blue-green does not automatically solve session serialization or database schema conflicts.

### 23.4. Maintenance Window

Use for breaking namespaces, incompatible sessions, protocol/cluster changes, or when all nodes must stop together. Prepare user notices, draining, backups, data migrations, restart sequences, and rollback triggers.

## 24. Readiness, Liveness, and Traffic Cutover

Upgrades alter startup duration, Context initialization, and dependency warm-up. Readiness permits traffic only when the application can serve its contract; liveness determines whether a process needs restarting and should not depend on every remote dependency in a way that triggers restart storms.

### 24.1. Cutover Sequence

1. Deploy new node/pool without user traffic.
2. Verify Tomcat process, Connectors, Context, and application readiness.
3. Run read-only smoke tests and isolated business test data.
4. Verify TLS, proxy headers, JNDI, and session policy.
5. Verify metrics/logging/alerts.
6. Shift a portion of traffic.
7. Compare p95/p99, errors, CPU/GC, DB waits, and session failures.
8. Ramp traffic through defined gates.
9. Decommission the old pool only after the rollback window closes.

### 24.2. Do Not Use Liveness to Force Restarts on Dependency Outages

If the DB goes down, readiness may fail per policy; however, liveness constantly restarting every Tomcat node can worsen connection storms. Probe semantics must reflect actual purpose and resilience.

## 25. Rollback: Design Before Starting

A rollback plan must be a rehearsable procedure, not a line saying "revert image tag."

### 25.1. Rollback Conditions

Define concrete thresholds before the change:

- 5xx or authentication failures exceed threshold.
- p95/p99 breaches SLO for a defined window.
- Startup/Context failures across a percentage of nodes.
- Session loss/serialization errors.
- TLS handshake or upstream connect failures.
- Database pool/queue saturation.
- Security regression or data integrity risk.

Thresholds must reflect system SLOs and baselines, not generic numbers across every workload.

### 25.2. Rollback Procedure

1. Incident/change owner confirms trigger.
2. Stop rollout / turn off canary.
3. Route traffic back to the old pool if still healthy.
4. Drain the new pool and block further writes if needed.
5. Identify sessions/state written by the new release.
6. Roll back binaries/configs/JDK/containers per plan.
7. Ensure database/schema and secrets remain compatible with the old version.
8. Smoke-test critical business flows.
9. Monitor errors/latency/sessions and data integrity.
10. Document non-rollbackable data and remediation.

### 25.3. Roll-Forward Can Be Safer Than Rollback

If the target wrote backward-incompatible data or contracted a schema, rollback can cause data loss. In that case, fixing forward may be safer, as decided by the owner/incident commander. Know the point of no return in advance.

## 26. Example Migration Record

A record can be structured as follows:

~~~yaml
migration:
  id: tomcat-branch-upgrade-2026-01
  source:
    tomcat: 9.0.x
    java: 11
    servlet: 4.0
  target:
    tomcat: 10.1.x
    java: 17
    servlet: 6.0
  strategy: blue-green
  changes:
    - id: namespace
      category: breaking
      impact: application-and-dependencies
      owner: application-team
      action: migrate-servlet-api-to-jakarta
      evidence:
        - clean-build
        - dependency-scan
        - war-deployment-test
    - id: connector-defaults
      category: changed-default
      impact: container-config
      owner: platform-team
      action: compare-effective-connector-values
      evidence:
        - startup-log-review
        - jmx-validation
        - http-load-test
  rollback:
    trigger: "predefined SLO or critical functional regression"
    old_artifact_retained: true
    database_backward_compatible: true
~~~

This is an **illustrative schema**, not a Tomcat configuration file. Never put fake versions, owners, or rollback conditions into real change records. Store document references, checksums, test run IDs, and approval evidence per organizational policy.

## 27. Lab: Reading a Migration Guide and Building a Compatibility Matrix

**Objective:** practice turning a finding in a migration guide into a verifiable action/test.

### 27.1. Preparation

- A chosen lab Tomcat source version and target version.
- Matching source/target JDKs, demo framework, and sample WAR.
- Migration guide, changelog, target config reference.
- Sanitized config files; dependency tree/SBOM.
- A staging database with synthetic data.
- Never use production secrets or real user sessions.

### 27.2. Execution Steps

1. Record source/target version tuple.
2. Read the migration guide for the target and intermediate branches.
3. Mark Required/Removed/Deprecated/Changed default/Security items.
4. Build a compatibility matrix for JDK, Servlet API, framework, and dependencies.
5. Compare source configs against the target reference.
6. Rebuild the WAR and inspect namespaces/dependency scopes.
7. Deploy onto fresh target Tomcat in an isolated environment.
8. Run Servlet, JNDI, session, TLS, logging, and JMX smoke tests.
9. Run a bounded load test and compare against baseline.
10. Rehearse rolling back to the source environment or prove the point of no return.
11. Write a migration record with evidence and unresolved risks.

### 27.3. PASS Criteria

- All required changes have actions/owners.
- No unresolved `javax`/`jakarta` dependency mismatches.
- Target Tomcat/JDK startup and WAR deployment succeed.
- Functional/security/session/connector tests pass.
- Metrics and logging work.
- Rollback path verified or risk approved.
- No real data/secrets used in test artifacts.

## 28. Lab: Comparing Connector and TLS Defaults

**Objective:** prove configurations are parsed and runtime values match target expectations.

1. Record source Connector XML, `SSLHostConfig`, and JVM/native versions.
2. Read target HTTP Connector and SSL/TLS references.
3. Create target configs in the lab, keeping only verified attributes.
4. Start Tomcat; save startup warnings/errors.
5. Check actual listening address/port.
6. Use JMX/runtime tools to inspect Connector/Executor values.
7. Test TLS certificates/SNI/protocols with an authorized client.
8. Send HTTP requests with valid and invalid methods/paths/headers.
9. Compare p95/p99, connection counts, handshake failures, and errors.
10. Restore lab configs and record diffs.

Never run `openssl s_client` with certificate verification disabled to mark a TLS test passed. Untrusted certificates represent a test failure needing explanation.

## 29. Lab: Session and Rolling Upgrade Compatibility

**Objective:** never assume session data between two versions is mutually readable.

1. Use two Tomcat nodes in the lab with planned source and target versions.
2. Check docs for mixed-version cluster/Manager compatibility.
3. Create a test session with a harmless marker on the source node.
4. Route requests to the target node via LB/sticky routing per scenario.
5. Observe membership, serialization/deserialization, and session state.
6. Create a new session on target; verify behavior if requests return to source.
7. Test session expiry/logout and cookie flags.
8. If incompatibility occurs, document that mixed-version operation is unsupported and select an appropriate cutover strategy.
9. Stop nodes, clean temporary sessions/test data and temporary secrets.

Never include raw `JSESSIONID` values or serialized session dumps in reports.

## 30. Lab: Dependency Graph and Namespace Transition

**Objective:** catch dependencies using the legacy Servlet namespace before deploying to Jakarta Tomcat.

### 30.1. Preparation

- A lab WAR built on the old Servlet API and a code branch migrated to Jakarta.
- Build tool and dependency tree.
- Demo libraries using Servlet types in public method signatures.
- Isolated target Tomcat in the lab.

### 30.2. Execution Steps

1. Export the dependency tree of the source artifact.
2. Locate dependencies containing `javax.servlet` and explain why they appear.
3. Inspect compile scope, runtime scope, `WEB-INF/lib`, and shared libraries.
4. Upgrade frameworks/libraries to Jakarta-compatible releases.
5. Migrate source imports, annotations, and descriptors.
6. Rebuild from a clean workspace.
7. Inspect the WAR and dependency report.
8. Deploy to target Tomcat and read startup logs.
9. Test Servlets, Filters, Listeners, security, and JSP if present.
10. Document dependencies lacking compatible versions and replacement/remediation decisions.

### 30.3. PASS Criteria

- No legacy Servlet namespace dependencies remain outside documented exceptions.
- Build and deployment on target succeed.
- No duplicate Servlet APIs in the WAR.
- Integrations using Servlet types pass.
- Binary transformation is not used as sole evidence.

## 31. Lab: Rollback and Backward-Compatible Data

**Objective:** verify rollback actually works after the new version has written data.

1. Clone a sanitized test database/schema.
2. Retain source version artifacts and configs.
3. Deploy the target version and execute sample writes.
4. Inspect schema/data changes made by the target.
5. Test running the source version against the new data on the clone.
6. Record any deserialization/schema/behavior errors.
7. If rollback is incompatible, test expand-contract or a roll-forward plan.
8. Restore the clone to its snapshot and confirm data integrity.
9. Explicitly document the point of no return and required approvals.

Never run destructive downgrades on a production database to "see if it works." Labs must use data clones with owner approval.

## 32. Case Study: Upgrading Tomcat 9 to 10.1 While Missing Namespace

**Hypothetical scenario:** Ops replaces Tomcat 9 with Tomcat 10.1 while keeping the same WAR. The container boots, yet Context deployment fails; logs show class/interface incompatibility.

### 32.1. Investigation

1. Tomcat process and Connector both start.
2. The application Context fails to deploy.
3. Dependency tree reveals a custom Filter still implementing `javax.servlet.Filter`.
4. The WAR uses `jakarta.servlet` APIs from the target container.
5. Both interfaces are binary-incompatible; the Jakarta container cannot treat the old filter as a valid Servlet Filter.

### 32.2. Initial Mistakes

- Swapped only the Tomcat binary.
- Changed only some source imports.
- Failed to check transitive dependencies and shared libraries.
- Ran only a smoke test against the root host without checking Context deployment.
- Failed to read the migration guide for the namespace transition.

### 32.3. Remediation

- Upgrade the custom Filter/library to a Jakarta-compatible version or replace it.
- Audit the full dependency graph and test utilities.
- Clean-rebuild the WAR and inspect classpath/`WEB-INF/lib`.
- Deploy on Tomcat 10.1 staging.
- Test filter mappings, security, sessions, error dispatches, and business routes.
- Retain old Tomcat/WAR artifacts and data contracts through the rollback window.

**Lesson:** The Tomcat process and Connector can be healthy while the WAR is incompatible. Migration must verify both container **and** application deployment.

## 33. Case Study: TLS Default Changes Breaking an Old Client

**Hypothetical scenario:** After upgrading JDK/Tomcat, most clients still connect via HTTPS, but one legacy device reports handshake failures.

### 33.1. Isolation

- DNS/TCP to the public endpoint passes.
- Certificate chain is valid for modern clients.
- Handshake failures appear only from clients using legacy TLS/ciphers.
- Proxy TLS logs indicate protocol/cipher negotiation has no overlap.
- Tomcat's internal HTTP hop is unrelated if TLS terminates at the LB.

### 33.2. Resolution

1. Identify the TLS termination point and actual client capabilities.
2. Compare target JDK/provider/Tomcat TLS defaults.
3. Inspect certificates/SNI/ciphers/protocols and security policy.
4. Prioritize upgrading the client or device.
5. If a compatibility exception is required, assess risk and approve a policy with expiration.
6. Test handshakes from that exact client class and run regression tests afterward.
7. Never disable certificate verification or enable weak TLS across all Connectors just for one client.

## 34. Runbook: Reading Migration Guides and Making Decisions

### Before Reading

1. Record complete source/target versions.
2. Identify Java, Servlet/Jakarta, framework, and packaging.
3. Inventory configs, custom components, JNDI, sessions, TLS, and clusters.
4. Lock migration goals and compatibility requirements.

### While Reading the Guide

1. Read release requirements and Java baseline.
2. Read breaking/removal/deprecation sections.
3. Read config/API changes and changed defaults.
4. Read security and behavior changes.
5. Trace intermediate branches between source and target.
6. Read relevant patch changelogs.
7. Cross-reference target config reference and Javadoc.
8. Check framework/dependency support statements.
9. Turn each finding into a task/test/owner.

### Before Rollout

1. Clean build and dependency/SBOM scan.
2. Deploy target on isolated staging.
3. Test Connector, Servlet, WAR, JNDI, session, security, proxy, logging, JMX.
4. Benchmark and soak with equivalent workloads.
5. Rehearse rollback on binary/config/data clones.
6. Finalize thresholds, observation windows, owners, and change approvals.

### After Rollout

1. Canary/traffic shift per chosen strategy.
2. Compare SLOs/errors/latency/saturation against baseline.
3. Verify login/sessions/failover and business data.
4. Keep rollback artifacts until the rollback window ends.
5. Update runbooks, inventory, SBOM, and decommission old environments per change record.

## 35. Anti-Patterns When Reading Migration Guides

| Anti-Pattern | Consequence | Right Practice |
|---|---|---|
| Reading only the latest patch changelog | Misses major migration changes | Read guides for every branch |
| Comparing only Tomcat versions | Misses Java/Servlet/framework | Build a version tuple |
| Swapping Tomcat without updating `javax` dependencies | WAR fails to deploy or linkage errors | Dependency graph + Jakarta migration |
| Copying old `server.xml` verbatim | Obsolete attributes/defaults/security | Rebuild configs from target reference |
| Testing only the home page | Misses JNDI/session/Filter/Realm bugs | Acceptance matrix |
| Assuming mixed-version cluster | Session/Tribes protocol incompatibility | Verify support or separate clusters |
| Rolling upgrade without session tests | Session loss/deserialization failures | Interoperability tests/drain |
| Rolling back binaries only | Incompatible schemas/state/secrets | Define rollback data boundaries |
| Benchmarking average throughput only | Misses tail latency/saturation | Compare p95/p99/errors/resources |
| Using `latest` tags | Unreproducible binaries | Pin exact versions/digests |
| Ignoring deprecated APIs | Harder future upgrades, sudden removals | Maintain remediation register |
| Disabling TLS/auth to pass tests | Weakens security | Fix client/config to match target contract |
| Skipping monitoring checks | Blind to new failures | Validate JMX/exporters/alerts |
| Declaring migration done after startup | Behavior unverified | Enforce acceptance, performance, recovery gates |

## 36. Checklist Before Approving Migration

### Versions and Documentation

- [ ] Source and target Tomcat versions are pinned exactly.
- [ ] Migration guides for every traversed branch have been read.
- [ ] Patch changelogs and target configuration reference have been read.
- [ ] Java/JDK vendor/build and Servlet/Jakarta specification verified.
- [ ] Framework/dependency support matrix updated.
- [ ] Every key conclusion cites a specific source and release.

### Application and Dependencies

- [ ] Dependency tree/SBOM archived.
- [ ] `javax`/`jakarta` namespaces audited.
- [ ] Custom Valves/Realms/Listeners/Factories compiled and tested.
- [ ] WAR descriptors/annotations/SCIs/JSP tested.
- [ ] Shared libraries/classloader conflicts checked.
- [ ] JNDI/DataSource/Realm and integration agents work.

### Configuration and Security

- [ ] `server.xml`/`context.xml`/`web.xml` compared against target schema/reference.
- [ ] Changed defaults and effective values verified.
- [ ] Connector/Executor/HTTP limits/timeouts tested.
- [ ] TLS/SNI/ciphers/certificates/native libraries tested.
- [ ] Proxy/`RemoteIpValve`/forwarded headers enforce proper trust boundaries.
- [ ] Manager/JMX/AJP/Shutdown access restricted.
- [ ] Logs/metrics do not leak secrets/session IDs/PII.
- [ ] File permissions and runtime user are appropriate.

### Stateful Behavior and Performance

- [ ] Session serialization/persistence/cookies/timeouts tested.
- [ ] Mixed-version cluster is supported or simultaneous deployment avoided.
- [ ] DB schema expand-contract and backward compatibility evaluated.
- [ ] Same-workload performance baseline captured.
- [ ] p95/p99, throughput, CPU/GC/DB waits/session errors meet acceptance.
- [ ] Startup/redeploy/stop cleanup verified.

### Rollout and Recovery

- [ ] Canary/rolling/blue-green/maintenance strategy fits state model.
- [ ] LB drain/readiness/liveness verified.
- [ ] Artifact/config/JDK/image digests archived.
- [ ] Binary/config/data rollback rehearsed.
- [ ] Rollback triggers/owners/observation window clearly defined.
- [ ] Roll-forward plan exists if data cannot roll back.
- [ ] Monitoring, alerting, runbooks, and support owners updated.
- [ ] Old environment decommissioned only after rollback window.

### 36.1. Checking Support Lifecycle and EOL

- Verify whether the source branch still receives security fixes or has reached end of life.
- Verify the target branch is actively maintained by Apache Tomcat with an appropriate production patch line.
- Do not pick the newest version blindly; pick a supported branch meeting Java/framework constraints and organizational policy.
- Record projected end-of-support dates, patch review schedules, and owners for the next upgrade.
- If forced to stay on an older branch due to dependencies, document the exception/risk, mitigations, and expiration date; never treat exceptions as permanent states.
- Cross-reference Tomcat's version selection page and project security announcements before locking the target.

## 37. Learning Outcomes

Upon completion, learners can:

1. Distinguish Migration Guides, Changelogs, Configuration References, Javadocs, and specifications.
2. Specify source/target version tuples covering Tomcat, Java, Servlet, frameworks, and dependencies.
3. Map out documentation reading paths across intermediate branches.
4. Classify required, removed, deprecated, changed-default, behavior, and security changes.
5. Explain the impact of `javax.servlet` -> `jakarta.servlet` on source, binaries, frameworks, and dependency graphs.
6. Verify Java/Jakarta baselines and compatibility matrices.
7. Interpret changes in `server.xml`, Context, WAR, Connectors, TLS, Realms, JNDI, and classloaders.
8. Evaluate session serialization, mixed-version clusters, and data backward compatibility.
9. Design migration phases, test matrices, canary/rolling/blue-green strategies, and rollback plans.
10. Use evidence to verify target runtime, behavior, security, performance, and monitoring.
11. Write migration records and runbooks with owners, sources, test evidence, and rollback boundaries.

**Conclusion:** Reading a migration guide effectively means turning each release change into a verifiable decision: which component is affected, what needs fixing, which test proves compatibility, and how far rollback remains safe. When combined with changelogs, configuration references, dependency inventories, and topology-accurate testing, upgrading Tomcat becomes a controlled engineering process rather than swapping a binary and hoping the application keeps running.

## References

- [Apache Tomcat 9.0 — Migration Guide](https://tomcat.apache.org/migration-9.html): migration and changes in the 9.0 branch.
- [Apache Tomcat 10.0 — Migration Guide](https://tomcat.apache.org/migration-10.html): Java EE to Jakarta EE namespace transition and 10.0 branch changes.
- [Apache Tomcat 10.1 — Migration Guide](https://tomcat.apache.org/migration-10.1.html): items to review when upgrading to the 10.1 branch.
- [Apache Tomcat 11.0 — Migration Guide](https://tomcat.apache.org/migration-11.0.html): requirements and changes for the 11.0 branch.
- [Apache Tomcat 10.1 — Changelog](https://tomcat.apache.org/tomcat-10.1-doc/changelog.html): per-release changes and fixes.
- [Apache Tomcat 10.1 — Configuration Reference](https://tomcat.apache.org/tomcat-10.1-doc/config/): target configuration for Connectors, Executors, Contexts, Hosts, Realms, and Valves.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): protocol handlers, connection limits, and timeouts.
- [Apache Tomcat 10.1 — SSL/TLS How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): TLS connectors, certificates, and `SSLHostConfig`.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): webapp/container classloader behavior.
- [Apache Tomcat 10.1 — Clustering How-To](https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html): session replication and cluster deployment.
- [Apache Tomcat — Jakarta EE Migration Tool](https://tomcat.apache.org/download-migration.cgi): tooling supporting namespace migration.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): Servlet API contract.
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/): baseline specification for containers supporting Servlet 6.1.
- [Apache Tomcat 10.1 — System Requirements](https://tomcat.apache.org/tomcat-10.1-doc/setup.html): Java/runtime prerequisites.
- [Apache Tomcat 11.0 — System Requirements](https://tomcat.apache.org/tomcat-11.0-doc/setup.html): Java/runtime prerequisites for the 11 branch.
- [Apache Tomcat — Which Version?](https://tomcat.apache.org/whichversion.html): choosing branches by Java/specification requirements and release lifecycle.
