# AOT and native image support conditions by library stack

This lesson belongs to the **Application Packaging** chapter of the **SPRING_CLOUD_KUBERNETES** module. The focus is on determining when a Spring application using Kubernetes integrations can run with Spring AOT or compile into a GraalVM native executable, and when to stay on standard JVM execution.

You cannot conclude solely from the statement "Spring Boot supports native." The outcome depends on **the version set, libraries actually on the classpath, enabled features, and the application's configuration update model**. DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher have different prerequisites; one component's capability does not automatically extend to the entire module.

## 1. Objectives and hands-on scenario

After this lesson, you can:

- Distinguish Spring AOT, JVM mode using AOT-generated code, GraalVM native executable, and container image.
- List support conditions by version and individual integration path, rather than evaluating by generic framework name.
- Separate configuration that determines bean existence from values supplied to beans at startup.
- Identify constraints regarding refresh, LoadBalancer service IDs, reflection/resource metadata, and Kubernetes client libraries.
- Design progressive verification from JVM to native and evaluate on a Pod with real identity, RBAC, TLS, DNS, and health endpoints.

Scenario: the development team wants to reduce startup time for `catalog-service`. The application currently reads configuration from Kubernetes, calls `inventory`, and may receive config updates. Before changing build commands, the team must pinpoint the exact config read path, service discovery mechanism, and runtime update requirements.

## 2. Four concepts not to lump together

| Concept | What happens | What needs verification |
| --- | --- | --- |
| Standard JVM | Spring builds the context at startup from classpath and runtime environment | Configuration and features work properly on the JVM |
| Spring AOT | Analyzes application structure at build time, generating initialization code and runtime hints | Bean structure can be determined ahead of time; libraries tolerate transformations |
| JVM using AOT code | Still runs on the JVM, using generated initialization | Separate verification of Spring AOT output |
| GraalVM native executable | Analyzes and compiles into a platform-specific machine executable | Metadata, runtime behavior, ABI, and all dependencies are compatible |

A container image is a deployment packaging layer, not one of the initialization mechanisms above. An image can contain a JVM plus JAR, or contain a native executable. "Cloud Native Buildpacks" also does not imply every image produced by Buildpacks is GraalVM native.

A native executable does not require a JVM to run, yet still has OS, CPU architecture, and system library requirements depending on how it is linked. Startup and memory may improve; the degree of improvement must be measured with the application's workload. [Spring Boot: introducing GraalVM native images](https://docs.spring.io/spring-boot/reference/packaging/native-image/introducing-graalvm-native-images.html).

```mermaid
flowchart LR
    A[Locked source code and dependencies] --> B[Standard JVM]
    A --> C[Spring AOT]
    C --> D[JVM using AOT code]
    C --> E[GraalVM Native Image]
    E --> F[Native executable]
    B --> G[Image containing JVM and JAR]
    F --> H[Image containing native executable]
```

Each arrow requires its own evidence. Passing on standard JVM does not prove AOT is right; AOT passing on JVM does not prove native has complete metadata.

## 3. Reading support statements for the exact version

### 3.1. Example of comparing Spring Cloud Kubernetes documentation

Documentation reviewed while writing this lesson on **24/11/2026** shows differences across release lines:

| Versioned documentation | Observed support statement scope | How to use this information |
| --- | --- | --- |
| Spring Cloud Kubernetes 3.3.3 | Does not support Spring Boot AOT transformations or native images | Do not treat AOT on JVM as a workaround to claim support |
| Spring Cloud Kubernetes 5.0.5 | Still states AOT/native is unsupported | Do not infer support merely because the major version increased |
| Spring Cloud Kubernetes 5.1.0 | Native docs labeled preview; documents Configuration Watcher build conditions | Evaluate only the described scope; do not treat as confirmation for every starter/client/feature |

Sources for the two unsupported lines: [Spring Cloud Kubernetes 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/index.html), [Spring Cloud Kubernetes 5.0](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/index.html). Preview scope is stated in [Spring Cloud Kubernetes AOT and Native Images](https://docs.spring.io/spring-cloud-kubernetes/reference/native-images.html), which displayed version 5.1.0 at the time of review.

Version-line or unpinned URLs may change content later. When applying to a project, record the displayed version number and cross-check docs for your actual artifacts. This table illustrates how to read evidence, not a pre-selected dependency set for all projects.

### 3.2. Three distinct conclusion levels

- **Supported with conditions:** you may proceed with testing within the described scope after meeting the conditions.
- **Builds/runs in experiments:** proves only that one configuration and set of tested paths passed; does not replace official library support statements.
- **Unconfirmed or unsupported:** keep a supported deployment path, or treat native exploration as an isolated experiment with clear boundaries.

For example, a Kubernetes client having native metadata does not automatically prove Spring Cloud Kubernetes auto-configuration, property sources, or discovery mechanisms are compatible too. The reverse holds as well: core framework having AOT does not guarantee every HTTP transport, codec, or plugin added by the app is right.

## 4. Support is the intersection of multiple layers

You can use the following model to evaluate:

```text
Suitable native candidate
  = compatible version stack
  + functional paths supported by libraries
  + AOT-compatible bean model
  + sufficient metadata for dynamic runtime paths
  + compatible native toolchain and runtime platform
  + passing functional, operational, and performance verification
```

Missing one layer leaves insufficient grounds for a native release. Giving the builder more memory does not fix an incompatible refresh model; adding reflection hints does not grant RBAC to the Pod.

### 4.1. Inventorying the library stack

Before choosing a native profile, record at least the following items for the practice project:

| Component to record | Information to identify | Why |
| --- | --- | --- |
| Java and Spring Boot | Exact versions and accompanying build plugin | Constrains toolchain and AOT mechanics |
| Spring Cloud release train | BOM and actually resolved versions | Select a combination compatible with Spring Boot |
| Spring Cloud Kubernetes | Artifact and version of each module used | Determine integration scope and support statements |
| Kubernetes client | Fabric8 or Kubernetes Java Client, plus transport | Not just the API facade, the implementation must also run |
| Spring Cloud Commons/LoadBalancer | Actively used or pulled transitively | Check context refresh and service IDs |
| Application libraries | JSON, DB drivers, migrations, HTTP clients, observability | Native failures may come from non-Kubernetes dependencies |
| Native Build Tools/GraalVM | Matching plugin, compiler, and Java versions | Metadata and build flags can differ by generation |
| Image platform | Builder/run image, OS, CPU, libc, and CA certificates | A compiled binary is not guaranteed to run inside the target image |

Use a compatible BOM to manage Spring Cloud dependencies, then inspect the resolved dependency tree; do not look only at versions typed directly in the build file. [Spring Cloud: choosing a release train](https://spring.io/projects/spring-cloud/).

Example inspection command in a practice Maven project:

```powershell
.\mvnw.cmd dependency:tree '-Dincludes=org.springframework.cloud:*,io.fabric8:*,io.kubernetes:*'
```

This filter only helps observe the relevant groups; when finalizing conclusions, also inspect transitive dependencies like HTTP transports, JSON codecs, and native libraries. Do not add both Kubernetes client families just to see which builds cleanly.

### 4.2. Evaluation table by functional path

| Functional path | Question to answer before AOT/native | Functional evidence required |
| --- | --- | --- |
| Call Service via DNS | Does the app truly need a Kubernetes client inside? | DNS, HTTP, and TLS work inside target image |
| DiscoveryClient | Are this exact starter, client, and watch/cache path supported? | Instance lookup, Pod replacement, list updates, and reconnect |
| ConfigMap/Secret via API | Are the config loading mechanism and client init compatible? | Reads right namespace, TLS/CA, auth, and missing-permission errors |
| Mounted ConfigMap/Secret | Does Spring only read files/env vars or also refresh context? | Startup value binding and clear update strategy |
| Spring Cloud LoadBalancer | Are service IDs declared ahead of time and is instance source compatible? | Requests use right supplier, handle instance swaps, and empty-instance cases |
| Configuration Watcher | Evaluating the watcher workload or the notified application? | Required detectors included in build; receiver handles via supported mechanism |

Evaluate the exact path used in production. Testing discovery with a mock instance list does not prove the Fabric8 client can authenticate and watch the API from a real Pod.

## 5. Build-time configuration vs. runtime configuration

### 5.1. Bean structure is determined early

Spring AOT processes context structure based on the classpath and the environment active during AOT processing. Properties deciding whether a bean is created, as well as profiles selecting configs, must be accounted for at this stage. [Spring Framework: AOT limitations](https://docs.spring.io/spring-framework/reference/core/aot.html).

Consider the following standalone illustrative configuration:

```java
package example.nativeprobe;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class AuditConfiguration {

    @Bean
    @ConditionalOnProperty(
            name = "feature.audit.enabled",
            havingValue = "true")
    AuditMarker auditMarker() {
        return new AuditMarker("audit");
    }

    public record AuditMarker(String channel) {
    }
}
```

If `feature.audit.enabled` is `false` or unset when AOT evaluates the condition, the `auditMarker` bean is omitted from that output. Setting `FEATURE_AUDIT_ENABLED=true` when starting the native binary will not regenerate an excluded bean.

Conversely, a value like `partner.base-url` read to initialize an existing bean can be supplied at startup, provided the corresponding binding path is supported. Do not infer from bean graph constraints that every configuration value or Secret must be baked into the binary.

| Configuration type | Example | Stage needing attention |
| --- | --- | --- |
| Determines bean existence | `feature.audit.enabled` on `@ConditionalOnProperty` | Environment running AOT |
| Selects config with different beans | `@Profile("cluster")` | Profile active when running AOT |
| Values for existing beans | URL, timeout, business thresholds | Usually supplyable before app startup |
| Alters context structure at runtime | Recreating beans via context refresh | Must verify framework and Spring Cloud limits |
| Data returned by external service | Pod/endpoint list from supported discovery source | Can change at runtime without altering bean graph |

### 5.2. Do not bring production environments into the AOT step

Set the exact structural flags needed when AOT runs, while keeping environment-specific credentials and addresses at runtime. Build configuration must be controlled so it does not accidentally use a personal kubeconfig or call production APIs during code generation.

A build profile can describe the expected topology while Pods supply ConfigMaps/Secrets at startup. If two environments need different bean sets, redesign configuration to share a suitable topology, or publish separately managed variants. Never promise one binary can substitute for arbitrary profiles.

With Maven, `-Pnative` activates a **Maven profile**; `spring.profiles.active` is a **Spring profile**. These two mechanisms do not substitute for each other. JVM properties for the AOT process must also be passed properly to that process. [Spring Boot Maven Plugin: AOT processing and build environment](https://docs.spring.io/spring-boot/maven-plugin/aot.html).

## 6. Reflection, resources, proxies, and metadata

### 6.1. Why can a successful build still fail when calling APIs?

GraalVM needs to know which elements will be accessed dynamically. The primary HTTP happy path may work fine, yet an error-deserialization branch, a retry-only resource, or a rarely invoked proxy may still lack metadata.

| Dynamic mechanism | Example in Kubernetes-integrated app | What to verify |
| --- | --- | --- |
| Reflection/binding | DTO received from partner or model instantiated by codec | Constructors, fields/methods are properly accessible |
| Classpath resources | Templates, schemas, library-bundled configs | Required resources exist inside executable |
| Proxies | Interfaces proxied by libraries at runtime | Interface set and proxy mechanism are supported |
| Java serialization | Paths using `ObjectInputStream` | Appropriate serialization metadata, if actually used |
| JNI/native libraries | Transport, compression, or extra crypto | Matching binaries and libraries for target platform |

Reachability metadata tells the compiler what to retain for dynamic access. It does not restore an arbitrary class-generation mechanism if that mechanism is unsupported in native mode. [GraalVM: reachability metadata](https://www.graalvm.org/latest/reference-manual/native-image/metadata/).

### 6.2. Adding narrowly scoped hints

Prefer metadata/hints provided officially by frameworks and libraries. If application code has an unrecognized dynamic binding or resource-loading path, you can register extra hints; the example below illustrates Spring's API:

```java
package example.nativeprobe;

import org.springframework.aot.hint.RuntimeHints;
import org.springframework.aot.hint.RuntimeHintsRegistrar;
import org.springframework.aot.hint.annotation.RegisterReflectionForBinding;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.ImportRuntimeHints;

@Configuration(proxyBeanMethods = false)
@RegisterReflectionForBinding(PartnerHintsConfiguration.PartnerPayload.class)
@ImportRuntimeHints(PartnerHintsConfiguration.TemplateHints.class)
public class PartnerHintsConfiguration {

    public record PartnerPayload(String code, String description) {
    }

    public static class TemplateHints implements RuntimeHintsRegistrar {
        @Override
        public void registerHints(RuntimeHints hints, ClassLoader classLoader) {
            hints.resources().registerPattern("partner-templates/*.json");
        }
    }
}
```

The example assumes the application actually has that DTO and resource. Do not copy it just because a Kubernetes starter is present; DTOs visible to Spring via endpoint signatures may already be handled by the framework. Registering only actual needs keeps root causes clear and minimizes retained footprint.

If using the tracing agent to collect metadata, exercise representative flows: success, errors, retries, disconnects, and rare branches. The agent only observes executed paths; observed output does not cover the entire program automatically. [GraalVM: tracing agent](https://www.graalvm.org/latest/reference-manual/native-image/metadata/AutomaticMetadataCollection/).

Adding a hint can resolve an identified missing-metadata error. It does not alter Spring Cloud Kubernetes support statements, does not re-enable beans excluded during AOT, and does not turn context refresh into a supported feature.

## 7. Constraints to examine specifically in Spring Cloud Kubernetes

### 7.1. Context refresh and configuration updates

Spring Cloud Commons states that context refresh is not supported with Spring AOT transformations and native images; the corresponding configuration is:

```yaml
spring:
  cloud:
    refresh:
      enabled: false
```

This limitation applies even when running AOT on the JVM. Do not design an update flow relying on `/actuator/refresh` or `@RefreshScope` and assume native is merely swapping artifact formats. [Spring Cloud Context: refresh scope and AOT](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html).

Separate three events for analysis:

1. ConfigMap or Secret on the API server changes.
2. Container receives the new value via the mechanism in use.
3. Application business objects use the new value.

The three events do not imply one another. With environment variables, running processes do not pick up new values. With mounted files, files can update yet beans are not automatically recreated. A suitable strategy may be creating new Pods to bind config at startup; that strategy must also be designed for rollouts, readiness, and business consistency.

For example, changing a promotion threshold does not necessarily require changing the image. Yet if the application currently applies changes via `@RefreshScope`, the team must decide whether to stay on standard JVM or migrate to another verified update mechanism. Disabling refresh while ignoring business update requirements breaks functionality even if the binary boots.

### 7.2. LoadBalancer: know service IDs upfront, not every Pod upfront

Spring Cloud LoadBalancer supports AOT/native provided service IDs are explicitly declared. One way to declare them in AOT configuration is:

```yaml
spring:
  cloud:
    loadbalancer:
      eager-load:
        clients:
          - inventory
          - pricing
```

You can use `@LoadBalancerClient(name = "inventory")` if appropriate for project configuration. This list describes the per-service-ID contexts to prepare; it is not a list of Pod IPs.

However, the instance source must also be compatible. LoadBalancer supporting native does not prove the accompanying Kubernetes DiscoveryClient is supported in your version. [Spring Cloud LoadBalancer: AOT/native conditions](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

If the application only makes standard HTTP calls over Kubernetes Service/DNS, do not add LoadBalancer and DiscoveryClient layers without need. Dropping dependencies must reflect real requirements; never silently alter the routing or algorithm business logic depends on.

### 7.3. Configuration Watcher and preview scope

In the 5.1.0 preview documentation, flags deciding Secret detectors or HA for the **watcher** must be passed to the JVM running `process-aot`. The argument pattern described by the docs is:

```text
-Dspring-boot.aot.jvmArguments=-Dspring.cloud.kubernetes.secrets.enabled=true -Dspring.cloud.kubernetes.configuration.watcher.ha.enabled=true
```

These are structural flags containing no Secret data. Apply them only to the corresponding watcher build pipeline; do not copy them onto every client application. See [Configuration Watcher preview conditions](https://docs.spring.io/spring-cloud-kubernetes/reference/native-images.html).

Watcher may be a separate workload from `catalog-service`. Watcher observing a change does not prove a native receiving application can refresh its context. Evaluate both processes and the update protocol between them separately.

## 8. Progressive verification workflow

The steps below are a workflow for learners to apply to their practice project. Do not run native on a configuration declared unsupported by the library and call a passing build a supported deployment.

```mermaid
flowchart TD
    A[Lock versions and functional paths] --> B{Does docs allow AOT/native evaluation?}
    B -->|No or unclear| C[Stay on JVM or bounded research]
    B -->|Yes within chosen scope| D[Standard JVM tests]
    D --> E[Run AOT on JVM]
    E --> F[Build and test native]
    F --> G[Run exact image on Pod]
    G --> H[Measure and decide release]
```

### 8.1. Step 1: establish a JVM baseline

Keep a runnable JVM build with the same API surface and functional scenarios for comparison. If the baseline already fails API permissions or TLS, fix that operational layer before blaming native.

At minimum, the baseline must prove:

- Receives environment-accurate configuration and never logs credentials.
- Calls dependencies over the expected network path.
- Behaves properly when dependencies return errors or temporarily disconnect.
- Has health endpoints and appropriate readiness/liveness policies.

### 8.2. Step 2: verify Spring AOT output on the JVM

Use the JAR containing AOT code, then enable the corresponding mode at launch:

```powershell
java '-Dspring.aot.enabled=true' -jar .\target\native-probe.jar
```

Run the same functional flows as the baseline. This step catches bean graph and AOT config discrepancies before paying native compilation time. It does not fully test native constraints because the JVM can still perform dynamic accesses that a binary needs explicit metadata for. [Spring Boot: testing AOT on the JVM](https://docs.spring.io/spring-boot/how-to/native-image/testing-native-applications.html).

### 8.3. Step 3: verify the native executable

Once the native build passes, run the actual native binary or image. Do not re-run the JAR on the JVM and call it a native test.

Send requests covering serialization, error handlers, retries, and optional data paths. If a library is only invoked after the first disconnect, starting up and calling a health endpoint has not exercised that path yet.

### 8.4. Step 4: verify on a Pod

Run the image with the target environment's ServiceAccount, namespace, volumes, DNS, CA certificates, and network policies. Test results using a developer machine's kubeconfig do not prove a workload using in-cluster identity works properly.

If the application actually calls the Kubernetes API, maintain least privilege by resource and verb. Native does not remove RBAC requirements. If the app only reads files/env vars and uses DNS, do not add an API client just to be called a Kubernetes app.

## 9. Conditional build command examples

### 9.1. Applicable scope of examples

The commands below target a practice project named `native-probe` that already has a compatible Spring Boot/GraalVM stack and a functional path eligible for native evaluation. They do not confirm all Spring Cloud Kubernetes starters are supported.

Conventions:

- Use PowerShell with the Maven Wrapper or Gradle Wrapper already in the practice project.
- Versions are managed in the project; do not randomly pick Java 21, Java 25, or the latest builder.
- If the docs for your Spring Cloud Kubernetes stack do not yet support AOT/native, use the examples only for an eligible Spring Boot baseline, or continue releasing on JVM.
- Choose Maven or Gradle; do not mix two pipelines to evaluate the same artifact.

### 9.2. Maven: preparing plugins and artifacts

For a project inheriting from `spring-boot-starter-parent`, merge the following `build` section into your existing config:

```xml
<build>
    <finalName>native-probe</finalName>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
        <plugin>
            <groupId>org.graalvm.buildtools</groupId>
            <artifactId>native-maven-plugin</artifactId>
            <configuration>
                <imageName>native-probe</imageName>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The parent provides the necessary profile configuration for the corresponding Spring Boot line. If the project does not use that parent, configure equivalent plugin executions and versions; importing a dependency BOM does not automatically create all AOT executions.

First run JVM tests:

```powershell
.\mvnw.cmd clean verify
```

To test the `feature.audit.enabled` flag from section 5's example, build the AOT JAR with the same expected refresh config:

```powershell
.\mvnw.cmd -Pnative clean package '-Dspring-boot.aot.jvmArguments=-Dspring.cloud.refresh.enabled=false -Dfeature.audit.enabled=true'
java '-Dspring.aot.enabled=true' -jar .\target\native-probe.jar --spring.cloud.refresh.enabled=false --feature.audit.enabled=true
```

Arguments outside `spring-boot.aot.jvmArguments` are read by Maven/plugin; `-D` flags inside are passed to the JVM running AOT processing. Maintain the same structural flags for native builds, not just for the AOT JVM test.

Example creating an executable via Native Build Tools on a machine with a matching native toolchain:

```powershell
.\mvnw.cmd -Pnative native:compile '-Dspring-boot.aot.jvmArguments=-Dspring.cloud.refresh.enabled=false -Dfeature.audit.enabled=true'
```

The output binary depends on the build platform; on Windows it typically has a `.exe` suffix, and a Windows binary cannot be copied into a Linux container to run. Build for the exact target platform. [Spring Boot: two ways to build a native application](https://docs.spring.io/spring-boot/how-to/native-image/developing-your-first-application.html).

### 9.3. Building a native image with Buildpacks

To follow the Linux container path, use a builder with native support and a compatible Java stack. With the Maven config above:

```powershell
.\mvnw.cmd -Pnative spring-boot:build-image '-Dspring-boot.build-image.imageName=native-probe:aot-lab' '-Dspring-boot.aot.jvmArguments=-Dspring.cloud.refresh.enabled=false -Dfeature.audit.enabled=true'
docker run --rm -p 8080:8080 -e SPRING_CLOUD_REFRESH_ENABLED=false -e FEATURE_AUDIT_ENABLED=true native-probe:aot-lab
```

The example assumes the web app listens on port `8080`. Confirm in build logs that the native path was used and inspect the running process in the image; a tag containing the word `native` is not proof.

The builder compiles within its own environment. Pin builder/run image, compiler version, and architecture; do not assume every JDK supported by Spring Boot for JVM execution qualifies for native with your chosen builder.

### 9.4. Gradle: equivalent tasks

For projects already applying the Spring Boot plugin and GraalVM Native Build Tools plugin at matching versions, common tasks include:

| Purpose | PowerShell command |
| --- | --- |
| Test and build JVM | `.\gradlew.bat clean build` |
| Process application AOT | `.\gradlew.bat processAot` |
| Build native executable | `.\gradlew.bat nativeCompile` |
| Run native tests | `.\gradlew.bat nativeTest` |
| Build native image when plugin is configured | `.\gradlew.bat bootBuildImage --imageName=native-probe:aot-lab` |

Configure environment and JVM arguments for `processAot` via the DSL matching your plugin version. Do not copy Maven's `spring-boot.aot.jvmArguments` flag assuming Gradle understands it automatically. [Spring Boot Gradle Plugin: AOT](https://docs.spring.io/spring-boot/gradle-plugin/aot.html).

Each task tests a different layer. `processAot` succeeding does not mean native tests ran; native tests using a test context also do not replace testing the release executable with real runtime configuration.

## 10. Validation scenarios by library stack and features

The table below is a planning template for learners. Keep only rows matching actually used features and record results separately for JVM, JVM AOT, local native, and native on Pod.

| Scenario | How to set up | Outcome to observe |
| --- | --- | --- |
| Startup config binding | Use two non-sensitive URL/timeout sets on the same binary | Runtime values are used properly within built topology |
| Bean condition flag | Build with flag off, then turn flag on only at runtime | Verify excluded bean is not magically added; never release this config |
| Happy-path deserialization | Return payload with representative fields | DTOs and codecs work in native |
| Deserialization/business errors | Return error payload, missing fields, or other valid branches | Error handler hits no hidden metadata failures |
| TLS to Kubernetes API | Use test cluster CA and endpoint | Client trusts certificate properly without disabling TLS checks |
| Valid RBAC | Grant exact namespace-scoped permissions | API accessible as needed without admin privileges |
| Denied RBAC | Remove one permission in a controlled test environment | Clear access error; not confused with native compiler error |
| Pod replacement in `inventory` | Roll out downstream workload in test cluster | Instance list updates and requests recover per design |
| Watch disconnect | Introduce controlled network interruption in lab | Reconnect/resync works with chosen client |
| No available instances | Stop downstream workload in lab | Timeout/fallback meets requirements; no crash on untested branch |
| ConfigMap/Secret change | Apply rollout strategy or designed mechanism | New values take effect on schedule without needing unsupported context refresh |
| Pod restart | Create new Pod with same image and expected config | Identity, mounts, and config reinitialize properly |
| Health and shutdown | Call probes, then stop Pod in lab | Readiness reflects reality; process exits within designed budget |

You do not need native tests for every unit test. Keep fast tests on the JVM and focus native tests on points of divergence; coverage must reflect application execution paths, not just green test counts.

When recording evidence, tie results to commit, dependency graph, AOT flags, native toolchain, image digest, namespace, and scenario. If any of those change, prior conclusions may need re-verification.

## 11. Choosing a deployment option based on real requirements

### 11.1. Case A: using Spring Cloud Kubernetes 3.3.x and refresh

`catalog-service` uses DiscoveryClient, loads ConfigMaps via API, and relies on `@RefreshScope` to update beans. With 3.3 docs stating AOT/native is unsupported, turning on a native profile does not yield a supported deployment path.

The appropriate decision in this example is to stay on standard JVM, optimize startup using measurements, and separate native research if there is a clear goal. Changing the update mechanism or library stack is a design change requiring functional evaluation, not merely toggling build flags.

### 11.2. Case B: Spring Boot using DNS and startup-provided config

The application only calls `http://inventory` via a regular HTTP client, receives config from files/env vars, and accepts rollouts when configuration changes. If Spring Cloud Kubernetes abstractions are not needed, that starter can be omitted from the classpath.

When remaining dependencies have appropriate native support, this is a simpler candidate for evaluating AOT/native. Dropping the starter must preserve agreed business requirements, network paths, and config update workflows. Kubernetes still deploys containers normally without requiring the app to bundle a Kubernetes client.

### 11.3. Case C: testing Configuration Watcher native preview

Evaluate the watcher as a separate workload under the specific preview version. Keep the receiving application on JVM if it still needs mechanisms supported only in that mode. One architecture can use different packaging per workload, provided the update protocol and operability are verified.

Do not escalate "this version's watcher passed experiments" into "all Spring Cloud Kubernetes applications support native."

### 11.4. Evaluating benefits with metrics

Compare under equivalent CPU/memory limits, data, connections, and external dependencies:

- Time from process start until readiness succeeds.
- Time from Pod creation until traffic can be served; this also includes scheduling and image pulling.
- Memory at idle and under representative load.
- Throughput, tail latency, and recovery time after failures.
- Build cost, CI cache footprint, debugging time, and observability.

Do not fold time spent loading config from the API or waiting on dependencies into compiler benefits. Native may initialize the process faster while time to readiness remains dominated by network or application startup work.

## 12. Isolate failures before fixing

| Symptom | Suspected layer | First check |
| --- | --- | --- |
| Standard JVM runs, AOT misses bean | Build-time context structure | Profile, bean conditions, and AOT process JVM arguments |
| AOT JVM runs, native fails reflection/resource | Reachability metadata | Dynamic access type and failing functional branch |
| Native build linking error | Toolchain/system libraries | Compiler, OS/CPU, libc, and native dependencies |
| Image reports file cannot execute | Binary platform | Executable format, architecture, and runtime libraries |
| Native starts yet API returns `Forbidden` | Identity and RBAC | ServiceAccount, namespace, resource types, and permissions |
| TLS handshake error on Pod | Trust/configuration | CA certificate, hostname, transport, and mount paths |
| ConfigMap changes yet bean keeps old value | Update model | Env/file/API, startup binding, and rollout strategy |
| New service not handled by LoadBalancer | Context/service ID and instance source | Was service ID declared at AOT; is supplier compatible? |
| Starts cleanly, fails only on reconnect | Uncovered branch | Watch, retry, codec, and recovery-path metadata |
| Only mock tests pass | Missing integration evidence | Repeat with real artifacts and real client on test cluster |

Do not fix every error by adding hints for entire packages or enabling build-time initialization for all classes. Pinpoint the failing component and stage; runtime state, tokens, or connections must not be captured as fixed executable data.

If a workaround alters the dependency graph or client initialization, document it clearly and re-run affected scenarios. A local workaround does not become an upstream support commitment.

## 13. Hands-on exercise and completion criteria

Perform on a chosen lab project, not on production workloads:

1. List features actually used: DNS, DiscoveryClient, API config, file mounts, LoadBalancer, refresh, and watcher.
2. Lock the version stack, read each component's support statements, and write a scoped conclusion.
3. Mark properties that decide beans; separate them from runtime-supplied URLs, timeouts, and credentials.
4. For unsupported combinations, stop the AOT/native release path and justify the JVM option. For combinations eligible for evaluation, proceed with JVM baseline then AOT JVM.
5. Build native and exercise success, error, retry, and deserialization paths with matching real dependencies.
6. Verify on a Pod using least-privilege identity and permissions; verify health, shutdown, and config updates.
7. Measure gains, document remaining limits, and decide whether to stay on JVM, trial native within the proven scope, or continue research.

Conclusion template for the practice project:

```text
Version stack: Java / Boot / Cloud BOM / Kubernetes / client / GraalVM
In-scope features: ...
Support statement source and doc version: ...
Bean structure and AOT flags: ...
Runtime config sources: ...
Strategy when config changes: ...
JVM / AOT JVM / native / Pod results: ...
Image digest and platform: ...
Unverified limits or scenarios: ...
Deployment decision and rationale: ...
```

The lesson is complete when you can explain why **the exact stack in use** meets or does not meet conditions. Do not use a single successful binary build or an endpoint returning `UP` as a blanket conclusion for every Spring Cloud Kubernetes feature.

### Self-check questions

1. Why is Spring Boot supporting native insufficient to confirm an application using Spring Cloud Kubernetes supports native?
2. If a version line's docs state neither AOT transformations nor native images are supported, does running AOT on the JVM bypass that limitation?
3. How does a bean-deciding flag disabled at AOT differ from a URL for an existing bean supplied at startup?
4. Why should rotating a Secret at runtime never be handled by embedding the real value inside a native executable?
5. Does LoadBalancer needing service IDs upfront mean all Pod IPs must be known at build time?
6. Does Watcher receiving a ConfigMap change event prove the native application can perform context refresh?
7. Which ServiceAccount, RBAC, DNS, and TLS conditions remain untested when running a native executable outside a cluster?
8. When AOT JVM succeeds yet native fails only on the reconnect branch, what evidence do you need before adding metadata?
9. Which metrics will you compare to decide whether native benefits justify build and operational costs?
