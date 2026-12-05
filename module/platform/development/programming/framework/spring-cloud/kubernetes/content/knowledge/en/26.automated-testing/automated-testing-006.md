# Testing ConfigMap and Secret Precedence

## Objectives and Scope

In the **Automated Testing** chapter of the **SPRING_CLOUD_KUBERNETES** module, configuration testing must answer two distinct questions: does the application load the right sources, and which source determines the value when multiple places declare the same key?

This lesson focuses on ConfigMaps and Secrets brought into the Spring `Environment` by Spring Cloud Kubernetes. After this lesson, you will be able to:

- Write test cases with real value conflicts between two sources.
- Prove both ConfigMap and Secret were loaded before concluding precedence.
- Verify effective values through both the `Environment` and configuration beans.
- Separate precedence between two Kubernetes sources from global Spring Boot precedence.
- Control profiles, namespaces, fixtures, context lifecycles, and test-runner configuration.
- Distinguish precedence from permission errors, missing data, and refresh behavior.

The examples use synthetic values only, never real credentials. They are hands-on guides, not test runs already executed in the current repository.

## 1. Define the Exact Rule Under Test

When a ConfigMap and a Secret are both loaded through Spring Cloud Kubernetes's PropertySource mechanism and both supply the same property, **the ConfigMap value takes higher precedence than the Secret**. Do not assume Secrets always win because they hold sensitive data. See [Order of ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/order_of_configMaps_and_secrets.html).

Example:

| Source | Key | Synthetic Value |
| --- | --- | --- |
| ConfigMap | `demo.precedence.winner` | `from-configmap` |
| Secret, after decoding | `demo.precedence.winner` | `from-secret` |
| Application default value | `demo.precedence.winner` | `from-default` |

Without a higher-precedence source intervening, the expected result is `from-configmap`.

Keep this statement scoped to the exact loading mechanism. If the Secret is injected as a process environment variable while the ConfigMap is loaded via Config Data, you are comparing two different PropertySource types. When both are injected via `envFrom`, PodSpec ordering is yet another layer.

A Kubernetes resource kind does not carry a universal “precedence” across every consumption method.

## 2. Separate Three Precedence Layers

| Layer | Conflict Example | Test Design Approach |
| --- | --- | --- |
| Inside one source | Flat key vs. key inside embedded config file | Use one ConfigMap/Secret, change one factor |
| Between Kubernetes sources | ConfigMap and Secret share a key | Same key name, different values, prove both loaded |
| Entire Environment | Config Data vs. command-line argument | Keep Kubernetes sources, add a single external override |

With Config Data, imported config follows Spring Boot rules; command-line arguments, Java system properties, and environment variables can outrank imported data. The legacy bootstrap mechanism must be tested separately according to your active release. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

Do not mix every layer in the first test. If you enable profiles, multiple ConfigMaps, and `@SpringBootTest(properties = ...)` all at once, the outcome makes it hard to tell which rule was verified.

## 3. Designing Fixtures Against False Passes

Checking only `winner=from-configmap` is insufficient. If Secrets are disabled or failed to load, that assertion can still pass.

The fixture should include one overlapping key and one unique marker key per source:

| Key | ConfigMap | Secret |
| --- | --- | --- |
| `demo.precedence.winner` | `from-configmap` | `from-secret` |
| `demo.probe.configmap-marker` | `cm-loaded` | Absent |
| `demo.probe.secret-marker` | Absent | `secret-loaded` |

Three baseline assertions:

1. ConfigMap marker is readable with its expected value.
2. Secret marker is readable with its expected value.
3. The overlapping key receives the value from the ConfigMap.

For deeper diagnosis, inspect candidate PropertySources containing the overlapping key. Markers prove sources loaded; candidates holding distinct values catch fixture or key-naming bugs.

Equivalent manifest for the lab:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: precedence-demo
  namespace: precedence-test
data:
  demo.precedence.winner: "from-configmap"
  demo.probe.configmap-marker: "cm-loaded"
---
apiVersion: v1
kind: Secret
metadata:
  name: precedence-demo
  namespace: precedence-test
type: Opaque
stringData:
  demo.precedence.winner: "from-secret"
  demo.probe.secret-marker: "secret-loaded"
```

ConfigMap and Secret may share the same name because they are distinct resource kinds. In manifests, `stringData` is convenient for synthetic data. Secret read responses from the API typically use `data` with base64-encoded values; HTTP mocks must reflect that read representation.

Never use the same string for the overlapping key in both sources. When both sides say `enabled`, the test cannot prove which source won.

## 4. Build a Test Matrix Before Writing Code

Start with independent cases:

| Case ID | Overlapping Key Setup | Expected Outcome | Additional Condition |
| --- | --- | --- | --- |
| P1 | Present in both ConfigMap and Secret | `from-configmap` | Both markers exist |
| P2 | Present only in Secret; ConfigMap still has marker | `from-secret` | ConfigMap is still loaded |
| P3 | Absent from both; markers still present | `from-default` | Both sources are still loaded |
| P4 | P1 plus command-line override | `from-cli` | Both Kubernetes sources still exist |
| P5 | Intentionally disable Secrets | Secret marker missing | Do not use this case to conclude precedence |
| P6 | ConfigMap has empty string at overlapping key | Explicitly verify empty-value policy | Do not assume empty string means absent key |
| P7 | Secret API returns 403 | Outcome matches fail-fast policy | Do not label this “Secret has lower precedence” |

P1–P4 test value resolution. P5 is a control case for enabling/disabling a source. P7 tests config-loading errors. They do not substitute for one another.

For keys present only in the Secret, P2 confirms the lower-precedence source still supplies unshadowed properties. Precedence applies per key; it does not mean the entire Secret is discarded when a ConfigMap exists.

## 5. Choosing the Test Environment

The main example uses:

- Java 17 or higher and JUnit Jupiter.
- Spring Boot with Config Data.
- `spring-cloud-starter-kubernetes-fabric8-config`.
- Fabric8 Kubernetes Mock Server in CRUD mode.
- A fresh Spring context opened and closed per test.

Minimal dependency coordinates, with versions managed by the project's compatible BOM:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>io.fabric8</groupId>
    <artifactId>kubernetes-server-mock</artifactId>
    <scope>test</scope>
</dependency>
```

If the project's BOM does not manage the mock artifact, declare a version matching the resolved Fabric8 client. Do not arbitrarily add a newer mock server and ignore dependency conflicts.

The code uses Config Data APIs and properties from the Spring Cloud Kubernetes 3.3.x branch; when applying to another release, check that release's BOM, configuration metadata, and docs. You can inspect [Fabric8 3.3.3 resolver](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-config/src/main/java/org/springframework/cloud/kubernetes/fabric8/config/Fabric8ConfigDataLocationResolver.java) to see how the client is constructed during the Config Data phase.

If your application uses the Kubernetes Java Client, keep the same matrix and assertions while swapping the mock/client to match your implementation. Do not switch the application to Fabric8 just to run a sample test.

## 6. Integration Example: Starting Real Spring with API Fixtures

### 6.1. Why Not Just Mock MapPropertySource?

A test that creates two maps and calls `addFirst(...)` only tests the order you just scripted. It does not verify the Spring Cloud Kubernetes loader, Secret decoding, or bean binding.

The example below seeds resources into the mock API before calling `SpringApplication.run(...)`. Spring uses the real starter to load configuration. Avoiding `@SpringBootTest` ensures the context is not initialized before fixture setup.

In a dedicated test process, disable Fabric8 kubeconfig autoconfiguration via JVM option `-Dkubernetes.disable.autoConfig=true`. The mock URL and namespace are still passed explicitly. This is a test-runner setting, not an application deployment change.

### 6.2. Test Class for P1–P4

```java
package example.precedence;

import io.fabric8.kubernetes.api.model.ConfigMapBuilder;
import io.fabric8.kubernetes.api.model.SecretBuilder;
import io.fabric8.kubernetes.client.KubernetesClient;
import io.fabric8.kubernetes.client.server.mock.EnableKubernetesMockClient;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.Environment;
import org.springframework.core.env.StandardEnvironment;

import static org.junit.jupiter.api.Assertions.*;

@EnableKubernetesMockClient(https = false, crud = true)
class ConfigMapSecretPrecedenceTest {
    private static final String NAMESPACE = "precedence-test";
    private static final String NAME = "precedence-demo";
    private static final String KEY = "demo.precedence.winner";
    private static final String CM_MARKER =
        "demo.probe.configmap-marker";
    private static final String SECRET_MARKER =
        "demo.probe.secret-marker";

    KubernetesClient client;

    @Test
    void configMapWinsWhenBothSourcesProvideTheKey() {
        seed(
            Map.of(KEY, "from-configmap",
                CM_MARKER, "cm-loaded"),
            Map.of(KEY, "from-secret",
                SECRET_MARKER, "secret-loaded"));

        try (ConfigurableApplicationContext context = open(Map.of())) {
            assertBothSourcesLoaded(context.getEnvironment());
            assertWinner(context, "from-configmap");
        }
    }

    @Test
    void secretSuppliesTheKeyMissingFromConfigMap() {
        seed(
            Map.of(CM_MARKER, "cm-loaded"),
            Map.of(KEY, "from-secret",
                SECRET_MARKER, "secret-loaded"));

        try (ConfigurableApplicationContext context = open(Map.of())) {
            assertBothSourcesLoaded(context.getEnvironment());
            assertWinner(context, "from-secret");
        }
    }

    @Test
    void defaultAppliesWhenNeitherSourceProvidesTheKey() {
        seed(
            Map.of(CM_MARKER, "cm-loaded"),
            Map.of(SECRET_MARKER, "secret-loaded"));

        try (ConfigurableApplicationContext context = open(Map.of())) {
            assertBothSourcesLoaded(context.getEnvironment());
            assertWinner(context, "from-default");
        }
    }

    @Test
    void commandLineCanOverrideTheKubernetesValue() {
        seed(
            Map.of(KEY, "from-configmap",
                CM_MARKER, "cm-loaded"),
            Map.of(KEY, "from-secret",
                SECRET_MARKER, "secret-loaded"));

        try (ConfigurableApplicationContext context =
                open(Map.of(KEY, "from-cli"))) {
            assertBothSourcesLoaded(context.getEnvironment());
            assertWinner(context, "from-cli");
        }
    }

    private void seed(
            Map<String, String> configValues,
            Map<String, String> secretValues) {

        client.configMaps().inNamespace(NAMESPACE)
            .resource(new ConfigMapBuilder()
                .withNewMetadata()
                    .withName(NAME)
                    .withNamespace(NAMESPACE)
                .endMetadata()
                .withData(configValues)
                .build())
            .create();

        Map<String, String> encoded = new HashMap<>();
        secretValues.forEach((key, value) ->
            encoded.put(key, Base64.getEncoder().encodeToString(
                value.getBytes(StandardCharsets.UTF_8))));

        client.secrets().inNamespace(NAMESPACE)
            .resource(new SecretBuilder()
                .withNewMetadata()
                    .withName(NAME)
                    .withNamespace(NAMESPACE)
                .endMetadata()
                .withType("Opaque")
                .withData(encoded)
                .build())
            .create();
    }

    private ConfigurableApplicationContext open(
            Map<String, String> overrides) {

        StandardEnvironment environment = new StandardEnvironment();

        // Isolate Spring's PropertySources from test runner host values.
        environment.getPropertySources().remove(
            StandardEnvironment.SYSTEM_ENVIRONMENT_PROPERTY_SOURCE_NAME);
        environment.getPropertySources().remove(
            StandardEnvironment.SYSTEM_PROPERTIES_PROPERTY_SOURCE_NAME);

        SpringApplication application =
            new SpringApplication(TestApplication.class);
        application.setEnvironment(environment);
        application.setWebApplicationType(WebApplicationType.NONE);
        application.setRegisterShutdownHook(false);
        application.setDefaultProperties(
            Map.of(KEY, "from-default"));

        Map<String, String> options = new LinkedHashMap<>();
        options.put("spring.application.name", NAME);
        options.put("spring.main.cloud-platform", "KUBERNETES");
        options.put("spring.cloud.bootstrap.enabled", "false");
        options.put("spring.profiles.active", "precedence-test");

        // Do not load the current module's default application.yaml.
        options.put("spring.config.location",
            "optional:classpath:/precedence-no-default-config/");
        options.put("spring.config.import", "kubernetes:");

        options.put("spring.cloud.kubernetes.client.master-url",
            client.getConfiguration().getMasterUrl());
        options.put("spring.cloud.kubernetes.client.namespace",
            NAMESPACE);

        options.put("spring.cloud.kubernetes.config.enabled", "true");
        options.put("spring.cloud.kubernetes.config.name", NAME);
        options.put("spring.cloud.kubernetes.config.namespace",
            NAMESPACE);
        options.put(
            "spring.cloud.kubernetes.config.include-profile-specific-sources",
            "false");
        options.put("spring.cloud.kubernetes.config.use-name-as-prefix",
            "false");
        options.put("spring.cloud.kubernetes.config.fail-fast", "true");
        options.put("spring.cloud.kubernetes.config.retry.enabled",
            "false");

        options.put("spring.cloud.kubernetes.secrets.enabled", "true");
        options.put("spring.cloud.kubernetes.secrets.enable-api", "true");
        options.put("spring.cloud.kubernetes.secrets.name", NAME);
        options.put("spring.cloud.kubernetes.secrets.namespace",
            NAMESPACE);
        options.put(
            "spring.cloud.kubernetes.secrets.include-profile-specific-sources",
            "false");
        options.put("spring.cloud.kubernetes.secrets.use-name-as-prefix",
            "false");
        options.put("spring.cloud.kubernetes.secrets.fail-fast", "true");
        options.put("spring.cloud.kubernetes.secrets.retry.enabled",
            "false");

        options.put("spring.cloud.kubernetes.discovery.enabled", "false");
        options.putAll(overrides);

        List<String> arguments = new ArrayList<>();
        options.forEach((key, value) ->
            arguments.add("--" + key + "=" + value));

        return application.run(arguments.toArray(String[]::new));
    }

    private static void assertBothSourcesLoaded(
            Environment environment) {
        assertEquals("cm-loaded",
            environment.getRequiredProperty(CM_MARKER));
        assertEquals("secret-loaded",
            environment.getRequiredProperty(SECRET_MARKER));
    }

    private static void assertWinner(
            ConfigurableApplicationContext context,
            String expected) {
        assertEquals(expected,
            context.getEnvironment().getRequiredProperty(KEY));
        assertEquals(expected,
            context.getBean(PrecedenceProperties.class).winner());
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @EnableConfigurationProperties(PrecedenceProperties.class)
    static class TestApplication {
    }

    @ConfigurationProperties(prefix = "demo.precedence")
    public record PrecedenceProperties(String winner) {
    }
}
```

### 6.3. What the Example Deliberately Controls

- The mock API and fixtures exist before the Config Data loader runs.
- Each case gets isolated resources and context tied to the extension/test lifecycle.
- Secrets have both the feature and API reading enabled.
- Namespace, resource names, and prefix settings are explicitly configured.
- Profile-specific sources are disabled to keep extra sources out of P1.
- Only P4 passes the target key on the command line.
- Effective values are verified in both `Environment` and the `@ConfigurationProperties` bean.
- The context closes before the extension stops the mock.

Removing the two system PropertySources in the example isolates Spring logic. It does not mean every Java library stops reading system properties or environment variables directly; therefore, the Fabric8 runner still needs dedicated configuration to avoid personal kubeconfig/proxy settings.

Options are assembled in a `Map` before converting to arguments. That lets you override one option without passing duplicate command-line options with the same name.

The `from-default` value in the example comes from `SpringApplication.setDefaultProperties(...)`. It does not represent every `application.yaml` location. To test precedence between the file declaring the import and the imported data, add a test using a dedicated config file for that exact path.

## 7. Inspecting Candidate Sources Without Hardcoding Internal Names

When P1 fails, looking only at the final value may not be enough. You need to know whether ConfigMap and Secret both supplied the overlapping key.

You can add the following helper to the test class strictly for inspecting the lab's synthetic key:

```java
record Candidate(String sourceName, Object value) {
}

static List<Candidate> candidates(
        ConfigurableEnvironment environment, String key) {
    List<Candidate> result = new ArrayList<>();
    for (org.springframework.core.env.PropertySource<?> source
            : environment.getPropertySources()) {
        collect(source, key, result);
    }
    return result;
}

static void collect(
        org.springframework.core.env.PropertySource<?> source,
        String key,
        List<Candidate> result) {
    if (source instanceof
            org.springframework.core.env.CompositePropertySource composite) {
        for (org.springframework.core.env.PropertySource<?> nested
                : composite.getPropertySources()) {
            collect(nested, key, result);
        }
        return;
    }

    // Composite adapter may delegate back to the underlying sources.
    if ("configurationProperties".equals(source.getName())) {
        return;
    }

    Object value = source.getProperty(key);
    if (value != null) {
        result.add(new Candidate(source.getName(), value));
    }
}
```

Example additional assertion for P1:

```java
List<Candidate> found =
    candidates(context.getEnvironment(), KEY);

assertTrue(found.stream()
    .anyMatch(candidate ->
        "from-configmap".equals(candidate.value())));
assertTrue(found.stream()
    .anyMatch(candidate ->
        "from-secret".equals(candidate.value())));
```

This asserts candidate presence rather than replacing the final-value assertion. Do not rely on fixed indices like “the third PropertySource” or names matching an exact internal provider string.

This helper is strictly for synthetic values. With real configs, diagnostics should log source names and key presence while avoiding writing Secret contents to logs or failure reports.

## 8. Preventing Test Overrides from Masking Results

A common mistake:

```java
@SpringBootTest(properties = {
    "demo.precedence.winner=from-configmap"
})
class MisleadingPrecedenceTest {
    // Assertion winner == from-configmap can pass
    // even if neither ConfigMap nor Secret was loaded.
}
```

The test property decided the outcome before you observed the relationship between the two Kubernetes sources. Similarly, `@TestPropertySource` or `@DynamicPropertySource` can shadow the target key.

Use test properties to configure the mock URL, namespace, and loader flags. Only place the target key in an override layer when that exact layer is the subject of the test case, as in P4.

For environment variables and system properties, write separate tests with a controlled environment/process. Because the main suite removes those two PropertySources, it does not prove their rules. See [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) before asserting global precedence.

Never simulate an environment variable by renaming a `MapPropertySource` and conclude that real environment variable relaxed binding has been verified.

## 9. Scaling Complexity Incrementally: Formats, Profiles, and Multiple Sources

Once P1–P4 are stable, expand one dimension at a time:

| Expansion Dimension | Suggested Fixture | What to Hold Constant |
| --- | --- | --- |
| Embedded files | `application.yaml` or `application.properties` inside `data` | Avoid unintended overlapping flat keys |
| Profiles | Base values and one profile's values | Active profile passed explicitly |
| Multiple ConfigMaps | Two sources with explicit declaration order | Omit Secrets in the initial step |
| Multiple Secrets | Sources with overlapping key and distinct markers | Namespace and source-selection settings |
| Prefixes | Two sources with distinct prefixes | Keys after prefixes known beforehand |
| Multiple namespaces | Same resource name, different values | Target namespace list |

Spring Cloud Kubernetes has specific rules for flat data, embedded files, profile-specific sources, and source lists. Therefore, results from a simple fixture do not automatically prove all these combinations. Cross-check [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html) when building an expanded matrix.

Example fixture for testing an embedded YAML file:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: precedence-demo
  namespace: precedence-test
data:
  application.yaml: |-
    demo:
      precedence:
        winner: from-configmap-yaml
      probe:
        configmap-marker: cm-loaded
```

The matching Secret must provide well-formed configuration content after decoding. Do not confuse base64-encoding an entire YAML file with per-property values.

If enabling prefixes turns two keys into `public.demo.precedence.winner` and `private.demo.precedence.winner`, they are no longer the same property. Tests should then assert both effective names instead of calling it a ConfigMap-vs-Secret conflict.

## 10. Distinguishing Missing Keys, Empty Strings, and Source Loading Errors

### 10.1. Non-Existent Keys

P2 removes the target key from the ConfigMap while keeping the ConfigMap marker. Thus, getting the value from the Secret proves per-key fallback rather than relying on disabling ConfigMaps altogether.

P3 keeps markers in both sources and omits the target key from both. This proves the default applies because the key is absent, not because loaders failed to run.

### 10.2. Empty String Is Not a Deleted Key

If a ConfigMap contains `demo.precedence.winner: ""`, inspect both the raw value and the bean value. Do not assume the Secret will be selected just because the ConfigMap value has no text.

If the application requires a non-empty string, add appropriate validation on the configuration bean and test the resulting startup failure. That is a data-validity policy, separate from winning-source resolution.

### 10.3. HTTP 403 Is Not Lower Precedence

To test 403, configure an expectation/dispatcher matching the GET/LIST requests the provider actually sends. Keep other resources valid and set fail-fast/retry flags per test goal.

If the context must fail, assert startup failure and the root cause in the exception chain instead of matching full error message text. If design allows skipping unreadable sources, test that behavior intentionally.

Secret API reading does not happen simply because you created a Secret. You must enable the corresponding reader and grant permissions in the real environment. See [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html).

## 11. Never Infer Precedence from Apply Order

A test might create the Secret first and the ConfigMap second. The ConfigMap winning does not mean “the later-created resource overrides”.

Precedence is governed by configuration mechanics, not creation timestamps, `resourceVersion`, resource age, or `kubectl get` output order.

You can add a control case that reverses the seeding order of the two resources while keeping loader config and values unchanged. Key resolution must still follow the exact same rule.

Similarly, calling `get configmap` before `get secret` in test code does not simulate Spring PropertySource order. Let the real loader execute its loading path.

## 12. Separating Startup Tests from Configuration Refresh Tests

The four core cases open a fresh context per fixture. They prove precedence at startup time.

If the application uses Configuration Watcher or a refresh mechanism, write a separate scenario:

1. Load both sources; confirm ConfigMap wins and Secret marker is present.
2. Change the overlapping key's value only in the Secret.
3. Wait conditionally with a deadline for the update mechanism.
4. Confirm the effective value is still determined by the ConfigMap.
5. Remove the overlapping key from the ConfigMap using a supported mechanism.
6. Confirm the value switches to the Secret after refresh or restart, matching design.

Do not conclude step 5 always takes effect on a running bean. Property removal, rebinding, and refresh have limitations depending on bean type and active mechanism; tests must cover actual application behavior. If the project updates configuration via rollouts, create new Pods/contexts rather than assuming refresh exists.

A log stating “ConfigMap event received” or a successful refresh POST does not yet prove request-serving beans changed their values.

When ConfigMaps/Secrets are consumed via environment variables or volumes, write tests matching that mechanism. Do not use API PropertySource results to infer a process picked up new environment variables or kubelet synced files.

## 13. Scope of Mocks vs. Real Kubernetes Checks

Mock APIs verify loaders, data structures, and precedence without requiring a full cluster. They do not verify:

- Real ServiceAccounts have permissions to read ConfigMaps/Secrets.
- Roles/RoleBindings specify the right namespace and verbs.
- Admission or security policies permit deployment.
- Volume projection and update propagation delay on Pods.
- Configuration differences between test images and release images.

A smoke test in a lab namespace should use the deployment's real image, ServiceAccount, and loading mechanism. Create non-sensitive fixtures and verify markers and values through application behavior or an internal observation endpoint.

Do not expose the full Actuator Environment or leak Secrets just to test precedence. Observing synthetic markers and the winning source within authorized scope is enough.

If the application does not use DiscoveryClient, LoadBalancer, or Watcher along this config-loading path, do not enable them just to finish tests. Keep scope tight enough to verify the rule in question.

## 14. Diagnosing Unexpected Outcomes

| Symptom | First Cause to Inspect |
| --- | --- |
| ConfigMap wins yet Secret marker is missing | Secrets disabled, API read not enabled, wrong name/namespace, or permission error |
| Both markers are missing | Import did not run, missing starter, wrong URL, or context started before fixtures |
| Markers present yet value is `from-default` | Wrong key, prefix, format, or fixture missing target key |
| Value comes from test/CLI | Key set in a higher-precedence source |
| `Environment` is right yet bean differs | Prefix binding, conversion, stale bean, or initialization timing |
| Passes alone, fails in full suite | Context caching, shared resources, system properties, or leaked fixtures between tests |
| Fails only when profile is active | Another profile source or embedded file participating |
| 403 treated as “missing key” | Ignore-error policy masking source loading failure |
| Test hangs or runs too long | Retries, timeouts, background requests, or unclosed resources |

When investigating, record provider, release, import mode, namespace, active profiles, source names, and synthetic keys. Never rewrite test expectations to match observed values before determining which sources participated.

Since internal PropertySource names change across versions, prefer assertions on behavior and data presence over exact full-string source names.

## 15. Exercises and Completion Criteria

Execute in a lab module configured with the right dependencies:

1. Run P1–P4 and verify both `Environment` and bean values.
2. Intentionally disable Secrets and prove the marker assertion in P1 catches the gap.
3. Reverse resource creation order; explain why creation order is not the precedence mechanism.
4. Add a ConfigMap case with an empty string and define the application's validation policy.
5. Switch fixtures to embedded YAML, then add a profile with a different value.
6. Write a test distinguishing a Secret-loading error from a Secret missing the key.
7. Name one check on a real cluster that mocks cannot replace.

The test suite meets its goal when it proves **both sources actually loaded**, **which value wins on overlapping keys**, **unique keys remain intact**, and **non-Kubernetes overrides are tested intentionally**.

Whenever you change BOMs, providers, or switch from bootstrap to Config Data, re-run these contract tests. They catch config behavior shifts before they impact deployed Pods.
