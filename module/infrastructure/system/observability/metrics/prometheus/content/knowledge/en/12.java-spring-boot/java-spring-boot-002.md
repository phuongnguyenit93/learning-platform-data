# Choosing a Registry Compatible with Your Spring Boot Version and Managing Dependencies with a BOM

## 1. The Problem: Same Prometheus Registry, Different Versions Determine How It Runs

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, a Java/Spring Boot application acts as a source of time-series metrics. Prometheus scrapes each instance's endpoint, writes data into TSDB for PromQL queries, evaluates recording/alerting rules, and renders dashboards in Grafana. Application-side integration typically goes through **Micrometer**, the instrumentation foundation supported by Spring Boot.

The practical challenge: upgrading an application from an older Spring Boot version to a newer one, or adding the registry to a project that already carries Micrometer dependencies. Simply grabbing the latest version of each library and combining them can trigger `NoClassDefFoundError`, `NoSuchMethodError`, conflicting Prometheus client families, a missing `/actuator/prometheus` endpoint, or metric names/formats changing after an upgrade.

**Guiding principle:** pick **one Spring Boot version as the starting anchor**, use Spring Boot's own BOM to manage Micrometer and related dependency versions, and then pick the exact registry artifact for the Prometheus client generation supported by that BOM. Only override versions when there is a solid technical reason and you have verified compatibility via the dependency tree and real endpoint testing.

After this lesson, learners will be able to:

1. Distinguish `micrometer-core`, `micrometer-registry-prometheus`, and `micrometer-registry-prometheus-simpleclient`.
2. Identify the appropriate registry across Spring Boot 2.x, 3.0–3.2, 3.3+, and 4.x lines.
3. Configure dependency management via Maven parent/BOM or Gradle platform/plugin.
4. Enable the Spring Boot Actuator endpoint for Prometheus scraping and verify the resolved library versions.
5. Isolate errors caused by BOM mismatches, pulling in two Prometheus client generations, or post-upgrade changes.

## 2. Understanding Three Layers: Instrumentation, Registry, and Scrape

```mermaid
flowchart LR
    A[Spring Boot Code<br/>Micrometer MeterRegistry API] --> M[Micrometer meters / instrumentation]
    M --> R[PrometheusMeterRegistry<br/>compatibility adapter]
    R --> P[Prometheus Java client<br/>1.x or legacy 0.x]
    P --> E[Actuator /actuator/prometheus]
    S[Prometheus server] -->|HTTP GET per scrape_interval| E
    S --> TS[Prometheus TSDB]
    TS --> Q[PromQL, rules and Grafana]
```

| Component | Role | Needs Explicit Declaration? |
| --- | --- | --- |
| `micrometer-core` | API and meter types such as `Counter`, `Gauge`, `Timer`; the app instruments through `MeterRegistry` | Usually already included via Spring Boot Actuator/starters; avoid picking a separate version manually |
| `spring-boot-starter-actuator` | Actuator operational capabilities and endpoint-related auto-configuration | **Yes**, if using Actuator endpoints in the standard way |
| `micrometer-registry-prometheus` | Adapter from Micrometer to Prometheus; in modern Micrometer, uses Prometheus Java Client **1.x** | **Yes**, runtime dependency for the Prometheus registry |
| `micrometer-registry-prometheus-simpleclient` | Adapter for legacy Prometheus Java Client **0.x** | Use only for verified legacy needs; do not choose by default for new projects |
| Spring Boot BOM `spring-boot-dependencies` | Manages a tested set of Spring, Micrometer, and related library versions | Used via parent, BOM import, or Gradle dependency management |
| Prometheus server | Periodically polls the endpoint, writes metrics to TSDB, and provides PromQL | Separate component, not a registry JAR inside the application |

Common pitfall: **adding `micrometer-core` does not mean a Prometheus endpoint exists**, and **having `/actuator/health` does not guarantee `/actuator/prometheus` is ready**. The registry handles formatting the exported metrics, while Actuator provides the HTTP path and endpoint protection mechanisms. The Prometheus server runs outside the application process.

## 3. Choosing a Registry by Spring Boot Line

Compatibility depends on the **Micrometer version managed by the Spring Boot BOM**, not just the Spring Boot version number alone.

| Project Line | Registry Choice Guidance | Rationale / Warnings |
| --- | --- | --- |
| Spring Boot **2.x** | Use `micrometer-registry-prometheus` from the BOM of the Boot version in use | Older Micrometer generation; do not independently bump Micrometer to a newer major/minor line |
| Spring Boot **3.0–3.2** | `micrometer-registry-prometheus` per BOM; client architecture belongs to the pre-1.x transition generation | Do not switch by default to the newer Micrometer line's `-simpleclient` artifact when your BOM does not manage it |
| Spring Boot **3.3–3.4** | Prefer `micrometer-registry-prometheus` using Prometheus Java Client **1.x** | Spring Boot 3.3 introduced client 1.x support; a legacy transition path exists but requires dedicated evaluation |
| Spring Boot **3.5+** | `micrometer-registry-prometheus` per BOM | Prefer the new client path; do not assume legacy auto-configuration support remains identical to Boot 3.3 |
| Spring Boot **4.x** | `micrometer-registry-prometheus` per the Spring Boot 4.x BOM, alongside corresponding Actuator and metrics components | Spring Boot 4 has revised module/starter structures; follow the exact 4.x documentation and inspect the classpath |

**Important note:** `micrometer-registry-prometheus` shares the **same artifact name** across different Micrometer lines, yet the underlying client implementation changed. Looking only at `groupId:artifactId` without checking the Micrometer version can lead to wrong conclusions.

Spring Boot 3.3 release notes describe the move to Prometheus Client 1.x and recommend switching to `micrometer-registry-prometheus-simpleclient` **if you must stay on** client 0.x during an upgrade. Legacy support was marked deprecated with a removal roadmap. For Spring Boot 3.5/4.x, do not apply 3.3 migration instructions verbatim without verifying actual auto-configuration behavior.

### 3.1. How Do the "New" and "Legacy" Registries Differ?

| Criterion | New Registry | Legacy Registry |
| --- | --- | --- |
| Maven coordinate | `io.micrometer:micrometer-registry-prometheus` | `io.micrometer:micrometer-registry-prometheus-simpleclient` |
| Underlying Prometheus client | `io.prometheus:prometheus-metrics-*` (1.x) | `io.prometheus:simpleclient_*` (0.x) |
| Prometheus library API | E.g., `io.prometheus.metrics.model.registry.PrometheusRegistry` | E.g., `io.prometheus.client.CollectorRegistry` |
| New deployments with modern Boot | **Preferred** | Do not pick simply because of older online examples |
| When upgrading | Check metric names, exposition format, histograms/exemplars, and custom integrations | Maintain only for concrete compatibility requirements with a clear migration policy |

Do not declare **both registries** expecting Spring Boot to automatically pick the "better" one. The two adapter layers use different client APIs; having both present can trigger unwanted auto-configuration, duplicate beans, or hard-to-diagnose differences. Choose one registry path supported by your BOM and Spring Boot version.

## 4. What Does a BOM Solve — and What Does It Not Solve?

A **BOM** (*Bill of Materials*) is a POM declaring managed versions for a set of artifacts. When a project uses Spring Boot's BOM, managed dependencies generally do not need explicit `<version>` tags in each declaration:

```text
Spring Boot version (deliberately chosen)
  └─ spring-boot-dependencies BOM
      ├─ spring-boot-starter-actuator → version matching Boot line
      ├─ micrometer-core → Micrometer version chosen by Boot
      ├─ micrometer-registry-prometheus → compatible version
      └─ other dependencies managed by the BOM
```

Two clear benefits:

- **Consistency:** Spring modules and observability libraries share a set of versions tested together, reducing runtime API mismatch risks.
- **Controlled upgrades:** change the Spring Boot/BOM version in one intentional change; most dependency versions follow along.

Three limitations to understand:

1. A BOM **only manages versions**; it does not automatically pull every dependency into your application. You still must declare Actuator and the registry you need.
2. A BOM cannot guarantee compatibility for arbitrary third-party libraries, especially when adding dependencies **outside** the managed list or overriding versions directly.
3. A standalone Maven BOM does not manage Maven plugins the same way `spring-boot-starter-parent` does; Gradle likewise needs an appropriate BOM-consumption mechanism to apply constraints.

### 4.1. Parent POM vs. BOM Import

| Maven Management Style | Pros | Things to Remember |
| --- | --- | --- |
| Inherit `spring-boot-starter-parent` | Manages dependencies as well as many Boot plugin/build conventions | Maven allows only one `parent`; cannot be used directly if the project must inherit a corporate parent |
| Import `spring-boot-dependencies` in `dependencyManagement` | Preserves the corporate parent | Only manages dependencies; plugin configs, build resources, and certain parent defaults must be managed separately |
| Import `micrometer-bom` directly | Suitable for non-Spring-Boot apps | In standard Spring Boot apps this easily creates two version sources; use only intentionally and understand BOM precedence |

With Spring Boot as the main framework, the easiest setup to govern is **having a single source of truth for Micrometer versions: the Spring Boot BOM**. Do not arbitrarily import a newer Micrometer BOM or set `micrometer.version` as a quick fix for a bug without verification.

## 5. Maven — Standard Configuration with Spring Boot Parent

Example web application using **Spring Boot 3.5.16** and Java 17. This is a **fixed example version chosen** to illustrate syntax; when applying it, verify supported versions, JDK, and project requirements. The most important part is **not declaring an explicit version for the registry**.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.16</version>
    <relativePath/>
  </parent>

  <groupId>example</groupId>
  <artifactId>checkout-service</artifactId>
  <version>0.0.1-SNAPSHOT</version>

  <properties>
    <java.version>17</java.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
      <groupId>io.micrometer</groupId>
      <artifactId>micrometer-registry-prometheus</artifactId>
      <scope>runtime</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
```

**Why use `runtime` scope for the registry?** When the application only injects the `MeterRegistry` API, business code does not need a direct compile-time dependency on `PrometheusMeterRegistry`. Spring Boot finds the registry on the runtime classpath and auto-configures it. If your code directly references a specific registry class, adjust the scope so it compiles; ideally, depend on the generic Micrometer API and let the framework choose the adapter.

### 5.1. Verifying the Actual Resolved Maven Versions

From the project directory, run:

```bash
./mvnw dependency:tree -Dincludes=io.micrometer:*
```

```bash
./mvnw dependency:tree -Dincludes=io.prometheus:*
```

If there is no Maven Wrapper, use `mvn` accordingly. On Windows, you can use `mvnw.cmd`. These commands reveal the exact versions of `micrometer-core`, the registry, and `io.prometheus` JARs present in the dependency graph. Cross-check against your Spring Boot version's **Managed Dependency Coordinates** and verify a single dominant client generation.

Maven also supports:

```bash
./mvnw help:effective-pom
```

The effective POM shows the inherited dependencyManagement and configuration after Maven merges parents, profiles, and imports. This is critical if the project has multiple parent levels.

## 6. Maven — Projects with a Corporate Parent: Importing the BOM Properly

Suppose an organization mandates a corporate parent. You can keep that parent and import `spring-boot-dependencies` inside `dependencyManagement`:

```xml
<properties>
  <!-- Single source defining the Boot line for the module -->
  <spring-boot.version>3.5.16</spring-boot.version>
</properties>

<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-dependencies</artifactId>
      <version>${spring-boot.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>

<build>
  <plugins>
    <plugin>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-maven-plugin</artifactId>
      <version>${spring-boot.version}</version>
    </plugin>
  </plugins>
</build>
```

This is a **POM snippet to insert into a project that already has a corporate parent and other POM sections**, not a complete standalone POM. If the application needs an HTTP server that the corporate parent does not already bring in, declare the appropriate web starter. Without the Boot parent, packaging/plugin configurations may need manual additions; a BOM only manages dependencies. If the corporate parent also imports another platform's BOM, verify the **final versions chosen by Maven after merging** rather than assuming the later import always wins.

**Common mistake:** adding `<version>1.x.y</version>` to `micrometer-registry-prometheus` while `micrometer-core` remains managed at a different version by the Boot BOM. Running `dependency:tree` and checking the compatibility table should happen **before** masking symptoms with another override.

## 7. Gradle — Two Ways to Use the BOM

The Spring Boot Gradle plugin can work with **Gradle native BOM support** or the `io.spring.dependency-management` plugin. Choose one approach aligned with project conventions and avoid mixing unnecessary version-constraint mechanisms.

### 7.1. Approach A: Gradle Native `platform()`

Example `build.gradle` in Groovy syntax (Spring Boot 3.5.16):

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.16'
}

repositories {
    mavenCentral()
}

dependencies {
    // BOM matching the Spring Boot Gradle plugin version
    implementation platform(
        org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES
    )

    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

`platform()` only affects configurations that inherit that platform dependency under Gradle's model. For projects with `testImplementation` or custom configurations, verify that dependencies in those scopes are managed properly as well. One transparent approach is importing the BOM into every needed configuration; `java-platform` and convention plugins can help standardize multi-module projects.

### 7.2. Approach B: Spring Dependency Management Plugin

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.16'
    id 'io.spring.dependency-management' version '1.1.7'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

When applying both the Spring Boot Gradle plugin and `io.spring.dependency-management`, the Spring Boot plugin automatically imports the `spring-boot-dependencies` BOM matching the plugin version. Hence `platform()` is unnecessary in Approach B. Version `1.1.7` of the dependency-management plugin is an illustrative value; pick a version compatible with your current Gradle/Boot setup. If your project already manages plugin versions via `settings.gradle` or convention plugins, do not declare versions repeatedly in multiple places.

### 7.3. Inspecting the Gradle Dependency Graph

```bash
./gradlew dependencies --configuration runtimeClasspath
```

```bash
./gradlew dependencyInsight \
  --dependency micrometer-registry-prometheus \
  --configuration runtimeClasspath
```

```bash
./gradlew dependencyInsight \
  --dependency micrometer-core \
  --configuration runtimeClasspath
```

Run `dependencyInsight` again for `prometheus-metrics-*` or `simpleclient_*` artifacts when needed. Gradle's dependency resolution can select versions based on constraints and transitive requirements; **declaring a BOM does not replace inspecting the actual `runtimeClasspath`**. On Windows, use `gradlew.bat` instead of `./gradlew`.

**Note on Gradle Kotlin DSL:** the examples above use Groovy; `build.gradle.kts` syntax differs, especially for parentheses, string quotes, and referencing BOM coordinates. Do not paste raw Groovy into a Kotlin DSL file.

## 8. Spring Boot 4.x and When a Separate Micrometer Starter Is Needed

Spring Boot 4 introduces more cleanly separated functional starters, such as `spring-boot-starter-micrometer-metrics` for Micrometer Metrics. This **does not change the role of the Prometheus registry**: to allow Prometheus scraping via an Actuator endpoint, the application still needs the required components to expose the endpoint and the appropriate registry on the runtime classpath.

When starting a Boot 4 application, rely on the documentation and BOM for the **exact 4.x line**; do not copy all Boot 3.x dependencies and merely bump the plugin version number. If the application already includes `spring-boot-starter-actuator`, inspect the dependency tree before adding another metrics starter to avoid redundant declarations. If you only need the Micrometer API inside a library module without web/Actuator runtime, choosing minimal dependencies per library design is a separate concern.

**Do not mix Boot 3.x and Boot 4.x within the same application:** starters, auto-configuration, and the dependency graph must all move together along a compatible line. Artifact names may remain the same while Java package names or auto-configuration rules have changed, especially for custom configurations.

## 9. Configuring the `/actuator/prometheus` Endpoint

After selecting the right dependencies, the Spring Boot application still needs to expose the endpoint over HTTP. A common `application.yml` example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  prometheus:
    metrics:
      export:
        enabled: true
```

These properties illustrate Spring Boot configuration with Micrometer integration. By convention, the Prometheus endpoint is not exposed over the web by default, so `prometheus` must be added to the exposure list. If a separate `management.server.port` is set or `management.endpoints.web.base-path` is changed, the actual URL changes accordingly.

Assuming the application runs on the default port 8080:

```bash
curl -i http://localhost:8080/actuator/prometheus
```

A valid result is typically a text response containing metric lines, such as:

```text
# HELP jvm_memory_used_bytes The amount of used memory
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{area="heap",id="G1 Eden Space",...} 123456.0
```

The example above is a **format illustration**, not guaranteed output across every JVM/Micrometer version. The ellipsis `...` is not a valid label for a real exporter. Read the actual metric names and labels from the endpoint, as they can differ across instrumentation suites and after upgrades.

**Operational safety:** allow only Prometheus and authorized monitoring systems to access Actuator; use internal networks, firewalls/NetworkPolicy, TLS, or appropriate security policies. Exposing `prometheus` does not mean exposing `env`, `heapdump`, or all Actuator endpoints to the Internet.

### 9.1. Configuring Prometheus to Scrape Spring Boot

```yaml
scrape_configs:
  - job_name: checkout-spring
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /actuator/prometheus
    scheme: http
    static_configs:
      - targets:
          - 'checkout-1.internal:8080'
          - 'checkout-2.internal:8080'
        labels:
          service: checkout
          environment: staging
```

Each target should map to **one stable application instance**. Do not place a round-robin load balancer across multiple Pods in front of the Prometheus endpoint: per-instance counters and histograms will get mixed together, while a shared target's `up` metric can hide a failing replica.

### 9.2. Checking Scrape Status with PromQL

```promql
up{job="checkout-spring"}
```

```promql
scrape_duration_seconds{job="checkout-spring"}
```

```promql
scrape_samples_scraped{job="checkout-spring"}
```

`up=1` means the target's most recent scrape succeeded; it does not guarantee the business API is completely healthy. If application metrics are missing even though `up=1`, inspect instrumentation, registry, filtering, and query labels.

## 10. Verifying Compatibility with a Repeatable Process

A "compiled successfully" check is not enough. Walk from the build graph down to the runtime endpoint:

| Step | Action | Pass Criteria |
| --- | --- | --- |
| 1 | Lock in Spring Boot version and BOM | The whole team knows a single primary version source with no accidental overlapping BOMs |
| 2 | Identify registry artifact | New `micrometer-registry-prometheus` for modern Boot; legacy only with an explicit requirement |
| 3 | Check `dependency:tree`/`dependencyInsight` | `micrometer-core` and registry share the BOM-managed line; Prometheus client is appropriate |
| 4 | Start the application | No `ClassNotFoundException`, `NoSuchMethodError`, duplicate bean, or auto-config errors |
| 5 | `curl /actuator/prometheus` | Valid HTTP status, proper content-type/exposition, real metrics present |
| 6 | Scrape each instance | `up=1` for expected targets, reasonable sample count |
| 7 | Verify dashboards and rules | Metric names, labels, and units did not change unexpectedly |
| 8 | Monitor after upgrade | Cardinality, samples/s, CPU, heap, and ingest errors within acceptable bounds |

If possible, automate several integration checks in CI or staging: inspect the dependency tree, boot the application, and hit the real endpoint. "Mocking the endpoint" with a fake controller will not catch registry creation failures or exposition format bugs.

### 10.1. Detecting Two Client Generations Coexisting

When inspecting the dependency tree:

```text
io.micrometer:micrometer-registry-prometheus:...
  └── io.prometheus:prometheus-metrics-...       # new generation

io.micrometer:micrometer-registry-prometheus-simpleclient:...
  └── io.prometheus:simpleclient_...             # legacy generation
```

This is an **illustrative artifact-name tree**, not Maven/Gradle output for a specific version. If both branches appear, trace which direct or transitive dependency pulled in the legacy client. Do not blindly strip JARs with `exclude` and hope errors disappear; determine which library depends on the legacy client API and whether that library needs to be migrated or upgraded.

### 10.2. Warning Against Fixing Versions via Overrides

Suspicious configuration example:

```xml
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-core</artifactId>
  <version>1.X.Y</version> <!-- Chosen arbitrarily, bypassing the BOM -->
</dependency>
```

Suppose the Boot BOM manages the registry at a different version than the overridden `micrometer-core`: code might compile yet fail during auto-configuration or on the first scrape. Instead of pinning more transitive libraries, remove the override and return to the BOM; if a security patch forces an override, document the verified versions, impact on the Prometheus client, and rollback plan.

## 11. Common Errors and How to Isolate Them

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| `/actuator/prometheus` returns **404** | Missing registry, missing Actuator, endpoint not exposed, different base path/management port | Runtime dependencies, `management.endpoints.web.exposure.include`, and target URL |
| **401/403** | Spring Security or proxy/network policy denies access | Prometheus scrape credentials, security config, and logs |
| Endpoint returns 200 but metrics are empty/missing | Instrumentation hasn't created meters, registry disabled, meter filter, or no traffic yet | `/actuator/metrics` if safely exposed, dependency graph, and auto-config |
| `ClassNotFoundException` or `NoSuchMethodError` | Mismatch between Micrometer core/registry/client or custom library using legacy client API | Dependency tree + stack trace + BOM version |
| Both `simpleclient_*` and `prometheus-metrics-*` present | Two Prometheus Java Client generations pulled in | Identify which dependency brings each branch; choose one supported path |
| `up=0` even though curl from laptop succeeds | Prometheus cannot reach target, timeout, TLS/auth, or endpoint failed at scrape time | Check Status → Targets, final URL, and last error |
| Empty dashboard after upgrade | Metric names or labels/format changed between client/instrumentation versions | Compare exposition before/after under the same scenario and update PromQL carefully |
| Cardinality, CPU, or TSDB spike | High-cardinality labels added, histogram buckets changed, more targets | Compare series, sample rate, and label dimensions before/after |

**Do not confuse registry errors with scrape errors:** if the application cannot serve `/actuator/prometheus` due to missing dependencies, fix the build/auto-configuration. If the endpoint serves valid data yet Prometheus reports DOWN, investigate connectivity, scrape config, and HTTP responses. Both issues look similar in Grafana, but their root causes live on opposite sides.

## 12. Phased Upgrades to Reduce Risk

### 12.1. From Boot 3.2 or Older to 3.3+

Spring Boot 3.3 introduced Prometheus Java Client 1.x as the default ecosystem for the new registry. Read the release notes because some metric names and formats changed; test affected PromQL expressions against staging data. If custom code previously used `CollectorRegistry`, `simpleclient_*`, or legacy client APIs, evaluate that code when adopting the new adapter.

Do not switch to `-simpleclient` merely to dodge changes without recording a follow-up upgrade milestone. It is a legacy compatibility branch with limited support across framework versions.

### 12.2. From Boot 3.x to 4.x

Check JDK, Spring Framework, module/starter, package structure, and configuration changes for Boot 4 in advance. Keep the Boot plugin, BOM, starters, and Micrometer registry aligned on the same version line. The examples above use Boot 3.5 as a baseline; when using 4.x, update versions across **every version control point** and inspect the effective dependency list rather than changing a single plugin line and hoping it runs.

### 12.3. Canary Process and Baseline Comparison

Run two environments under equivalent simulated workloads: a **control** using the old version set and a **candidate** using the new Boot/BOM. Compare:

1. Key metric names and labels at `/actuator/prometheus`.
2. JVM, HTTP, and business metric series (rates, histograms, units).
3. Series counts, `scrape_samples_scraped`, scrape duration, and `up`.
4. PromQL results for core SLIs, recording rules, alerting rules, and Grafana dashboards.
5. Application and Prometheus logs for parse/duplicate/ingest errors.

Do not compare raw counter values across two processes as though they shared the same startup history; use equivalent workloads and observe rates, ratios, buckets, or trends.

## 13. Practice Exercises: Choosing the Right Registry and BOM

### Exercise A — Spring Boot 3.5 Application

A service uses `spring-boot-starter-parent:3.5.16`, has `spring-boot-starter-web`, and wants to open an endpoint for Prometheus. A teammate proposes:

```xml
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
  <version>1.13.0</version>
</dependency>
```

Answer: should you declare the registry's `version`? What else must be added to expose the endpoint? What must be verified before deployment?

**Solution:** Do not pin `1.13.0` when the project already uses Boot 3.5's BOM. Remove `<version>` so the BOM manages it, add `spring-boot-starter-actuator`, configure exposure for `prometheus`, and secure the endpoint. Run `dependency:tree`, start the app, `curl /actuator/prometheus`, and then verify scrape targets and series counts in Prometheus.

### Exercise B — Corporate Parent and Gradle

Team A uses Maven with a corporate parent; Team B uses Gradle. Both need the same Spring Boot line, but Team A imports `spring-boot-dependencies` in `dependencyManagement` while Team B only declares the Spring Boot Gradle plugin **without any BOM management mechanism**.

Describe the requirements to omit dependency versions in each project.

**Solution:** Maven must have a proper BOM import in `dependencyManagement` or inherit a dependency-managing parent; a standalone BOM does not configure plugins in place of a parent. Gradle needs either the `io.spring.dependency-management` plugin so the Boot plugin auto-imports the matching BOM, or Gradle `platform(...)` declared on the appropriate configurations. Afterward, inspect `runtimeClasspath`/effective POM because actual resolved versions can still be altered by other constraints.

### Exercise C — Post-Upgrade Error

A new Boot application has `micrometer-registry-prometheus` on the classpath, yet startup throws `NoClassDefFoundError` referencing an old Prometheus client class. An internal library previously used `CollectorRegistry` and `simpleclient_*`.

**Solution:** Use the dependency tree to identify the internal library pulling in client 0.x or calling legacy APIs directly; choose either to migrate the library to client 1.x APIs or retain a supported legacy framework/registry version during a transition phase. Do not attempt to fix this by tossing both registries onto the runtime without explicit auto-configuration design. Re-verify endpoints and dashboards once versions are unified.

## 14. Deployment Checklist

| Item to Confirm | Expectation |
| --- | --- |
| Does Spring Boot have one clear version? | Parent, BOM, and plugin align on the same line with no conflicting versions |
| Is the registry the right artifact? | Modern Boot prefers `micrometer-registry-prometheus` |
| Is Micrometer's version managed by the BOM? | Not hardcoded unless backed by a documented compatibility check |
| Is the dependency tree clean? | No unintended mixing of two client generations; core and registry align |
| Are Actuator and exposure configured? | `/actuator/prometheus` returns valid exposition |
| Is the endpoint secured? | Only Prometheus and authorized components can access it |
| Per-instance scraping? | Each target represents one stable process/metric source |
| Are metrics and rules verified? | SLIs, counters, histograms, labels, and PromQL preserve intended meaning |
| Is the upgrade/rollback plan clear? | Baseline, canary, and runtime test results documented |

## 15. Takeaways

**The Spring Boot BOM is the primary version authority for Micrometer in a Spring Boot application.** On modern lines, use the BOM-managed `micrometer-registry-prometheus` and expose the endpoint through Actuator. The `micrometer-registry-prometheus-simpleclient` artifact serves legacy client 0.x in specific compatibility contexts; it is not the default replacement for the new registry.

Choosing the right dependencies is only the first step. A reliable integration also requires verifying **resolved dependency tree → application startup → valid scrape endpoint → target `up=1` → semantically accurate dashboards/rules**. Whenever Spring Boot, Micrometer, or the Prometheus client changes, compare real data before and after the change instead of relying solely on a passing build.

### Official References

- [Spring Boot — Build Systems / Dependency Management](https://docs.spring.io/spring-boot/reference/using/build-systems.html): role of `spring-boot-dependencies` and the managed version set.
- [Spring Boot — Gradle Plugin / Managing Dependencies](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html): Gradle native BOM and `io.spring.dependency-management`.
- [Spring Boot 3.5 — Metrics / Prometheus](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html): Micrometer registry and Actuator endpoint for the 3.5 line.
- [Spring Boot 4.0 — Metrics](https://docs.spring.io/spring-boot/4.0/reference/actuator/metrics.html): configuration guidance for the Boot 4 line.
- [Spring Boot 4.0 — Build Systems](https://docs.spring.io/spring-boot/4.0/reference/using/build-systems.html): starters and dependency structure changes in Boot 4.
- [Micrometer — Prometheus implementation](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): client 1.x vs. legacy 0.x, BOM, and scraping.
- [Spring Boot 3.3 Release Notes — Prometheus Client 1.x](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.3-Release-Notes): client transition context and compatibility notes.
- [Spring Boot — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html): actual version listing per Spring Boot release.
