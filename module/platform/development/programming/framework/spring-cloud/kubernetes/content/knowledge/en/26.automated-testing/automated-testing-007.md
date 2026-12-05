# Testing Required, Optional, and Fail-Fast Configuration Loading

A Spring application can fail to load configuration because a source does not exist, lacks permissions, loses connectivity, or contains invalid data. These situations require different expectations. If everything is collapsed into “use defaults whenever unreadable”, the application might start with a configuration the deployment team never approved.

This lesson belongs to the **Automated Testing** chapter of the **SPRING_CLOUD_KUBERNETES** module. It focuses on how to test loading policies for ConfigMaps, Secrets, and configuration sources consumed by Spring. Tests connect directly to RBAC, Pod startup state, and configuration update requirements; DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher only participate when a scenario actually requires them.

After this lesson, you will be able to:

- Distinguish required sources, required values, and optional-to-omit features.
- Test `optional:` along the real Config Data loading path.
- Verify fail-fast without confusing an empty source with an API access error.
- Design a test matrix for missing sources, HTTP 403, timeouts, and invalid data.
- Control retries, wait durations, and observable evidence when running on Kubernetes.

## 1. Write the Policy Before Writing Tests

Suppose the `catalog` service has:

- Required routing configuration so it knows which service to call.
- A configuration revision marker to identify inputs.
- A product-recommendations toggle, defaulting to off if the supplementary source does not yet exist.
- Required credentials whenever a feature requiring authentication is enabled.

Saying “configuration is optional” is not clear enough. You must answer optional at which layer:

| Layer | Example | What Must Be Defined |
| --- | --- | --- |
| Config Data source | Imported file might not exist yet | Should location/resource-not-found errors be ignored? |
| Kubernetes resource | ConfigMap or Secret might not be created yet | How does the API/mount reader handle absence? |
| Application value | `service-id` must not be missing | Which default value or validation applies? |
| Feature | Product recommendations can stay off | When the source is absent, what fallback behavior is acceptable? |

An optional source can still contain invalid data once it appears. A required source can still exist yet lack a needed business key.

Therefore, each test scenario should state:

~~~text
Loading path: file import / Kubernetes API / volume / environment variable
Input: present, missing, denied, timeout, or invalid data
Policy: allow fallback or halt startup
Expected outcome: application state and actual effective values
Evidence: exception/cause, API requests, configuration bean, or container state
~~~

Do not treat “the test threw no exception” as sufficient without knowing which configuration the application actually used.

## 2. Distinguishing optional, fail-fast, and Validation

The startup flow can be described as:

~~~mermaid
flowchart TD
    A["Start loading source"] --> B{"Did loading path find the source?"}
    B -->|No| C["Handle per loader and source contract"]
    B -->|Yes| D["Read and parse data"]
    C --> E{"Allowed to continue?"}
    E -->|No| F["Startup fails"]
    E -->|Yes| G["Remaining property set and fallbacks"]
    D --> H{"Read/parse succeeded?"}
    H -->|No| I["Error policy, fail-fast, and retry"]
    I --> E
    H -->|Yes| G
    G --> J["Binding and validation"]
    J --> K{"Is application data valid?"}
    K -->|No| F
    K -->|Yes| L["Application starts with resolved configuration"]
~~~

### 2.1. `optional:` Belongs to the Config Data Contract

For Spring Boot file sources:

~~~yaml
spring:
  config:
    import: "optional:file:/etc/catalog/extra.properties"
~~~

The `optional:` prefix allows startup to continue when the corresponding location/resource is not found. It does not mean every exception is ignored, nor does it guarantee the configuration bean will pass validation afterward.

For example:

- Optional file absent, required values provided by another source: startup can succeed.
- Optional file absent, required value has no remaining source: validation can still fail startup.
- File exists with broken YAML or an unconvertible value: the corresponding failure must be verified.

This belongs to [Spring Boot — Optional Locations](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files.optional). When using an external system's loader, also check how that loader represents errors; do not treat every network failure as “not found”.

### 2.2. Spring Cloud Kubernetes Fail-Fast

The policy properties dedicated to the two source kinds are:

~~~properties
spring.cloud.kubernetes.config.fail-fast=true
spring.cloud.kubernetes.secrets.fail-fast=true
~~~

They govern error handling when reading the respective sources via Spring Cloud Kubernetes. Do not confuse them with `spring.cloud.config.fail-fast`, which belongs to Spring Cloud Config.

Fail-fast also does not mean “never retry”. If retry is configured and active, halting may happen after permitted attempts complete. [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html) documents the relevant fail-fast and retry properties.

### 2.3. Validation Checks the Final Data

For example, `@NotBlank` on `serviceId` requires the bean not to receive a missing or blank string. It does not verify which ConfigMap supplied that value.

If a CI machine accidentally supplies a valid `service-id` via an environment variable, validation can pass even when the intended source was never loaded. Tests must check a dedicated marker value and isolate external sources when verifying the loading path.

## 3. Preparing Layered Test Suites

The Spring Boot examples below use **Java 17 or higher, Spring Boot 3.5.x, JUnit Jupiter, and AssertJ**. The Spring Cloud Kubernetes core tests specifically reference **v3.3.0 source code** to clarify the behavior and APIs used in the examples.

A real project must lock down a compatible Spring Boot/Spring Cloud/Spring Cloud Kubernetes version set. Tests touching internal library support APIs should be reviewed on upgrades; do not treat one tag's behavior as a promise for every future release.

Basic dependencies in a project using Spring Boot dependency management:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

Split evidence across three layers:

| Test Layer | What It Executes | What Remains Unproven |
| --- | --- | --- |
| Spring Boot Config Data | Loads real files in temp directory, starts up, and binds bean | Kubernetes API, RBAC |
| Spring Cloud Kubernetes source-loading core | Executes named-source handling code with controlled supplier | HTTP client, ServiceAccount identity, full bootstrap path |
| API or cluster integration | Runs real client/loader with defined API scenarios | Behavior in other environments without matching evidence |

To test the import process, the example uses `SpringApplication` instead of injecting properties directly into a minimal context. [SpringApplication](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/SpringApplication.html) goes through Spring Boot's environment preparation phase, where Config Data is processed.

## 4. Application Configuration Model for Observing Results

~~~java
package com.example.catalog.config;

import jakarta.validation.constraints.NotBlank;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "catalog.runtime")
public record CatalogRuntimeProperties(
    @NotBlank
    String serviceId,

    @NotBlank
    String configRevision,

    @DefaultValue("false")
    boolean recommendationsEnabled
) {
}
~~~

In this example:

- `service-id` and `config-revision` are required values.
- `recommendations-enabled` has an explicit fallback of `false`.
- `config-revision` is a non-sensitive marker to verify whether a source was loaded and overridden.
- The `catalog.runtime.*` keys are application-defined; they do not automatically configure discovery or load-balancing clients.

Markers aid observation but do not authenticate the source by themselves. If multiple sources can supply the same marker, tests must still control sources and precedence.

## 5. Testing Required and Optional File Sources via Real Config Data

The test suite below creates fixture files with `@TempDir`. Each scenario loads an explicitly specified base file without relying on `application.yaml` from the current working directory.

~~~java
package com.example.catalog.config;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.yaml.snakeyaml.error.YAMLException;

import org.springframework.boot.Banner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.autoconfigure.ImportAutoConfiguration;
import org.springframework.boot.autoconfigure.validation.ValidationAutoConfiguration;
import org.springframework.boot.context.config.ConfigDataNotFoundException;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.context.properties.bind.BindException;
import org.springframework.boot.context.properties.bind.validation.BindValidationException;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.StandardEnvironment;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class ConfigDataLoadingPolicyTest {

    @TempDir
    Path directory;

    private static final String LOCAL_VALID = """
        catalog.runtime.service-id=catalog
        catalog.runtime.config-revision=local-001
        """;

    private static final String LOCAL_WITHOUT_REVISION = """
        catalog.runtime.service-id=catalog
        """;

    @Test
    void requiredSourceIsLoaded() throws IOException {
        Path remote = writeFixture("required.properties", """
            catalog.runtime.config-revision=required-002
            """);

        try (var context = start(
                remote.toUri().toString(),
                LOCAL_WITHOUT_REVISION)) {
            var properties =
                context.getBean(CatalogRuntimeProperties.class);

            assertThat(properties.serviceId()).isEqualTo("catalog");
            assertThat(properties.configRevision())
                .isEqualTo("required-002");
            assertThat(properties.recommendationsEnabled()).isFalse();
        }
    }

    @Test
    void requiredMissingSourceFailsEvenWhenLocalValuesAreValid() {
        String missing = directory.resolve("missing.properties")
            .toUri().toString();

        assertThatThrownBy(() -> startAndClose(missing, LOCAL_VALID))
            .satisfies(failure ->
                assertThat(findCause(
                    failure, ConfigDataNotFoundException.class))
                    .isNotNull());
    }

    @Test
    void optionalMissingSourceUsesApprovedFallback() throws IOException {
        String missing = directory.resolve("missing.properties")
            .toUri().toString();

        try (var context = start(
                "optional:" + missing,
                LOCAL_VALID)) {
            var properties =
                context.getBean(CatalogRuntimeProperties.class);

            assertThat(properties.serviceId()).isEqualTo("catalog");
            assertThat(properties.configRevision())
                .isEqualTo("local-001");
            assertThat(properties.recommendationsEnabled()).isFalse();
        }
    }

    @Test
    void optionalPresentSourceIsStillLoaded() throws IOException {
        Path extra = writeFixture("extra.properties", """
            catalog.runtime.config-revision=optional-003
            catalog.runtime.recommendations-enabled=true
            """);

        try (var context = start(
                "optional:" + extra.toUri(),
                LOCAL_VALID)) {
            var properties =
                context.getBean(CatalogRuntimeProperties.class);

            assertThat(properties.configRevision())
                .isEqualTo("optional-003");
            assertThat(properties.recommendationsEnabled()).isTrue();
        }
    }

    @Test
    void optionalMissingSourceDoesNotBypassRequiredValueValidation() {
        String missing = directory.resolve("missing.properties")
            .toUri().toString();

        assertThatThrownBy(() -> startAndClose(
                "optional:" + missing,
                LOCAL_WITHOUT_REVISION))
            .satisfies(failure ->
                assertThat(findCause(
                    failure, BindValidationException.class))
                    .isNotNull());
    }

    @Test
    void optionalPresentSourceWithInvalidValueFails() throws IOException {
        Path invalid = writeFixture("invalid.properties", """
            catalog.runtime.recommendations-enabled=not-a-boolean
            """);

        assertThatThrownBy(() -> startAndClose(
                "optional:" + invalid.toUri(),
                LOCAL_VALID))
            .satisfies(failure ->
                assertThat(findCause(failure, BindException.class))
                    .isNotNull());
    }

    @Test
    void optionalPresentSourceWithMalformedYamlFails() throws IOException {
        Path invalidYaml = writeFixture(
            "invalid.yaml", "catalog: [\n");

        assertThatThrownBy(() -> startAndClose(
                "optional:" + invalidYaml.toUri(),
                LOCAL_VALID))
            .satisfies(failure ->
                assertThat(findCause(failure, YAMLException.class))
                    .isNotNull());
    }

    private ConfigurableApplicationContext start(
            String importLocation, String localValues)
            throws IOException {
        Path base = writeFixture(
            "base.properties",
            "spring.config.import=" + importLocation + "\n"
                + localValues);

        var environment = new StandardEnvironment();
        environment.getPropertySources().remove(
            StandardEnvironment.SYSTEM_ENVIRONMENT_PROPERTY_SOURCE_NAME);
        environment.getPropertySources().remove(
            StandardEnvironment.SYSTEM_PROPERTIES_PROPERTY_SOURCE_NAME);

        var application = new SpringApplication(TestConfiguration.class);
        application.setEnvironment(environment);
        application.setWebApplicationType(WebApplicationType.NONE);
        application.setBannerMode(Banner.Mode.OFF);
        application.setLogStartupInfo(false);
        application.setRegisterShutdownHook(false);

        return application.run(
            "--spring.config.location=" + base.toUri(),
            "--spring.main.cloud-platform=none",
            "--spring.cloud.bootstrap.enabled=false",
            "--spring.cloud.kubernetes.enabled=false");
    }

    private void startAndClose(
            String importLocation, String localValues)
            throws IOException {
        try (var context = start(importLocation, localValues)) {
            // Close the context even if a negative case unexpectedly starts.
        }
    }

    private Path writeFixture(String name, String content)
            throws IOException {
        return Files.writeString(
            directory.resolve(name),
            content,
            StandardCharsets.UTF_8);
    }

    private static <T extends Throwable> T findCause(
            Throwable failure, Class<T> expectedType) {
        for (Throwable current = failure;
                current != null;
                current = current.getCause()) {
            if (expectedType.isInstance(current)) {
                return expectedType.cast(current);
            }
        }
        return null;
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(CatalogRuntimeProperties.class)
    @ImportAutoConfiguration(ValidationAutoConfiguration.class)
    static class TestConfiguration {
    }
}
~~~

### 5.1. Why Does the Required Test Still Supply Valid Local Values?

The `requiredMissingSourceFailsEvenWhenLocalValuesAreValid` test intentionally supplies complete business values locally. The expectation is still failure because the imported location is required.

That ensures the test checks the source-loading contract itself, rather than failing coincidentally due to a missing field after the loader skipped the source.

For file sources, [ConfigDataNotFoundException](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/context/config/ConfigDataNotFoundException.html) is the parent type for location- or resource-not-found errors. Using the parent type here avoids coupling the test to an unnecessary subclass.

### 5.2. Why Are Both Absent and Present Optional Cases Needed?

If you only test an absent optional source, a loader that never reads that source at all would produce the exact same test result.

The present-optional test verifies that the marker and feature toggle actually changed. The two invalid-data tests confirm `optional:` is not treated as “ignore every error when the source appears”.

The malformed YAML test targets a different boundary than the binding test: when the parser cannot read the document, execution never reaches converting a value into a boolean.

### 5.3. Isolating Tests from Personal Environments

The helper removes system properties and environment variables from the test application's `Environment` without modifying global process state. It uses an absolute base file in a temporary directory and does not start a web server.

The Kubernetes-disabling flags in the helper apply solely to this file-source test group. Never reuse the same helper with those flags and claim the `kubernetes:` path was tested.

For projects with custom environment post-processors or listeners, keep controlling those components as well. Avoid letting file-policy tests accidentally read kubeconfig or call external APIs.

## 6. Missing ConfigMap Is Not Automatically a Fail-Fast Error

Do not copy `file:` source expectations verbatim onto `kubernetes:`.

In Spring Cloud Kubernetes **v3.3.0** source code, `NamedSourceData.compute(...)` returns an empty source if the supplier finds none of the named sources. That branch does not throw an exception merely because `failFast=true`. Only when the supplier throws an exception does `ConfigUtils.onException(...)` decide whether to rethrow or log and skip.

You can inspect [NamedSourceData v3.3.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/NamedSourceData.java) and [ConfigUtils v3.3.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ConfigUtils.java) directly.

Consequences for test design:

- Include a case for “API succeeds, yet the named ConfigMap does not exist”.
- Include a separate case for “reading the API raises an error”.
- Do not use `fail-fast=true` as sole proof that every named resource in config must exist.
- If a value is mandatory for the application, add validation and avoid accidental fallbacks hiding missing sources.
- If the requirement mandates the exact source resource exist, check presence/provenance per design rather than merely checking that a final string is non-empty.

This behavior applies to the referenced tag. When upgrading versions or switching between Fabric8 and Kubernetes Java Client, re-run behavioral spec tests along the real path.

### 6.1. Testing Source Handling with Library Core Code

The test group below needs `spring-cloud-kubernetes-commons` on the test classpath, pinned by the project's dependency set. It may already be present transitively via the config starter; do not add a conflicting version.

Example using v3.3.0 APIs:

~~~java
package com.example.catalog.config;

import java.util.LinkedHashSet;

import org.junit.jupiter.api.Test;

import org.springframework.cloud.kubernetes.commons.config.ConfigUtils;
import org.springframework.cloud.kubernetes.commons.config.MultipleSourcesContainer;
import org.springframework.cloud.kubernetes.commons.config.NamedSourceData;
import org.springframework.cloud.kubernetes.commons.config.SourceData;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class NamedSourceFailurePolicyTest {

    @Test
    void failFastPropagatesSupplierFailure() {
        var apiFailure =
            new IllegalArgumentException("simulated source read failure");

        NamedSourceData source = failingSource(apiFailure);

        assertThatThrownBy(() -> read(source, true))
            .isInstanceOf(IllegalStateException.class)
            .hasCause(apiFailure);
    }

    @Test
    void nonFailFastDoesNotProduceUsableBusinessConfiguration() {
        var apiFailure =
            new IllegalArgumentException("simulated source read failure");

        SourceData result = read(failingSource(apiFailure), false);

        assertThat(result).isNotNull();
        assertThat(result.sourceData())
            .doesNotContainKey("catalog.runtime.config-revision");
    }

    @Test
    void emptyLookupResultDoesNotThrowEvenWithFailFast() {
        NamedSourceData source = new NamedSourceData() {
            @Override
            public MultipleSourcesContainer dataSupplier(
                    LinkedHashSet<String> sourceNames) {
                return MultipleSourcesContainer.empty();
            }
        };

        SourceData result = read(source, true);

        assertThat(result.sourceData()).isEmpty();
    }

    private static NamedSourceData failingSource(
            RuntimeException failure) {
        return new NamedSourceData() {
            @Override
            public MultipleSourcesContainer dataSupplier(
                    LinkedHashSet<String> sourceNames) {
                throw failure;
            }
        };
    }

    private static SourceData read(
            NamedSourceData source, boolean failFast) {
        return source.compute(
            "catalog-required",
            ConfigUtils.Prefix.DEFAULT,
            "configmap",
            false,
            failFast,
            "config-policy-test",
            new String[0]);
    }
}
~~~

These tests execute Spring Cloud Kubernetes's named-source handling with a controlled supplier. They do not reimplement fail-fast logic inside a fake application function.

However, a fake supplier is not an HTTP client. A simulated exception does not prove converting HTTP 403 or timeouts into exceptions on the real client. The non-fail-fast test also does not start an application context; it only confirms this processing path supplies no expected business key when a read failure occurs.

For empty sources, the third test demonstrates why “source not found” must be separated from “source read error”. Do not change the assertion to “must throw” solely because of the name fail-fast.

### 6.2. Do Not Assume `optional:kubernetes:` Ignores All Errors

Spring Cloud Kubernetes has its own Config Data loader. At the reference tag, [KubernetesConfigDataLoader](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/KubernetesConfigDataLoader.java) invokes property source locators to fetch data.

The `optional:` prefix on the location does not automatically convert every exception from the locator into `ConfigDataNotFoundException`. An exception thrown by fail-fast and a missing source can follow different branches.

Therefore, for the `optional:kubernetes:` and `fail-fast=true` pair, run an API-error case on your exact version/client and inspect the cause and result. Do not assume “optional always wins” or “fail-fast always confirms the source exists” without running the corresponding test.

## 7. Testing the Real Kubernetes Loading Path

### 7.1. Input Configuration for a ConfigMap Test Group

Illustrative configuration for a ConfigMap-only integration test:

~~~yaml
spring:
  application:
    name: catalog
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        name: catalog-required
        namespace: config-policy-test
        include-profile-specific-sources: false
        fail-fast: true
        retry:
          enabled: false
      secrets:
        enabled: false
      discovery:
        enabled: false
~~~

Source-selection parameters and error policies must be present before the loader reads the source: place them in startup configuration, environment variables, or appropriately managed arguments. Putting `fail-fast` only inside the unreadable ConfigMap itself cannot supply the policy beforehand.

This example deliberately:

- Specifies namespace and source name.
- Disables profile-specific sources to minimize out-of-scenario lookups.
- Disables Secrets and discovery in a ConfigMap-focused test group.
- Disables retry so a read error is observed without extra retry loops.

If running API tests outside a cluster, verify that the Kubernetes loader selection condition is genuinely satisfied. In controlled mock environments, you may need to set the Kubernetes cloud platform using that version's mechanism; that only selects the code path without creating real Kubernetes connectivity or permissions.

Use either Config Data or legacy bootstrap clearly. [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html) notes not to mix these two loading mechanisms.

### 7.2. Matrix for API Stubs or Test Clusters

| Case ID | Input | Expectation to Verify |
| --- | --- | --- |
| K1 | Source exists, valid data | Startup succeeds; bean holds the source's dedicated marker |
| K2 | API succeeds, target source absent | Record loader behavior; missing required values must be rejected per application contract |
| K3 | Source exists yet lacks required key | Do not confuse “resource found” with complete configuration |
| K4 | API returns 403, fail-fast on, retry off | Startup does not complete; cause confirms authorization failure |
| K5 | Same 403 error, fail-fast off, valid fallback | Can continue via supported path; confirm exact fallback and error-source indicator |
| K6 | Fail-fast off yet required data absent | Validation still rejects; do not attribute this failure to fail-fast |
| K7 | API unresponsive within allowed window | Time-bounded failure; root cause not misreported as missing ConfigMap |
| K8 | HTTP 5xx then recovers within retry budget | Attempt count and final marker match scenario |
| K9 | Optional import combined with API error | Outcome verified under exact optional/fail-fast pair and active implementation |
| K10 | Optional source contains invalid data | Does not continue with invalid data outside defined policy |

K5 must have valid local data because the goal is observing the source-reading policy without validation accidentally blocking before outcomes can be distinguished. K6 intentionally omits required fallbacks to test the downstream safety layer.

To verify “the exact named required source loaded”, use a marker unique to that source fixture and inspect query traces too. When policy requires proving provenance, a plain marker still needs to be tied to source metadata and proper observability.

### 7.3. Stub the Exact Endpoint the Real Client Uses

A test might stub `GET /.../configmaps/catalog-required` while the client actually `LIST`s ConfigMaps in the namespace and filters by name. In that case, the stub never affects the path under test.

In the Fabric8 path of reference tag v3.3.0, [Fabric8ConfigMapsCache](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-fabric8-config/src/main/java/org/springframework/cloud/kubernetes/fabric8/config/Fabric8ConfigMapsCache.java) lists ConfigMaps by namespace. API stubs must handle the real requests sent by the client.

When implementing tests:

1. Pin namespace, profile, and test identity.
2. Point the client to the test API using configuration supported by that version.
3. Control discovery calls or secondary queries if the client issues them.
4. Record method/path/status of relevant requests.
5. Verify the config-read request actually occurred.
6. Assert startup state and bean values or failure causes.
7. Clean up clients, servers, and test caches/resources per fixture lifecycle.

For a successful list lacking the target object, return a valid list omitting that source name. Do not use HTTP 404 to represent every missing-object case if the client does not call the single-object GET endpoint.

An API stub simulating 403 tests client/loader error handling. It does not prove a real RoleBinding on the cluster denied the right ServiceAccount.

## 8. Testing RBAC and Secrets at the Right Layer

### 8.1. Config-Read Permissions Must Belong to the Right Identity

Separate two test accounts:

- A ServiceAccount granted config-read permissions required in the test namespace.
- A ServiceAccount lacking those read permissions, to create a real denial case.

Do not run the application with an administrative kubeconfig and conclude the ServiceAccount has permissions.

Permissions must match actual requests. With the list-based client in the reference Fabric8 example, granting only `get` on a specific `resourceNames` entry does not satisfy a namespace `list` request. When changing implementations or read modes in other versions, re-verify the permission contract instead of copying an old Role blindly.

Roles/RoleBindings and subject identities are documented in [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 8.2. Secrets Have Separate Policies and Delivery Paths

Secret tests must check `spring.cloud.kubernetes.secrets.*` properties, not just ConfigMap fail-fast.

For Secret reads via the API, confirm API reading is actually enabled and the identity holds corresponding permissions. Setting `secrets.fail-fast=true` alone does not prove the application attempted to read Secrets. See [Spring Cloud Kubernetes — Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

If Secrets are delivered via volumes or environment variables, test that path separately. Fixture data must be synthetic; never use real credentials to test validation messages or logs.

For required data:

- Missing the entire Secret is one case.
- Secret present yet missing the key is another case.
- Key present yet invalid data is a third case.
- Well-formed credentials rejected by the target service belong in integration tests with that service.

Test outputs should avoid exposing Secret values in assertions, property sources, or collected exception artifacts.

## 9. `optional` in Kubernetes Manifests Is a Separate Mechanism

Example environment variable reference from a ConfigMap:

~~~yaml
env:
  - name: CATALOG_RUNTIME_SERVICEID
    valueFrom:
      configMapKeyRef:
        name: catalog-required
        key: service-id
        optional: false
~~~

Example volume source declared as optional:

~~~yaml
volumes:
  - name: extra-config
    configMap:
      name: catalog-extra
      optional: true
~~~

These two `optional` attributes belong to Kubernetes container/volume preparation. They are not Spring Boot's `optional:` or Spring Cloud Kubernetes's `fail-fast`.

When a non-optional reference is missing, the container may never be created or the application may never start. In that case, there is no JVM fail-fast exception because Spring never ran.

With an optional volume source, the application still needs a policy for missing files or keys. Kubernetes allowing a missing source does not mean the application's `@ConfigurationProperties` already hold valid values.

Reference behavior is described in [Kubernetes — Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/) and [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

When interpreting deployment test outcomes, distinguish:

| Observation | Layer to Investigate First |
| --- | --- |
| Container waiting due to missing ConfigMap/Secret/key | Kubelet and Pod spec references |
| JVM started then exited on config source error | Spring bootstrap/loading path |
| Source readable yet rejected by validation | Application data contract |
| Application running yet not Ready | Readiness and actual serving conditions |

Never let an “expected fail-fast” case pass merely because the Pod stayed unready due to an image pull failure.

## 10. Bounded Retries and Time Budgets

First, test fail-fast with retries disabled to identify the base error. Only then add retry tests:

- API fails a few times then returns valid data.
- API keeps failing until retries exhaust.
- API is slow or times out.
- Deterministic unrecoverable errors, such as unfixed 403 permissions.

Startup budget can be estimated as:

~~~text
Configuration loading time
    ≈ total request durations
      + total backoff durations
      + remaining processing and initialization time
~~~

Configure per-request timeouts, retry limits, and a test deadline. A deadline wrapping only the Pod wait step does not replace client timeouts; the application can still remain stuck on one hanging request.

With API stubs, total requests may include secondary queries or profile lookups. Count the exact request type under test; never assume total server hits equal one source's retry count.

When running on Kubernetes, startup/liveness probes must fit the designed budget. If a probe kills the container before the loader finishes its valid retry cycle, the test is observing probe termination rather than loader retry exhaustion.

“Fail-fast” must be expressed as an observable expectation—such as failing to complete startup after an unacceptable read error and terminating within the set budget. Never assert an arbitrary hard millisecond ceiling for whole-process startup across all CI hosts.

## 11. Collecting Evidence and Avoiding False Greens

### 11.1. Verifying Success

A passing case should verify:

- The application context or application finished starting.
- Bean values match the intended source, with a distinct marker.
- Fallbacks match when the scenario permits missing sources.
- Features relying on required configuration can actually operate.
- If running in a Pod, readiness status and instance identity are recorded.

Do not merely check that a property exists in `Environment`: the consuming component might not have bound it or may retain a previously constructed value.

### 11.2. Verifying Failure

A failing case should pinpoint:

~~~text
Phase: container prep / source loading / binding / validation
Cause: missing source / 403 / timeout / parse / invalid value
Policy: active import, fail-fast, and retry settings
Evidence: cause or API response, process/container state
Timing: started and terminated within test budget
~~~

For in-JVM unit/integration tests, inspect cause types and relevant properties. For API stubs, retain method/path/status and necessary request counts. For clusters, retain rendered Pod specs, UIDs, container states, events, and logs scrubbed of sensitive data.

Do not use a generic log line like “Application failed” as sole evidence. Never treat timing out waiting for Ready as success for a negative test; tests must distinguish fail-fast from image errors, resource shortages, or scheduling failures.

### 11.3. Avoiding Error-Masking Fixtures

| Test Habit That Masks Bugs | Adjustment |
| --- | --- |
| Always supplying every key via high-priority test properties | Supply only values the scenario intentionally provides |
| Using the same marker locally and remotely | Use distinct markers to identify outcomes |
| Mocking 404 for a client that lists resources | Stub the real request and response shape |
| Asserting only that context failed | Assert cause and corresponding phase |
| Testing only absent optional sources | Add present optional and invalid-data cases |
| Running every case with admin privileges | Run with the exact identity under test |
| Relying on personal machine profiles or kubeconfig | Pin fixtures, client, and test environment |
| Rewriting fail-fast logic inside a mock and testing the mock | Execute real loader/core and keep simulation at the I/O boundary |

When running multiple tests in parallel, allocate separate namespaces or resource names; never share retry state, fixture data, or caches unexpectedly.

## 12. Scope Related to Discovery, Load Balancing, and Watcher

An application may only need to load ConfigMaps at startup. Enabling DiscoveryClient, Spring Cloud LoadBalancer, or Configuration Watcher is unnecessary to run these loading-policy tests.

When an application uses those features, add tests aligned with each responsibility:

| Feature | Additional Things to Verify |
| --- | --- |
| DiscoveryClient | Namespace and discovery read permissions; finding the right instances |
| Spring Cloud LoadBalancer | Configuration consumed by the real client; selecting/calling valid backends |
| Configuration Watcher | Detecting and notifying changes; per-replica application results |
| Pod Health | Distinguishing startup, readiness, and actual business serving |

Fail-fast at startup does not automatically define how an invalid configuration update later is handled. If the application runs version A and Watcher signals invalid version B, write a separate test verifying whether the app retains A, logs errors, requires a restart, or follows another designed mechanism.

Do not assume Bean Validation rejecting B transactionally rolls every component back to A. Update behavior must be observed on beans, config-consuming resources, and each Pod.

## 13. Exercise and Completion Criteria

1. Document policies for one required source and one optional source of your application.
2. Run the Config Data test suite with present, missing, and invalid-data sources in an appropriate sample project.
3. Verify the required-source test still rejects a missing source even when local data is valid.
4. Verify absent optional uses the right fallback, present optional loads, and optional does not ignore invalid-data errors.
5. Specify empty-source vs. read-error behavior for your active Spring Cloud Kubernetes version.
6. Add API or cluster integration tests for 403 errors, timeouts, and missing required data.
7. Test retries in a separate group with a finite time budget.
8. Document which evidence belongs to loader, validation, RBAC, container startup, and readiness.

The exercise meets its goal when every missing- or bad-config scenario has a clear expectation, tests observe the true loading path, and outcomes are not masked by unexpected fallback sources. Permitted absences must lead to a designed behavior; unmet mandatory conditions must be caught at the exact responsible layer.
