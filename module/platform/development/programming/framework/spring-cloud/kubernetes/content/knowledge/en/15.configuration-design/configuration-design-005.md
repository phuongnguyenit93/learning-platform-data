# Designing Default Values and Required Properties

## 1. Default Values Are Behavioral Decisions

An application missing a timeout can fall back to a pre-designed limit. However, missing a payment endpoint or token while silently using dummy data can make the application target the wrong endpoint or fail only when a real request arrives. The question to answer is not merely "what to fill in when missing," but also "what is the application permitted to do in that situation?"

In the `SPRING_CLOUD_KUBERNETES` module, this lesson belongs to the **Configuration Design** chapter and focuses on the contract between application code, ConfigMaps, Secrets, and deployers. These rules help choose required properties, place bounded defaults, and detect errors before business consumers use the data.

DiscoveryClient, Spring Cloud LoadBalancer, Configuration Watcher, and Pod health can all participate in a Spring system running on Kubernetes, yet they do not replace a configuration contract. Adding a starter or receiving a refresh notification does not automatically make a default value appropriate.

The examples use Java 17, Spring Boot 3.2, and Spring Cloud Kubernetes 3.1. Dependencies must be managed with a compatible BOM. The durations and limits in this lesson are illustrative policies that must be evaluated against the load and requirements of a real system. The practice results below are expected outcomes, not a report of a cluster run.

## 2. Classifying Properties Before Writing YAML

For each property, identify the owner, impact scope, when omission is allowed, and response when data is invalid.

| Property Type | Usually Appropriate Design | Example |
| --- | --- | --- |
| Target or environment identity | Must be supplied; do not guess a shared default | Endpoint, tenant, integration account ID |
| Access secrets | Required when the feature needs them; no sample tokens in production | Token, password |
| Behavioral limits with shared policy | May have finite, validated defaults | Timeout, batch size |
| Optional feature flags | Default to an explicitly designed state | Disabling retry on the illustrative adapter |
| Conditionally required properties | Validate relationship with feature state | Enabling the feature requires its corresponding endpoint |

An appropriate default needs predictable behavior, a known blast radius, and an owner accountable for changing it. Never pick localhost endpoints, a `demo` token, or infinite wait times just so startup always succeeds.

When an integration is mandatory to serve business logic, missing endpoints or tokens should be caught at startup. If a feature is genuinely optional, design an explicit disabled state; do not use a fake credential to represent a disabled state.

### 2.1. Example Configuration Contract

The illustrative application has a required checkout adapter configured as follows:

| Key | Externally Required? | Default When Missing | Constraints |
| --- | --- | --- | --- |
| `checkout.endpoint` | Yes | None | Absolute HTTPS URI, with host, no user info |
| `checkout.token` | Yes | None | Non-null, non-blank |
| `checkout.connect-timeout` | No | `1s` | Greater than 0, at most 10 seconds |
| `checkout.request-timeout` | No | `3s` | Greater than 0, at most 30 seconds, not less than connect timeout |
| `checkout.retry.enabled` | No | `false` | Both true and false allowed per retry policy |
| `checkout.retry.max-attempts` | No | `1` | From 1 to 3, including the initial attempt |

In this contract, request timeout means the limit for a single attempt, including the connection phase. When retry is disabled, max attempts must equal 1; when enabled, it must be 2 or 3. These semantics are defined by the adapter, not yet configuration automatically applied to a specific HTTP library.

## 3. Distinguishing Missing, Blank, Type Mismatch, and Constraint Violations

```mermaid
flowchart TD
    INPUT[Properties from configuration sources] --> FOUND{Key found?}
    FOUND -->|No| DEFAULT{Default declared?}
    DEFAULT -->|Yes| CONVERT[Convert to Java type]
    DEFAULT -->|No| MISSING[Missing or null value]
    FOUND -->|Yes| CONVERT
    CONVERT -->|Success| VALIDATE[Validate fields and relationships]
    CONVERT -->|Failure| FAIL[Reject configuration]
    MISSING --> VALIDATE
    VALIDATE -->|Pass| CONSUMER[Eligible bean provided to consumer]
    VALIDATE -->|Fail| FAIL
```

| Input | Design Meaning | Expected Reaction |
| --- | --- | --- |
| No source provides timeout | Property is missing | Use the declared default if the contract permits |
| Source provides empty string | Key exists without useful content | Check conversion/validation outcome; do not treat automatically as missing |
| Source provides `very-fast` for Duration | Invalid type representation | Fail binding; do not fall back to default |
| Timeout is 0 or negative | May convert to type, violates policy | Validation rejects |
| Token is whitespace | String exists but fails requirement | Non-blank constraint rejects |
| Token is `changeme` | Non-blank, not necessarily usable | Presence validation does not authenticate the credential |

`@NotNull` only requires the value to be non-null; `@NotBlank` also requires at least one non-whitespace character. See [NotNull](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/constraints/NotNull.html) and [NotBlank](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/constraints/NotBlank.html).

Similarly, `@Min` does not replace presence requirements because null is considered valid by that constraint. See [Min](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/constraints/Min.html). For required numbers, combine presence constraints with range constraints.

## 4. Choosing One Place to Define Defaults

Spring offers several fallback mechanisms, but they do not carry the same meaning:

| Mechanism | Scope | Notes |
| --- | --- | --- |
| Value in `application.yml` | One application configuration source | Can be overridden by higher-precedence sources |
| `@DefaultValue` on parameter/record component | Constructor binding default | Used when the Binder cannot find the property |
| Initializer in a mutable JavaBean | Initial object state | Can mask unbound fields unless verification is designed |
| Placeholder with fallback | Fallback value for a single reference | Must be distinguished from the schema-wide default policy |
| Java language default | `0`, `false`, `null` by type | Not evidence that the deployer declared a value |

The example chooses `@DefaultValue` as the single place to define business defaults on the bean. Do not repeat the same timeout in annotations, shared YAML, ConfigMaps, and custom constructors unless intentional overriding is required. When duplicate copies drift, tracing where behavior comes from becomes harder.

Per the [DefaultValue API](https://docs.spring.io/spring-boot/docs/3.2.12/api/org/springframework/boot/context/properties/bind/DefaultValue.html), the default is used only when the property is not found in the PropertySources consulted by the Binder. If the property is present, even as an empty value, the annotation does not replace it with the default. Annotation values must be constants and do not support placeholder resolution.

Because this is a binding-time default, do not treat the annotation as writing a property into the `Environment`. When only the annotation default exists, the bean can receive 1 second while an `Environment` lookup for that key still returns nothing. Consumers should inject the same contract bean instead of building separate `@Value` fallbacks.

## 5. Implementing the Contract with @ConfigurationProperties

### 5.1. Required Dependencies

Assume the application already includes `spring-boot-starter-web`. Add the dependencies matching the example:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Versions are determined by the project's dependency management. The example chooses the Fabric8 family solely for configuration integration; there is no need to add DiscoveryClient or LoadBalancer to perform binding and validation.

### 5.2. Immutable Configuration Type with Defaults and Constraints

Create `CheckoutProperties.java`:

```java
package example.checkout;

import java.net.URI;
import java.time.Duration;

import jakarta.validation.Valid;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "checkout", ignoreUnknownFields = false)
public record CheckoutProperties(
    @NotNull URI endpoint,
    @NotBlank String token,
    @DefaultValue("1s") @NotNull Duration connectTimeout,
    @DefaultValue("3s") @NotNull Duration requestTimeout,
    @DefaultValue @NotNull @Valid Retry retry
) {
    @AssertTrue(message = "checkout.endpoint must be an absolute HTTPS URI without user info")
    public boolean isEndpointAllowed() {
        return endpoint == null || (
            "https".equalsIgnoreCase(endpoint.getScheme())
                && endpoint.getHost() != null
                && endpoint.getUserInfo() == null
        );
    }

    @AssertTrue(message = "checkout timeouts must be positive, bounded and request >= connect")
    public boolean isTimeoutPolicyValid() {
        if (connectTimeout == null || requestTimeout == null) {
            return true;
        }
        return positiveAtMost(connectTimeout, Duration.ofSeconds(10))
            && positiveAtMost(requestTimeout, Duration.ofSeconds(30))
            && requestTimeout.compareTo(connectTimeout) >= 0;
    }

    private static boolean positiveAtMost(Duration value, Duration limit) {
        return !value.isZero() && !value.isNegative()
            && value.compareTo(limit) <= 0;
    }

    @Override
    public String toString() {
        return "CheckoutProperties[redacted]";
    }

    public record Retry(
        @DefaultValue("false") @NotNull Boolean enabled,
        @DefaultValue("1") @NotNull @Min(1) @Max(3) Integer maxAttempts
    ) {
        @AssertTrue(message = "disabled retry requires one attempt; enabled retry requires two or three")
        public boolean isAttemptPolicyValid() {
            if (enabled == null || maxAttempts == null) {
                return true;
            }
            return enabled ? maxAttempts >= 2 : maxAttempts == 1;
        }
    }
}
```

The `is...` methods annotated with `@AssertTrue` are getter-style validation constraints; they are not extra keys that deployers need to fill into YAML. `@AssertTrue` checks a boolean expression; see [AssertTrue](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/constraints/AssertTrue.html).

When a field is null, cross-field relationship checks return true so `@NotNull` reports the missing field error. They do not legitimize null for the whole bean. This also avoids calling methods on null objects while building validation messages.

`@DefaultValue` with no argument on `retry` tells binding to instantiate the nested object even when no retry keys exist; its inner components receive their defaults. `@Valid` triggers validation of the nested object's constraints. Cascading validation is described at [Valid](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/Valid.html).

`Boolean` and `Integer` let us represent null when needed. In a design requiring deployers to explicitly pick a flag, you can use `@NotNull Boolean` and omit the default; `false` remains valid. Never use `@AssertTrue` solely to require that a boolean flag was declared, as that would also reject a valid `false`.

`ignoreUnknownFields = false` catches misspelled or stray keys inside the prefix owned by this bean, such as `checkout.conect-timeout`. It does not replace required-field constraints and needs careful consideration if multiple beans share a prefix. Option semantics are in the [ConfigurationProperties API](https://docs.spring.io/spring-boot/docs/3.2.12/api/org/springframework/boot/context/properties/ConfigurationProperties.html).

### 5.3. Registering the Bean and Using the Same Contract

```java
package example.checkout;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(CheckoutProperties.class)
public class CheckoutApplication {
    public static void main(String[] args) {
        SpringApplication.run(CheckoutApplication.class, args);
    }
}
```

Consumers inject this bean and pass values to the adapter/client through its API. Having a `requestTimeout` field on the record does not automatically configure timeouts on every HTTP client or Spring Cloud LoadBalancer.

Do not call the constructor manually with separate data and assume that object has gone through Spring binding and validation. Annotation defaults also do not populate parameters for an ordinary `new CheckoutProperties(...)` call.

## 6. Connecting to ConfigMap and Secret

### 6.1. External Source-Loading Configuration

Place in `application.yml` of the practice application running in the cluster:

```yaml
spring:
  application:
    name: checkout-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enableApi: true
        name: checkout-runtime
        namespace: defaults-lab
        includeProfileSpecificSources: false
        fail-fast: true
      secrets:
        enabled: false
```

Do not redeclare timeout or retry in this file: the lesson needs to demonstrate that schema defaults operate when those keys are absent from configuration sources. The endpoint comes from the ConfigMap, while the token is injected by Kubernetes from a Secret via a container environment variable.

`"kubernetes:"` uses Config Data. Do not enable legacy bootstrap at the same time; see [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config.html).

`config.fail-fast` and validation guard two different layers. This flag handles errors when reading the API source; constraints validate effective data after binding. Do not assume every missing ConfigMap raises the same error as an API failure, or that successfully reading a resource means all required properties are present. See [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/configmap-propertysource.html).

### 6.2. Minimal Manifest for a Practice Run

Replace the illustrative image with an actual image containing the application. All tokens in this manifest are fake data for lab use.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: defaults-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-runtime
  namespace: defaults-lab
data:
  checkout.endpoint: "https://sandbox.payments.example"
---
apiVersion: v1
kind: Secret
metadata:
  name: checkout-credentials
  namespace: defaults-lab
type: Opaque
stringData:
  token: "lab-only-token-not-a-real-credential"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-app
  namespace: defaults-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-config-reader
  namespace: defaults-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-config-reader
  namespace: defaults-lab
subjects:
  - kind: ServiceAccount
    name: checkout-app
    namespace: defaults-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-config-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-service
  namespace: defaults-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: checkout-service
  template:
    metadata:
      labels:
        app: checkout-service
    spec:
      serviceAccountName: checkout-app
      containers:
        - name: app
          image: registry.example.com/learning/checkout-service:defaults-lab
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: defaults-lab
            - name: CHECKOUT_TOKEN
              valueFrom:
                secretKeyRef:
                  name: checkout-credentials
                  key: token
```

The application does not read the Secrets API in this example, so the Role grants only ConfigMap permissions. `secretKeyRef` is Kubernetes's path for injecting data into the container; if the Secret or required key is missing, the container may fail to start before Spring validation even runs. See [Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

A non-blank token only proves it satisfies the presence constraint. An HTTPS endpoint does not prove DNS, networking, or the target service works. This lesson does not call the illustrative endpoint to verify credentials.

### 6.3. Observing Bound Defaults

Add observation configuration inside a package scanned by the application:

```java
package example.checkout;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("defaults-lab")
public class DefaultsLabEvidence {
    private static final Logger log =
        LoggerFactory.getLogger(DefaultsLabEvidence.class);

    @Bean
    ApplicationRunner reportDefaults(CheckoutProperties properties) {
        return args -> log.info(
            "DEFAULT_CONTRACT_READY connect={} request={} retryEnabled={} "
                + "maxAttempts={} tokenConfigured={}",
            properties.connectTimeout(), properties.requestTimeout(),
            properties.retry().enabled(), properties.retry().maxAttempts(),
            properties.token() != null && !properties.token().isBlank()
        );
    }
}
```

Expected output when optional keys are all absent:

```text
DEFAULT_CONTRACT_READY connect=PT1S request=PT3S retryEnabled=false maxAttempts=1 tokenConfigured=true
```

The log states only non-sensitive contract values. Do not print the whole bean or the token to confirm credentials were supplied. This READY line does not replace readiness probes or real connectivity checks for the deployment.

## 7. Testing the Contract Without a Cluster

Binding tests should prove at least three things: missing optional properties receive the right defaults, missing required properties are rejected, and provided but invalid data is not "rescued" by defaults.

The example uses a small context that registers only the configuration class, without running the application class containing the Kubernetes import. The two process PropertySources are removed from the test context so missing-field tests are not accidentally satisfied by machine or CI environment variables; this does not alter OS environment variables.

```java
package example.checkout;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.validation.ValidationAutoConfiguration;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.StandardEnvironment;

import static org.assertj.core.api.Assertions.assertThat;

class CheckoutPropertiesContractTest {
    private final ApplicationContextRunner runner = new ApplicationContextRunner()
        .withConfiguration(AutoConfigurations.of(ValidationAutoConfiguration.class))
        .withUserConfiguration(PropertiesConfiguration.class)
        .withInitializer(context -> {
            var sources = context.getEnvironment().getPropertySources();
            sources.remove(StandardEnvironment.SYSTEM_ENVIRONMENT_PROPERTY_SOURCE_NAME);
            sources.remove(StandardEnvironment.SYSTEM_PROPERTIES_PROPERTY_SOURCE_NAME);
        });

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(CheckoutProperties.class)
    static class PropertiesConfiguration {
    }

    @Test
    void missingOptionalValuesUseSchemaDefaults() {
        runner.withPropertyValues(
            "checkout.endpoint=https://sandbox.payments.example",
            "checkout.token=test-only-token"
        ).run(context -> {
            assertThat(context).hasNotFailed();
            CheckoutProperties properties = context.getBean(CheckoutProperties.class);
            assertThat(properties.connectTimeout()).isEqualTo(Duration.ofSeconds(1));
            assertThat(properties.requestTimeout()).isEqualTo(Duration.ofSeconds(3));
            assertThat(properties.retry().enabled()).isFalse();
            assertThat(properties.retry().maxAttempts()).isEqualTo(1);
            assertThat(context.getEnvironment()
                .getProperty("checkout.connect-timeout")).isNull();
        });
    }

    @Test
    void missingRequiredTokenFails() {
        runner.withPropertyValues(
            "checkout.endpoint=https://sandbox.payments.example"
        ).run(context -> assertThat(context).hasFailed());
    }

    @Test
    void explicitBlankTimeoutDoesNotUseDefault() {
        runner.withPropertyValues(
            "checkout.endpoint=https://sandbox.payments.example",
            "checkout.token=test-only-token",
            "checkout.connect-timeout="
        ).run(context -> assertThat(context).hasFailed());
    }

    @Test
    void enablingRetryAlsoRequiresAConsistentAttemptCount() {
        runner.withPropertyValues(
            "checkout.endpoint=https://sandbox.payments.example",
            "checkout.token=test-only-token",
            "checkout.retry.enabled=true"
        ).run(context -> assertThat(context).hasFailed());
    }

    @Test
    void explicitValidOverridesAreAccepted() {
        runner.withPropertyValues(
            "checkout.endpoint=https://sandbox.payments.example",
            "checkout.token=test-only-token",
            "checkout.connect-timeout=250ms",
            "checkout.request-timeout=2s",
            "checkout.retry.enabled=true",
            "checkout.retry.max-attempts=2"
        ).run(context -> {
            assertThat(context).hasNotFailed();
            CheckoutProperties properties = context.getBean(CheckoutProperties.class);
            assertThat(properties.connectTimeout()).isEqualTo(Duration.ofMillis(250));
            assertThat(properties.requestTimeout()).isEqualTo(Duration.ofSeconds(2));
            assertThat(properties.retry().enabled()).isTrue();
            assertThat(properties.retry().maxAttempts()).isEqualTo(2);
        });
    }
}
```

Negative tests should be inspected together with the startup failure cause: key, binding/validation layer, and constraint message. Seeing only that the context failed without reading the cause does not distinguish a contract violation from an unintended test setup error. As you expand the test suite, add cause assertions matching the version in use.

These tests do not prove RBAC, ConfigMap loading, or Kubernetes Secret injection. Those delivery paths require separate integration verification runs. The token in test code is merely a fake fixture.

## 8. Test Cases When Deploying on Kubernetes

After preparing the image and manifests, save the practice manifest as `defaults-lab.yaml` and run:

```powershell
kubectl apply -f .\defaults-lab.yaml
kubectl -n defaults-lab get pods -l app=checkout-service -o wide

$podName = 'REPLACE-WITH-ACTUAL-POD-NAME'
kubectl -n defaults-lab get pod $podName -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,SA:.spec.serviceAccountName,IMAGE:.spec.containers[*].image'
kubectl -n defaults-lab logs $podName -c app --tail=150
```

Make one change at a time and record the exact new Pod. When changing only ConfigMap data in this lesson without refresh configured, trigger a fresh startup to verify:

```powershell
kubectl -n defaults-lab rollout restart deployment/checkout-service
```

| Intentional Change | Expected Outcome |
| --- | --- |
| Baseline with only endpoint and token | Uses defaults 1s, 3s, retry false, one attempt |
| Remove endpoint from ConfigMap with no other source providing it | Required-field validation fails |
| Secret/key required for env does not exist | Kubernetes may fail to create the container; check Pod events |
| Token provided but blank | `@NotBlank` validation fails |
| Set connect timeout to `very-fast` | Type conversion fails; does not fall back to 1s default |
| Set connect timeout to `0ms` | Converts to type, fails positivity constraint |
| Set connect timeout to 2s and request timeout to 1s | Violates relationship between the two timeouts |
| Enable retry without declaring max attempts | Default of one attempt disagrees with enabled state; validation rejects |
| Enable retry and set max attempts to 2 | Passes example policy if remaining fields are valid |
| Typo `checkout.conect-timeout` | Strict unknown-fields policy catches stray configuration |

If you delete a key and the application still starts, check other sources before concluding validation is broken. The property may still come from environment variables, application args, another profile, or a file outside the JAR.

## 9. Design Decisions to Document Explicitly

### 9.1. Requiring a Value Differs from Requiring the Right Source

`@NotBlank` on the token only checks the effective value. If another source provides a non-blank token, the bean still passes validation even though the intended Secret was not used. Likewise, a sample endpoint left in the JAR can hide the fact that the ConfigMap lacked an endpoint key.

To enforce data from the right place, combine the schema with a source policy: do not place fallbacks for required properties inside the JAR, control manifests and overrides, verify source/origin when needed, and test source-loading paths separately. Never downgrade a credential to optional just to bypass RBAC errors or ConfigMap loading failures.

### 9.2. Conditionally Required Properties

The example treats the checkout adapter as mandatory. For an optional feature, the contract may look different:

| State | Condition |
| --- | --- |
| Feature disabled | Do not instantiate active consumer; feature endpoint/token may not be required |
| Feature enabled | Endpoint/token and related bounds must be valid |

In that case, use a relational validator or appropriate conditional configuration registration instead of placing unconditional `@NotBlank` and inserting a dummy token to satisfy validation. A disabled-by-default setting is meaningful only when the consumer genuinely honors the disabled state.

### 9.3. Even Good Defaults Must Be Bounded

Timeouts must have clear units, positive bounds, and client-specific semantics. For retries, specify whether `max-attempts` includes the initial call or counts retries only, and examine the total time budget as well as operation idempotency.

The bean's `retry=false` default controls only the adapter using that bean. Another client or load-balancing layer may have its own retry policy; check the actual call path before concluding the entire system performs no retries.

### 9.4. Changing a Default Is a Behavioral Release Change

If you change the default request timeout from 3 seconds to 5 seconds, deployments that omit the key will change behavior when running the new version; deployments with overrides may remain unchanged. Therefore, record default changes alongside application version, contract documentation, and verification plans.

Do not test only in an environment that always sets an override and conclude the new default has no impact. Know which environments actually rely on defaults and why they are allowed to do so.

### 9.5. Startup Validation Does Not Define an Automatic Update Policy

The configuration record in this lesson serves a startup snapshot. Spring Cloud Commons 4.1 notes that `@ConfigurationProperties` records are not refreshed; see [Environment Changes and Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/4.1/spring-cloud-commons/application-context-services.html).

If the system needs in-place updates via Configuration Watcher or another mechanism, separately design validation timing, how consumers receive the new dataset, and behavior when the new dataset is invalid. Never assume that removing a property after an update restores the "last known good value" or defaults in an atomic transaction.

## 10. Evidence of a Complete Design

A sufficiently clear configuration contract specifies whether each key is optional or required, where defaults are defined, units, bounds, cross-field relationships, and behavior on invalid data. The exact same contract must be used across binding, consumers, and tests.

When deploying, record namespace, Pod UID, image, non-sensitive bound values, and origins of critical properties. Do not treat a Running Pod or a single startup log line as proof that credentials are authenticated or all dependencies are healthy.

The design meets its goal when missing optional fields yield expected behavior, missing required fields are caught at the right layer, and invalid provided data is never masked by defaults. That policy must remain straightforward to verify across application versions and configuration source changes.
