# Writing Tests to Verify Your Project's Precedence Order

## Objective and Real-World Scenario

In the `SPRING_CLOUD_KUBERNETES` module, a Spring application integrates with Kubernetes through DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. When a property appears in multiple sources, the value the application uses depends on the loading mechanism, active profiles, source set, and precedence rules of the running version.

Suppose `orders-service` has defaults inside the image, profile-specific configuration, a ConfigMap, a Secret, and an environment variable used for operations. A test that merely confirms "the application starts" does not prove the intended source won. You must deliberately introduce conflicts with dummy data, then verify both the effective value and that all participating sources actually loaded.

This lesson uses examples with **Spring Boot 3.5.x**, **Spring Cloud Kubernetes 3.3.x**, JUnit Jupiter, and AssertJ. Dependencies must follow your project's BOM. Code snippets are material to place into your practice project; they are not a claim that the test suite has already been executed in your environment.

## 1. Turning Precedence Rules into a Test Contract

A test case should answer four questions:

1. Which sources are participating?
2. Which distinct dummy value does each source supply for the same key?
3. Which source is required to win in the project's configuration?
4. What evidence confirms the remaining sources were actually read rather than skipped?

Example contract:

```text
Test key: lab.value
Source A: application.yaml file, value from-base
Source B: imported.yaml file, value from-import
Expected: from-import
Evidence source B loaded: lab.marker-import = import-loaded
Target consumers: Environment and LabProperties
```

Markers are non-sensitive dummy data. Never use real passwords or tokens: assertion failure messages commonly print both expected and actual values.

### Initial Test Matrix

| Relationship to verify | Competing sources | Expectation in example |
| --- | --- | --- |
| Import and declaring document | `application.yaml`, `imported.yaml` | Value from import |
| Profile and base configuration | Base document, `application-prod.yaml` | Profile value for declared keys |
| Environment and Config Data | `LAB_VALUE`, config files | Environment value |
| Java system property and environment | `lab.value`, `LAB_VALUE` | System property value |
| Arguments and the sources above | `--lab.value`, system property, env, files | Argument value |
| ConfigMap and Secret | Same dummy key in both enabled sources | Follows pinned mechanism and version |
| Unreadable required source | Missing resource or missing permissions | Defined error behavior; never succeed via defaults |

This matrix covers the specific sources under test, not the complete ordering of every `PropertySource` type. Spring Boot includes additional sources for testing and other deployment setups. See [Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

## 2. Separating File-Loading Tests from Kubernetes Tests

```mermaid
flowchart TB
    A["Project configuration contract"] --> B["Local Config Data tests"]
    A --> C["Kubernetes integration tests"]
    A --> D["Process or deployed image tests"]
    B --> B1["Files, imports, profiles, binding"]
    C --> C1["Real resolver, real client, namespace, and RBAC"]
    D --> D1["Real env vars, JVM args, command, and entrypoint"]
```

The local tier runs fast and isolates easily. It does not prove the Kubernetes resolver read a ConfigMap or Secret.

The integration tier exercises the real library and client against controlled data sources. It does not substitute for testing the image's entrypoint or how the platform injects environment variables.

The process tier verifies the actual runtime environment of the deployed program. Do not treat a hand-crafted `MapPropertySource` as proof that real container environment variables were tested.

## 3. Creating Config Data Fixtures with Observable Conflicts

Common test dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Use a dedicated fixture directory to avoid accidentally reading real application configuration:

```text
src/test/resources/precedence-lab/
├── application.yaml
├── application-prod.yaml
└── imported.yaml
```

`application.yaml`:

```yaml
spring:
  config:
    import: "classpath:/precedence-lab/imported.yaml"

lab:
  value: "from-base"
  timeout-ms: 1000
  marker-base: "base-loaded"
```

`imported.yaml`:

```yaml
lab:
  value: "from-import"
  timeout-ms: 2000
  marker-import: "import-loaded"
```

`application-prod.yaml`:

```yaml
lab:
  value: "from-prod"
  timeout-ms: 3000
  marker-profile: "prod-loaded"
```

Three distinct values for `lab.value` identify the winning source. Separate marker keys prove each source loaded without depending on the overridden key.

Do not put the same string in every source. If all sources say `expected`, tests cannot detect an order change.

## 4. Writing Local Tests Through the Real Config Data Startup Path

The example below uses plain JUnit and `SpringApplicationBuilder`. It does not use `@SpringBootTest(properties = "lab.value=...")` to inject the very value under test.

Each launch creates a fresh `StandardEnvironment`. The environment and system-property sources are replaced with controlled data inside the test context without mutating global JVM state.

```java
package example.precedence;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

import org.springframework.boot.Banner;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.context.properties.source.ConfigurationProperty;
import org.springframework.boot.context.properties.source.ConfigurationPropertyName;
import org.springframework.boot.context.properties.source.ConfigurationPropertySource;
import org.springframework.boot.context.properties.source.ConfigurationPropertySources;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;
import org.springframework.core.env.SystemEnvironmentPropertySource;

import static org.assertj.core.api.Assertions.assertThat;

class PrecedenceContractTest {

    @ConfigurationProperties(prefix = "lab")
    public record LabProperties(String value, int timeoutMs) {
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(LabProperties.class)
    static class ProbeConfiguration {
    }

    @Test
    void importedFileOverridesItsDeclaringDocument() {
        try (var context = start(Map.of(), Map.of())) {
            assertWinner(context, "from-import");

            assertThat(context.getBean(LabProperties.class).timeoutMs())
                    .isEqualTo(2000);
            assertThat(context.getEnvironment()
                    .getProperty("lab.marker-base"))
                    .isEqualTo("base-loaded");
            assertThat(context.getEnvironment()
                    .getProperty("lab.marker-import"))
                    .isEqualTo("import-loaded");
            assertThat(origin(context.getEnvironment(), "lab.value"))
                    .contains("imported.yaml");
        }
    }

    @Test
    void prodProfileSelectsItsConfiguredValue() {
        try (var context = start(
                Map.of(),
                Map.of(),
                "--spring.profiles.active=prod")) {

            assertWinner(context, "from-prod");

            assertThat(context.getEnvironment().getActiveProfiles())
                    .contains("prod");
            assertThat(context.getEnvironment()
                    .getProperty("lab.marker-profile"))
                    .isEqualTo("prod-loaded");
            assertThat(context.getEnvironment()
                    .getProperty("lab.marker-import"))
                    .isEqualTo("import-loaded");
            assertThat(context.getBean(LabProperties.class).timeoutMs())
                    .isEqualTo(3000);
        }
    }

    @Test
    void environmentSourceOverridesConfigData() {
        try (var context = start(
                Map.of("LAB_VALUE", "from-env"),
                Map.of())) {

            assertWinner(context, "from-env");
            assertThat(context.getEnvironment()
                    .getProperty("lab.marker-import"))
                    .isEqualTo("import-loaded");
        }
    }

    @Test
    void systemPropertySourceOverridesEnvironmentSource() {
        try (var context = start(
                Map.of("LAB_VALUE", "from-env"),
                Map.of("lab.value", "from-system"))) {

            assertWinner(context, "from-system");
        }
    }

    @Test
    void commandLineOverridesOtherConfiguredSources() {
        try (var context = start(
                Map.of("LAB_VALUE", "from-env"),
                Map.of("lab.value", "from-system"),
                "--lab.value=from-cli")) {

            assertWinner(context, "from-cli");
            assertThat(context.getEnvironment()
                    .getProperty("lab.marker-import"))
                    .isEqualTo("import-loaded");
        }
    }

    private static ConfigurableApplicationContext start(
            Map<String, Object> environmentValues,
            Map<String, Object> systemValues,
            String... extraArguments) {

        StandardEnvironment environment = new StandardEnvironment();

        environment.getPropertySources().replace(
                StandardEnvironment.SYSTEM_ENVIRONMENT_PROPERTY_SOURCE_NAME,
                new SystemEnvironmentPropertySource(
                        StandardEnvironment.SYSTEM_ENVIRONMENT_PROPERTY_SOURCE_NAME,
                        environmentValues));

        environment.getPropertySources().replace(
                StandardEnvironment.SYSTEM_PROPERTIES_PROPERTY_SOURCE_NAME,
                new MapPropertySource(
                        StandardEnvironment.SYSTEM_PROPERTIES_PROPERTY_SOURCE_NAME,
                        systemValues));

        List<String> arguments = new ArrayList<>();
        arguments.add(
                "--spring.config.location=classpath:/precedence-lab/");
        arguments.addAll(List.of(extraArguments));

        return new SpringApplicationBuilder(ProbeConfiguration.class)
                .environment(environment)
                .web(WebApplicationType.NONE)
                .bannerMode(Banner.Mode.OFF)
                .logStartupInfo(false)
                .run(arguments.toArray(String[]::new));
    }

    private static void assertWinner(
            ConfigurableApplicationContext context,
            String expected) {

        assertThat(context.getEnvironment().getProperty("lab.value"))
                .isEqualTo(expected);
        assertThat(context.getBean(LabProperties.class).value())
                .isEqualTo(expected);
    }

    private static String origin(
            ConfigurableEnvironment environment,
            String key) {

        ConfigurationPropertyName name =
                ConfigurationPropertyName.of(key);

        for (ConfigurationPropertySource source
                : ConfigurationPropertySources.get(environment)) {

            ConfigurationProperty property =
                    source.getConfigurationProperty(name);

            if (property != null) {
                assertThat(property.getOrigin()).isNotNull();
                return property.getOrigin().toString();
            }
        }

        throw new AssertionError("Expected synthetic key was not found");
    }
}
```

### What This Test Suite Verifies

`spring.config.location` is passed via argument to select the fixture directory and replace the default location set. Files are loaded by Config Data rather than manually reading YAML and sorting it yourself.

`ProbeConfiguration` is a minimal configuration for local testing. It does not enable the application's full auto-configuration and does not call Kubernetes. Therefore, this test suite verifies local Config Data loading and binding, not the full deployment configuration of `orders-service`.

`SystemEnvironmentPropertySource` models how `LAB_VALUE` maps. It does not alter OS environment variables. To test variables supplied by a real entrypoint or container, use the process tier.

The pair of assertions on `Environment` and `LabProperties` catches mismatches between resolution outcomes and binding outcomes. For project lists, maps, or complex types, add assertions on the bound object rather than reading a single string key.

### Checking Origin Without Hardcoding the Full Description String

`ConfigurationProperty` can carry origin metadata. The example checks only the relevant resource name instead of matching an entire string containing absolute paths and line numbers.

Not every source supplies origins in the same format. For sources without origin metadata, use markers and appropriate adapter metadata rather than assuming a fixed origin string. See the API docs for [ConfigurationProperty](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/context/properties/source/ConfigurationProperty.html) and [ConfigurationPropertySources](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/context/properties/source/ConfigurationPropertySources.html).

## 5. Avoid Letting the Test Framework Supply the Winning Value

An approach that fails to prove the ConfigMap/Secret relationship:

```java
@SpringBootTest(properties = "lab.value=from-configmap")
class MisleadingPrecedenceTest {
    // Asserting lab.value == from-configmap only proves the test property took effect.
}
```

Similarly, if `@TestPropertySource`, `@DynamicPropertySource`, or an `addFirst` helper inserts `lab.value`, the outcome can be decided by the test harness rather than the sources being verified.

Distinguish two categories of properties:

| Role | Example | May be supplied by harness? |
| --- | --- | --- |
| Controlling the test environment | Namespace, fixture name, mock server address | Yes, when aligned with the goal |
| Value being verified | `lab.value` | Supply only from the exact source that test case targets |
| Test expectation | `from-configmap` in assertions | Yes, but never inject it back into `Environment` under the tested key |

Using `@DynamicPropertySource` to pass a test server address can be valid. Using it to also inject the expected value of the competing key defeats the test. The framework documents the high precedence of dynamic properties in [DynamicPropertySource documentation](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/context/DynamicPropertySource.html).

If using `ApplicationContextRunner`, do not assume a minimal context automatically runs the full Config Data pipeline like the application. When file loading is needed, configure an appropriate initializer or startup path. `ConfigDataApplicationContextInitializer` is a tool provided by Spring Boot; its capabilities and limits are covered in [Test Utilities](https://docs.spring.io/spring-boot/3.5/reference/testing/test-utilities.html).

## 6. Writing Integration Tests with Real ConfigMaps and Secrets

For projects using Config Data, integration tests must exercise the `kubernetes:` resolver, the real client, and controlled Kubernetes resources. A mock returning a property map tests only what you simulated.

### 6.1. Integration Environment Prerequisites

Prepare beforehand:

- The same client family and Spring Cloud Kubernetes version as the project.
- A practice namespace or an isolated namespace per CI job.
- Fixture ConfigMap and Secret inside that namespace.
- An identity holding the exact permissions and API connectivity the client needs.
- A test process that injects no extra `lab.value` outside the sources under test.

The example chooses namespace `precedence-lab-001`. In CI, create a fresh namespace per run, apply fixtures, and clean up that run's resources on completion, even when tests fail.

Sample starter:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

If your project uses Kubernetes Java Client, keep that exact client family's starter for testing. Do not switch clients just to make a test easier to run and treat the result as equivalent to deployment.

### 6.2. Dedicated Integration Configuration Document

Create fixture `src/test/resources/kubernetes-contract/application.yaml` in your practice project:

```yaml
spring:
  application:
    name: precedence-probe
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        fail-fast: true
        name: precedence-cm
        include-profile-specific-sources: false
      secrets:
        enabled: true
        enable-api: true
        fail-fast: true
        name: precedence-secret
        include-profile-specific-sources: false
      discovery:
        enabled: false
      reload:
        enabled: false

lab:
  value: "from-local"
```

The namespace will be supplied by the harness as a control input. Disabling profile-specific sources keeps the baseline case focused strictly on the two named resources. Do not mix legacy bootstrap with `spring.config.import`. See [Kubernetes PropertySource implementations 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

### 6.3. Two Resources Sharing a Key with Distinct Markers

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: precedence-cm
  namespace: precedence-lab-001
data:
  lab.value: "from-configmap"
  lab.marker-configmap: "cm-loaded"
---
apiVersion: v1
kind: Secret
metadata:
  name: precedence-secret
  namespace: precedence-lab-001
type: Opaque
stringData:
  lab.value: "from-secret"
  lab.marker-secret: "secret-loaded"
```

This is a fixture Secret containing dummy data, not real credentials.

Spring Cloud Kubernetes 3.3 documentation specifies that when both ConfigMaps and Secrets are enabled and share a property, the ConfigMap value has higher precedence. Therefore, the test below expects `from-configmap`, rather than assuming Secrets must win because they are more sensitive. See [Order of ConfigMaps and Secrets 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/order_of_configMaps_and_secrets.html).

This expectation is tied to the chosen mechanism and version. When upgrading versions or changing loading modes, re-run the contract rather than applying one universal precedence table across every project.

### 6.4. Integration Test Class

Place in the same package as `PrecedenceContractTest` to reuse the `LabProperties` record:

```java
package example.precedence;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.springframework.boot.Banner;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.Configuration;

import static org.assertj.core.api.Assertions.assertThat;

@Tag("kubernetes")
class KubernetesPrecedenceIT {

    @Configuration(proxyBeanMethods = false)
    @EnableAutoConfiguration
    @EnableConfigurationProperties(
            PrecedenceContractTest.LabProperties.class)
    static class ClusterProbeConfiguration {
    }

    @Test
    void configMapWinsWhenBothRemoteSourcesAreLoaded() {
        try (var context = start()) {
            assertRemoteSourcesLoaded(context);
            assertWinner(context, "from-configmap");
        }
    }

    @Test
    void disablingConfigMapExposesSecretValue() {
        try (var context = start(
                "--spring.cloud.kubernetes.config.enabled=false")) {

            assertThat(context.getEnvironment()
                    .getProperty("lab.marker-configmap"))
                    .isNull();
            assertThat(context.getEnvironment()
                    .getProperty("lab.marker-secret"))
                    .isEqualTo("secret-loaded");
            assertWinner(context, "from-secret");
        }
    }

    @Test
    void commandLineWinsWhileRemoteSourcesRemainLoaded() {
        try (var context = start("--lab.value=from-cli")) {
            assertRemoteSourcesLoaded(context);
            assertWinner(context, "from-cli");
        }
    }

    private static ConfigurableApplicationContext start(
            String... extraArguments) {

        String namespace = System.getenv("CONTRACT_NAMESPACE");

        if (namespace == null || namespace.isBlank()) {
            throw new IllegalStateException(
                    "CONTRACT_NAMESPACE is required");
        }

        if (System.getenv("LAB_VALUE") != null
                || System.getProperty("lab.value") != null) {
            throw new IllegalStateException(
                    "Remove unrelated lab.value overrides before this test");
        }

        List<String> arguments = new ArrayList<>();
        arguments.add(
                "--spring.config.location=classpath:/kubernetes-contract/");
        arguments.add(
                "--spring.cloud.kubernetes.config.namespace=" + namespace);
        arguments.add(
                "--spring.cloud.kubernetes.secrets.namespace=" + namespace);
        arguments.addAll(List.of(extraArguments));

        return new SpringApplicationBuilder(
                ClusterProbeConfiguration.class)
                .web(WebApplicationType.NONE)
                .bannerMode(Banner.Mode.OFF)
                .logStartupInfo(false)
                .run(arguments.toArray(String[]::new));
    }

    private static void assertRemoteSourcesLoaded(
            ConfigurableApplicationContext context) {

        assertThat(context.getEnvironment()
                .getProperty("lab.marker-configmap"))
                .isEqualTo("cm-loaded");
        assertThat(context.getEnvironment()
                .getProperty("lab.marker-secret"))
                .isEqualTo("secret-loaded");
    }

    private static void assertWinner(
            ConfigurableApplicationContext context,
            String expected) {

        assertThat(context.getEnvironment().getProperty("lab.value"))
                .isEqualTo(expected);
        assertThat(context.getBean(
                PrecedenceContractTest.LabProperties.class).value())
                .isEqualTo(expected);
    }
}
```

This tier keeps the real environment so the client can use kubeconfig or a prepared workload identity. Consequently, CI must also control other sources such as `SPRING_APPLICATION_JSON`, JVM arguments, and inherited profiles. The two guard checks in code do not replace full process isolation.

`ClusterProbeConfiguration` verifies the config-loading path and binding with the necessary auto-configuration. It does not start all business configuration of the real application. If the project classpath also includes databases, messaging, or infrastructure-dependent components, provide matching fixtures or a probe module with controlled dependencies. Never strip out the very resolver, client, or source under test just to make tests pass.

### Why Is the ConfigMap-Disabled Case Needed?

If you only assert `from-configmap`, a configuration that forgot to enable Secrets can still pass that check. The Secret marker and the ConfigMap-disabled test case add proof that the Secret source participated and can supply the value when the ConfigMap source is absent.

The CLI case also requires markers from both sources. Without markers, receiving `from-cli` might only prove the app ran with command-line arguments without reading Kubernetes at all.

## 7. Running Each Tier in the Pipeline and Reporting Accurate Scope

One Maven convention names local tests `*Test` and integration tests `*IT`. Maven Failsafe must be configured to run the integration group; merely adding `@Tag` does not create a CI job by itself.

If the project uses Maven, declare Failsafe goals per your project's plugin management:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

The plugin version should be governed by parent/plugin management or pinned explicitly by the project. The example avoids imposing a version outside your active dependency management system.

Illustrative commands for a project with Maven Wrapper on Windows:

```powershell
.\mvnw.cmd '-Dtest=PrecedenceContractTest' test
```

Once the cluster and fixtures are ready:

```powershell
$env:CONTRACT_NAMESPACE = 'precedence-lab-001'
.\mvnw.cmd '-Dit.test=KubernetesPrecedenceIT' verify
```

Do not report "Kubernetes tests passed" if only the first command ran. For mandatory integration jobs, a missing namespace, missing permissions, or cluster connectivity failure must be reported as an infrastructure or test failure—never silently skipped while claiming the pipeline verified the contract.

If your project uses another build tool, configure an equivalent test group and still verify the count of test cases that actually executed.

## 8. Adding Process-Level Tests for Real Launch Behavior

Local tests modeled the two system sources without mutating global environment variables. Add process-level tests when the contract involves:

- Environment variables injected by Kubernetes or an entrypoint.
- Java system properties passed by a launch script via `-D`.
- Application arguments after `-jar`.
- Mounted file paths and the process working directory.
- Images packaged with exact-version configuration documents.

A process test should have a clear result protocol: launch the project artifact or image, wait for readiness within a bounded timeout, read a diagnostic result containing only dummy markers, and check the exit code or termination status.

Example matrix:

| File/remote value | Environment variable | JVM property | Application arg | Expected |
| --- | --- | --- | --- | --- |
| `from-configmap` | `LAB_VALUE=from-env` | Omitted | Omitted | `from-env` |
| `from-configmap` | `LAB_VALUE=from-env` | `-Dlab.value=from-system` | Omitted | `from-system` |
| `from-configmap` | `LAB_VALUE=from-env` | `-Dlab.value=from-system` | `--lab.value=from-cli` | `from-cli` |

With JUnit, you can use `ProcessBuilder.environment()` to supply variables to a **child process**. That differs from trying to mutate the running JVM's environment variables via reflection.

JVM properties go before `-jar`; application arguments go after the JAR filename. Tests should run the exact command your deployment uses, because entrypoints may append or transform arguments.

The harness must clean up processes/containers in `finally`, enforce timeouts, and retain non-sensitive evidence on failure. If the job inherits environment variables, strip any overrides outside the matrix before running. Never use fixed sleeps and assume the application is ready.

## 9. Extending from Examples to Your Project's Configuration Contract

Once the foundational relationships are clear, pick conflicts that can occur in your real project:

| Project characteristic | Tests to include |
| --- | --- |
| Multiple named ConfigMap sources | Key collisions across sources and markers confirming each source |
| Sources selected by labels | Key-collision behavior; avoid relying on unguaranteed resource ordering |
| Profile-specific sources | Active profiles, base resource, profile resource, and winning source |
| Per-source prefixes | Final keys after prefixing; avoid collisions or double-prefixing |
| Embedded YAML/properties documents | Direct keys and keys parsed from documents |
| Lists or maps in `@ConfigurationProperties` | Full bound structure per contract, not just one element |
| Mandatory sources | Behavior on missing source, missing key, parse error, or denied permissions |
| Configuration Watcher | Before/after update state and which beans/clients actually receive changes |

Do not lump everything into one giant test. Each test should isolate a specific relationship; on failure, the test name and fixture alone should point toward the changed source.

For version-upgrade testing, keep the project-approved expectations unchanged and run against the new dependencies. If results differ, investigate the mechanism change before editing expected values. Immediately updating expected values to match actual turns regressions into green tests.

If your project adopts a contract different from framework defaults, an explicit configuration or extension must implement that choice. An assertion alone never changes runtime precedence.

## 10. Tests That Pass Green Yet Prove Nothing About Precedence

### Supplying the Expected Value from a High-Precedence Test Source

The test gets the right value without going through the two sources being compared. Fix this by removing the override on the target key and creating the conflict inside real fixtures.

### Sorting `PropertySource`s Manually and Testing the Order You Built

A test calling `addFirst` for source A and asserting A wins only verifies a structure you assembled yourself. That can help when testing a custom ordering extension your project wrote, yet does not prove the Kubernetes adapter registers sources as assumed.

### Failing to Verify the Losing Source Actually Loaded

If source B fails to connect and gets skipped, A winning does not prove A has higher precedence than B. Use markers or corresponding loading evidence.

### Reading Only `Environment` When Business Logic Uses a Bound Object

A bean may be instantiated at a different time, use a different prefix, or hold stale data. When project behavior depends on a bean, assertions must touch that exact object.

### Reusing a Mutated Context Across Multiple Tests

Profiles, property sources, or refresh state from an earlier test can bleed into later tests. Examples in this lesson create and close a context per test case. If using Spring TestContext caching, keep configuration differences explicit and dirty the context only when truly necessary.

### Mutating Global System Properties During Parallel Test Runs

Calling `System.setProperty` and forgetting to restore it pollutes other tests. Prefer isolated environments for logic tests or child processes for realistic tests. If global state is unavoidable, restore it in `finally` and control concurrent execution.

### Matching the Entire Source Name String

CI machine paths, namespace names, origin formatting, and line numbers can vary while the value contract stays identical. Write assertions strong enough to verify the relevant source without coupling to details outside the contract.

## 11. Recording Results So Others Can Reproduce Them

A useful test report can include:

```text
Mechanism: Config Data
Versions: taken from the run's dependency lock/BOM
Kubernetes client: client family used by the project
Profiles: list for the test case
Key: lab.value, dummy data
Competing sources: ConfigMap precedence-cm and Secret precedence-secret
ConfigMap marker: observed
Secret marker: observed
Expected: from-configmap
Actual: from-configmap
LabProperties binding: matched
Scope: resolver/client integration; image entrypoint not yet verified
```

If only local fixtures ran, record the scope strictly as local. If the integration job did not run or was blocked by infrastructure, report that separately rather than inferring cluster behavior from other tests.

What needs protecting is a repeatable contract: the same sources, the same activation conditions, the same loading mechanism, and the same binding must reproduce the project-approved outcome. Markers and assertions on the actual consuming object catch regressions before they turn into deployment incidents.
