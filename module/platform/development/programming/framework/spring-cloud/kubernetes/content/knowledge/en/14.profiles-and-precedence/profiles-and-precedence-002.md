# Separate Profiles for Local, Testing, and Production

## 1. Selecting the Runtime Environment Through a Clear Contract

A Spring application can run on a developer's machine, inside a test process, and inside a production Pod. These three places need the same business logic, yet differ in dependency addresses, test data, configuration sources, and Kubernetes access permissions.

In the `SPRING_CLOUD_KUBERNETES` module, this lesson in the **Profiles and Precedence** chapter focuses on how to organize the three profiles `local`, `test`, and `prod`. This design enables local development and testing without depending on a cluster, while requiring production deployments to explicitly select their environment and configuration sources.

DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher are independent features that must be chosen based on need. Profiles can govern their configuration, but a profile name by itself does not create RBAC, does not prove Pod health, and does not automatically enable a complete configuration refresh mechanism.

The examples use Java 17, Spring Boot 3.2, and Spring Cloud Kubernetes 3.1. Dependencies must be managed using the project's compatible BOM. The configurations, tests, and outputs below serve as hands-on guidance rather than proof of execution on a live cluster.

| Environment profile | Purpose | Property source in the example | Operating prerequisites |
| --- | --- | --- | --- |
| `local` | Running and debugging on a personal machine | Local files and dummy token | No Kubernetes API access required |
| `test` | Spring context testing in CI/IDE | Fixtures in test resources | No cluster or real Secrets required |
| `prod` | Running the deployment on Kubernetes | ConfigMap via API and token injected from Secret | Appropriate namespace, ServiceAccount, and permissions |

This is the convention of the sample project. Spring assigns no special meaning to the strings `local`, `test`, or `prod`; you must define the corresponding configuration and activation rules yourself.

## 2. Distinguishing Profiles, Platform Detection, and Security Boundaries

### 2.1. Profiles Select Which Configuration and Beans Apply

Profiles allow selecting groups of configuration or beans per environment. The file `application-local.yml` is evaluated when `local` is active; a bean annotated with `@Profile("local")` is only eligible for registration when the profile condition matches. `@Profile` also supports expressions such as `local | test`; see [Profile API](https://docs.spring.io/spring-framework/docs/6.1.15/javadoc-api/org/springframework/context/annotation/Profile.html).

Having a configuration file does not activate the profile. Neither the working directory name, the Kubernetes namespace, nor the image name automatically selects `prod` under this lesson's convention.

### 2.2. The `kubernetes` Profile Is Not Synonymous with `prod`

Spring Cloud Kubernetes can automatically add the `kubernetes` profile when it detects the application is running inside Kubernetes. That same platform can host development, integration testing, or production environments. Therefore, a deployment still needs to select its environment profile, such as `prod`.

In the 3.1 line, platform detection uses Spring Boot's mechanism and can be controlled by `spring.main.cloud-platform`. The legacy property `spring.cloud.kubernetes.enabled` was removed in 3.0; do not use it as a switch for this example. See [Kubernetes Ecosystem Awareness](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/kubernetes-awareness.html).

Both kinds of profiles can coexist:

```text
Environment profile: prod
Platform profile:    kubernetes
```

The "only one environment" rule below applies solely to `local`, `test`, and `prod`, and does not forbid platform profiles or other feature profiles.

### 2.3. Profiles Are Not an Authorization Mechanism

Enabling `prod` does not grant permission to read ConfigMaps. Enabling `local` also does not revoke any kubeconfig or ServiceAccount permissions that the process happens to possess. To isolate CI from production, you must control credentials, networking, and Kubernetes permissions outside of profile selection.

Good design combines two layers: application configuration loads only the sources it needs, and the runtime environment holds only the permissions it genuinely requires.

## 3. Organizing Files by Shared vs. Environment-Specific Settings

Assume the Spring Boot web application already has `spring-boot-starter-web`. Additional dependencies for the example:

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

The example only needs configuration integration via Fabric8. Do not add DiscoveryClient or LoadBalancer starters just for profile selection; do not mix the Fabric8 and Kubernetes Java Client families within this same design.

Sample resource layout following standard Maven structure:

```text
src/
  main/
    resources/
      application.yml
      application-local.yml
      application-prod.yml
  test/
    resources/
      application-test.yml
```

`application-test.yml` belongs on the test classpath, not in the configuration set packaged into a production JAR under standard packaging. If you need an application process running inside an integration test cluster, design dedicated release configuration for that purpose; do not assume the production JAR will include test resources.

### 3.1. `application.yml`: Shared and Environment-Agnostic

```yaml
spring:
  application:
    name: checkout-service
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: false
      discovery:
        enabled: false

logging:
  level:
    root: INFO
```

The shared file contains no `spring.profiles.active`, no Kubernetes import, and no default token. A missing profile should be caught explicitly rather than silently falling back to local data in a misconfigured deployment.

Required fields for the `checkout` group also have no values here. Each environment must supply its own data set. Disabling unused integrations prevents accidentally starting to read cluster resources simply because a dependency was added.

### 3.2. `application-local.yml`: Dummy Data and Local Machine Dependencies

```yaml
spring:
  main:
    cloud-platform: NONE

checkout:
  endpoint: "http://localhost:9095"
  timeout: 5s
  token: "local-dummy-token"

logging:
  level:
    example.checkout: DEBUG
```

`NONE` explicitly disables cloud-platform detection for local runs. There is no `kubernetes:` import; Config, Secrets, and discovery integrations remain disabled per the shared file.

This token is purely a fixture. The endpoint points to a mock service or dependency prepared by the learner; this lesson does not start an HTTP server on port 9095. Successful configuration binding does not prove the endpoint is reachable.

Enable detailed logging only for the application package being debugged. Do not raise log levels across the entire Kubernetes client or dump configuration containing credentials just to verify profiles.

### 3.3. `application-test.yml`: Deterministic Data for Context Tests

```yaml
spring:
  main:
    cloud-platform: NONE

checkout:
  endpoint: "http://localhost:19095"
  timeout: 100ms
  token: "test-dummy-token"

logging:
  level:
    root: WARN
```

The test fixture differs from `local` so a test can detect if the wrong file was loaded. It uses no real tokens, selects no production namespace, and declares no cluster imports.

The endpoint above is not called in the configuration test in section 7. If testing an HTTP client, create a mock server or manage a dedicated dependency service, including its lifecycle and port.

### 3.4. `application-prod.yml`: Intentional External Configuration Loading

```yaml
spring:
  main:
    cloud-platform: KUBERNETES
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enableApi: true
        name: checkout-runtime
        namespace: "${APP_NAMESPACE}"
        includeProfileSpecificSources: false
        fail-fast: true
```

This profile selects a fixed-name ConfigMap in the namespace supplied by the deployment. `KUBERNETES` instructs platform detection to match the profile's intent; it does not create a cluster, supply an API token, or grant access permissions.

The import is placed exclusively in the prod file so `local` and `test` do not participate in this external loading path. With Spring Cloud Kubernetes 3.1, `"kubernetes:"` activates Config Data, and the `config` properties select the resource to read. Do not simultaneously enable legacy bootstrap; see [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config.html).

`secrets.enabled` remains `false`: the production token is injected by Kubernetes via `secretKeyRef` rather than read by the application through the Secrets API. DiscoveryClient and LoadBalancer are not used in this example; using them requires the corresponding dependencies, configuration, and RBAC.

Disabling `includeProfileSpecificSources` ensures the baseline lookup reads only `checkout-runtime`, avoiding automatic lookups for additional resources named after active profiles. Profile-suffixed ConfigMap sources are a separate mechanism from `application-local.yml` or `application-prod.yml` inside the JAR; see [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/configmap-propertysource.html).

## 4. Activating Profiles from the Right Place

### 4.1. Local: Specify the Profile in the Run Configuration

With a built JAR, you can run in PowerShell:

```powershell
java -jar .\target\checkout-service.jar --spring.profiles.active=local
```

The JAR path is illustrative; replace it with the actual artifact. An IDE can pass the same application argument. If using a Java system property, place it before `-jar`:

```powershell
java "-Dspring.profiles.active=local" -jar .\target\checkout-service.jar
```

Choose one explicit configuration method and inspect pre-existing arguments in your IDE/CI. Do not leave an old environment variable set and assume the new run is affected only by the file you just edited.

### 4.2. Test: Declare on the Spring Test Class

`@ActiveProfiles("test")` selects the profile for the Spring TestContext. Creating `application-test.yml` does not cause every test to use that profile automatically. Unit tests that do not open a Spring context also do not benefit from profile file loading.

The complete test example in section 7 uses `inheritProfiles = false` so it does not merge profiles from a parent test class. Inheritance behavior is documented in [ActiveProfiles API](https://docs.spring.io/spring-framework/docs/6.1.15/javadoc-api/org/springframework/test/context/ActiveProfiles.html).

### 4.3. Production: Deployment Selects the Profile at Process Creation

In the container specification:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: prod
```

This is an excerpt; the full hands-on manifest is in section 8. Kubernetes allows setting environment variables in the container spec; see [Define Environment Variables for a Container](https://kubernetes.io/docs/tasks/inject-data-application/define-environment-variable-container/).

Do not wait until reading a production ConfigMap to discover the instruction enabling `prod`, while the ConfigMap import itself lives in a file loaded only after `prod` is already active. The environment selection input must be available from launch configuration.

### 4.4. Do Not Place Self-Activation Directives in Profile-Dependent Files

Do not write the following configuration into `application-prod.yml`:

```yaml
# Invalid inside a profile-specific file
spring:
  profiles:
    active: prod
```

`spring.profiles.active` and `spring.profiles.default` belong to profile-independent documents; do not put them inside profile-specific files or documents activated via `spring.config.activate.on-profile`. This structure and its constraints are documented in [Spring Boot Profiles](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/features.html#features.profiles).

In this lesson's design, the deployment or run configuration chooses the profile, so no fixed `active` value is needed inside the JAR.

## 5. Registering Typed Configuration and Detecting Misselected Environments

### 5.1. One Shared Properties Type Across All Three Environments

Create `CheckoutProperties.java`:

```java
package example.checkout;

import java.net.URI;
import java.time.Duration;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "checkout")
public record CheckoutProperties(
    @NotNull URI endpoint,
    @NotNull Duration timeout,
    @NotBlank String token
) {
    @Override
    public String toString() {
        return "CheckoutProperties[redacted]";
    }
}
```

All three environments share the same data contract. There is no need to triple the classes merely because values differ. Constraints catch missing fields or blank tokens; they do not validate full URL policies, timeout bounds, or credential validity.

Overriding `toString()` prevents logging the entire record along with the token. Do not separately log the `token()` accessor or serialize the whole bean through a diagnostic endpoint.

Create the application class:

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

### 5.2. Project Rule: Exactly One Environment Profile

Spring allows multiple simultaneous profiles. To keep the example's environments from mixing, add `RuntimeProfilePolicy.java`:

```java
package example.checkout;

import java.util.Arrays;
import java.util.Set;

import org.springframework.beans.factory.config.BeanFactoryPostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
public class RuntimeProfilePolicy {
    private static final Set<String> ENVIRONMENTS =
        Set.of("local", "test", "prod");

    @Bean
    static BeanFactoryPostProcessor requireOneEnvironment(Environment environment) {
        return beanFactory -> {
            long count = Arrays.stream(environment.getActiveProfiles())
                .filter(ENVIRONMENTS::contains)
                .count();

            if (count != 1) {
                throw new IllegalStateException(
                    "Activate exactly one environment profile: local, test, prod"
                );
            }
        };
    }
}
```

This is a custom policy, not a Spring default. It accepts `prod,kubernetes` because only one profile belongs to the environment set, while rejecting `local,test` or having no environment profile at all.

`BeanFactoryPostProcessor` executes during bean definition processing; the example only reads `Environment` and does not eagerly instantiate business beans. The relevant lifecycle is described in [BeanFactoryPostProcessor API](https://docs.spring.io/spring-framework/docs/6.1.15/javadoc-api/org/springframework/beans/factory/config/BeanFactoryPostProcessor.html).

Config Data has already been processed before this step. If `prod` is accidentally enabled alongside `test`, the Kubernetes import may already be attempted and fail before the guard runs. The guard detects unacceptable configurations rather than acting as a firewall against all network requests; CI must still control profiles and access permissions upfront.

### 5.3. Logging Configuration Evidence Without Printing the Token

Create `ProfileConfigurationEvidence.java`:

```java
package example.checkout;

import java.util.Arrays;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
public class ProfileConfigurationEvidence {
    private static final Logger log =
        LoggerFactory.getLogger(ProfileConfigurationEvidence.class);

    @Bean
    ApplicationRunner reportProfileConfiguration(
            Environment environment, CheckoutProperties properties) {
        return args -> log.info(
            "PROFILE_CONFIG_READY profiles={} timeout={} tokenConfigured={}",
            Arrays.toString(environment.getActiveProfiles()),
            properties.timeout(),
            properties.token() != null && !properties.token().isBlank()
        );
    }
}
```

With `local` and no external overrides, the expected output includes:

```text
PROFILE_CONFIG_READY profiles=[local] timeout=PT5S tokenConfigured=true
```

This line confirms the observed profile and selected post-binding fields; it does not prove the endpoint is healthy or that the token is accepted by the target system. If you need to identify the winning source, inspect PropertySource/origin names with redacted values rather than publishing the entire `Environment`.

## 6. When Should You Use `@Profile` for Beans?

Different values usually only require different configuration files. `@Profile` is useful when selecting a distinct implementation or group of beans, such as a mock adapter in `local`/`test` and an adapter calling a real system in `prod`.

A configuration snippet for diagnostics enabled only in development/testing environments:

```java
@Bean
@Profile("local | test")
ApplicationRunner announceNonProductionMode() {
    return args -> log.info("Non-production diagnostics enabled");
}
```

This snippet illustrates a method inside a `@Configuration` class with an appropriate logger and imports. It does not replace a profile guard or application security configuration.

Avoid `@Profile("!prod")` for a mock bean with business impact if all non-prod environments are not strictly defined. A typo in a profile name can leave the negated condition evaluating to true. The positive expression `local | test` explicitly names the two places permitted to use that implementation.

If two implementations of the same interface get registered because multiple profiles are active, the application may fail to resolve which bean to inject or pick an unintended one. Design your profile policy before reaching for `@Primary` to mask ambiguity.

## 7. Testing to Prove the `test` Profile Is Truly Independent

Place the following test class in test sources, in the same package as or beneath the application package:

```java
package example.checkout;

import java.net.URI;
import java.time.Duration;
import java.util.Arrays;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@ActiveProfiles(value = "test", inheritProfiles = false)
class TestProfileConfigurationTest {
    @Autowired
    private CheckoutProperties properties;

    @Autowired
    private Environment environment;

    @Test
    void usesTestFixtureWithoutKubernetesConfigImport() {
        assertThat(Arrays.asList(environment.getActiveProfiles()))
            .contains("test")
            .doesNotContain("local", "prod");

        assertThat(properties.endpoint())
            .isEqualTo(URI.create("http://localhost:19095"));
        assertThat(properties.timeout())
            .isEqualTo(Duration.ofMillis(100));
        assertThat(properties.token()).isEqualTo("test-dummy-token");

        assertThat(environment.getProperty(
            "spring.cloud.kubernetes.config.enabled", Boolean.class))
            .isFalse();
        assertThat(environment.getProperty(
            "spring.cloud.kubernetes.secrets.enabled", Boolean.class))
            .isFalse();
        assertThat(environment.getProperty("spring.config.import")).isNull();
    }
}
```

This is a Spring context configuration test: it catches cases where the test file was not packaged onto the test classpath, the wrong profile was selected, fixtures were overridden, or an external config import was added unintentionally. It does not make HTTP calls, exercise DiscoveryClient, or verify production RBAC.

Comparing the token against a constant here applies solely to the dummy fixture. Never put real tokens into test expected values, failure reports, or snapshots.

A CI environment can still supply other properties via environment variables, Java system properties, or run configurations. The example's assertions make changes affecting the fixture visible; proving a process has no path to access production requires environment and permission isolation in addition to checking a few properties.

Clearly separate unit tests, context tests, and cluster integration tests. Only the last group should be granted dedicated cluster permissions, isolated resources and data, and an appropriate cleanup workflow.

## 8. Hands-on `prod` Profile in an Isolated Namespace

The following manifest demonstrates supplying `prod`-style configuration using dummy data inside the `profile-lab` namespace. Using the `prod` profile name here serves the hands-on exercise and does not turn the lab namespace into a real production environment.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: profile-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-runtime
  namespace: profile-lab
data:
  checkout.endpoint: "http://payment-api.profile-lab.svc.cluster.local:8080"
  checkout.timeout: "1500ms"
---
apiVersion: v1
kind: Secret
metadata:
  name: checkout-credentials
  namespace: profile-lab
type: Opaque
stringData:
  token: "lab-only-prod-token-not-a-real-credential"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-app
  namespace: profile-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-config-reader
  namespace: profile-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-config-reader
  namespace: profile-lab
subjects:
  - kind: ServiceAccount
    name: checkout-app
    namespace: profile-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-config-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-service
  namespace: profile-lab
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
          image: registry.example.com/learning/checkout-service:profiles-lab
          ports:
            - containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: APP_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: CHECKOUT_TOKEN
              valueFrom:
                secretKeyRef:
                  name: checkout-credentials
                  key: token
```

Replace the image with a real image containing the application and the main resources configuration files. The `payment-api` endpoint is an illustrative dependency address and is not created by this manifest; the runner only checks configuration data and does not call it in this step.

`APP_NAMESPACE` obtains the Pod's namespace; `CHECKOUT_TOKEN` is retrieved by Kubernetes from the Secret and placed into the container environment. The application needs no Secrets API permissions for this injection path. The application's access to ConfigMaps is still granted separately via the RoleBinding. Using `secretKeyRef` and the limitations on updating environment variables are covered in [Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

The Role in this lesson only supports the initial ConfigMap read in the lab namespace and grants no discovery or watch permissions. When adding other features, evaluate the exact API resources and verbs required rather than copying a broad Role across every environment.

After saving the hands-on manifest, for example as `profiles-lab.yaml`:

```powershell
kubectl apply -f .\profiles-lab.yaml
kubectl -n profile-lab rollout status deployment/checkout-service --timeout=120s
kubectl -n profile-lab get pods -l app=checkout-service -o wide

$podName = 'REPLACE-WITH-ACTUAL-POD-NAME'
kubectl -n profile-lab get pod $podName -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,SA:.spec.serviceAccountName,IMAGE:.spec.containers[*].image'
kubectl -n profile-lab logs $podName -c app --tail=150
```

With this data, application logs should show `prod` in the active profiles and a timeout equivalent to `PT1.5S`. The profile set may also include `kubernetes`; do not require a fixed ordering or exact formatting across the full profile string.

The manifest does not yet declare a readiness probe. Rollout status or Pod phase does not substitute for binding evidence, dependency connectivity checks, and health criteria of a complete deployment.

## 9. Relationship to Precedence and Extension Patterns

### 9.1. Profiles Select Data, Not Locked Effective Values

Within configuration at the same location group, profile-specific files supplement or override the shared file. Other sources still participate in Spring Boot's precedence rules. For example, running locally with `--checkout.timeout=8s` can cause the bean to receive 8 seconds instead of the 5-second value in the local file.

Therefore, when a value differs from expectations, inspect both the active profiles and the property's origin. Looking solely at the filename `application-prod.yml` is not enough to guarantee that every effective value came from that file. See [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/features.html#features.external-config).

Do not resolve mixed environments by trying to swap the order of `local,prod` until a value appears right. This lesson's policy rejects having both active together, even when the framework might resolve individual properties by order.

### 9.2. `on-profile` Is a Match Condition, Not an Activation Command

Instead of multiple files, you can use YAML documents separated by `---` with the `spring.config.activate.on-profile` condition. Example excerpt:

```yaml
spring:
  application:
    name: checkout-service
---
spring:
  config:
    activate:
      on-profile: local
checkout:
  timeout: 5s
```

The second document takes effect only when `local` is already active. It does not activate `local` merely by being placed in the same file. This snippet illustrates an alternative organization style and does not yet include all required configuration for the full application in this lesson.

Choose either separate files or multi-document files to fit your project and apply it consistently. Avoid scattering the same property across multiple places simply because both styles exist.

### 9.3. Feature Profiles Can Accompany an Environment

If you need an additional set of observability configuration, you can use a secondary profile such as `observability` alongside `prod`. For recurring combinations, Spring Boot offers profile groups; groups are declared in profile-independent documents.

Example extension design in the shared file:

```yaml
spring:
  profiles:
    group:
      release:
        - prod
        - observability
```

Activating `release` adds the member profiles via the group mechanism. The lesson's guard still sees exactly one environment profile, `prod`. The contents of `observability` must be defined separately if used; the snippet does not install Actuator or a monitoring system by itself.

Do not add `local` to a shared group or `spring.profiles.include` across all runs. Doing so would allow a `prod` run to pull in local configuration and get rejected by the environment policy.

## 10. Verification and Troubleshooting Matrix

### 10.1. Meaningful Test Runs

Execute each run with a known run configuration and environment. When changing a deployment's profile, create a new Pod; do not treat it as an ordinary business property change within the same context.

| Run | Expectation | Evidence to inspect |
| --- | --- | --- |
| Run JAR with `local` | Uses local fixture, no prod Kubernetes import | Active profiles, 5-second timeout, and import configuration |
| Run test class with `@ActiveProfiles("test")` | Test fixture applies and assertions pass | Test results along with verified values |
| Omit `local`, `test`, and `prod` | Fails to start per policy | Profile guard error; possibly other config errors if environment interfered |
| Select `local,test` simultaneously | Rejected by guard | Error message requiring exactly one environment profile |
| Select `test,prod` simultaneously | Unacceptable combination | Possible import error before guard; remove `prod` from the test run |
| Run `prod` profile in valid lab namespace | Binds data from ConfigMap and injected Secret | Pod UID, profiles containing `prod`, 1.5-second timeout, and non-blank token |
| Omit the Secret or key required by `secretKeyRef` | Container may fail to start | Pod events/status, do not wait for runner logs that do not exist yet |
| Token provided as a blank string | Bean validation fails | Field error for `checkout.token`, without printing a real token |
| `prod` cannot read ConfigMap or lacks required fields | Config loading or validation fails | API/permission error, selected source, and bean constraints |
| `local` adds `--checkout.timeout=8s` | Effective timeout can become 8 seconds | Actual bean and overriding source, not just the local file |

### 10.2. Questions for Rapid Isolation

| Symptom | Investigation path |
| --- | --- |
| Running tests but seeing `local` data | Is `@ActiveProfiles` present, is the test file on the classpath, are profiles inherited |
| Tests attempt to connect to a cluster | Shared import or bootstrap, `prod` profile added, feature enabled, or unintended ambient credentials |
| Pod has `kubernetes` profile but not `prod` | Check `SPRING_PROFILES_ACTIVE` in the container spec and actual launch arguments |
| `prod` reports `APP_NAMESPACE` not found | Downward API and container env vars; do not arbitrarily hardcode a default namespace |
| 403 error loading ConfigMap | Verify ServiceAccount, namespace, RoleBinding, and the denied API verb/resource |
| `prod` file changed yet Pod keeps old config | Image, Pod UID, start time, and actual file inside the artifact |
| Secret token changed yet container uses old value | Environment variables do not auto-update; plan container recreation/rollout |
| Mock bean appears in the wrong environment | `@Profile` expression, multiple active profiles, and environment selection policy |

Configuration Watcher is not a mechanism for switching a context from `local` to `prod`. Profile activation affects the set of beans and startup configuration; under this design, change environments through a fresh startup and re-verify data, permissions, and Pod health.

A deployment is only considered profile-verified when you know the exact active profile set, the origins of critical properties, and the beans consumers use. Configuration test results, cluster access permissions, and dependency health are separate pieces of evidence that must each be evaluated within their proper scope.
