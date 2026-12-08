# Testing the WAR on the Exact Target Tomcat Branch

A Java application can pass all unit tests, package cleanly into a WAR, and even run on embedded Tomcat, yet still fail when deployed to production Tomcat: missing libraries in `WEB-INF/lib`, wrong Servlet namespace, missing JNDI `Resource`, unregistered Filter, broken JSP compilation, or a patch-level Tomcat change altering HTTP behavior. **Testing the WAR on the exact target Tomcat branch** catches discrepancies right at the boundary between the *release artifact* and the *Servlet container executing it*.

The rule is not merely "works on Tomcat," but: **take the exact WAR built for release, deploy it onto a Tomcat instance on the target branch with matching Java and configuration, and verify the startup conditions and behaviors production relies on**. Afterward, preserve evidence of the WAR checksum, Tomcat build, JDK, Context/Connector/JNDI config, test results, and failures; if either the artifact or runtime changes afterward, prior results no longer apply.

This lesson belongs to the **Testing** chapter of **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Along the learning path covering Apache Tomcat architecture and operations—Connectors, Servlet lifecycles, classloaders, WAR deployment, sessions, JNDI, TLS, logging, monitoring, performance, and production troubleshooting—it unifies those topics into **a deployment verification gate**. Examples primarily use **Apache Tomcat 10.1.x, Jakarta Servlet 6.0, and JDK 17**, which is *one illustrative stack* rather than a mandate for every project. Paths, hostnames, credentials, and API names are hypothetical.

## 1. Learning Objectives and Definition of Done

Upon completion, readers should be able to:

- Distinguish the *target Tomcat branch* from a specific patch/build, and Servlet API compatibility from runtime compatibility.
- Align the WAR, Tomcat, JDK, Host/Context/Connector config, Realm/JNDI, filesystem, and external dependencies.
- Inspect real WAR archives: `META-INF`, `WEB-INF/classes`, `WEB-INF/lib`, `web.xml`, fragments, `ServletContainerInitializer`, annotation discovery, and runtime libraries.
- Deploy the exact WAR onto a clean Tomcat environment, observe Context startup, and verify URL mappings and HTTP contracts with a real client.
- Design an integration test matrix covering Servlets, Filters, JSPs, sessions, authentication, authorization, multipart uploads, async, WebSockets, DB/JNDI, and TLS/proxies.
- Run post-packaging WAR tests in CI, store evidence, and never silently skip failures or test a different artifact than what is promoted.
- Verify patch upgrades within the same branch, mixed-version rollouts, rollbacks, and resource cleanup across repeated deploy cycles.
- Recognize what single-node tests do not prove: production load capacity, multi-node failover, network partitions, and full business workflow quality.

**Minimum completion criteria:** A WAR with a fixed checksum passes on the target-line Tomcat environment; Context reports successful startup; critical endpoint/negative/security tests pass; logs contain no ignored startup/deployment exceptions; runtime and test versions are archived; and release promotion is blocked whenever a mandatory check fails.

## 2. What Does "Exact Target Tomcat Branch" Mean Precisely?

In practice, specify **the version line including the minor branch**, e.g., Tomcat 10.1.x rather than just "Tomcat 10." Branches 10.0.x and 10.1.x are not drop-in equivalent runtimes. Matching the minor branch is necessary for many tests, while certain bugs appear only on a specific patch/build—so match production as closely as possible.

### 2.1. Four Levels of Equivalence

| Level | Hypothetical Example | Meaning | Limitations |
|---|---|---|---|
| Same product family | Tomcat 9 vs. Tomcat 11 | Both are Tomcat | No API or namespace compatibility guarantee |
| Same major | 10.0.x vs. 10.1.x | Both major 10 | Different Servlet/Jakarta APIs and minimum Java |
| Same minor branch | 10.1.6x vs. another 10.1.y | Both on 10.1.x | Patch fixes and config defaults can still differ |
| Exact same build | 10.1.x with identical binary/digest | Container binary matches | JDK, OS, config, and dependencies can still differ |

For a WAR targeting production Tomcat 10.1.x, passing on Tomcat 9.0 or 11.0 **cannot substitute** for the 10.1.x release gate. Even when testing on 10.1.x at a different patch level, plan regression tests on **the exact chosen deployment patch**.

### 2.2. Tomcat Branch API Map

| Branch | Servlet Specification | Typical Namespace | Minimum Java per Migration Docs |
|---|---|---|---|
| Tomcat 9.0.x | Java Servlet 4.0 | `javax.servlet.*` | Java 8 |
| Tomcat 10.0.x | Jakarta Servlet 5.0 | `jakarta.servlet.*` | Java 8 |
| Tomcat 10.1.x | Jakarta Servlet 6.0 | `jakarta.servlet.*` | Java 11 |
| Tomcat 11.0.x | Jakarta Servlet 6.1 | `jakarta.servlet.*` | Java 17 |

**Do not use this table instead of checking currently supported releases and active security patches.** Support status and patches evolve over time. Always consult Tomcat's official "Which Version Do I Want?" and migration guides at release time.

### 2.3. Wrong Namespace Is a Structural Bug, Not a Minor Config Issue

~~~text
WAR compiled against javax.servlet.Filter
                   ↓
Deployed to Tomcat 10.1, which expects jakarta.servlet.Filter
                   ↓
ClassNotFoundException / NoClassDefFoundError /
ClassCastException / startup failure (depending on code path)
~~~

A WAR building green against `javax` Servlet APIs on the test classpath **never proves** Tomcat 10.1's `jakarta` runtime can load it. Crossing between namespaces requires migrating libraries, frameworks, and WAR contracts—never just editing `server.xml` or dropping an incompatible API JAR into `WEB-INF/lib`.

### 2.4. What Can Differ Across Patches in the Same Branch?

- Bug fixes in HTTP parsing, header/cookie handling, path normalization, or multipart parsing.
- Behavior changes or fixes in Servlet, JSP, or WebSocket implementations.
- Warnings, security defaults, resource limits, or configuration attributes.
- Changes in bundled third-party components or class scanning behavior.
- Interactions with JVM, TLS providers, and native libraries in the distribution.

Manage a two-dimensional matrix: **WAR releases** × **Tomcat/JDK patches**. When upgrading only the Tomcat patch, rerun relevant tests instead of assuming "unchanged WAR means zero regression risk."

## 3. The Release Artifact Is the Unit Under Test, Not the Source Directory

### 3.1. Chain of Evidence

~~~mermaid
flowchart LR
    SRC[Source revision] --> B[Reproducible build]
    B --> W[Immutable WAR + SHA-256]
    W --> E[Test target Tomcat/JDK/config]
    E --> T[Smoke, security, DB, integration]
    T --> G{Release gate PASS?}
    G -->|Yes| R[Promote exact WAR digest]
    G -->|No| F[Hold artifact, fix and rebuild]
~~~

If a pipeline rebuilds the WAR from source right before production—even from the same Git commit—outputs can differ due to dependency resolution, generated assets, plugin/JDK updates, or timestamps. **Never assume two WARs from the same Git SHA are identical bytes.** Test a known WAR checksum and promote those exact bytes.

### 3.2. Minimum Metadata to Record

| Group | Values to Store |
|---|---|
| Source | Git commit/tag, branch, build dependency changes |
| Build | JDK, Maven/Gradle, build plugins, dependency lock/BOM |
| WAR | Artifact filename, SHA-256, byte size, manifest/build version |
| Target Tomcat | Branch 10.1.x, exact patch/build/binary digest |
| JVM | Vendor, exact JDK version, JVM options, GC |
| Deployment | Context path, Host, config descriptors, deploy mode |
| Runtime | `CATALINA_HOME`/`BASE`, OS/container image digest, Connector/TLS |
| Services | Database type/version, JNDI Resource, auth providers/stubs |
| Result | Test suite/version, pass/fail, timings, trace/log locations |

Store metadata in the CI release record or deployment manifest without inserting passwords or secrets. When production fails, this metadata lets you reproduce **the exact WAR/runtime pair** instead of guessing from mutable image tags.

### 3.3. Computing Checksums After Build

On a Linux build host with `sha256sum`:

~~~bash
sha256sum target/inventory.war
~~~

In PowerShell, use `Get-FileHash` with `SHA256`; `sha256sum` is not required on Windows. `target/inventory.war` is an example path; pick your Maven/Gradle output path. Re-verify the hash after uploading/downloading through an artifact registry, not only pre-upload.

### 3.4. Source Build Tests and WAR Tests Are Different Checks

Unit tests calling Java methods or mocking `Servlet.doGet` check business logic. Only WAR tests verify **artifact packaging, container classloading, descriptor/annotation registration, HTTP mappings, and deployment lifecycles**. Keep both: unit tests for fast feedback, WAR tests for container contracts, and E2E tests for live topology.

## 4. Compatibility Matrix to Lock Before Running

Define an explicit "target deployment contract" instead of saying vaguely "runs on Tomcat."

### 4.1. Target Contract Example

~~~yaml
# Illustrative metadata only; not a mandatory Tomcat config file.
application: inventory
artifact: inventory.war
artifact_sha256: "SHA256_FROM_BUILD"
target_context: /inventory
tomcat_branch: "10.1.x"
tomcat_exact_version: "APPROVED_VERSION"
java_vendor: "CHOSEN_VENDOR"
java_version: "17.x"
environment: staging
deployment_mode: "WAR_to_external_Tomcat"
connector:
  protocol: http
  port: 8080
  behind_reverse_proxy: true
database:
  engine: PostgreSQL
  version: "CHOSEN_VERSION"
session:
  strategy: local_or_cluster_or_external
~~~

This YAML is a **metadata presentation template**, never an endorsement to store passwords or JDBC secrets here. Pin Tomcat via image digest or binary checksum when reproducibility matters; a floating Docker tag like `tomcat:10.1` shifts as patches release.

### 4.2. Axes to Align

| Axis | What Tests Miss If Mismatched |
|---|---|
| Tomcat branch / exact patch | Patch-specific API/mapping/behavior fixes and regressions |
| Java vendor / version | Bytecode, TLS providers, GC, reflection, JVM flags |
| Servlet / Jakarta versions | Namespaces, removed APIs, binary linkage |
| WAR bits and runtime JARs | `ClassNotFound`, `NoSuchMethod`, duplicate APIs |
| Context / Host descriptors | Mappings, `ResourceLink`s, cookies, sessions |
| Connector | Header/body limits, compression, HTTP/2, TLS |
| JNDI / Realm | Authentication/DB resources and driver placement |
| Filesystem / user | WAR unpacking, `temp`, JSP compile, logs, permissions |
| Proxy / LB | Forwarded scheme, redirects, `Secure` cookies, routing |
| Database | SQL dialect, migrations, constraints, transactions |
| Cluster / session | Failover, sticky affinity, serialized state compatibility |

You do not need production data clones or production secrets to achieve parity; aim for **equivalence in behavior, versions, limits, and trust boundaries** using safe synthetic data.

### 4.3. Parity Levels and Documenting Gaps

A test running Tomcat 10.1.x with matching JDK and WAR over localhost HTTP without JNDI, Realm, or proxy may PASS. That proves this small deployment slice works—**not** full production config compatibility. Reports must separate "tested" from "untested" rather than collapsing all outcomes into a single compatibility badge.

## 5. A Multi-Layer Testing Strategy

| Layer | Objective | Relative Cost | Typical Gate |
|---|---|---|---|
| Unit / Component | Java logic, validation, mapping | Low | Every commit |
| Embedded Servlet / Tomcat | Real HTTP via chosen Tomcat API/config | Low–medium | Every PR |
| WAR on exact target branch | Artifact packaging + target container lifecycle | Medium | Release candidate |
| WAR + real DB/JNDI/Realm | End-to-end server integration with key deps | Medium–high | Release gate |
| Proxy/TLS/cluster deployment | Nginx/HAProxy, certificates, affinity, failover | High | Pre-rollout staging |
| Performance/soak/canary | Capacity, memory, latency, lifecycle leaks | High | Risk-based / major changes |

This builds **complementary layers of evidence**. Do not force an entire HA cluster test on every commit, yet never allow green unit tests to replace the WAR deployment gate before release.

### 5.1. Faults Caught at Different Layers

- Unit test: Wrong VAT calculation or field validation.
- Embedded Servlet test: Misconfigured Filter response header or programmatic Servlet mapping.
- WAR deployment test: Broken `web.xml`, classloader, annotations, JAR packaging, or listener init.
- Real DB test: Wrong JDBC URL/JNDI, driver, migrations, SQL types, or transaction boundaries.
- Proxy/TLS test: Wrong `Location` scheme, missing `Secure` cookie, or mismatched request-size caps.
- Cluster test: Session replication lag, rolling-deploy class incompatibility, failover routing.
- Soak test: Metaspace/classloader retention across redeploys, gradual heap/thread growth.

**This lesson focuses on WAR deployment testing on the exact target Tomcat branch**, while marking where outer layers are mandatory to satisfy release contracts.

## 6. Choosing the Test Tomcat Environment

### 6.1. Three Ways to Provision the Target Runtime

| Approach | When Suitable | What to Watch |
|---|---|---|
| Standalone Tomcat binary distribution on VM/CI agent | Testing scripts, `CATALINA_BASE`, `server.xml`, service user | Isolate instances, ports, `work`, `logs`, and cleanup |
| Official Tomcat container image | Fast CI provisioning/teardown, immutable runtime image | Pin exact version/digest, inject config, map ports |
| Managed staging Tomcat instance | Testing LB/JNDI/Realm/OS/proxy near production | Ensure isolation; never overwrite shared apps |

Embedded Tomcat launched via `new Tomcat()` + `addContext` can skip full deployment descriptors used by a distributed WAR on standalone Tomcat. For this lesson's purpose, **launching an actual Tomcat distribution or pinned official image and deploying the WAR artifact** is preferred. If using embedded `addWebapp` to test a WAR, document explicitly where it diverges from production `server.xml`/Context settings.

### 6.2. `CATALINA_HOME` and `CATALINA_BASE`

`CATALINA_HOME` holds the binaries and shared libraries of a Tomcat release. `CATALINA_BASE` holds an instance's configuration and runtime data: `conf`, `logs`, `temp`, `work`, and `webapps`.

~~~text
/opt/apache-tomcat-10.1.x/  <- CATALINA_HOME
/srv/tomcat-tests/run-123/ <- CATALINA_BASE
  conf/
    server.xml
    web.xml
    catalina.properties
    context.xml
    logging.properties
  webapps/
    inventory.war
  logs/
  temp/
  work/
~~~

This structure is illustrative. A Tomcat `BASE` needs valid mandatory config files, not an empty directory. When mimicking production binary deployments, provision `BASE` from version-controlled config with test-only secret injection—never copy raw production `CATALINA_BASE` containing JNDI credentials or private keys into CI.

### 6.3. What Real Isolation Requires

Every job needs:

- Its own `BASE`/`work`/`temp`/`logs`, never shared across parallel builds.
- Dynamically allocated or partitioned ports, never colliding with active apps.
- The exact checksum-verified WAR in a controlled deploy directory.
- Dedicated test databases/schemas/fixtures, or isolated namespaces on shared services.
- Test-only credentials and least-privilege filesystem permissions.
- CPU/RAM/disk caps and teardown timeouts.
- Capture of logs, exit codes, and evidence bundles on failure.

Never drop a test WAR into a production `Host` `appBase` merely because that directory is convenient. A test can accidentally trigger `autoDeploy` and replace the live application.

### 6.4. Exact Target Build and Image Pinning

Tags like `tomcat:10.1` or `tomcat:10.1-jdk17-temurin` shift whenever upstream publishes patches. For reproducible CI release gates:

~~~text
TARGET_TOMCAT_BRANCH=10.1.x
TARGET_TOMCAT_EXACT_VERSION=<chosen-patch>
TARGET_IMAGE_DIGEST=<trusted-sha256-digest>
TARGET_JDK_VENDOR=<vendor>
TARGET_JDK_VERSION=<exact-build>
~~~

This block is a logical specification table, not a shell `EnvironmentFile`. In Docker/Testcontainers, pull from an approved registry and pin the image digest; whenever a tag's digest changes, rerun tests. Pinning digests never removes the duty to apply security patches and scan images.

### 6.5. Runtime Config Differs from Test Tool Config

The Tomcat test runtime usually runs in a **separate server JVM** from Maven, Gradle, or JUnit. Maven might run on Java 21 while the Tomcat container runs JDK 17. Verify both runtimes; never infer from `mvn -version` that Tomcat inside the container runs Java 21.

## 7. Inspecting the WAR Archive Before Deployment

### 7.1. Checking File Existence and Archive Integrity

~~~bash
test -s target/inventory.war
sha256sum target/inventory.war
unzip -t target/inventory.war
jar tf target/inventory.war
~~~

`unzip -t` checks basic ZIP integrity; it **does not** prove classes load. `jar tf` lists entries without running Servlet initializers. Use equivalent tools on Windows. Never unpack untrusted WARs onto arbitrary filesystem paths; verify provenance, signatures/digests, and file size limits first.

### 7.2. WAR Layout to Inspect

~~~text
inventory.war
  META-INF/
    MANIFEST.MF
    context.xml             # Only if the app intentionally packages a Context descriptor
  WEB-INF/
    web.xml                 # May be absent if app uses programmatic/annotation registration
    classes/
      com/example/...
    lib/
      app-dependency-*.jar
  static/
  ...
~~~

This layout is illustrative; apps without JSPs or `META-INF/context.xml` are completely valid. A Spring Boot executable WAR adds extra directories and nested launcher classes. Do not enforce one rigid layout on every WAR; compare against the Servlet spec and your packaging model.

### 7.3. Checking for Missing or Extra Libraries

Inspect whether:

- `WEB-INF/classes` and `WEB-INF/lib` include all application code and runtime dependencies.
- Jakarta Servlet API was accidentally packaged in a version conflicting with Tomcat's container API.
- JDBC drivers needed by Tomcat JNDI `DataSource`s sit in the right classloader.
- Logger bridges, SLF4J bindings, or JSON libraries exist in duplicate versions.
- Compile/test-only JARs (Mockito, JUnit, Testcontainers) leaked into the production WAR.
- Any JAR targets Java 21 bytecode while the Tomcat JVM runs Java 17.
- Config files hardcode `localhost`, production credentials, or wrong profiles.

In WARs built for external Tomcat, the Jakarta Servlet API typically uses Maven `provided` scope. However, `jakarta.*` libraries that **Tomcat does not bundle** (such as JPA/persistence or JAX-RS implementations) must still be packaged or supplied per contract—do not blindly mark every `jakarta.*` dependency as `provided`.

### 7.4. Manifests and Checksums Serve Different Purposes

An `Implementation-Version=1.2.3` entry in `MANIFEST.MF` is helpful yet cannot identify exact bytes across non-deterministic rebuilds. SHA-256 verifies the exact artifact moving through the pipeline, yet **a hash does not prove an artifact is safe or functional**. Combine provenance/signatures, dependency scanning, runtime tests, and authorized approvals.

### 7.5. ZIP Slip and Archive Policies

A WAR is a ZIP archive; if custom pipeline tooling unpacks WARs manually, guard against path-traversal (`../`) or absolute entry paths and cap extracted size and file counts against ZIP bombs. Prefer Tomcat's managed deployment of vetted artifacts over custom `unzip` scripts running as `root` on arbitrary uploads.

### 7.6. Checking Bytecode Major Versions

Java class file major versions define the minimum JVM required to load bytecode:

| Java | Class File Major Version |
|---:|---:|
| 8 | 52 |
| 11 | 55 |
| 17 | 61 |
| 21 | 65 |

When a WAR is compiled with `javac` 21 yet deployed on JDK 17, major version 65 throws `UnsupportedClassVersionError`. Check suspect classes with `javap -verbose` or compiler `--release` settings across **transitive JAR dependencies**, not only application classes.

When building on JDK 21 with `--release 17`, verify runtime Java APIs and third-party libraries also remain compatible with Java 17; class version 61 is necessary yet insufficient for full behavioral compatibility.

## 8. Tomcat Deployment: `appBase`, Context Path, and Parallel Versions

### 8.1. Deployment on Startup

Per the Tomcat deployer guide, a `Host` defines an `appBase`, typically `CATALINA_BASE/webapps`. With `deployOnStartup="true"`, Tomcat discovers Context descriptors, exploded webapps, and WARs in `appBase` per its rules.

Example:

~~~text
CATALINA_BASE/webapps/inventory.war
                         ↓
Context path /inventory (absent custom descriptor/config)
                         ↓
GET http://127.0.0.1:8080/inventory/health/ready
~~~

This URL is an illustrative app-provided endpoint, not a built-in Tomcat endpoint. `ROOT.war` maps to the empty `""` root context; versioned WAR filenames or external Context descriptors alter path resolution per Tomcat rules.

### 8.2. `deployOnStartup`, `autoDeploy`, and `unpackWARs`

| `Host` Option | Test-Relevant Behavior |
|---|---|
| `deployOnStartup` | Scans and deploys apps when `Host` boots |
| `autoDeploy` | Watches for artifact/config changes while Tomcat is running |
| `unpackWARs` | Unpacks WAR archives into exploded directories |
| `deployXML` | Controls whether apps may supply Context descriptors per policy |
| `appBase` | Base directory for Host deployments |

The same WAR needs different filesystem permissions when `unpackWARs="true"`. If production keeps `webapps` read-only with pre-exploded artifacts while CI lets Tomcat unpack on startup, CI passes only the CI mode. Match **the target deployment mode** whenever directory layout or write permissions matter.

### 8.3. Avoid Accidental `autoDeploy`

Copying a test WAR into the `appBase` of a Tomcat serving live traffic can trigger automatic reload/redeploy, dropping in-flight requests and sessions or causing pipeline races. For deterministic tests:

1. Boot a completely isolated target Tomcat instance.
2. Stage the artifact cleanly before startup, or use a secured deployer API.
3. Align `deployOnStartup`, `autoDeploy`, and `unpackWARs` with the target environment.
4. Poll until the Context is genuinely ready rather than sleeping blindly.
5. Tear down **only the test instance** afterward without touching shared WARs.

### 8.4. Tomcat Manager: Convenient Yet Sensitive

Tomcat Manager exposes text APIs such as `/manager/text/deploy` and `/manager/text/list` when installed and accessed by a `manager-script` user. This is a high-privilege admin interface. Use it in isolated test instances if desired for automated deploy/status checks, never exposed to the Internet or granted to application users.

In many CI jobs, **copying the WAR into a clean `appBase` and starting Tomcat** is simpler and requires fewer privileges than enabling Manager. If Manager is required, enforce network isolation/TLS, short-lived credentials, least-privilege roles, redacted logs, and explicit checks of every response body.

### 8.5. Context Descriptors and Pathnames

Apps may supply `META-INF/context.xml` or an external descriptor at `CATALINA_BASE/conf/Catalina/localhost/inventory.xml`, altering `docBase`, JNDI Resources, session Managers, Valves, and Context paths. When testing the WAR:

- Document which descriptors are allowed and active in the target environment.
- Verify `deployXML`/`copyXML` semantics for your Tomcat version.
- Never let untrusted WAR-bundled Context descriptors grant access to shared resources or arbitrary paths.
- Verify the Context actually deployed under the **expected name/path**.

Avoid defining `<Context>` in `server.xml` alongside a matching WAR in `appBase` in ways that cause double deployment.

### 8.6. Parallel Deployment of Versioned WARs

Tomcat supports parallel deployment via `##version` filenames, routing sessions to matching versions. This is completely distinct from **upgrading Tomcat 10.1.x patches**: one versions the **WAR/Context**, the other versions the **servlet container**.

If production uses parallel deployment, test versioned WAR filenames, session routing, fallback behavior, and cross-version session handling. Testing a plain `inventory.war` alone does not prove parallel deployment workflows are safe.

## 9. Config and Runtime Parity Factors with Highest Impact

### 9.1. `server.xml` and Connectors

Behavior varies across Connector settings:

- HTTP/HTTPS ports and bind addresses.
- `maxThreads`, `maxConnections`, `acceptCount`, and `connectionTimeout`.
- `maxHttpRequestHeaderSize`, `maxParameterCount`, and body parsing limits.
- Compression, keep-alive, URI encoding, and `allowTrace`.
- HTTP/2 `UpgradeProtocol`, ALPN, and TLS provider.
- `RemoteIpValve` for trusted proxy forwarded headers.

Do not mirror all production ports and live certificates on a CI runner. Match **behavioral equivalents and limits** safely in CI, and test public TLS/proxies in staging topologies.

### 9.2. `Host`, `Engine`, and Access Logs

`Host`/`Engine` configs govern virtual host routing, `appBase`, `jvmRoute`, `AccessLogValve`, security valves, and classloading. Hitting `localhost` on the default `Host` does not prove multi-domain virtual host routing works. Send explicit `Host` headers and assert routing when multi-domain configs apply.

### 9.3. `Realm` and Authentication

Container-managed `BASIC`/`FORM`/`CLIENT-CERT` auth depends on `Realm`, `web.xml` security constraints, and Connector/TLS settings. Calling only public Servlets without configuring a `Realm` leaves role-based access untested. Use synthetic test accounts and matching `Realm`s or authorized staging auth providers.

### 9.4. JNDI Resources and Shared Libraries

A WAR looking up `java:comp/env/jdbc/Inventory` relies on a Tomcat Context resource present in production `CATALINA_BASE`. A test missing that Resource may fail at boot or on the first request; conversely, injecting a `DataSource` programmatically in test code **never proves** Tomcat JNDI naming works.

For Tomcat-managed connection pools, verify `Resource` syntax, factory class, JDBC driver placement in Common vs. Webapp classloaders, pool limits, and credentials. Use test/staging databases rather than copying production passwords to CI.

### 9.5. Application Profiles and Precedence

`APP_ENV`, `SPRING_PROFILES_ACTIVE`, `JAVA_OPTS`/`CATALINA_OPTS`, and `setenv.sh` / `systemd` `EnvironmentFile` select profiles, logging, backend URLs, and feature flags. An identical WAR hash behaves differently under a different profile. Log **non-sensitive profile identifiers** and key active options without dumping full environments or secrets.

### 9.6. Native Libraries, JNI, and JDK Crypto

Apps relying on native compression, OpenSSL-backed TLS, image codecs, or Kerberos can behave differently across JDK vendors and OS distributions. Tomcat 10.1.x branch parity is insufficient if the native stack differs. Match image/JDK/vendor/architecture and test native features explicitly—or record the parity gap if staging lacks them.

## 10. A Standalone Tomcat WAR Smoke Test Workflow

This workflow targets an **authorized staging or CI instance**—never run it on production Hosts or shared Tomcat services. Substitute managed paths, ports, and endpoints carefully, and never delete/replace WARs without verifying target paths.

### 10.1. Preconditions

Assume the harness provisioned:

~~~text
WAR under test: /ci/artifacts/inventory.war
Tomcat HOME:    /opt/ci/apache-tomcat-10.1.x
Tomcat BASE:    /ci/work/tomcat-inventory-run-001
JDK:            /opt/ci/jdk-17
Connector:      127.0.0.1:18080
Context:        /inventory
Readiness URL:  http://127.0.0.1:18080/inventory/health/ready
~~~

These values are illustrative, **not verified existing paths or endpoints**. Real runners provision a valid `BASE`, inject `server.xml` and test credentials, allocate conflict-free ports, and register failure cleanup.

### 10.2. Verify Exact Tomcat Branch and Java

~~~bash
/opt/ci/apache-tomcat-10.1.x/bin/catalina.sh version
/opt/ci/jdk-17/bin/java -version
sha256sum /ci/artifacts/inventory.war
~~~

Never trust folder names like `apache-tomcat-10.1.x` as proof of version; run the binary/script and archive output. In containers, verify image digest, container Java runtime, and startup logs—host Java versions often differ from container Java versions.

### 10.3. Stage the WAR in Controlled `appBase`

~~~bash
install -m 0644 \
  /ci/artifacts/inventory.war \
  /ci/work/tomcat-inventory-run-001/webapps/inventory.war
~~~

Run only after verifying the provisioned test `BASE` and user permissions. Adjust paths if `appBase` differs or an external Context descriptor specifies a custom `docBase`. Never run recursive deletes on unvalidated directory variables.

### 10.4. Validate Container XML Before Boot

~~~bash
CATALINA_HOME=/opt/ci/apache-tomcat-10.1.x \
CATALINA_BASE=/ci/work/tomcat-inventory-run-001 \
JAVA_HOME=/opt/ci/jdk-17 \
  /opt/ci/apache-tomcat-10.1.x/bin/catalina.sh configtest
~~~

`configtest` checks Tomcat configuration parsing/startup within supported scope. It **does not** execute requests, initialize all webapp listeners, connect external dependencies, or replace deployment smoke tests.

### 10.5. Start, Inspect Errors, and Verify Context

In CI with a process supervisor, launch foreground `catalina.sh run` capturing stdout/stderr into pipeline logs. On staging VMs with `systemd`, use `systemctl`. **Never** fire `startup.sh` in a script and abandon the PID; failed tests must still tear down their own Tomcat instance.

Check two classes of conditions post-start:

1. **Process/Connector health:** Main JVM alive, port bound, startup logs free of fatal errors.
2. **Application readiness:** Expected Context `/inventory` started, critical Servlets/Filters/listeners initialized, and readiness endpoint returns the contracted result.

Poll readiness with **bounded deadlines**, e.g., retrying up to 90 seconds, rather than sleeping a blind 60 seconds and assuming readiness. If the deadline expires, capture logs and fail the pipeline instead of proceeding against an unready server.

### 10.6. Send Real HTTP Requests

~~~bash
curl --fail --silent --show-error \
  --max-time 5 \
  --output /dev/null \
  --write-out 'http_code=%{http_code}\n' \
  http://127.0.0.1:18080/inventory/health/ready
~~~

This Linux `curl` example assumes readiness returns `2xx`. `curl --fail` rejects `4xx`/`5xx`, while `3xx` redirects or `204` may require explicit handling; assert exact status, headers, and body per app contract.

If health returns `200` before DB connectivity or Context initialization completes, tests false-pass. Design clear readiness checks and follow up with integration calls exercising real dependencies.

### 10.7. Teardown and Environment Cleanup

Teardown must:

- Stop only the test JVM/Tomcat instance via supervisor, `systemd`, or container runtime.
- Close client sockets, DB fixtures, mock services, and background tasks.
- Archive logs and diagnostics per access and retention policy.
- Remove only **test-owned** `BASE`/containers/databases, never any live Tomcat app.
- Confirm zero listening sockets or orphan Java processes remain.

Prevent failed integration runs from leaving stale processes that cause `BindException` on subsequent CI jobs.

## 11. Proving Context Deployment Succeeded

### 11.1. Milestones to Distinguish

~~~mermaid
flowchart TD
    A[Tomcat JVM process started] --> B[Connector bound]
    B --> C[Host finds WAR or Context descriptor]
    C --> D[WAR unpack / class scanning]
    D --> E[ServletContainerInitializer / listeners / filters initialized]
    E --> F[Context reports started]
    F --> G[HTTP readiness checks]
    G --> H[Business integration requests]
~~~

Milestones can interleave or run concurrently depending on Tomcat config. This flow shows **increasing levels of evidence**, not a strict sequential callback guarantee. "Connector bound" can succeed even when a Context fails; never stop verifying at step B.

### 11.2. Failures That Process Health Misses

- `web.xml` parse failure or Servlet API version mismatch.
- `ServletContainerInitializer` throws an exception or Filter/listener class is missing.
- Spring `ApplicationContext` fails while the JVM stays alive serving another Context.
- Missing JNDI `Resource` or wrong JDBC credentials.
- JSP compilation fails only when first requested.
- Wrong `Realm`/roles while public health still returns `200`.
- Incomplete WAR unpacking or unwritable filesystem.

### 11.3. Tomcat Has No Built-In App Readiness Endpoint

Tomcat does not create `/inventory/health/ready` automatically. With Spring Boot Actuator, the path may be `/actuator/health` or a configured readiness group. Pick **a real app-committed endpoint** with appropriate access controls.

Liveness should reflect whether the JVM/app process can continue operating, whereas readiness reflects eligibility to receive traffic. Do not fail liveness on temporary remote DB outages, or orchestrators will restart healthy nodes in a cascade.

### 11.4. Inspecting Deployment Logs

Inspect JULI logs in `CATALINA_BASE/logs`, stdout/stderr from `catalina.sh run`, or journal/container logs. Look for:

- Exact Tomcat and Java runtime versions in startup logs.
- `Host` deployer locating the intended WAR/path.
- Absence of deployment-specific `ERROR`/`SEVERE` root causes.
- Successful `ServletContextListener`, framework, JNDI, and Filter bootstrap.
- Live endpoint responses matching contracts; log lines alone never replace HTTP tests.

Never blindly fail every run simply because `"SEVERE"` appears in logs: deliberate negative tests or harmless third-party messages can log `SEVERE`, while silent failures may omit `SEVERE`. Combine Context state, exception capture, and targeted assertions.

### 11.5. Manager Text API and Privileges

On **test-only Tomcats** with Manager enabled and secured, `/manager/text/list` shows apps and states. Yet `"running:true"` still does not prove database or API contracts work. Never expose Manager publicly just for CI checks; prefer direct HTTP probes and secured internal JMX when Manager is unnecessary.

## 12. Servlets, Filters, and Listeners Must Be Tested from the Real WAR

### 12.1. Testing Exact `web.xml` and Annotation Discovery

For a WAR containing:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
          https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <display-name>Inventory</display-name>
    <session-config>
        <session-timeout>30</session-timeout>
    </session-config>
</web-app>
~~~

This is a valid Servlet 6.0 descriptor example, yet many apps rely on annotations or programmatic registration without `web.xml`. **Never inject a fake test `web.xml` that diverges from the production artifact.** Test the actual built WAR, including `ServletContainerInitializer`s, `web-fragment.xml`, and `metadata-complete` rules.

### 12.2. Testing Servlet Mapping and Context Path

| Request | Illustrative Expectation |
|---|---|
| `GET /inventory/api/items` | 200 with valid schema |
| `GET /inventory/api/items/unknown` | 404 per API contract |
| `GET /api/items` | 404 when app is mounted at `/inventory` |
| `POST /inventory/api/items` with valid JSON | 201/202 per contract |
| `POST` with wrong `Content-Type` | 400/415/422 per API contract |
| `TRACE`/unsupported methods | Handled per security/method policy |

Do not hardcode fixed Tomcat error HTML across every endpoint; frameworks map exceptions via `@ControllerAdvice` or `ErrorPage`. Test the **client-facing contract** rather than internal exception message strings.

### 12.3. Testing Filter Ordering and Dispatcher Types

Suppose requests traverse `SecurityFilter → CorrelationFilter → Servlet`. Test both success and error paths, verifying:

- Security Filters execute on all declared URLs and methods.
- Role checks return `401`/`403` cleanly without leaking data.
- Correlation IDs propagate into responses and logs per contract.
- Error dispatches follow intended mappings.
- Async dispatches configure `DispatcherType.ASYNC` and `asyncSupported` where needed.

Mocking `doFilter` in unit tests never proves Tomcat **registered** the Filter on the right mapping or `web.xml` version.

### 12.4. `ServletContextListener` and Startup Failures

`ServletContextListener`s open caches, initialize clients, or verify DB state. An exception in `contextInitialized` can abort the Context while the Tomcat JVM keeps running. Explicitly test:

- Happy path: resources ready, endpoints serve.
- Failed dependency: startup/readiness fails with a clear cause rather than falsely returning 200.
- Context stop/undeploy: schedulers, JDBC pools, HTTP clients, and `ThreadLocal` resources clean up.

### 12.5. Testing Servlet Initializers and Discovery

Frameworks like Spring bootstrap via `ServletContainerInitializer` or `WebApplicationInitializer`. A WAR on external Tomcat behaves differently from `main()` in embedded Boot. If JAR packaging, web fragments, or classpath isolation prevent initializer discovery, Tomcat starts yet APIs return 404. WAR deployment tests catch this via **real Servlet registration**.

### 12.6. Encodings and Edge-Case Paths

Test Unicode in paths, queries, and forms, percent-encoded slashes/backslashes, semicolon path parameters if relevant, `Content-Type` charsets, and path-traversal attempts. Exact behavior varies across Tomcat Connector versions and framework routing. Rather than merely asserting "rejected," confirm requests cannot bypass authorization or read files outside intended scope.

## 13. Meaningful HTTP Contract Assertions

### 13.1. Assert Status, Headers, Body, and Side Effects

| Element | What to Assert | Pitfall to Avoid |
|---|---|---|
| Status | 200/201/204/4xx/5xx per API | Treating every 200 as business success |
| `Content-Type` | `application/json`, charset | Failing on unimportant parameter/header order |
| JSON body | Fields, types, schema, error codes | Comparing raw JSON strings sensitive to whitespace |
| `Location` | Redirects match public origin/path | Leaking internal Tomcat URLs in redirects |
| `Set-Cookie` | `Secure`/`HttpOnly`/`Path`/`SameSite` if used | Asserting hardcoded raw `JSESSIONID` values |
| `Cache-Control` | `no-store` for sensitive responses | Assuming Tomcat sets this for every Servlet |
| Security headers | Headers owned by app/proxy | Testing at the wrong layer (localhost vs. ingress) |
| DB side effects | Accurate rows, transactions, idempotency | Asserting HTTP 200 alone |
| Logs / traces | Request ID and app errors | Logging `Authorization`, cookies, or secrets |

For async `202` APIs, verify job status/results afterward instead of assuming work finished. For `204` DELETEs, an empty body is part of the contract.

### 13.2. Mandatory Negative Cases

- Missing `Authorization` or session cookie.
- Authenticated user lacking resource permissions.
- Missing required body fields, malformed JSON, wrong `Content-Type`.
- Unsupported HTTP methods and nonexistent paths.
- Exceeding header, body, or parameter count limits.
- Oversized multipart files and filenames containing path traversal.
- Invalid Unicode or control characters.
- Client disconnects, timeouts/retries, and duplicate POSTs with side effects.

Never run unbounded fuzz payloads against shared CI or production. Bound test input sizes and rates so they never exhaust RAM/disk or cause DoS.

### 13.3. Test Error Contracts, Not Catalina Exception Text

Tomcat patches may tweak stack trace formatting or default error pages. For stable JSON error APIs, assert status, schema, and error code—never couple builds to internal exception strings outside the public contract unless specifically testing patch wording.

### 13.4. Send Real Requests Through the HTTP Connector

Java `HttpClient`, RestAssured, `curl`, or client SDKs all work well as long as **requests traverse the target Tomcat HTTP listener**. Calling Servlet methods directly with mock `HttpServletRequest`/`Response` skips request parsing, Context routing, Filter chains, session cookies, and Connector limits.

## 14. Classloaders and Binary Linkage: Top WAR Failure Causes

### 14.1. Where a Class Loads Governs Behavior

Tomcat separates container classloaders from each web application's classloader. Conceptually:

~~~text
JVM / Bootstrap classes
     |
System + Common classes (Tomcat shared / HOME/lib or BASE/lib)
     |
WebappClassLoader for /inventory
     |-- WEB-INF/classes
     |-- WEB-INF/lib/*.jar
~~~

This is a simplified educational diagram; exact delegation rules, container-reserved packages, shared/common loaders, and search order are detailed in the Tomcat Class Loader How-To. **Never assume** dropping a newer JAR into `WEB-INF/lib` overrides Tomcat's own Jakarta Servlet implementation.

### 14.2. Errors Whose Root Causes You Must Read

| Message | Possible Causes |
|---|---|
| `ClassNotFoundException` | Class absent from searched classloader or missing from packaging |
| `NoClassDefFoundError` | Missing runtime dependency/linkage or prior static init failure |
| `NoSuchMethodError` | Binary ABI version mismatch between compile time and runtime |
| `AbstractMethodError` | Incompatible interface/implementation versions |
| `ClassCastException` | Two classloaders loaded the same class name separately, or type mismatch |
| `UnsupportedClassVersionError` | Bytecode compiled for a newer Java than runtime |
| `LinkageError` | Duplicate/incompatible class definitions or loader constraint violation |
| `ExceptionInInitializerError` | Static initializer threw an exception (inspect underlying cause) |
| `ServiceConfigurationError` | Broken `ServiceLoader` provider, classpath, or service descriptor |

Never blindly fix class errors by copying JARs into `CATALINA_HOME/lib`. That breaks webapp isolation, can break sibling WARs, and complicates rollbacks. Determine whether each dependency belongs to the *container* or *WAR* and fix its scope.

### 14.3. JDBC Drivers and JNDI Are a Special Case

A `DataSource` managed by Tomcat's JNDI pool normally requires the JDBC driver in a classloader visible to Tomcat. Conversely, an app-managed `DataSource` loads its driver from `WEB-INF/lib`. Match production's ownership model; never drop the driver into both places assuming it is harmless.

### 14.4. Testing Dependency Drift

Using the same WAR hash, test against:

- Target Tomcat patch with production-managed shared libraries.
- A prior baseline when evaluating a patch upgrade.
- Exact target JDK build.

Inspect startup logs, endpoints/DB paths, and build dependency trees. If class scanning passes yet a rare code path loads an optional library lazily, ensure integration tests exercise that path—startup smoke alone does not load every class.

## 15. JNDI and Databases: Indispensable "WAR Works" Checks

### 15.1. Java Naming Context and `Resource`

A WAR may look up:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource dataSource = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/Inventory");
~~~

These are Java SE JNDI and `DataSource` APIs; **`javax.naming` and `javax.sql` remain the right package names** on Tomcat 10.1/Jakarta Servlet. Never rename them to `jakarta.naming` or `jakarta.sql`. Real code must handle `NamingException` and connection closing cleanly.

### 15.2. Resource Declarations Must Match Production

Example test-only Tomcat Context resource:

~~~xml
<Context>
    <Resource name="jdbc/Inventory"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://test-db:5432/inventory_test"
              username="inventory_test"
              password="INJECT_SECURELY"
              maxTotal="12"
              maxIdle="4"
              maxWaitMillis="3000" />
</Context>
~~~

**Reference layout only** for a Tomcat JDBC pool, not real credentials or copy-paste production tuning. Supported factory properties depend on the Tomcat pool module; check the active `DataSource` factory, driver visibility, and test DB reachability. Inject passwords securely rather than committing them to WARs or versioned configs.

### 15.3. Real Database vs. Fake Database

| Test Goal | Appropriate Choice |
|---|---|
| HTTP/Filter routing without SQL | Fake repository |
| Migrations, SQL types, locks, unique constraints | Real staging/container DB engine |
| Tomcat JNDI `Resource` wiring | Real Context descriptor + test `DataSource` |
| Unreachable DB fault handling | Stubbed fault / severed connection on test-only DB |
| SQL performance under load | Dedicated performance environment |

If production runs PostgreSQL, H2 cannot reproduce JSONB, locking, collations, sequence semantics, query planners, or transaction isolation. H2 tests help locally yet never prove PostgreSQL integration.

### 15.4. Essential Test Cases

- Does `java:comp/env/jdbc/Inventory` match the declared resource name?
- Can Tomcat load the real JDBC driver?
- Does the pool open connections, authenticate cleanly, and avoid connection leaks across requests?
- Do migrations run cleanly to the right schema version?
- Do foreign keys, unique constraints, and transactions behave as expected?
- Do query timeouts, pool exhaustion, and retries map cleanly to the error contract?
- Does shutdown/undeploy close the pool cleanly per ownership lifecycle?

**An API health endpoint returning 200 before opening any DB connection** produces false deployment passes. When the DB is essential, readiness should check it without causing overload, alongside a real transactional integration request.

### 15.5. WAR Deployment Differs from Spring Boot Injection

If production WARs use Tomcat JNDI container resources while unit/Boot tests auto-configure a `DataSource` via `application.properties`, tests are exercising two different wiring paths. Release gates must run **at least one test through real JNDI**—or explicitly document that production does not use JNDI.

## 16. Sessions, Cookies, and State Correctness

### 16.1. Sessions Across Multiple Requests

When an app uses `HttpSession`, tests must replay cookies across calls:

~~~bash
# Cookie jar for controlled test environments only.
curl --silent --show-error \
  --cookie-jar ./inventory-cookies.txt \
  http://127.0.0.1:18080/inventory/test/session-counter

curl --silent --show-error \
  --cookie ./inventory-cookies.txt \
  http://127.0.0.1:18080/inventory/test/session-counter
~~~

`/test/session-counter` is an illustrative **staging-only fixture**, never to be shipped unintentionally in production WARs. Cookie jars hold `JSESSIONID` credentials; restrict permissions, delete after tests, and never publish them in CI artifacts.

### 16.2. Assertions to Include

- Client A preserves session state across requests; Client B with a separate cookie jar sees isolated state.
- Session timeout and `invalidate()` enforce policy.
- Login rotates session ID (`changeSessionId`) against fixation if required.
- Cookie `Path` matches `/inventory`, and `Secure`/`HttpOnly`/`SameSite` match HTTPS/security policy.
- Logout prevents old session tokens from retaining access when required.
- Session attributes survive node failover if production uses replication or an external session store.

A WAR test on **one** Tomcat instance proves local sessions only—never `DeltaManager`/`BackupManager` replication or LB sticky affinity.

### 16.3. Rolling Deployment Failures

WAR v1 stores a `Serializable` session DTO; WAR v2 changes `serialVersionUID`, package, field types, or semantics. When both run side by side, failover can hit `InvalidClassException` or silent data corruption. Single-WAR/single-node tests miss this completely.

For parallel deployment or rolling upgrades, test **v1→v2 and v2→v1**, covering logout, cart, auth, and expiration. Never test only brand-new logins on v2 and assume existing sessions are safe.

### 16.4. Concurrent Requests and Lost Updates

Two concurrent requests in the same session can read the same cart state and overwrite each other even on one JVM. `HttpSession` is not a transactional database. Checkout, inventory, and payments need authoritative DB transactions, optimistic locking, and idempotency keys rather than relying on session replication to merge conflicts.

## 17. JSP, JSTL, TLDs, and Commonly Overlooked Parts

### 17.1. JSPs Usually Compile on First Request

A WAR full of JSPs can deploy cleanly and only trigger Jasper compilation on `GET /inventory/views/report.jsp`. Missing tag libraries, bad imports, or incompatible EL syntax surface only then.

Minimum tests:

- Critical JSP entry points return 2xx and render cleanly.
- JSTL and TLD tags scan and load from expected JARs.
- EL evaluation, escaping, and Unicode render without errors.
- JSP source code is never exposed as static text due to broken mappings.
- JSP `work` directory is writable under production-like permissions.

Pure REST JSON apps without JSPs can skip JSP suites. For legacy JSP apps, testing only JSON endpoints leaves the view tier completely unverified.

### 17.2. JAR/TLD Scanning and Startup Time

Tomcat's `JarScanner` handles pluggability and TLD discovery; patch or library changes can alter startup time or discovered providers. On Tomcat patch upgrades, watch scanned JAR counts, startup warnings, SCIs, and JSP rendering. Never blindly exclude JARs in `JarScanFilter` if they contain required providers or taglibs.

### 17.3. Static Resources and `WEB-INF`

Verify CSS/JS/assets return proper `Content-Type` and cache headers while `WEB-INF` files cannot be fetched via URL. Minimal `addContext` tests often miss `DefaultServlet` and security rules from `default web.xml`; real WAR tests with matching Host/defaults catch them.

### 17.4. WebSocket Endpoints

If the WAR exposes Jakarta WebSocket endpoints:

- Target Tomcat includes the matching WebSocket implementation.
- Endpoint discovery succeeds on WAR deploy.
- HTTP Upgrade handshake enforces subprotocol, Origin, and auth rules.
- Text/binary frames, close codes, and cleanup work properly.
- Behind proxies, test Upgrade headers and proxy idle timeouts.

HTTP 200 on the homepage never proves WebSocket endpoints registered.

### 17.5. Async Servlets and SSE

Test `asyncSupported`, `DispatcherType.ASYNC`, `AsyncContext.complete`, timeout/error callbacks, and client aborts/cancellations. For long-lived SSE streams, read bounded events and close the connection rather than waiting forever with `BodyHandlers.ofString`.

## 18. Authentication, Authorization, and Proxy Boundaries

### 18.1. Auth Scenarios to Test

| Scenario | Expected Contract Outcome |
|---|---|
| Public endpoint, anonymous | Served normally |
| Private endpoint, anonymous | 401 or login redirect |
| Authenticated user, missing role | 403 |
| Authenticated user, authorized role | 2xx with authorized data only |
| Expired session | Old privileges rejected |
| Logout and cookie replay | Rejected per policy |
| Missing/invalid CSRF on state mutation | Blocked when session + CSRF protection apply |
| Spoofed HTTP headers | Cannot bypass trusted proxy or auth rules |

Do not hardcode 401/403 when FORM auth uses redirects, yet explicitly assert the security contract on **the real deployment path**. Checking only admin login 200 misses insecure direct object references where User A reads User B's orders.

### 18.2. `web.xml` Security Constraints

Container-managed auth relies on `<security-constraint>`, `<login-config>`, `<security-role>`, and `Realm`. Test exact URL, HTTP method, and role constraints on the target branch—watching for uncovered HTTP methods, empty `<auth-constraint>`, and `CONFIDENTIAL` transport rules. Never assume static assets or alternate HTTP methods are protected just because private `GET` endpoints were tested.

### 18.3. Reverse Proxy TLS Termination

When production terminates TLS at Nginx/HAProxy/Ingress while Tomcat receives internal HTTP:

~~~text
Browser --HTTPS--> Reverse proxy --HTTP--> Tomcat /inventory
~~~

Tomcat needs trusted proxy awareness (`RemoteIpValve` or framework forwarded headers) to resolve Host, scheme, and client IP for redirects, absolute URLs, and `Secure` cookies. Local HTTP tests without a proxy pass even when production redirects to `http://internal:8080` or drops `Secure`.

Separate two gates:

- **WAR/target Tomcat gate:** HTTP behavior directly against the target Tomcat Connector.
- **Proxy/TLS gate:** Client requests traversing proxy/TLS with real certificate and forwarded-header policies.

### 18.4. Header Parsing, Path Normalization, and Security Regressions

When upgrading Tomcat patches, add regression tests from recent migration notes and security advisories:

- Encoded path separators and normalization.
- Oversized headers, invalid `Transfer-Encoding`, and framing boundaries in controlled tests.
- Cookie parsing and `SameSite`/`Partitioned` attributes if used.
- HTTP method constraints and `TRACE` policy.
- Request-smuggling boundaries across reverse proxies.

Run security/fuzz checks strictly in isolated labs; never direct hazardous traffic at production or unauthorized external services.

## 19. Maven Failsafe: Running WAR Tests After Packaging

### 19.1. Why WAR Tests Must Not Run in `compile` or `test`

Maven builds WARs during **`package`**. Unit tests (Surefire) run during `test`, **before** `package`, so any test opening `target/inventory.war` in `test` either fails to find it or silently reads a stale WAR from an earlier build—worse, passing against stale code instead of the current commit.

Run WAR integration tests in `integration-test`/`verify`, or build the artifact first and pass its exact digest to a downstream test pipeline. Never pick up an arbitrary stale file from `target/`.

### 19.2. Sample Maven Failsafe Configuration

POM excerpt for `<packaging>war</packaging>`:

~~~xml
<packaging>war</packaging>

<build>
    <finalName>inventory</finalName>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>3.6.1</version>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
                <systemPropertyVariables>
                    <warUnderTest>target/inventory.war</warUnderTest>
                    <tomcatTargetVersion>10.1.62</tomcatTargetVersion>
                    <tomcatTargetImage>tomcat:10.1.62-jdk17-temurin</tomcatTargetImage>
                </systemPropertyVariables>
            </configuration>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

**The version, image tag, and path above illustrate one Tomcat 10.1.x target, not permanent recommendations.** Mutable tags change over time, and production CI should pin approved image digests matching the exact target runtime—never keep a vulnerable older patch just because an example showed it. Real POMs also include JUnit Jupiter, Testcontainers, Maven WAR Plugin, and project dependency management.

Check inherited includes/excludes so `*IT` classes are actually discovered. `failIfNoTests=true` catches silent empty suites; never pass `skipITs` or `maven.test.skip` on release gates without explicit approval.

### 19.3. Running the Full Maven Lifecycle

~~~bash
mvn --batch-mode --no-transfer-progress clean verify
~~~

Normally `package` runs before `integration-test`, `post-integration-test` handles teardown, and `verify` fails the build on errors. Stopping at `mvn integration-test` **skips** `verify` checks and can bypass `post-integration-test` cleanup.

Never treat a build as PASS if 0 tests executed, suites were skipped, or tests silently fell back to `MockMvc` instead of booting target Tomcat.

### 19.4. Separating Unit and Integration Test Names

Common convention:

~~~text
src/test/java/.../InventoryServiceTest.java   -> unit, Surefire
src/test/java/.../WarOnTargetTomcatIT.java     -> integration, Failsafe
~~~

This is a convention, not a hard law. Verify actual plugin includes/excludes and JUnit platform discovery in CI test reports.

### 19.5. Using Gradle

Gradle does not auto-create an `integrationTest` task solely from an `IT` suffix. Configure a test source set or the JVM Test Suite Plugin per your Gradle version, ensuring the WAR packaging task runs before integration tests and passes the exact WAR path to the test JVM. Avoid assuming `test` opens the newly packaged WAR without explicit task wiring.

### 19.6. Build Reproducibility and Dependencies

- Pin plugin and dependency versions per policy.
- Forbid unpinned `SNAPSHOT` or floating artifacts in release builds.
- Use approved repositories with provenance and vulnerability scanning.
- Build and checksum the WAR once, then promote that exact artifact.
- If WARs are signed, verify signatures and trust chains per policy.
- Archive build JDK/Maven versions separately from test runtime JDK/Tomcat versions.

Remember that **differing WAR checksums do not always mean source changed** when builds embed timestamps; yet promotion gates must treat distinct bytes as distinct artifacts requiring re-testing or deterministic-build verification.

## 20. JUnit + Testcontainers Example: Real WAR on Tomcat 10.1.x

This adaptable Java 17 / JUnit Jupiter skeleton uses Testcontainers `GenericContainer` to launch an official Tomcat image and copy the **packaged WAR** into `appBase`. It exercises real HTTP through Tomcat without mocking Servlets.

### 20.1. Preconditions

- Docker or compatible container runtime available and permitted in CI.
- `target/inventory.war` built in `package` as the exact release artifact.
- WAR implements a real readiness endpoint at `/inventory/health/ready` returning HTTP 200 once ready.
- Chosen Tomcat image matches target minor branch, exact patch, and JDK.
- Test classpath contains JUnit Jupiter, `org.testcontainers:junit-jupiter`, core Testcontainers, and required deps.
- No external JNDI/Realm needed for this minimal fixture; mount configs/resources or use a fuller fixture if production relies on them.

### 20.2. Sample JUnit Test

~~~java
package com.example.inventory.it;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.utility.MountableFile;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
final class WarOnTargetTomcatIT {
    private static final String EXPECTED_VERSION =
            System.getProperty("tomcatTargetVersion");
    private static final String TARGET_IMAGE =
            System.getProperty("tomcatTargetImage");
    private static final Path WAR = Path.of(
            System.getProperty("warUnderTest"))
            .toAbsolutePath();

    @Container
    static GenericContainer<?> tomcat = new GenericContainer<>(
            DockerImageName.parse(TARGET_IMAGE))
            .withCopyFileToContainer(
                    MountableFile.forHostPath(WAR),
                    "/usr/local/tomcat/webapps/inventory.war")
            .withExposedPorts(8080)
            .waitingFor(Wait.forHttp("/inventory/health/ready")
                    .forPort(8080)
                    .forStatusCode(200)
                    .withStartupTimeout(Duration.ofSeconds(120)));

    @Test
    void usesTargetTomcatVersion() throws Exception {
        org.testcontainers.containers.Container.ExecResult version =
                tomcat.execInContainer(
                "/usr/local/tomcat/bin/catalina.sh", "version");
        assertEquals(0, version.getExitCode());
        String output = version.getStdout() + version.getStderr();
        assertTrue(output.contains("Apache Tomcat/" + EXPECTED_VERSION),
                "Tomcat runtime does not match target version");
    }

    @Test
    void warReallyServesHttpOnTargetTomcat() throws Exception {
        String origin = "http://" + tomcat.getHost()
                + ":" + tomcat.getMappedPort(8080);
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();
        HttpRequest request = HttpRequest.newBuilder(
                        URI.create(origin + "/inventory/health/ready"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();
        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());
        assertEquals(200, response.statusCode());
    }
}
~~~

**Implementation note:** `org.testcontainers.containers.Container` (interface containing `ExecResult`) collides by simple name with the `@Container` annotation from `org.testcontainers.junit.jupiter`. The example uses the fully qualified name for `ExecResult` to prevent import clashes. Compile and run against your project's pinned Testcontainers/JUnit versions; this document provides an illustrative template rather than claiming live execution output.

### 20.3. Expand Beyond Minimal Smoke

This snippet verifies exact Tomcat version and readiness HTTP 200, which **does not** prove all API contracts. Add calls against key endpoints checking JSON schemas, role restrictions, state changes, database rows, and logs.

Example endpoint check under the Context path:

~~~java
HttpRequest request = HttpRequest.newBuilder(
        URI.create(origin + "/inventory/api/items/unknown"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
assertEquals(404, response.statusCode());
~~~

This snippet sits inside a test method where `origin` and `client` exist and **assumes** the API specifies 404 for unknown items. Never treat that as a universal assertion for every framework.

### 20.4. Guaranteeing the Exact WAR Is Used

The WAR passed to Testcontainers must come from the current pipeline's packaging step. If the WAR path is missing, the test **must fail** instead of falling back to another WAR. Validate `exists`/`isRegularFile` before booting the container and log the SHA-256 into the report. Promote only that exact WAR afterward.

In remote container runtimes or Docker-in-Docker, `MountableFile.forHostPath` reads from the **test runner's accessible filesystem** and Testcontainers copies it in; the destination path inside the container must match the image's `appBase`. If a custom image relocates `CATALINA_BASE`, `/usr/local/tomcat/webapps` may differ—match the image contract and verify Context paths.

### 20.5. Why Pin Image Digests?

`tomcat:10.1.62-jdk17-temurin` names a version yet does not guarantee immutable bytes. Registries can re-tag images; preserve release-gate integrity by recording and pinning approved image digests in CI. Still run `catalina.sh version`, while remembering it does not verify OS/native libraries if the image digest changed.

### 20.6. Startup Waiting and Diagnostics

`Wait.forHttp` against readiness with a startup timeout avoids infinite waits. If the Context fails, preserve logs for triage. CI runners can capture `tomcat.getLogs()` or attach a log consumer on failure while scrubbing secrets and capping log sizes. Never write raw environments or `JSESSIONID` into reports.

### 20.7. Never Mistake a Default Container Image for Full Production

A stock official Tomcat image lacks production `server.xml`, JNDI Resources, `SSLHostConfig`, users, `Realm`, `Common/lib` JARs, `systemd` flags, and filesystem permissions. Where those matter, build a **test runtime image/config** from approved configuration with test-only secrets and verify parity. A default-image WAR test is a strong packaging gate, provided parity gaps are explicitly documented.

## 21. Testing Patch Upgrades Within the Same Branch

A solid release-gate strategy separates two independent axes of change:

1. **New WAR, unchanged Tomcat:** Verify new application/packaging against the exact production runtime.
2. **New Tomcat patch, unchanged WAR:** Verify runtime compatibility and regressions against the running WAR.

When both change together, test **the new artifact + new runtime pair** and verify rollback paths. Never cite a pass with an old WAR or old Tomcat as proof the new pair works.

### 21.1. Four-Combination Matrix

| WAR | Runtime | Question Answered |
|---|---|---|
| `W_old` | `T_old` | Current baseline |
| `W_new` | `T_old` | Is the new WAR compatible with the current runtime? |
| `W_old` | `T_new` | Does the new runtime patch break the current WAR? |
| `W_new` | `T_new` | Does the candidate release pair work together? |

`T_old` and `T_new` **must be concrete pinned builds**, e.g., an older and newer patch on 10.1.x. Testing only `W_new`/`T_new` leaves you blind if rollback to `W_old`/`T_old` is needed after DB/session schema changes.

### 21.2. Backwards Compatibility Across Patches

The 10.1.x branch generally preserves spec compatibility, yet patches still fix non-compliant behavior or tighten security defaults. Therefore:

- Read changelogs, migration notes, and security advisories for **the exact target patch**.
- Run regression tests covering parsers, cookies, static resources, JSPs, sessions, and TLS.
- Verify exact JDK builds and native dependencies per target.
- Do not skip deprecated APIs/metadata behavior assuming a patch fixes only a CVE.

**Compatibility is a hypothesis to test, not a promise that non-standard configs keep working forever.**

### 21.3. When the Target Branch Changes

Upgrading Tomcat 9.0 → 10.1 or 10.1 → 11.0 crosses major/minor boundaries with new Servlet and Java requirements. Expand tests to API namespaces/removed methods, JSP/EL/WebSocket APIs, minimum JDK, XML descriptors, classloader/Realm configs, and framework versions. **Tests from the old branch never suffice** for a new branch migration.

Tomcat migration guides recommend against copying old major-version configs verbatim into new major versions; start from the new version's default config and port reviewed customizations. Even within same-branch patch upgrades, review changed defaults and security behavior.

### 21.4. Patch Upgrades Carry Independent Security Decisions

Never pin an outdated vulnerable patch merely because the WAR once passed there. When security fixes ship, select a compliant target patch and verify compatibility/rollout. If tests fail, root-cause and fix the app/config rather than holding off security patches indefinitely to keep CI green.

### 21.5. Watch Out for Non-Tomcat Variables

If `T_new` uses JDK 21 while `T_old` used JDK 17, a test delta **cannot** be blamed solely on the Tomcat patch. To isolate cleanly:

- Keep WAR, JDK, OS, and config fixed while changing only the Tomcat patch.
- Test the new JDK in a separate controlled step if also planned.
- Record image digests and base image package changes.

Where variables cannot all be held constant, document the differences and assess risk rather than making unsupported causal claims.

## 22. Feature-Driven Release Gate Matrix for WARs

Focus tests on features the application **actually uses** rather than running a broad yet shallow checklist.

| Feature | Target WAR / Tomcat Test | PASS Evidence |
|---|---|---|
| WAR packaging | Checksum and archive integrity | SHA-256, manifest, archive checks |
| Servlet startup | WAR deploys to right Context | Context state + app readiness |
| URL mapping | GET/POST on real API paths | Status, schema, side effects |
| Filter chain | Auth, error, async dispatches | Roles, ordering, headers |
| Servlet listeners | Startup and shutdown lifecycles | Resources ready, clean teardown |
| Security constraints | `BASIC`/`FORM`/`CLIENT-CERT` if used | 401/403/redirect and access tests |
| `HttpSession` | Cookies, `Path`, timeouts, invalidation | State continuity across requests |
| JSP / JSTL | View and taglib rendering | Jasper compilation and expected HTML |
| Static resources | JS/CSS/assets, `WEB-INF` isolation | `Content-Type`, cache headers, security |
| JSON / form encoding | Unicode and malformed inputs | Accurate parsing and error contracts |
| Multipart uploads | Small/large files, temp cleanup | Quotas and proper responses |
| Async / SSE | Completion, timeout, disconnect | No hangs or leaked threads |
| WebSockets | Upgrade, frames, close | Handshake and protocol contract |
| JNDI `DataSource` | Lookup, borrow, query | DB transactions and cleanup |
| Spring context | Bootstrapping external WAR | Controllers and Filters initialized |
| TLS / HTTP/2 | If Connector serves TLS directly | Negotiated protocol and cert validation |
| Proxy headers | If behind reverse proxy | Trusted source, scheme, redirects |
| Session failover | If multi-node | RPO/RTO and session continuity |
| Observability | JULI/access logs/JMX/metrics | Telemetry arrives without leaking secrets |
| Classloader lifecycle | Reload/redeploy if required | No retained old loaders or threads |

### 22.1. Minimum Gate vs. Comprehensive Gate

**Minimum gate** for a simple REST WAR: verified artifact hash and runtime version, Context ready, one public endpoint, one authenticated endpoint, one unauthorized/forbidden case, DB query if needed, HTTP error contract, and error-free startup logs.

**Comprehensive gate** for legacy apps using JSP, JNDI, and container-managed auth: add Jasper/TLD scanning, JNDI/`Realm`/roles, session cookies, Context descriptors, resource permissions, and undeploy cleanup—plus proxy/TLS or cluster topology tests where applicable.

### 22.2. Prioritize by Risk Rather Than Raw Test Count

10,000 unit assertions can miss a `javax.*` filter preventing a WAR from loading on Tomcat 10.1. One failing deployment integration test exercising the real boundary is worth more. Ask: "What bugs appear only when running *this* WAR on *this* runtime?" and target that boundary.

### 22.3. Avoid Brittle Assertions

- Never assert patch-dependent stack trace text unless part of a public contract.
- Never assert literal `JSESSIONID` values or JSON key ordering.
- Never rely on fixed scheduler delays.
- Never treat HTTP 200 on Tomcat `ROOT` as proof `/inventory` is ready.
- Never infer exact Tomcat version from `User-Agent` or `Server` headers.
- Never accept empty passes from skipped tests or fallback local servers.

## 23. CI/CD Release Pipeline and Artifact Promotion

### 23.1. Recommended Flow

~~~mermaid
flowchart TD
    S[Source revision] --> U[Unit and static tests]
    U --> P[Package WAR]
    P --> H[Record WAR SHA-256 and SBOM]
    H --> V[Select approved Tomcat exact patch/JDK]
    V --> C[Create isolated Tomcat runtime]
    C --> D[Deploy exact WAR]
    D --> R[Readiness and HTTP contract tests]
    R --> J[JNDI/DB/auth/proxy tests as needed]
    J --> G{All required gates pass?}
    G -->|No| F[Reject release and keep evidence]
    G -->|Yes| A[Promote exact WAR digest]
    A --> O[Staging canary / production rollout]
    O --> M[Monitor SLO and rollback thresholds]
~~~

### 23.2. Never Rebuild After Testing

If a pipeline tests WAR A and then reruns `mvn package` to build WAR B for production, either prove B matches A's digest or retest B. Non-deterministic build plugins produce different outputs from the same commit. Strong promotion pipelines carry one **immutable artifact reference + checksum** through staging to production.

### 23.3. Minimum Release Evidence

~~~text
release-id             = inventory-2026-11-RC
source-revision        = COMMIT_ID
war-sha256             = SHA256_FROM_BUILD
tomcat-line            = 10.1.x
tomcat-exact-build     = PATCH_FROM_RUNTIME
tomcat-image-digest    = APPROVED_DIGEST
jdk-version            = EXACT_JDK_BUILD
test-suite-id          = WAR_TARGET_IT_SUITE
test-count             = POSITIVE_NONZERO
test-failures          = 0
deployment-context     = /inventory
readiness-result       = PASS
security-contract      = PASS
database-contract      = PASS_OR_NOT_APPLICABLE
release-decision       = PASS_OR_BLOCK
~~~

All fields are **illustrative metadata**, not live records. For `NOT_APPLICABLE`, record justification; never mark PASS for an unexecuted check.

### 23.4. Actively Prevent Skipped Tests

Verify:

- Failsafe reports include expected test classes with `test count > 0`.
- `skipITs`, `maven.test.skip`, and `skipTests` are off in release profiles.
- Missing Docker/Testcontainers daemons do not silently skip integration suites.
- Endpoint tests never silently fall back to an already-running local dev server.
- Target image version assertions actually execute.
- Mocked JNDI never substitutes when the release contract requires container JNDI.

If container runtimes are unavailable, the pipeline must **FAIL explicitly** or route to an approved equivalent runner—never mark green.

### 23.5. Debug Artifacts and Retention

Preserve on failure: deployment logs, Catalina/JULI errors, Failsafe XML reports, WAR hash, Tomcat/JDK versions, HTTP response summaries, controlled thread dumps if needed, and container exit codes. Strip raw cookies, passwords, JWTs, PII-bearing heap dumps, and unredacted environments. Where heap dumps/JFR are saved, enforce encryption, strict access controls, and short retention.

### 23.6. Classify Failures to Cut Mean Time to Fix

| Gate Failure Type | Example | Owning Team |
|---|---|---|
| Artifact | Corrupt or missing WAR | Build / dependency team |
| Version | Wrong JDK or Tomcat build | Platform / release pipeline |
| Startup | Context fails, missing class | App / runtime integration |
| Security | Anonymous access to private route | App / security |
| Database | JNDI, SQL, or migration failure | Data / platform / app |
| Proxy / TLS | Broken cookies or redirects | Networking / platform |
| Performance | p99 or heap exceeds baseline | Performance / SRE |
| CI harness | Port clash or Docker unavailable | Test infrastructure |

Distinguish **harness failures** from **application failures**; both block release until resolved with evidence. Never label an uninvestigated failure "infra flaky" to bypass a security gate.

## 24. Performance, Memory, and Resources in WAR Tests

### 24.1. Running Does Not Mean Handling Production Load

An API passing 10 requests on a CI runner can stall in production on `maxThreads`/`maxConnections`, DB pools, GC, direct buffers, Servlet async queues, or bloated `HttpSession`s. Include a risk-based **smoke/performance baseline**, without mistaking CI runner throughput for production hardware capacity.

Metrics to capture:

- Context startup time and time to readiness.
- HTTP p50/p95/p99 by endpoint category (reads, writes, uploads).
- Error rates, timeouts, and thread pool saturation.
- Heap used/after-GC, allocation rate, GC pauses, and process RSS.
- Live threads/FDs, DB pool active/queued waits.
- Session count/size, multipart temp disk usage, and log volume.
- CPU throttling and GC behavior under container limits vs. VMs.

### 24.2. Controlled Warm-Up and Benchmarking

JIT compilation, DB caches, classloading, and JSP compilation make early requests differ from steady state. When comparing Tomcat patches:

1. Boot with pinned WAR, config, and JDK.
2. Run sufficient warm-up while separately recording cold-path startup figures.
3. Drive realistic endpoint and payload mixes.
4. Compare percentiles and error rates against baseline—never averages alone.
5. Repeat runs to filter environmental noise.

Never run heavy load on shared CI agents where sibling jobs suffer. Use dedicated environments recording exact CPU, memory, and network topology.

### 24.3. Redeploy Loops and Classloader Leaks

During WAR undeploy/redeploy, Tomcat can fail to garbage-collect the old `WebappClassLoader` if the app left `ThreadLocal`s, schedulers, HTTP clients, JDBC drivers, or logging handlers dangling. Patch-upgrade gates requiring hot redeploy should run a bounded lifecycle test:

~~~text
Deploy WAR v1 -> warm-up -> collect baseline class count/metaspace
Undeploy       -> verify Context stop, app executors closed
Redeploy WAR   -> verify new requests and classloader activity
Repeat bounded times -> observe after-GC trends and live classloaders
~~~

Do not cry leak solely because *reserved* Metaspace did not shrink after one redeploy. Track loaded/unloaded class counts, committed/used Metaspace, live classloaders, and GC roots. Bound the loop and never intentionally crash production JVMs with OOM.

### 24.4. Cost of WAR Unpacking, `work`, and `temp`

Large WARs create disk/I/O spikes when `unpackWARs="true"`; compiled JSPs and multipart buffers can fill tight container volumes. Monitor disk usage, file counts, startup times, and permissions. Testing with `unpackWARs="false"` when production uses `true` misses write-permission and disk-quota failures.

### 24.5. Performance Across Tomcat Patches and JDKs

Patches altering request parsing or security checks can shift latency or error rates. Compare `T_old` vs. `T_new` with WAR, JDK, OS, and config held fixed before attributing changes to Tomcat. When JDK also changes, isolate it on its own axis.

### 24.6. Never Turn JUnit Tests into Unbounded Stress Tests

JUnit integration tests should stay fast, deterministic, and hard-timeout-bounded. Looping until the kernel OOMKills the container hides logs and obscures failures. Reserve stress, soak, and fault-injection suites for dedicated environments with quotas, monitoring, and rollbacks.

## 25. Bounded Failure Scenarios to Exercise

### 25.1. Context Startup Failure

In a test-only fixture, intentionally break a dependency such as a JNDI name. Verify:

- Tomcat reports startup failure or readiness returns false.
- No traffic routes to the unready Context.
- Root cause appears in logs without leaking credentials.
- Restoring config allows clean redeploy and cleanup.

Never break production or shared staging databases to simulate faults.

### 25.2. Request Timeouts

Stub a slow downstream API with bounded delay and verify:

- HTTP clients/apps enforce real timeouts.
- Error contracts return 503/504/5xx per policy without hanging forever.
- Threads, connections, and async tasks clean up.
- Retries do not cause duplicate side effects or retry storms.

Where timeouts fire at the Tomcat Connector rather than the framework, test status/body at that boundary and document which layer owns the timeout.

### 25.3. Client Disconnects Mid-Response

Streaming and download endpoints must close `InputStream`s, file handles, and async contexts when clients abort. Test by closing the HTTP socket mid-stream on a small dummy file. Never blast gigabytes or thousands of sockets into shared hosts.

### 25.4. Over-Limit Requests

Test parameter counts, HTTP header sizes, multipart file/request sizes, and JSON depth/payload caps across proxy, Connector, Servlet multipart, and app layers. Ensure limits reject safely without OOME, DoS, or exceeding temp disk quotas.

Tomcat Connector's `maxPostSize` **is not** a universal cap on all request bodies: it primarily governs form-parameter parsing per configuration. Never test one large multipart upload and assume JSON body caps are covered.

### 25.5. Session Invalidation and ID Rotation

Log in, rotate session ID, log out, and replay the old cookie using test-only users. In clusters, test replication lag and cross-node revocation separately. Never dump raw `JSESSIONID` values in CI logs or share them outside authorized teams.

### 25.6. Cross-Version WAR Deployment

Test `W_old→W_new` across class/schema compatibility, session DTOs, DB migrations, and rollbacks. When production uses canary nodes, test mixed-version traffic as deployed. `W_new` starting cleanly alone does not prove warm user sessions survive.

### 25.7. Full Disk or Wrong File Permissions

Only in an isolated fixture, configure tight test volume quotas or restricted permissions to verify graceful error handling and logging for `work`/`temp`/`logs`. Never fill a shared CI host or production disk; use isolated quotas.

### 25.8. Tomcat Shutdown

Verify `ContextDestroyed` callbacks, `DataSource`s, executors, scheduled jobs, WebSockets, and file handles close cleanly. If non-daemon threads keep the JVM alive past shutdown, teardown should fail loudly with diagnostics rather than masking leaks with silent `kill -9`.

## 26. Practical Exercise: Release Candidate WAR on Target Tomcat

Deployable in an isolated staging/CI lab using authorized Tomcat instances, container images/registries, test DBs, and synthetic data. **Never replace production WARs** or send test traffic against real user accounts.

### 26.1. Preparation

Illustrative Inventory system:

~~~text
Release candidate: Inventory WAR build RC-17
Target Tomcat: 10.1.x, exact organization-approved patch
Target JDK: 17.x, organization-approved vendor
Deployment: /inventory on Tomcat distribution
Critical endpoints:
  GET  /inventory/health/ready
  GET  /inventory/api/items
  POST /inventory/api/items
Dependencies:
  JNDI jdbc/Inventory -> PostgreSQL test
Security:
  GET /inventory/admin/reports restricted to REPORTER/ADMIN
~~~

All endpoints, roles, and versions are **fictional exercise values**, not an existing live service.

### 26.2. Step 1 — Lock Inputs

Record source SHA, WAR SHA-256, Tomcat binary/image digest, JDK version, and config fingerprint. Generate a test run ID. Ensure no concurrent job mutates the WAR mid-test; if storage is not immutable, compare hashes before and after.

### 26.3. Step 2 — Inspect Packaging

- WAR exists, archive is valid, and checksum matches the artifact store.
- `META-INF`/`WEB-INF` layout fits the application.
- No stray `javax` Servlet API JARs inside a Jakarta-target WAR.
- No unintentional duplicate logging or JDBC drivers.
- Bytecode target matches JDK 17.
- Context path and deployment descriptors match.

**PASS:** Valid metadata and uncorrupted artifact; not yet proof the app works.

### 26.4. Step 3 — Provision Target Runtime

Provision exact Tomcat 10.1.x patch + JDK 17 in an isolated `BASE` or digest-pinned image. Apply approved test `Host`/`Connector`/`Context`/`JNDI`/`Realm` config. Enforce permissions and memory/disk caps; never expose admin ports publicly.

**PASS:** Tomcat/JDK versions match target, config parses cleanly, server instance is isolated.

### 26.5. Step 4 — Deploy the Locked WAR

Stage the WAR into controlled `appBase`/deploy path, boot Tomcat, and wait for Context `/inventory` within deadline. On failure, retain Catalina/`Host` deployment logs and abort. Never swap in a rebuilt WAR mid-run while keeping the old release record.

**PASS:** Context starts cleanly and readiness meets contract.

### 26.6. Step 5 — Exercise HTTP/Servlet Contracts

| Request | Lab Expectation |
|---|---|
| `GET /inventory/health/ready` | 200 when Context and essential DB are ready |
| `GET /inventory/api/items` | 200 with expected JSON array/object schema |
| Valid `POST /inventory/api/items` | 201 and matching DB row |
| `POST` invalid JSON | 400 per app error schema |
| Anonymous `GET /inventory/admin/reports` | 401/redirect per auth contract |
| Regular user `GET` reports | 403 |
| `REPORTER` `GET` reports | 2xx with no unauthorized data leakage |
| `GET /inventory/unknown` | 404 |

Statuses above are **lab contract expectations**; adapt assertions to your real API. Never send test POSTs to a production DB.

### 26.7. Step 6 — Test Deployment Lifecycle

Stop the test Tomcat/Context and verify threads, pools, and resources clean up. For JSP or session-based apps, warm-render critical JSPs and verify cookie persistence. If pipelines use hot deploy or parallel deployment, test version switching across the real topology.

### 26.8. Step 7 — Run Patch Comparison

When upgrading Tomcat patches, hold WAR SHA and JDK/config fixed while deploying onto `T_old` and `T_new` in parallel isolated environments. Run identical suites and compare status codes, schemas, security, latency, and startup logs. On failure, capture evidence separating Tomcat behavioral changes from config drift.

### 26.9. Step 8 — Release Decision

PASS criteria:

- Zero required tests skipped; `tests executed > 0`.
- WAR hash unchanged; Tomcat/JDK match exact target versions.
- Application readiness passed without severe deployment exceptions.
- Critical security, DB, and HTTP tests passed.
- Baseline logs/metrics captured; resources cleaned up cleanly.
- Zero unapproved regressions relative to baseline.

If Docker, DBs, or test credentials are unavailable, report **`BLOCKED` or `FAILED`**, never PASS. File a ticket recording the testing gap and owner rather than downgrading the gate to ship.

## 27. Troubleshooting: WAR Fails on Target Tomcat

### 27.1. Investigation Decision Tree

~~~mermaid
flowchart TD
    A[WAR test FAIL] --> B{Right WAR hash / Tomcat / JDK?}
    B -->|No| C[Fix artifact/runtime selection and rerun]
    B -->|Yes| D{Tomcat JVM process started?}
    D -->|No| E[JVM flags, CATALINA_HOME/BASE, permissions, ports]
    D -->|Yes| F{Context deployed and started?}
    F -->|No| G[web.xml, SCI, classpath, JNDI, listener logs]
    F -->|Yes| H{Readiness endpoint 2xx per contract?}
    H -->|No| I[DB/auth/config/Context path/health implementation]
    H -->|Yes| J{HTTP/security/integration tests PASS?}
    J -->|No| K[Mappings, filters, sessions, JSP, data, proxy]
    J -->|Yes| L[Check performance/cleanup and release evidence]
~~~

Verify evidence at each branch before changing config. Never tweak five JVM flags, Context descriptors, and WAR dependencies simultaneously: if it starts passing, you will not know why and may introduce hidden bugs.

### 27.2. WAR Missing at Expected Context

Check:

- Is the WAR actually in the right `Host` `appBase`?
- What are `Host` `deployOnStartup`, `autoDeploy`, and `unpackWARs`?
- Is the WAR named `inventory.war`, `ROOT.war`, or versioned `inventory##002.war`?
- Does an external descriptor in `conf/Catalina/localhost` override `docBase` or path?
- Does the Context path collide with another app?
- Is a stale exploded directory taking precedence over the WAR?

**Never guess paths solely from WAR filenames when Context descriptors or parallel deployment apply.** Verify via deployment logs, Manager list (if enabled), and live requests.

### 27.3. `javax` vs. `jakarta` Namespace Mismatch

Symptoms include `NoClassDefFoundError: javax/servlet/Filter` or type compatibility errors on Tomcat 10.1.

Resolution:

1. Ensure the WAR, frameworks, and dependencies target Jakarta Servlet 6.
2. Inspect `WEB-INF/lib` JARs and Servlet API scopes.
3. Read the cause stack trace: which class and JAR require `javax.*`?
4. Upgrade or replace with Jakarta-compatible versions.
5. Rebuild the WAR, recompute SHA-256, and rerun target Tomcat tests.

Never drop `servlet-api` 4.x into Tomcat 10.1 hoping to "supply the missing class"—it cannot turn `javax.servlet.Filter` into `jakarta.servlet.Filter`.

### 27.4. `UnsupportedClassVersionError`

The WAR or a transitive library contains bytecode newer than the running JDK. Check class major versions, runtime Java version, and Maven/Gradle compiler targets. If production runs Java 17, compile compatible artifacts or upgrade runtime per policy; **passing on a Java 21 test JVM never proves a Java 17 Tomcat runtime can load the bytecode**.

### 27.5. `NoSuchMethodError` After Deploy

The app compiled against library version X while Tomcat loaded version Y from `Common/lib` or `WEB-INF/lib`. Inspect classloader trees, duplicate packages, actual loaded JAR paths, and dependency mediation/BOMs. Re-checking source imports does not fix runtime ABI mismatches.

### 27.6. Context Fails on JNDI `Resource`

Symptoms: `NamingException`, `NameNotFoundException`, `SQLException`, or missing driver class. Verify exact `java:comp/env` name, active Context descriptor, factory/driver placement, DB host/port, and test credentials. If the app intends fail-fast on missing DB, Context/readiness must fail clearly; if graceful degradation is intended, assert which features degrade.

### 27.7. WAR Deploys Yet Every API Returns 404

Check whether `ServletContainerInitializer`/`web-fragment` scanning failed, `SpringBootServletInitializer` is missing for external WARs, endpoints map under another context path, or tests hit the wrong `Host`. Never stop debugging just because port 8080 is open.

### 27.8. Only JSP Routes Fail

Check Jasper/JSP engine compatibility, taglibs/TLDs, EL version, JSP imports, `web.xml`/default servlet, WAR resources, and `BASE/work` write access. Because compilation waits for first request, startup logs omit the cause; send HTTP requests to JSP routes and read compilation logs.

### 27.9. WAR Boots Cleanly Yet Sessions Vanish

Check cookie `Path`/`Domain`/`Secure`/`HttpOnly`/`SameSite`, HTTP vs. HTTPS, client cookie jars, session timeouts, `changeSessionId`, and Context paths. Plain HTTP test clients rejecting `Secure`-only cookies behave correctly; test `Secure` cookies over real HTTPS.

### 27.10. `413` / `400` / `500` on Uploads

Locate the rejecting layer: reverse proxy limit, Tomcat Connector parsing, Servlet multipart caps, app validation, disk full, or `maxPartCount`. Do not raise `maxPostSize` blindly when the limit belongs to raw JSON bodies or the proxy. Keep file fixtures bounded and clean temp dirs.

### 27.11. Passes Locally, Times Out in CI

Common causes:

- Different CPU/RAM/disk quotas slowing startup and class scanning.
- Parallel CI jobs copying WARs and booting Tomcats concurrently.
- Docker host networking, DNS, or firewall blocking test DB access.
- Port conflicts, Context collisions, or missing teardown.
- Missing credential/config fixtures causing startup retry loops.
- Readiness endpoint waiting on an unstarted service.

Raise timeouts only after measuring valid slow startup, never with giant sleeps hiding deadlocks. Log timestamps for process start, first socket bind, and Context ready alongside root causes.

### 27.12. Thread Leaks After Undeploy

If repeated deploys accumulate threads, sessions, or classloaders, check `ServletContextListener.contextDestroyed`, scheduler/executor shutdowns, `ThreadLocal.remove`, JDBC driver deregistration, and logging handlers. Force-killing processes after every single test masks leaks that hit production rolling deploys.

### 27.13. Header/Security Differences Behind a Proxy

Local Tomcat passes while production HTTPS redirects or cookies break. Check trusted proxy configs, `RemoteIpValve`, `Forwarded`/`X-Forwarded` headers, `Secure` cookies, and `Host` headers. Where failures occur at the proxy layer, expand integration topologies rather than claiming direct Tomcat WAR tests cover TLS termination.

### 27.14. CI Artifact Mismatches Released WAR

If Maven tests `target/inventory.war` while deployment pulls from another module or rebuilds post-test, a green release check is invalid. Compare SHA-256 across every stage and block promotion on mismatch. Never match artifacts merely by filename or version string.

## 28. Case Studies: 10 Release-Gate Failure Scenarios

These case studies are hypothetical scenarios for practicing evidence analysis, **not real incident records**.

### 28.1. Case A — Green Unit Tests, Tomcat 10.1 Rejects the WAR

A legacy Servlet app includes a `javax.servlet.Filter`. Unit tests with old mocks pass. Deploying to Tomcat 10.1 throws `NoClassDefFoundError` during Filter startup.

**Evidence:** Test harness logs exact Tomcat 10.1 version, WAR SHA, and `javax.servlet.Filter` stack trace. **Fix:** Migrate dependencies/frameworks to Jakarta, rebuild the WAR, and retest—never edit `server.xml` or inject a `javax` Servlet API JAR as a patch.

### 28.2. Case B — Runs on Embedded Tomcat, 404 on External Tomcat

Spring Boot `main()` runs embedded Tomcat and controllers respond. The release WAR lacks `SpringBootServletInitializer` or uses wrong packaging/scopes, so standalone Tomcat never initializes Spring's `DispatcherServlet`.

**Evidence:** Connector listens yet `/inventory/api/items` returns 404; logs lack framework bootstrap. **Fix:** Check `SpringBootServletInitializer`, external WAR packaging, and framework versions; add a WAR-target integration test instead of relying solely on `RANDOM_PORT`.

### 28.3. Case C — JNDI Connection Fails Only in Production

Developers use a Spring `DataSource` bean with H2; production WAR looks up `java:comp/env/jdbc/Inventory`. Build and embedded tests pass while external Tomcat throws `NameNotFoundException` or driver-not-found.

**Evidence:** Test Tomcat/Context descriptor lacked the `Resource` or driver placement. **Fix:** Add WAR-target JNDI tests with real naming/resource configs against the matching DB engine without committing real production passwords.

### 28.4. Case D — Tomcat Patch Fixes Cookie Parsing and Breaks Login

A same-branch patch tightens cookie parsing/validation, breaking an app emitting non-compliant cookies. `T_old`/`W_old` passed; `T_new`/`W_old` login fails.

**Analysis:** The patch fixed prior non-standard leniency. **Fix:** Read changelog/security advisories, fix cookie generation to conform to spec, and retest—never stay on unpatched releases indefinitely.

### 28.5. Case E — JSP Fails Only When First Opened

WAR boots cleanly and health returns 200; the first customer opening `report.jsp` hits HTTP 500 due to a missing taglib class. Target tests exercised only JSON APIs and missed it.

**Fix:** Add critical JSP warm-up/render tests, verify `WEB-INF/lib`/TLDs/Jasper and `work` permissions, and do not rely solely on API readiness when views exist.

### 28.6. Case F — Tomcat Opens Port While Context Fails Startup

JVM boots, Connector binds 8080, `systemctl`/container health passes. `ServletContextListener` crashes due to missing DB pool credentials. CI hits `GET /` on Tomcat's default page and reports success.

**Fix:** Point readiness checks at `/inventory` plus a DB-backed integration call; fail the release gate whenever Context startup fails, never using the root Tomcat splash page as WAR health.

### 28.7. Case G — Deployment Succeeds While Role Restrictions Leak

A `SecurityFilter` mapping misses `/admin/*` or `web.xml` omits an HTTP method in `<security-constraint>`. Public health and normal GETs pass while anonymous requests reach private resources.

**Fix:** Add negative authn/authz tests across HTTP methods and path variants against the real target WAR rather than testing admin logins alone.

### 28.8. Case H — Stale WAR Sneaks Into Release

CI builds a new commit, yet Failsafe reads a leftover `target/inventory.war` from an earlier run because tests ran in the wrong phase while production pulls the newly packaged WAR. Green tests covered the wrong artifact.

**Fix:** Run `clean verify` post-package, pass exact artifact paths, verify SHA-256 against promoted bytes, and fail if missing or mismatched.

### 28.9. Case I — Hot Redeploy Grows Metaspace

In staging, repeated Context redeploys log warnings about unstopped webapp threads as Metaspace and classloader counts climb. Cold-startup-only testing missed it completely.

**Fix:** Add bounded repeated-redeploy tests, clean up `ThreadLocal`s/schedulers/clients, and verify class unloading. Raising `MaxMetaspaceSize` only delays OOM if old classloaders remain pinned.

### 28.10. Case J — Local Tomcat HTTP Passes, Ingress HTTPS Redirects Break

WAR and Servlet mappings work on `localhost:8080`. Behind TLS ingress, absolute redirects emit `http://internal:8080`, `Secure` cookies fail, and users lose sessions.

**Fix:** Add a proxy/TLS release gate with proper trust boundaries and `RemoteIpValve`, verifying `Location`, cookies, and authentication. Single-branch Tomcat WAR tests still add value yet cover only **the internal HTTP hop**.

## 29. Common Misconceptions That Break Release Gates

**"Any Tomcat running the WAR is equivalent."** False. Major/minor branches, Servlet APIs, namespaces, minimum Java, and config defaults differ.

**"Tomcat 10.0.x and 10.1.x are 100% interchangeable."** False. One implements Servlet 5.0 and the other Servlet 6.0 with API changes; specify `10.1.x` explicitly.

**"Testing on Tomcat 11 substitutes for Tomcat 10.1 gates."** False. Tomcat 11 uses Servlet 6.1 and newer Java baselines; passing on 11 does not prove 10.1 compatibility.

**"Matching the minor branch means patches don't matter."** False. Patches alter security behavior, parsing defaults, performance, and regressions; test exact target patches on risky changes.

**"Knowing the image tag is enough without checking internal versions."** False. Tags move or mirror differently; verify runtime digests and versions.

**"WAR builds green means Tomcat can load it."** False. Packaging, runtime linkage, Servlet initializers, and descriptors remain untested.

**"Fix every `ClassNotFound` by dropping the JAR into `lib`."** False. Check ownership, scope, and classloaders; polluting `Common/lib` causes cross-app conflicts.

**"A WAR with `javax.servlet-api` runs on Tomcat 10.1 if you add the dependency."** False. `javax` and `jakarta` Servlet types are incompatible types requiring migration.

**"Compiles on Java 21 means Java 17 can load it."** False. Both bytecode target and Java API calls must match Java 17.

**"Maven runs Java 17, so the Tomcat container must run Java 17."** False. Build JVMs and server JVMs can differ in version and vendor.

**"Same WAR filename in staging and production means same artifact."** False. Compare SHA-256 digests to confirm identical bytes.

**"Release WARs can be rebuilt after testing without re-checking hashes."** False. Changed bytes invalidate earlier test results.

**"Putting a WAR in `webapps` guarantees the Context starts."** False. `deployOnStartup`, descriptors, `Host`, permissions, classloading, and listeners all decide.

**"`unpackWARs` affects only speed, not behavior."** It changes filesystem write requirements, work paths, and deployment races.

**"Active Tomcat process means the WAR is healthy."** False. Connectors and processes stay up even when Context startup crashes.

**"`GET /` returning 200 means `/inventory` passed."** False. That often hits the root/default webapp.

**"Spring Boot `RANDOM_PORT` proves external WAR packaging works."** False. Bootstrapping and classloading differ; deploy the real WAR.

**"`web.xml` can be ignored because the framework uses annotations."** Verify actual WAR SCIs, fragments, and security/session configs instead of assuming.

**"Tomcat provides every Jakarta library."** False. Tomcat implements only a subset of specs; JPA/JAX-RS and others need app-supplied runtimes.

**"`javax.sql.DataSource` becomes `jakarta.sql.DataSource` on Tomcat 10."** False. `javax.sql` belongs to Java SE.

**"Mocked JNDI lookups prove production JNDI `Resource`s work."** False. Test real container naming paths whenever production uses JNDI.

**"Testing PostgreSQL through H2 is enough."** H2 differs in SQL dialects, locking, and collations; test critical paths on a production-like DB engine.

**"All Servlets/Filters initialized means JSPs compile cleanly."** False. JSPs typically compile lazily on first request.

**"HTTP 200 proves WebSockets work."** False. Test Upgrade handshakes and frames.

**"HTTP/2 is tested because `HttpClient` supports HTTP/2."** Clients may fall back to HTTP/1.1; assert the negotiated protocol.

**"One GET with a cookie proves session HA."** False. Multi-node clusters require replication/external-store and failure tests.

**"One admin login test proves authorization works."** False. Test anonymous, forbidden roles, object-level access, and HTTP methods.

**"HSTS and `Secure` cookies passed on localhost HTTP means proxy TLS works."** False. Test over HTTPS with forwarded headers at the real trust boundary.

**"Increasing startup timeout fixes slow WAR deployment."** False. Hangs can stem from retry loops, deadlocks, class scanning, or permissions.

**"Any `SEVERE` log line must fail all tests."** False. Inspect actual causes; deliberate negative tests log errors, while silent failures may log none.

**"`mvn integration-test` runs full cleanup and verification."** False. Use `mvn verify` so `post-integration-test` and Failsafe verification execute.

**"Green CI means integration tests ran."** False. Skipped or zero-count suites must fail or mark `BLOCKED`.

**"Default Testcontainers images match production `server.xml`."** False. Mount and configure matching critical contracts.

**"One WAR test covers all future Tomcat patches."** False. Runtime updates require targeted regression testing.

**"Upgraded both Tomcat and JDK, performance dropped, so Tomcat is at fault."** Insufficient evidence; isolate each variable.

**"Cleanup doesn't matter because the container gets destroyed."** Force-killing containers masks classloader and thread leaks that hit production hot redeploys.

**"Tomcat branch compatibility testing is a penetration test."** False. It includes security checks yet never replaces security reviews, threat modeling, or pentests.

**"The WAR runs, so we have HA and zero session loss."** False. Cluster, LB, external-store, and RPO/RTO designs require dedicated testing.

## 30. Release Candidate Checklist on the Target Tomcat Branch

### 30.1. Target Definition

- [ ] Full Tomcat branch recorded (e.g., `10.1.x`), not just major `"10"`.
- [ ] Exact Tomcat patch, build, and image digest locked within security support policy.
- [ ] JDK vendor, exact version, and architecture locked.
- [ ] Servlet/Jakarta API compatibility aligned with target branch.
- [ ] Target patch migration guides, changelogs, and security advisories reviewed.
- [ ] Target Context/Host, Connector, and database requirements documented.
- [ ] Old/new WAR × old/new Tomcat matrix planned for patch upgrades.

### 30.2. Artifact and Build

- [ ] Release WAR packaged with explicit path and verified archive integrity.
- [ ] SHA-256 recorded and promoted artifact proved identical to tested WAR.
- [ ] `WEB-INF/classes`, `WEB-INF/lib`, `web.xml`/annotations packaged accurately.
- [ ] No wrong-namespace or duplicate Servlet API JARs inside `WEB-INF/lib`.
- [ ] All runtime dependencies present without unexpected duplicate JARs.
- [ ] Bytecode/compiler release matches target Java.
- [ ] Manifest/build metadata and scanning records archived.
- [ ] Zero test tools, secrets, or debug endpoints packaged in the production WAR.

### 30.3. Tomcat Environment

- [ ] `CATALINA_HOME`/`BASE`, Host `appBase`, `deployOnStartup`/`autoDeploy`/`unpackWARs` match contract.
- [ ] `server.xml`, Context descriptors, and default `web.xml` aligned with target.
- [ ] Test Tomcat runs isolated without touching shared/production `appBase`.
- [ ] Filesystem user, permissions, and SELinux/AppArmor match deploy mode.
- [ ] Connector ports and bind addresses configured without conflicts.
- [ ] JNDI Resources, drivers, Realms, and test credentials provisioned as needed.
- [ ] JVM flags, heap, and native memory budgets match test and target runtimes.
- [ ] `logs`, `temp`, and `work` directories have quotas and cleanup.
- [ ] Versions verified from live processes/images, not filenames/tags alone.

### 30.4. Startup and Deployment

- [ ] Tomcat `configtest`/validation completed within supported scope.
- [ ] Exact release-candidate WAR bytes placed in `appBase`/`docBase`.
- [ ] Context path verified from live deployment state, not assumed from filenames.
- [ ] `ServletContainerInitializer`s, listeners, and Filter registrations succeed.
- [ ] Readiness endpoint for the target webapp passes within deadline.
- [ ] Zero deployment `NotSerializable`/`ClassNotFound`/`NoSuchMethod`/`NoClassDef` errors.
- [ ] If JSPs are used, Jasper compiles critical views cleanly.
- [ ] Active JVM or bound Connector never treated alone as app health.

### 30.5. HTTP and Security

- [ ] Happy-path status, headers, JSON/body, and DB side effects pass.
- [ ] Unsupported methods, missing paths, and malformed JSON return contracted errors.
- [ ] UTF-8, forms, multipart, and over-limit uploads tested.
- [ ] Anonymous, forbidden, and authorized role flows tested separately.
- [ ] Cookie `Path`/`Secure`/`HttpOnly`/`SameSite`, login/logout, and invalidation accurate.
- [ ] No object-level authorization bypasses and no leaked stack traces or secrets.
- [ ] Async paths, SSE, WebSockets, and JSPs tested if used.
- [ ] Proxy/TLS/forwarded-header policies verified on matching topology when present.

### 30.6. Database, Sessions, and Rollout

- [ ] JNDI name, pool, JDBC driver, and real queries meet contract.
- [ ] Migrations and DB constraints tested on an equivalent DB engine.
- [ ] Test data isolated with no production credentials or production mutations.
- [ ] Session state across multiple HTTP requests works with proper cookie jars.
- [ ] If clustered, session failover and stickiness verified in multi-node tests.
- [ ] Versioned/parallel WAR deployments and session DTO compatibility tested if used.
- [ ] Rollback plan accounts for DB schemas and new-version session state.
- [ ] Zero unaccepted hot-redeploy lifecycle leaks.

### 30.7. CI/CD and Evidence

- [ ] WAR built prior to integration phase with exact artifact path passed.
- [ ] Maven Failsafe / Gradle suite discovers tests (`test count > 0`).
- [ ] Zero required tests skipped or silently falling back.
- [ ] Missing Docker/VM runtime fails or marks `BLOCKED`, never PASS.
- [ ] Startup, request, and cleanup deadlines enforced with instance-scoped log capture.
- [ ] Run metadata records WAR SHA, exact Tomcat/JDK versions, config ID, and suite ID.
- [ ] All required gates PASS: runtime/version, readiness, HTTP, security, DB as needed.
- [ ] No unapproved regressions in startup time, latency, or memory.
- [ ] Artifacts and logs scrubbed of secrets with proper permissions and retention.
- [ ] Explicit release decision and owner recorded; no release with unapproved blockers.

### 30.8. Post-Pass Promotion

- [ ] Staging/production receives **the exact same WAR checksum** verified by tests.
- [ ] Rollout Tomcat patch/JDK/config matches target contract or deltas were risk-assessed.
- [ ] HA rollouts proceed via canary / one node at a time.
- [ ] LB/readiness routes traffic only after full Context startup.
- [ ] Dashboards monitor 5xx, p95/p99, GC/RSS, session/login errors, and DB saturation.
- [ ] Rollback commands, artifacts, and configs staged and rehearsed.
- [ ] Never run simultaneous cluster-wide `systemctl restart` if it breaks availability or sessions.

## 31. Official References and Further Reading

- [Apache Tomcat — Which Version Do I Want?](https://tomcat.apache.org/whichversion.html): supported Tomcat branches and Servlet/JSP/WebSocket version matrix.
- [Apache Tomcat — Migration Guides](https://tomcat.apache.org/migration): changes across major/minor versions and upgrade guidance.
- [Apache Tomcat 10.1 — Migration Guide](https://tomcat.apache.org/migration-10.1.html): Java 11+ requirement, Servlet 6.0, and behavioral changes from 10.0.
- [Apache Tomcat 11.0 — Migration Guide](https://tomcat.apache.org/migration-11.0.html): Java 17+ requirement and Servlet 6.1.
- [Apache Tomcat 10.1 — Web Application Deployment](https://tomcat.apache.org/tomcat-10.1-doc/deployer-howto.html): `appBase`, `deployOnStartup`, `autoDeploy`, `unpackWARs`, and Context naming.
- [Apache Tomcat 10.1 — Manager App How-To](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): WAR deploy/list/undeploy via Manager text API, roles, and error messages.
- [Apache Tomcat 10.1 — Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): `appBase`, `deployOnStartup`, `unpackWARs`, and dynamic deployment.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): `docBase`, Context descriptors, resources, and webapp lifecycle.
- [Apache Tomcat 10.1 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): Connector limits, methods, encoding, compression, and TLS/HTTP2.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): Common vs. Webapp classloaders, library placement, and delegation.
- [Apache Tomcat 10.1 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html): `javax.sql.DataSource`, resource definitions, lookup, and classloading.
- [Apache Tomcat 10.1 — Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, `logging.properties`, log paths, and application logging.
- [Apache Tomcat 10.1 — Memory Leak Protection](https://tomcat.apache.org/tomcat-10.1-doc/config/listeners.html): `JreMemoryLeakPreventionListener` and classloader lifecycle mitigations.
- [Apache Tomcat 10.1 — Parallel Deployment](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html#Automatic_Application_Deployment): context version naming and deployment behavior.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): Servlet registration, `web.xml`, Filters, Listeners, sessions, async, multipart, and security constraints.
- [Oracle Java 17 — `java` command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): Java runtime flags and version compatibility.
- [Oracle Java 17 — `javap`](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html): class bytecode inspection.
- [JUnit 5 User Guide](https://docs.junit.org/5.12.2/user-guide/): Jupiter tests, lifecycle, assertions, extensions.
- [Testcontainers for Java — `GenericContainer` and startup checks](https://java.testcontainers.org/features/creating_container/): isolated container tests, HTTP wait strategies, and lifecycle.
- [Testcontainers for Java — Copying files to containers](https://java.testcontainers.org/features/files/): `MountableFile` and file copy behavior.
- [Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/index.html): `integration-test`/`post-integration-test`/`verify` lifecycle.
- [Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html): configuring `integration-test`, `verify`, and JUnit Platform.
- [Gradle JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): splitting test suites and task dependencies.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): negative/security tests for auth, session, and access control.

These references define **behavior and configuration for specific runtimes**. URLs never replace pinning the target patch/JDK/config and running the actual WAR artifact. Some `docs/10.1` pages auto-update to the latest patch in the branch: to reproduce an older patch bug, keep release artifacts, checksums, and matching changelogs. All commands, Java, and XML snippets here are illustrative examples not executed during authoring; adapt them accurately for your project, permissions, and tooling.

**Conclusion:** Testing the WAR on the exact target Tomcat branch is **a compatibility gate between the packaged artifact and the live runtime**, never a token add-on unit test. Pin the WAR's SHA-256, exact Tomcat patch, JDK, and critical configuration; deploy onto an isolated target-line Tomcat; verify Context startup and real Servlet/Filter/JNDI/JSP/HTTP/security behavior; block releases whenever required tests fail or are skipped; and promote **the exact WAR that passed the gate**. When upgrading Tomcat patches, evaluate old/new WAR × old/new runtime combinations, review migration/security advisories, and check for regressions under representative workloads. This forms the practical foundation for eliminating Java WAR deployment failures to production Tomcat, while still pairing with dedicated proxy/TLS, database, performance, and clustering tests for complete availability and business-correctness assurance.
