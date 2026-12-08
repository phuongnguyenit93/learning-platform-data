# JAR Scanning, TLD Scanning, and Verified Optimization

When Apache Tomcat deploys a Java web application, the container does more than unpack the WAR and open an HTTP port. It also discovers metadata to initialize the application: Servlet pluggability descriptors, JSP tag libraries, and framework-registered components. Part of this work is **JAR scanning**. In applications containing hundreds of dependencies, opening and inspecting numerous JARs can contribute noticeably to startup time, particularly on high-latency disks or networked filesystems.

A common message in Tomcat logs is:

~~~text
At least one JAR was scanned for TLDs yet contained no TLDs.
Enable debug logging for this logger for a complete list of JARs
that were scanned but no TLDs were found in them.
Skipping unneeded JARs during scanning can improve startup time
and JSP compilation time.
~~~

This message is an optimization hint—it **does not by itself indicate a deployment failure**, nor does it mean all scanned JARs can be skipped safely. A JAR without a Tag Library Descriptor (TLD) can still contain `web-fragment.xml`, a `ServletContainerInitializer`, or classes required by another startup step. Optimization is only worthwhile when you identify the scan type, why each JAR was scanned, which features depend on scan results, and the measured improvement on a representative workload.

This lesson belongs to the **JSP and Resources** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module, covering Apache Tomcat architecture and operations as a servlet container for Java web applications: connectors, servlet lifecycle, classloaders, WAR deployment, sessions, JNDI, and production practices for logging, monitoring, performance, TLS, and troubleshooting. The goal is to understand JAR/TLD scanning, configure scoped filters, measure timings before and after changes, re-verify JSPs and frameworks, and integrate findings into a safe release workflow.

## 1. What Does Tomcat Need to Discover When Deploying an Application?

Inside a WAR, metadata and code can reside in multiple locations:

~~~text
inventory.war
├── index.jsp
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   └── com/example/inventory/...
│   ├── tags/
│   │   └── card.tag
│   └── lib/
│       ├── jakarta-tags-implementation.jar
│       │   └── META-INF/
│       │       └── ... .tld
│       ├── inventory-web.jar
│       │   └── META-INF/
│       │       ├── web-fragment.xml
│       │       └── services/
│       │           └── jakarta.servlet.ServletContainerInitializer
│       └── inventory-core.jar
└── assets/
    └── css/
~~~

This diagram illustrates metadata locations and does not imply every listed library exists in a real application. Actual `.tld` filenames and `META-INF/services` entries must match real artifacts.

Tomcat performs distinct discovery activities:

| Activity | What It Looks For | Related Components |
|---|---|---|
| TLD scan | Tag Library Descriptors, taglib URI mappings, listeners declared inside TLDs | JSP/Jasper, tag libraries |
| Servlet pluggability scan | `web-fragment.xml`, `ServletContainerInitializer`, classes matching `@HandlesTypes`, startup metadata | Servlet container, frameworks |
| Annotation processing | Annotations such as `@WebServlet`, `@WebFilter`, `@WebListener`, depending on deployment rules | Web component initialization |
| Class loading | Classes and resources needed at runtime | `WebappClassLoader` and parent classloaders |
| JSP compilation | Compiling JSP/tag files into servlets on demand or during precompilation | Jasper, JSP compiler |

These activities are related yet **not identical**. Filtering one type of JAR scan does not stop Tomcat from loading classes out of that JAR, nor does a precompiled JSP eliminate the runtime need for its library.

## 2. What Is Tomcat's JAR Scanner?

Tomcat provides the `JarScanner` mechanism, commonly implemented by `org.apache.tomcat.util.scan.StandardJarScanner`. The container and Jasper use the scanner to traverse JAR/directory sources that may carry discoverable metadata.

~~~mermaid
flowchart TD
    A[Deploy a Context] --> B[Parse web application configuration]
    B --> C[JarScanner and JarScanFilter]
    C --> D[Pluggability scan branch]
    C --> E[TLD scan branch for Jasper]
    D --> F[web-fragment.xml, SCI, HandlesTypes]
    E --> G[TLDs and taglib info]
    F --> H[Application initialization]
    G --> I[JSP/taglib consumes metadata]
    H --> J[Application serves requests]
    I --> J
~~~

This diagram models conceptual responsibilities; exact callback order and scan depth depend on Tomcat version, WAR contents, and application configuration. Do not infer from it that every JAR is scanned strictly twice or that TLD scanning always follows pluggability scanning.

### 2.1. Scope of Inspected Sources

A scanner can inspect JARs in `WEB-INF/lib`, classpath sources visible to the web application, and certain manifests/directories depending on configuration. Actual traversal is governed by `StandardJarScanner` and `JarScanFilter`.

Common `StandardJarScanner` attributes include:

| Attribute | Purpose | Risk When Changing |
|---|---|---|
| `scanClassPath` | Allows inspecting classpath entries outside the WAR per scanner rules | May miss metadata in container/shared libraries |
| `scanManifest` | Inspects `Class-Path` entries in JAR manifests to find extra sources | May miss JARs only referenced via manifest |
| `scanAllDirectories` | Allows scanning directories as potential JAR metadata sources | May miss metadata unpacked into directories |
| `scanAllFiles` | Allows inspecting files containing JAR data even without a `.jar` extension | May skip uniquely named artifacts |
| `scanBootstrapClassPath` | Extends inspection to bootstrap classpath where appropriate | Unnecessarily expands scan scope in most applications |

You do not need to enable all attributes to "optimize." In fact, broadening scope generally raises scan overhead. Conversely, do not disable attributes simply because specific JARs did not appear in logs; first verify where the metadata your app relies on actually lives.

### 2.2. What Does JarScanFilter Do?

`JarScanFilter` decides whether a JAR should be scanned for a given purpose. Tomcat's `StandardJarScanFilter` implementation supports patterns to skip or include specific JARs.

The key rule is that **TLD scanning and pluggability scanning maintain separate filter lists**. A JAR may safely skip TLD scanning while remaining mandatory for Servlet pluggability discovery.

## 3. TLD Scan: How Does Jasper Locate Tag Libraries?

A **TLD (Tag Library Descriptor)** is XML metadata describing a JSP tag library, including taglib URI, tag/function definitions, and potentially listeners. JSPs reference libraries via taglib directives:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<c:out value="Tag library loaded" />
~~~

This example uses the modern Jakarta Tags URI; it requires compatible Jakarta Tags API/implementation libraries in the application. Tomcat does not bundle every popular tag library alongside its Servlet/JSP engine by default. If the WAR omits the library or filters it out of scanning, JSP compilation fails.

### 3.1. Where Can TLDs Reside?

The JSP container discovers TLDs per Jakarta Pages/JSP rules, typically from:

- TLD files explicitly referenced in the deployment descriptor.
- Valid TLD files located within the web application's `WEB-INF` scope.
- TLDs packaged inside JARs, usually under the library's `META-INF` folder.

For JSP custom tags or Jakarta Tags, if a required TLD is not discovered, the directive URI cannot be mapped. The symptom is typically an error stating the taglib URI cannot be resolved when compiling the JSP.

### 3.2. Why Does Tomcat Scan JARs Without TLDs?

Any JAR in the scanned source set might contain a TLD. Unless excluded beforehand, Jasper must inspect it per scan rules. Pure business, JDBC, utility, or JSON libraries carry no TLDs, so logs report that JARs were scanned with no TLDs found.

That message is a cue to **classify unnecessary scan targets**, not a cue to delete JARs from the WAR. A JAR without TLDs can still provide essential runtime classes.

### 3.3. TLD Scanning and JSP Compilation Timing

Tomcat/Jasper manages taglib metadata across the web application lifecycle and compiles JSPs into servlets. JSPs can compile on first request or during precompilation depending on workflow. Therefore, when optimizing, measure both deployment duration and first-hit JSP latency if lazy compilation applies.

Do not equate "faster JAR scan" with "every JSP request is faster." If the real bottleneck is database queries, rendering, I/O, or first-hit JSP compilation, cutting TLD scanning may affect only a tiny fraction of total time.

## 4. Pluggability Scan: Do Not Confuse with TLD Scan

The Servlet specification lets extension libraries self-register components during application startup. Common mechanisms include:

- `META-INF/web-fragment.xml` inside a JAR contributing web application metadata.
- `META-INF/services/jakarta.servlet.ServletContainerInitializer` declaring a `ServletContainerInitializer` implementation.
- `@HandlesTypes` annotations on an initializer telling Tomcat which matching classes to discover.
- Servlet API annotations, depending on metadata processing paths and deployment configuration.

For example, a framework might ship:

~~~text
META-INF/services/jakarta.servlet.ServletContainerInitializer
~~~

Containing:

~~~text
com.example.framework.FrameworkInitializer
~~~

Tomcat processes this metadata as part of Servlet pluggability. Frameworks rely on it to register servlets, filters, or listeners at Context startup. Skipping or inadvertently filtering out a JAR can prevent auto-initialization, causing `404` errors, missing filters, unexecuted listeners, or uninitialized framework contexts.

On Tomcat 9, the service interface belongs to `javax.servlet`; on Tomcat 10.1, the namespace is `jakarta.servlet`. Do not apply Jakarta examples directly to a Tomcat 9 application without adapting framework, dependencies, and metadata.

### 4.1. "No TLD" Can Still Require Pluggability

| JAR Contents | TLD Scan | Pluggability Scan |
|---|---|---|
| JSP tag library with TLD | Usually needed | Potentially needed if it also carries Servlet metadata |
| Framework with `ServletContainerInitializer` and no TLD | Usually safe to skip TLD after verification | Must keep initializer discovery |
| JAR with `web-fragment.xml` | Depends on TLD presence | May be required to process fragment |
| Pure utility library without web metadata | Candidate to skip | Candidate to skip if no classes match `@HandlesTypes` |
| JDBC driver or business library | Depends on actual contents | Depends on metadata, class scans, and framework usage |

Never assume a JAR "not used by JSPs" can skip all scans. Frameworks can rely on Servlet initializers even in applications with zero JSP files.

### 4.2. metadata-complete Is Not an All-Scan Kill Switch

In `WEB-INF/web.xml`, `metadata-complete="true"` governs how the container processes deployment-descriptor-scoped annotations per Servlet specification. However, it is not a universal switch guaranteeing Tomcat halts all JAR scanning, SCI discovery, or TLD scanning.

Likewise, `absolute-ordering` in `web.xml` affects pluggability per Servlet rules, yet using it blindly to speed up startup can disable framework components. Always verify which initializers and fragments your application actually relies on.

## 5. Configuration Files Related to JAR Scanning

On Tomcat 10.1, common configuration locations are:

| Location | Scope | When to Use |
|---|---|---|
| `$CATALINA_BASE/conf/catalina.properties` | Instance-wide scan/filter defaults when using the corresponding system properties | When managing default skip/scan lists instance-wide |
| `$CATALINA_BASE/conf/context.xml` | Context defaults inherited by multiple apps | When enforcing a shared policy across Contexts |
| `$CATALINA_BASE/conf/Catalina/localhost/inventory.xml` | External descriptor for a single app on the default Host | When controlling one specific Context |
| `META-INF/context.xml` inside WAR | Packaging Tomcat-specific config with the app, if allowed by Host | When the app is permitted to supply Tomcat-specific config |

In non-default setups, Engine/Host names and `xmlBase` may differ from `Catalina/localhost`. External Context descriptors take precedence over WAR-packaged descriptors per Tomcat deployment rules; verify which file is **actually effective** before editing.

Host attributes in `server.xml` such as `deployXML`, `copyXML`, `autoDeploy`, and `deployOnStartup` affect how Tomcat loads descriptors and deploys apps. They do not directly toggle TLD scanning.

## 6. JarScanFilter: Targeted Skip Configuration

`StandardJarScanFilter` provides four pattern lists:

| Attribute | Effect |
|---|---|
| `tldSkip` | JARs matching patterns are excluded from TLD scans per filter rules |
| `tldScan` | JARs matching patterns are explicitly included for TLD scans per filter rules |
| `pluggabilitySkip` | JARs matching patterns are excluded from Servlet pluggability scans |
| `pluggabilityScan` | JARs matching patterns are explicitly included for pluggability scans |

Additional default-control attributes govern JARs that match no specific pattern. Do not guess precedence between skip/scan or defaults across Tomcat branches; consult Jar Scan Filter docs and verify logs after configuring.

### 6.1. Context-Level Optimization Example

Suppose inspection proves `inventory-math-1.4.jar` and `inventory-json-2.2.jar` contain no TLDs, no Servlet initializers/web fragments, and no classes matched by `@HandlesTypes`. You might test:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <JarScanner
        className="org.apache.tomcat.util.scan.StandardJarScanner">
        <JarScanFilter
            className="org.apache.tomcat.util.scan.StandardJarScanFilter"
            tldSkip="inventory-math-1.4.jar,inventory-json-2.2.jar"
            pluggabilitySkip="inventory-math-1.4.jar,inventory-json-2.2.jar" />
    </JarScanner>
</Context>
~~~

This illustrates an **analyzed hypothetical application**, not a template to copy blindly into any system. If a library carries TLDs, web fragments, initializers, providers, or framework-scanned classes, excluding it from the relevant scan will break the app. Tie patterns to controlled artifacts; re-check policies on version upgrades because filenames and metadata can change.

In particular, when setting `tldSkip` or `pluggabilitySkip` explicitly in Context, **do not assume Tomcat appends your new list onto existing built-in skip defaults**. Verify how default values/system properties are merged or overridden in your Tomcat version. An overly narrow override can accidentally re-enable scanning of dozens of JARs normally skipped by default, slowing startup down.

### 6.2. Instance-Level List Configuration

Tomcat's `conf/catalina.properties` typically defines properties:

~~~text
tomcat.util.scan.StandardJarScanFilter.jarsToSkip
tomcat.util.scan.StandardJarScanFilter.jarsToScan
~~~

These are **configuration property keys**, not complete property lines. On a real instance, read and preserve the default list shipped by your Tomcat distribution, then **add verified patterns** onto that list.

Example change proposal record:

~~~text
Before: jarsToSkip contains the default list of the running Tomcat version
After:  preserve the entire default list;
        append inventory-math-1.4.jar and inventory-json-2.2.jar
~~~

Never replace `jarsToSkip` wholesale with a short list copied from a blog or tutorial. Default lists evolve across Tomcat versions and environments. Also review `jarsToScan` when a required metadata-bearing library gets caught by a default skip pattern.

### 6.3. Naming Patterns

Patterns match JAR names per `StandardJarScanFilter` rules. Wildcards can match version ranges:

~~~text
inventory-math-*.jar
inventory-json-*.jar
~~~

Wildcards avoid editing config on every patch bump, yet overly broad wildcards risk skipping a new release that introduces TLDs or initializers. Start with exact JAR names when prioritizing safety; if moving to wildcards, verify artifact metadata in CI on every dependency update.

## 7. StandardJarScanner: Tuning Scan Scope

Besides JAR filter lists, Tomcat lets you tune how `StandardJarScanner` discovers metadata sources. Example:

~~~xml
<Context>
    <JarScanner
        className="org.apache.tomcat.util.scan.StandardJarScanner"
        scanManifest="false" />
</Context>
~~~

Use this only after confirming the application **does not need** metadata discovered via JAR manifest `Class-Path` entries. Disabling `scanManifest` does not mean classloaders ignore manifests when loading classes; it restricts scanner discovery paths.

`scanClassPath="false"` can reduce scanning libraries outside the WAR, provided you verify no required TLDs or pluggability metadata live on shared classpaths. When multiple webapps share libraries in the Common loader, test per Context.

Options like `scanAllDirectories` or `scanAllFiles` fit special packaging layouts. Never toggle them solely because an online tip claims they are "faster"; base settings on how your WAR and libraries are actually packaged.

## 8. Gathering Evidence Before Excluding JARs from Scans

### 8.1. Reading TldScanner Logs

Jasper logs notices when JARs are scanned without finding TLDs. To identify exact JAR names and paths, **temporarily** enable detailed logging in JULI config on that specific Tomcat instance, e.g., `$CATALINA_BASE/conf/logging.properties`:

~~~properties
org.apache.jasper.servlet.TldScanner.level = FINE
org.apache.tomcat.util.scan.StandardJarScanner.level = FINE
~~~

Logger names, `FINE`/`FINEST` levels, and output details can vary across Tomcat versions. Match log levels to your Tomcat docs and inspect actual output. Restart or use your environment's supported logging reconfiguration mechanism so changes take effect; do not assume editing the file updates live logger levels automatically.

Enable verbose logging only in staging or short, controlled diagnostic windows. Detailed scanner output can produce large logs revealing filesystem paths and artifact names. Revert logger levels afterward.

Monitor:

- Context name and deployment start timestamp.
- JARs inspected by the TLD scanner.
- JARs with or without TLDs.
- Taglib or JSP compilation warnings.
- Context deploy time in container logs.
- Initialization errors for `ServletContainerInitializer`, web fragments, or annotations.

A log line stating "JAR scanned without TLDs" **is insufficient to justify `pluggabilitySkip`**. It speaks only to TLDs; evaluate pluggability separately.

### 8.2. Reading Logs for the Exact Context

A single Tomcat instance may host multiple WARs and Hosts, interleaving startup logs. Record:

~~~text
Instance:  inventory-staging-01
CATALINA_BASE: /opt/tomcat/staging
Host:      localhost
Context:   /inventory
WAR:       inventory.war
Timestamp: controlled redeploy time
~~~

Without isolating the right Context, you can misread another app's JARs and craft irrelevant filters. Across multiple workers or shared log aggregators, include instance ID, pod ID, or deployment ID wherever possible.

### 8.3. Inspecting Metadata in Deployed Artifacts

For a WAR artifact, first list libraries:

~~~bash
jar tf inventory.war | grep '^WEB-INF/lib/'
~~~

On Windows PowerShell:

~~~powershell
jar tf inventory.war | Select-String '^WEB-INF/lib/'
~~~

To inspect a JAR inside the WAR, extract it into a **temporary inspection folder** or pull it from your artifact repository. Never operate directly inside an exploded directory managed by a running Tomcat.

Then inspect a JAR file:

~~~bash
jar tf inventory-web.jar | grep -E \
  '(^META-INF/.*[.]tld$|^META-INF/web-fragment[.]xml$|^META-INF/services/)'
~~~

This checks common indicators of TLDs, Servlet fragments, and service providers. However, a JAR lacking these files **can still contain classes matched by `@HandlesTypes` on an initializer in another JAR**. Static metadata inspection is therefore a screening step, not absolute proof that pluggability scanning can skip that JAR.

Additionally, custom tags using tag files under `WEB-INF/tags` or explicitly declared TLDs may not appear in JAR `META-INF` scans. Test every JSP/tag the application actually uses.

### 8.4. Identifying Tomcat lib vs. WEB-INF/lib JARs

Scanner targets can include classpath libraries visible via the Common classloader. Check:

~~~text
$CATALINA_BASE/lib/
$CATALINA_HOME/lib/
Application's WEB-INF/lib/
~~~

Do not hastily remove or move JARs from Common lib because changes affect every web application on the instance. On multi-WAR instances, container-scope JAR changes must be tested across all affected Contexts, not only the one being tuned.

## 9. Building a Skip Candidate List

A sound skip list documents **rationale** and **evidence** for every entry. Sample evaluation matrix:

| JAR | Has TLD? | Has web-fragment/SCI? | Referenced by `@HandlesTypes`? | Decision |
|---|---|---|---|---|
| `inventory-tags.jar` | Yes | Undetermined | Undetermined | Do not skip TLD |
| `framework-web.jar` | No | Has SCI | Possibly | Consider `tldSkip` only |
| `inventory-json.jar` | No | None found | Needs verification | `tldSkip` candidate; do not skip pluggability yet |
| `inventory-math.jar` | No | None found | Verified none | Can test skipping both scans |

JAR names here are illustrative of the classification workflow. Real conclusions must come from the exact artifact version, framework setup, and regression testing.

### 9.1. Start with the Lowest-Risk Change

A sensible order:

1. Record baseline timings and verbose logs identifying unnecessarily scanned JARs.
2. For JARs confirmed free of TLDs, test **`tldSkip` only**, leaving pluggability untouched.
3. Re-measure and test all real JSP/taglib pages.
4. Only with independent proof regarding pluggability, test `pluggabilitySkip`.
5. If JARs come solely from external manifests/classpaths, evaluate `scanManifest` or `scanClassPath` on a dedicated test Context.
6. Roll out via canary and monitor post-change.

This progression isolates which change caused a failure or delivered a gain. Changing libraries, Tomcat versions, JSP compilers, and scan filters all at once makes root-cause analysis impossible.

### 9.2. When Should You Fix Packaging First?

Sometimes high scan cost stems from bloated WAR packaging:

- Build pulls test libraries into runtime.
- Two versions of the same library ship inside the WAR.
- Tomcat-provided Servlet APIs got bundled into `WEB-INF/lib`.
- A massive starter bundle drags in unused modules.
- A shaded dependency left the original unshaded JAR behind.

If a JAR is unneeded at runtime, removing it via dependency management is far better than keeping it and skipping scans. However, removing JARs directly impacts classloading and requires independent testing. Never use scanner tuning to mask broken dependency packaging.

## 10. Measuring Performance Before and After Changes

Optimization is not successful merely because logs "stopped listing scanned JARs." Measure timings and verify functionality. On Tomcat, track at minimum:

| Metric | Question to Answer |
|---|---|
| Context deploy duration | Total time from Tomcat starting deploy until Context finishes |
| TLD scan duration | How much time went into TLD discovery, if observable via logger/profiler |
| Pluggability/annotation processing duration | Which JARs are still scanned and how long does it take? |
| Overall Tomcat startup time | Did the change improve the whole instance or one Context? |
| JSP first-hit latency | Is the first JSP visit after deploy faster? |
| JSP steady-state latency | Did changes affect requests once JSPs are compiled? |
| CPU, I/O, heap, and GC | Did work merely shift from startup elsewhere? |
| Count of opened/scanned JARs | Did the number of inspected sources genuinely drop? |
| Error rates and startup failures | Were any taglibs, initializers, listeners, or servlets lost? |

### 10.1. Measure in Comparable Environments

Hold key variables constant:

- Same Tomcat and JDK versions, same JVM options.
- Same WAR checksum and Common loader libraries.
- Same Host/Context config except for the single scanner change under test.
- Same number of deployed Contexts on the instance.
- Same disk/filesystem type, CPU/memory limits, and node count.
- Consistent warm/cold filesystem cache conditions per measurement group.
- Identical JSP access patterns, request counts, and workload.

Take multiple runs—for example, 7–10 baseline runs and 7–10 candidate runs. Use medians or appropriate percentiles rather than cherry-picking a single fastest run. Watch for skew from OS page caches, JVM warmup, antivirus, or shared disk/network contention. Never promise fixed gains like "cuts startup by 50%" without measuring on the target system.

### 10.2. Distinguishing Measured Timings

In Tomcat logs, lines like:

~~~text
Deployment of web application archive [.../inventory.war]
has finished in [N] ms
~~~

report the deployment time Tomcat recorded for that deploy operation. This is **not total JVM startup time** and **not solely TLD scan time**. To break down exact costs, combine scanner/Jasper logs, profiling, or Java Flight Recorder where supported.

When using external Context XML files, deployment logs may reference the descriptor instead of the WAR filename. Track the Context name and matching markers rather than hardcoding a single log string.

### 10.3. Recording Experimental Results

Fill in real measurements with units and conditions:

| Metric | Baseline | Candidate | Interpretation |
|---|---:|---:|---|
| Median Context deploy (ms) | Enter measurement | Enter measurement | Faster or slower |
| p95 Context deploy (ms) | Enter measurement | Enter measurement | Run-to-run consistency |
| Median first-hit JSP (ms) | Enter measurement | Enter measurement | Impact on initial JSP compilation |
| JARs inspected for TLDs | Enter count | Enter count | Did scope actually shrink |
| JVM CPU during startup (%) | Enter measurement | Enter measurement | Did CPU profile shift |
| Failed JSP/initializer smoke tests | Enter count | Enter count | Must be 0 across test suite |

Never declare success from one faster metric if correctness regressed. Faster deploys that break a tag library must be rejected as regressions and rolled back.

### 10.4. Comparison Formula

Using identical time units:

~~~text
Time reduction (%) =
    (median_baseline - median_candidate)
    / median_baseline * 100
~~~

Compute only when `median_baseline > 0`. A negative value indicates the new configuration is slower and must not be framed as a speedup. Check measurement variance as well so environmental noise is not mistaken for a real gain.

## 11. Functional Verification After Optimization

### 11.1. Minimum Smoke Test Suite

After any scan/filter change, verify:

1. Context starts with no listener, servlet, or framework initializer errors.
2. Simple JSPs without taglibs compile and return proper HTTP responses.
3. JSPs using version-matched Jakarta Tags/JSTL work properly.
4. JSPs using custom tags, tag files, and app-declared taglibs work properly.
5. Annotation-registered Servlets/Filters/Listeners still handle mapped routes.
6. Frameworks bootstrapping via `ServletContainerInitializer` initialize cleanly.
7. Required `web-fragment` descriptors still contribute metadata per rules.
8. Sessions, authentication, authorization, and security filters remain enforced.
9. Static resources, JSP includes/forwards, and error pages work.
10. Other apps sharing the Tomcat instance keep working if instance-wide configs changed.

Do not merely hit `/` or a `200` health endpoint that never touches JSPs or framework extensions affected by scanning. Test **the actual metadata paths**.

### 11.2. TLD Verification JSP

For apps bundling compatible Jakarta Tags, a test JSP might look like:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<html>
<body>
    <p>JSP compiled</p>
    <c:out value="TLD detected" />
</body>
</html>
~~~

Expose such test URLs only in test environments or behind protection. If Jakarta Tags libraries are absent from the WAR, this test will fail; test with your application's real tag libraries instead. Tomcat ships Jasper, not every taglib automatically.

If adding `tldSkip` triggers unresolved taglib URI errors, find the JAR carrying the TLD and remove the blocking pattern. If the real cause is a missing dependency or wrong namespace, fix packaging rather than blaming the scanner.

### 11.3. Verifying Servlet Pluggability

Pick an endpoint or feature known to be registered via `ServletContainerInitializer` or `web-fragment`. Confirm the framework's listeners, filters, or servlets are actually instantiated and invoked, and inspect startup logs for initializer activity.

An app can serve static URLs even with incomplete framework initialization. Ensure tests exercise mappings, security filters, and lifecycle callbacks dependent on pluggability.

### 11.4. Testing Reloads and Redeploys

Test both fresh startups and operational Context reloads/redeploys. Do not assume cached scan state from an old deployment reflects a fresh one. When using external Context descriptors, confirm the active descriptor rather than a shadowed `META-INF/context.xml` inside the WAR.

## 12. Analyzing Common Failure Modes

| Symptom | Possible Cause | Evidence to Inspect |
|---|---|---|
| Log notes JARs scanned without TLDs | Scanner inspected JARs lacking taglib metadata | `TldScanner` logger and actual JAR inventory |
| JSP fails to resolve taglib URI after changes | Needed TLD filtered out, missing dependency, or wrong-version URI | JAR holding TLD, `tldSkip`/`tldScan`, JSP compiler stack trace |
| Framework stops auto-registering servlets/filters | Pluggability scan skipped SCI, `web-fragment`, or scanned classes | `META-INF/services`, `web-fragment`, `@HandlesTypes`, Context logs |
| Some URLs 404 after optimization | Auto-registered servlet mappings missing | Registered mappings and framework startup logs |
| Security Filter does not execute | Filter installed via initializer/fragment was skipped | Security request smoke tests and filter registration logs |
| Startup slower after setting `tldSkip` | Overrode default skip list, re-enabling scans of many JARs | Effective filter list, count of scanned JARs before/after |
| Only one WAR fails | Context-level `JarScanner`/`JarScanFilter` differs or unique dependencies | Effective descriptor and Context's WAR artifact |
| Multiple WARs break after editing `catalina.properties` | Instance-wide list update impacted all Contexts | Config diff and per-app startup logs |
| First JSP hit slow yet deploy is fast | First-time JSP compilation, I/O, or JIT | First-hit timings, Jasper logs, CPU profile |
| Tomcat stays up yet Context fails to start | Exception in initializer, listener, or metadata parsing | First stack trace in localhost/catalina logs |
| Scan count stays unchanged after pattern edit | Mismatched JAR name, wrong config file, or config not reloaded | Base JAR name, XML base, restart/redeploy, and debug logs |

### 12.1. "The absolute uri ... cannot be resolved"

When the JSP compiler fails to resolve a taglib URI, distinguish:

- JSP uses an older-generation URI while artifacts moved to a new namespace/version.
- Jakarta Tags/JSTL library is not packaged in the WAR.
- TLD is present yet discovery was blocked by `tldSkip` or scan settings.
- TLD is missing from the current artifact even though it existed in older sources.
- An external Context descriptor overrides the `JarScanner` config inside the WAR.

Resolution: verify taglib URI, list TLDs in the actual artifact, inspect `tldSkip`/`tldScan` patterns, and read Jasper logs. Remove filters only if evidence shows a filter hid a valid TLD; if the dependency is missing, fix the WAR.

### 12.2. SCI or Listener Not Running

When a `ServletContainerInitializer` is missed, Tomcat may still report successful deployment even though expected servlet mappings are missing. Check:

1. Is the JAR containing the initializer's `META-INF/services` file packaged?
2. Does the service interface use `javax` or `jakarta` matching the Tomcat version?
3. Was the JAR caught by `pluggabilitySkip`?
4. Did a `web-fragment` or `absolute-ordering` alter discovery?
5. Did the initializer actually execute and register the required components?
6. Was a class required by `@HandlesTypes` skipped or failing to load?

Do not blame `JarScanFilter` for every missing SCI. Framework version mismatches, classloader conflicts, or initialization errors produce identical symptoms.

### 12.3. Shifting Cost from Startup to First Request

If an optimization speeds up deploy only by deferring discovery to JSP or framework work on the first hit, users experience steep first-request latency. Measure startup and first-hit JSP latency together; if using precompilation or warmup, count their duration toward readiness.

### 12.4. No Improvement Despite Scanning Fewer JARs

Cutting TLD-scanned JARs yields little gain when the true bottleneck lies in:

- Opening database connections during framework startup.
- `ApplicationContext` component scanning and bean creation.
- Database migrations, cache warmups, or initial data loads.
- Heavy CPU usage precompiling numerous JSPs.
- Warm filesystem caches making scan overhead negligible already.
- Shared CPU quotas or container I/O contention.

In that case, inspect profilers/JFR and startup logs to find the real hotspot instead of aggressively expanding skip lists for unverified speedups.

## 13. Optimizing in Multi-Application or Containerized Environments

One Tomcat instance can host multiple WARs and shared JARs. Changes in `conf/context.xml` or `catalina.properties` ripple across Contexts. A library lacking TLDs in Inventory might still provide pluggability metadata in another app.

Therefore:

- Prefer **per-Context** configuration while testing and whenever apps have distinct dependencies.
- Promote patterns to instance-wide config only after auditing and testing every affected Context.
- Track Tomcat versions and image digests per instance; default skip lists can change on upgrades.
- For standalone instances, keep configuration in versioned infrastructure source for traceable rollouts/rollbacks.
- Avoid sharing one `catalina.properties` across heterogeneous instances with differing artifact layouts.

### 13.1. Container Images and Filesystems

In containers, WARs and Tomcat libraries often live in image layers; scan speed varies with layer caching, overlay filesystems, concurrent pod startups, and I/O limits. Local laptop runs cannot reliably predict Kubernetes startup timings.

Benchmark using production-like images, resource limits, and topologies. For pod startup/readiness probes, distinguish Tomcat's Connector listening from Contexts finishing startup and key JSP/framework endpoints becoming ready.

### 13.2. Concurrent Instance Startups

Simultaneous scaling of many pods or VMs can cause shared I/O contention during scanning. If startup slows down only during large scale-outs, investigate shared storage and rollout concurrency before blaming the scanner.

JAR scan tuning reduces file opens, yet a healthy solo canary does not guarantee identical startup times under mass concurrent rollouts.

### 13.3. Tomcat Upgrades and Default Lists

Built-in JAR skip/scan lists shipped with Tomcat may update between releases. During upgrades:

1. Diff scan properties between the old and new Tomcat versions.
2. Retain only measured organization-specific additions along with their documented rationale.
3. Drop obsolete workarounds.
4. Re-audit new JARs across the WAR, frameworks, and classpath.
5. Re-run JSP and pluggability smoke tests before opening traffic.

Never overwrite a newer Tomcat's default skip list with an old custom list without reviewing the diff.

## 14. Hands-On Case Study: Reducing Deploy Time for the Inventory App

Suppose an Inventory application runs on Tomcat 10.1 with JSPs using Jakarta Tags and many business dependencies. Deploy logs show lengthy deployment times; `TldScanner` logs several JARs scanned without TLDs.

**Initial conditions:** compatible Tomcat 10.1 and JDK, fixed WAR checksum, staging instance; the application currently works completely. Operations can update Inventory's dedicated Context descriptor and revert if tests fail.

### Step 1: Capture Baseline

Measure multiple deploys and first-hit JSP requests. Save logs, deploy durations, first-hit JSP times, and any errors/timeouts per run, along with JDK, Tomcat, WAR checksum, and JVM flags. Never rely on a single measurement.

### Step 2: Classify JARs

In the TLD scan log, suppose you find:

~~~text
inventory-math-1.4.jar       No TLDs found
inventory-json-2.2.jar       No TLDs found
jakarta-tags-impl-3.x.jar    Has TLDs used by JSPs
framework-web-6.x.jar        Has ServletContainerInitializer
~~~

This is **hypothetical illustrative data** showing classification, not real measurements from any live system. Do not guess from JAR filenames—inspect actual artifact contents. Further assume classes inside `inventory-math` and `inventory-json` are not targeted by `@HandlesTypes` in the application.

### Step 3: Try Skipping TLD Scan Only

First add `tldSkip` for `inventory-math` and `inventory-json`, keeping pluggability intact. Update the active Context descriptor while preserving default skip policies. Redeploy in staging.

If JSPs using Jakarta Tags still compile, the framework still initializes, and TLD-scanned JAR counts drop, compare deploy/JSP timings against baseline. If gains are negligible, do not expand the change further.

### Step 4: Verify Pluggability Independently

After verifying `web-fragment`, SCI, `@HandlesTypes`, and framework tests, if the two libraries truly do not need pluggability scans, test `pluggabilitySkip` in a separate experiment, then re-measure and re-run all tests.

Never add `framework-web` to `pluggabilitySkip` simply because it has no TLDs. Skipping it can stop the framework from registering Servlets/Filters even while static JSP pages appear to work.

### Step 5: Define Acceptance Criteria

Accept the change only when:

- Zero new TLD resolution or JSP compilation errors appear.
- `ServletContainerInitializer`, listeners/filters, and framework endpoints operate properly.
- Deploy or first-hit timings improve reproducibly across multiple runs.
- No meaningful regressions in CPU/memory/GC, errors, or timeouts.
- Rollback procedure has been tested.

If speedups fall within measurement noise, keeping default settings often wins on lower operational complexity. There is no obligation to enable every Tomcat tuning flag.

## 15. Production Rollout and Rollback

Scan changes affect application initialization; treat them like any runtime application configuration change.

1. Prepare a versioned Context descriptor or scan configuration.
2. Back up current configuration and tested WAR.
3. Validate in staging with a production-equivalent artifact.
4. Run smoke tests covering JSPs, taglibs, SCIs, listeners/filters, and authentication.
5. Deploy to a canary instance/pod where architecture supports it.
6. Monitor deploy time, first-hit JSP latency, readiness, errors, and latency post-release.
7. Expand rollout gradually if acceptance criteria hold.
8. If errors occur, revert scan configuration and redeploy/restart per system reload rules.

Instance-wide edits in `conf/catalina.properties` typically require restarting Tomcat to take effect. External Context descriptor edits may trigger auto-redeploy when `autoDeploy` is enabled, depending on Host and deployment setup. Assess impact on active sessions, in-flight requests, and sibling Contexts.

Never hand-edit multiple config files repeatedly on a live traffic-serving node. Use reproducible versioned configs with deployment IDs so root causes stay traceable.

## 16. JAR/TLD Scan Optimization Verification Checklist

- [ ] Confirmed exact `CATALINA_BASE`, Host, Context, and Tomcat/JDK versions.
- [ ] Distinguished TLD scanning from Servlet pluggability/annotation processing.
- [ ] Recorded baseline deploy, JSP first-hit, and error rates before editing.
- [ ] Enabled diagnostic logging temporarily with a plan to disable it.
- [ ] Identified scanned JARs against the exact running artifact.
- [ ] Verified each JAR targeted for `tldSkip` contains no needed TLDs.
- [ ] Verified each JAR targeted for `pluggabilitySkip` has no SCI, fragment, `@HandlesTypes`, or framework reliance.
- [ ] Preserved built-in default skip lists when adding new patterns.
- [ ] Verified `tldScan`/`pluggabilityScan` for mandatory discovery JARs.
- [ ] Confirmed which Context descriptor actually takes effect.
- [ ] Avoided changing JDK, framework, Tomcat, and WAR simultaneously in the same test.
- [ ] Verified real JSPs, taglib URIs, custom tags, and tag files.
- [ ] Smoke-tested SCIs, listeners, servlets, filters, sessions, and security behavior.
- [ ] Tested sibling Contexts if changes had instance-wide scope.
- [ ] Measured deploy/first-hit timings repeatedly under matching conditions.
- [ ] Compared CPU, I/O, heap, GC, error rates, and readiness.
- [ ] Prepared canary, config audit trail, acceptance criteria, and rollback.
- [ ] Removed verbose diagnostic logging from production.

## 17. Official References

- [Apache Tomcat 10.1 - The Jar Scanner Component](https://tomcat.apache.org/tomcat-10.1-doc/config/jar-scanner.html): `StandardJarScanner` attributes and scope.
- [Apache Tomcat 10.1 - The Jar Scan Filter Component](https://tomcat.apache.org/tomcat-10.1-doc/config/jar-scan-filter.html): `tldSkip`, `tldScan`, `pluggabilitySkip`, `pluggabilityScan`, and filter rules.
- [Apache Tomcat 10.1 - Jasper 2 JSP Engine How-To](https://tomcat.apache.org/tomcat-10.1-doc/jasper-howto.html): JSP/Jasper processing and configuration.
- [Apache Tomcat 10.1 - The Context Container](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context XML, nested components, and descriptor precedence.
- [Apache Tomcat 10.1 - Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): `WEB-INF/lib` scope and Common classpath.
- [Apache Tomcat 10.1 - Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, logger config, and runtime logs.
- [Jakarta Server Pages 3.1 Specification](https://jakarta.ee/specifications/pages/3.1/): TLDs, taglib URIs, and JSP rules.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): `web-fragment`, `ServletContainerInitializer`, annotations, and pluggability mechanics.

Examples target Tomcat 10.1 / Jakarta Servlet 6.0 and Jakarta Pages 3.1. Other Tomcat branches may use different namespaces, JSP versions, or scan defaults. Before deploying, check documentation for your exact Tomcat branch, live config files, and released artifacts.

`JarScanner` and `TldScanner` enable Tomcat/Jasper to discover essential metadata for JSPs and web application startup. In dependency-heavy applications, selective scan filtering can reduce startup overhead, yet misconfigured skips break taglibs or prevent frameworks from registering components. Reliable optimization requires **observing scanned JARs, classifying metadata, changing one variable at a time, testing actual functionality, and repeating measurements with real numbers**. Good results deliver measurable savings without altering application behavior.
