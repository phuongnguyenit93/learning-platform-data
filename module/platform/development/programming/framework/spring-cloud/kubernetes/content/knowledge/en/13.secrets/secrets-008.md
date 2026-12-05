# Merging Secrets with ConfigMaps and Handling Duplicate Keys

## 1. Purpose of Configuration Merging

A payment application typically needs a service URL, a timeout, and an access key. The URL and timeout may live in a ConfigMap; the access key lives in a Secret. The configuration object consumed by business logic needs to receive all of these values even though they come from different resources.

In the `SPRING_CLOUD_KUBERNETES` module, this lesson belongs to the **Secret** chapter and focuses on how Spring Cloud Kubernetes brings both resource types into the Spring `Environment`, how the effective value is determined, and how to prevent duplicate keys from misconfiguring the application. DiscoveryClient, Spring Cloud LoadBalancer, Pod health, and Configuration Watcher address other deployment concerns; they do not override the precedence rules here.

After this lesson, you should be able to do four things:

- Combine non-overlapping properties from a ConfigMap and a Secret into the same configuration bean.
- Predict and verify the effective value when both sources provide the same key.
- Design key ownership or prefixes so conflicts do not happen unintentionally.
- Investigate the winning source without outputting secret values to logs.

Examples use Java 17, Spring Boot 3.2, and Spring Cloud Kubernetes 3.1, loading configuration via the Kubernetes API using Config Data. This is an illustrative version scope; dependencies should be managed by your project's compatible BOM. The outputs shown below are **expected results**, not reports from a run on a live cluster.

## 2. The Two Resources Remain Independent; `Environment` Is Where They Combine

Kubernetes does not create a combined resource when an application reads both a ConfigMap and a Secret. Both objects retain their own names, access permissions, and lifecycles. Spring Cloud Kubernetes converts the read data into `PropertySource` instances; Spring looks up values across the property source chain, and the Binder turns them into Java objects.

```mermaid
flowchart TD
    CM[ConfigMap payment-public] --> CPS[ConfigMap PropertySource]
    SEC[Secret payment-private] --> SPS[Secret PropertySource]
    CPS --> ENV[Environment lookup by precedence]
    SPS --> ENV
    OTHER[Environment variables and other config sources] --> ENV
    ENV --> BIND[Binder and validation]
    BIND --> PROP[PaymentProperties]
    CLIENT[Business consumer]
    PROP --> CLIENT
```

For a single key, lookup selects the value from the highest-precedence source that provides that key. If two sources provide different keys, the bean can receive some fields from one source and the remaining fields from the other. There is no operation that concatenates two strings or selects one entire resource for all properties.

For example, the ConfigMap has `payment.base-url` and the Secret has `payment.api-key`: sharing the `payment` prefix lets the Binder put them into two fields of the same bean. Resource names `payment-public` and `payment-private` do not automatically become part of the key name when per-source prefixing is off.

### 2.1. Core Rule When ConfigMap and Secret Have Duplicate Keys

For Spring Cloud Kubernetes 3.1 Kubernetes PropertySources, **ConfigMap takes higher precedence than Secret if both contain the same property**. Thus, a Secret does not automatically win by holding sensitive data. This is the documented rule in [Order of ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/order_of_configMaps_and_secrets.html).

Considering only these two sources with no external overrides:

| Key | ConfigMap | Secret | Effective Value |
| --- | --- | --- | --- |
| `payment.base-url` | Has URL | Absent | URL from ConfigMap |
| `payment.api-key` | Absent | Has access key | Value from Secret |
| `payment.route` | `from-configmap` | `from-secret` | `from-configmap` |

This is the ordering between the PropertySources of this integration. Do not infer from this table that ConfigMap always beats environment variables, process arguments, or every method of injecting configuration into a container.

### 2.2. Empty Values and Type-Mismatched Values Are Not Absent Keys

If the ConfigMap provides `payment.route: ""`, that key still exists. There is no rule that automatically falls back to the Secret's value just because an empty string is unsuitable for business logic. Similarly, when the winning value cannot be converted to the target Java type, handle it as a configuration error; do not expect the Binder to try each source in turn until it finds a valid value.

This leads to two separate questions: **which source wins** and **whether the winning value is valid**. Storing a valid value in the Secret cannot fix a same-named key overriding it from the ConfigMap.

## 3. Practice Dataset with an Easily Observable Conflict

The example uses a dedicated `merge-lab` namespace. Combine the Kubernetes resources from this section and section 5 into a practice manifest, such as `merge-lab.yaml`.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: merge-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: payment-public
  namespace: merge-lab
data:
  payment.base-url: "https://sandbox.payments.example"
  payment.timeout: "2s"
  payment.route: "from-configmap"
---
apiVersion: v1
kind: Secret
metadata:
  name: payment-private
  namespace: merge-lab
type: Opaque
stringData:
  payment.api-key: "lab-only-token-not-a-real-credential"
  payment.route: "from-secret"
```

`payment.route` is a non-sensitive marker intentionally duplicated to observe precedence order. In a real design, decide which source owns this key and remove the unnecessary duplicate.

`stringData` lets you write string values without manually Base64-encoding them. Kubernetes converts that data to Secret storage format; the application reads values already processed by the Kubernetes integration. Base64 does not provide confidentiality like encryption. Do not replace the dummy token in documentation with real credentials and commit the manifest to a repository. See [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

The dataset is designed to have **one key belonging only to the ConfigMap**, **one key belonging only to the Secret**, and **one key appearing in both**. If you only use duplicate keys, it is hard to prove the application successfully read each source's own data.

## 4. Configuring Spring Cloud Kubernetes to Read Both Sources

### 4.1. Choosing Dependencies Based on Required Features

The example assumes the application already uses `spring-boot-starter-web`. Add the configuration and validation starters below; versions are governed by the application's dependency management:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

The example picks the Fabric8 family. If a project chooses the Kubernetes Java Client, use the corresponding `spring-cloud-starter-kubernetes-client-config` and standardize on one client family in the application. The [Spring Cloud Kubernetes Starters documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/getting-started.html) explicitly states not to mix the two starter families.

There is no need to add DiscoveryClient or LoadBalancer just to merge properties. Minimizing dependencies also limits the Kubernetes resources the application needs to read.

### 4.2. Explicitly Selecting Source Names and Namespace

Place the following configuration in `application.yml` loaded at application startup:

```yaml
spring:
  application:
    name: payment-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enableApi: true
        namespace: merge-lab
        fail-fast: true
        useNameAsPrefix: false
        includeProfileSpecificSources: false
        sources:
          - name: payment-public
      secrets:
        enabled: true
        enableApi: true
        namespace: merge-lab
        fail-fast: true
        useNameAsPrefix: false
        includeProfileSpecificSources: false
        sources:
          - name: payment-private
```

`"kubernetes:"` enables the Config Data path; the `sources` lists select which resources to read. Do not append Secret or ConfigMap names onto the import string using an unsupported syntax. Do not simultaneously enable legacy bootstrap for this same loading path; see [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config.html).

The two Secret flags have different meanings:

- `secrets.enabled` enables the Secrets PropertySource integration.
- `secrets.enableApi` permits reading Secrets via the API; in the 3.1 line, this flag defaults to `false`.

Enabling `enabled` while forgetting `enableApi` is not enough for this API-reading exercise. Flag descriptions and Secret reading options are listed in [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/secrets-propertysource.html).

In the baseline run, disable profile-specific sources so that when enabling the verification profile, the application does not also look up resources like `payment-public-merge-lab`. Do not redeclare `payment.*` inside the JAR, environment variables, or launch arguments. Fallback values identical to the lab data will mask failures to read external sources. Corresponding options are in [Common application properties](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/appendix.html).

`fail-fast` requires handling loading errors by failing at startup; it does not replace declaring required business fields. A missing resource or property should also be caught at binding/validation rather than assuming every missing-data case turns into the same API error.

### 4.3. Expected Values After Merging

| Java Field | Configuration Key | Baseline Expectation |
| --- | --- | --- |
| `baseUrl` | `payment.base-url` | `https://sandbox.payments.example` |
| `timeout` | `payment.timeout` | `Duration` equal to 2 seconds |
| `apiKey` | `payment.api-key` | Has value from Secret dataset; do not print value |
| `route` | `payment.route` | `from-configmap` |

Do not swap the positions of the `config` and `secrets` blocks in YAML to try to invert precedence. The textual order of the two property groups is not a directive to change how PropertySources are ordered.

## 5. Read Permissions for the Right ServiceAccount

Add the resources below to the practice manifest. The Role applies only within this lesson's dedicated namespace; this example reads initial configuration and does not implement a watch mechanism or DiscoveryClient.

```yaml
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payment-app
  namespace: merge-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: payment-config-reader
  namespace: merge-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps", "secrets"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: payment-config-reader
  namespace: merge-lab
subjects:
  - kind: ServiceAccount
    name: payment-app
    namespace: merge-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: payment-config-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-service
  namespace: merge-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: payment-service
  template:
    metadata:
      labels:
        app: payment-service
    spec:
      serviceAccountName: payment-app
      containers:
        - name: app
          image: registry.example.com/learning/payment-service:merge-lab
          ports:
            - containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: merge-lab
```

Replace the illustrative image with an actual image containing the lesson's application and configuration. There is no need to create a Service or Ingress to observe startup verification in logs.

`list` permission on Secrets allows reading Secret data across the namespace, not merely viewing names. The `secrets.sources` list narrows what the application selects; **it does not narrow the Role**. Therefore, the Role above fits a lab namespace containing only dummy data; when designing a real system, choose an appropriate permission scope and Secret delivery method. Do not add `cluster-admin` to bypass access errors.

Spring Cloud Kubernetes describes the resource types the starter needs to read in [Security Configurations Inside Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/security-service-accounts.html). Features that need to watch changes may require `watch` permission; do not grant that permission solely for this example's startup read.

A `kubectl get secret` command succeeding under your personal account does not prove ServiceAccount `payment-app` has read permission. You must verify the exact namespace, RoleBinding, and running Pod identity.

## 6. Binding and Verifying the Bean Used by the Application

### 6.1. Validated Configuration Type

Create `PaymentProperties.java`:

```java
package example.payment;

import java.net.URI;
import java.time.Duration;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "payment")
public record PaymentProperties(
    @NotNull URI baseUrl,
    @NotNull Duration timeout,
    @NotBlank String apiKey,
    @NotBlank String route
) {
    @Override
    public String toString() {
        return "PaymentProperties[redacted]";
    }
}
```

`@ConfigurationProperties` binds a Java type to an external property group; see [ConfigurationProperties API](https://docs.spring.io/spring-boot/docs/3.2.12/api/org/springframework/boot/context/properties/ConfigurationProperties.html). When binding this record, fields can come from different sources.

The constraints here require a URL, a timeout, and two non-blank strings. They do not validate the entire business contract, such as URL scheme or positive timeout. Nor does any constraint prove `apiKey` originated from a Secret: a non-blank value from a ConfigMap can still pass validation.

A default record has a `toString()` containing its components. The example overrides that method to avoid accidentally exposing the API key when logging the whole bean. This protects only the `toString()` call path; it does not protect every serializer, management endpoint, or manual per-field log.

### 6.2. Registering the Bean in the Application

Create `PaymentApplication.java`:

```java
package example.payment;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(PaymentProperties.class)
public class PaymentApplication {
    public static void main(String[] args) {
        SpringApplication.run(PaymentApplication.class, args);
    }
}
```

`@EnableConfigurationProperties` registers the configuration type for Spring to process; see [EnableConfigurationProperties API](https://docs.spring.io/spring-boot/docs/3.2.12/api/org/springframework/boot/context/properties/EnableConfigurationProperties.html). Consumers should inject this bean rather than manually invoking the constructor with constants and treating that as binding evidence.

### 6.3. Lab-Profile-Specific Verification

Create `MergeLabVerification.java` in the same package:

```java
package example.payment;

import java.net.URI;
import java.time.Duration;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("merge-lab")
public class MergeLabVerification {
    private static final Logger log =
        LoggerFactory.getLogger(MergeLabVerification.class);

    @Bean
    ApplicationRunner verifyMergedProperties(PaymentProperties properties) {
        return args -> {
            require("payment.base-url",
                URI.create("https://sandbox.payments.example")
                    .equals(properties.baseUrl()));
            require("payment.timeout",
                Duration.ofSeconds(2).equals(properties.timeout()));
            require("payment.route",
                "from-configmap".equals(properties.route()));
            require("payment.api-key presence",
                properties.apiKey() != null && !properties.apiKey().isBlank());

            log.info(
                "MERGE_LAB_PASS route={} timeout={} apiKeyConfigured={}",
                properties.route(), properties.timeout(), true
            );
        };
    }

    private static void require(String key, boolean matches) {
        if (!matches) {
            throw new IllegalStateException("Merge lab mismatch: " + key);
        }
    }
}
```

The test expectations are defined from the manifest, not constructed by reading back the bean under test. This class runs only when `merge-lab` is active; fixture constants should not become production policy.

Expected log with the baseline dataset:

```text
MERGE_LAB_PASS route=from-configmap timeout=PT2S apiKeyConfigured=true
```

The log line proves the injected bean received the checked values. `apiKeyConfigured=true` alone only proves the API key is non-empty, not its origin. When an environment has multiple sources, combine bean checks with PropertySource/origin names and negative tests. Do not print the API key in place of tracing the source.

### 6.4. Running the Baseline and Tying Evidence to the Pod

After preparing the right image and assembling the manifest:

```powershell
kubectl apply -f .\merge-lab.yaml
kubectl -n merge-lab rollout status deployment/payment-service --timeout=120s
kubectl -n merge-lab get configmap payment-public
kubectl -n merge-lab get secret payment-private
kubectl -n merge-lab get pods -l app=payment-service -o wide

$podName = 'REPLACE-WITH-ACTUAL-POD-NAME'
kubectl -n merge-lab get pod $podName -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,SA:.spec.serviceAccountName,IMAGE:.spec.containers[*].image'
kubectl -n merge-lab logs $podName -c app --tail=150
```

The commands above are instructions for the lab environment. They do not output full Secret data. Record the Pod UID and image to avoid comparing a new Pod's configuration against an old Pod's logs during a rollout.

The illustrative manifest does not declare a readiness probe. Therefore, rollout status or Pod status does not replace checking the bean verification outcome; a process can start and then fail in the runner. When a container has restarted, you may need to check the previous run's logs using `--previous`.

## 7. Testing Conflicts with Intentional Changes

Execute each scenario individually using dummy data, and restore the baseline before the next run. After editing the ConfigMap/Secret, trigger a fresh startup so the test does not depend on refresh mechanisms.

```powershell
kubectl apply -f .\merge-lab.yaml
kubectl -n merge-lab rollout restart deployment/payment-service
```

For runs expected to succeed, proceed to check the rollout and the new Pod's logs. For intentionally broken runs, check binding, validation, or mismatch errors instead of treating rollout failure as the sole conclusion.

| Change from Baseline | Expectation on Fresh Startup | Meaning |
| --- | --- | --- |
| No changes | Runner PASS, route is `from-configmap` | Distinct fields combine, duplicate key follows precedence |
| Remove `payment.route` from ConfigMap | Bean receives `from-secret`; baseline runner reports mismatch | Secret can supply the key once ConfigMap no longer has it |
| Set `payment.route: ""` in ConfigMap | `@NotBlank` validation fails | Empty string does not yield to Secret |
| Disable `secrets.enableApi`, with no Secret mount or fallback | Missing API key; validation fails | Reading ConfigMap does not prove Secret was read |
| Remove `payment.api-key` from Secret with no other source | Validation fails | Required field is not masked by default values |
| Add `payment.api-key` to ConfigMap with another dummy token | Bean uses ConfigMap copy; presence check may still PASS | Validation and presence do not verify secret origin |
| Add `PAYMENT_ROUTE=from-env` env var to container | Bean receives `from-env`; baseline runner reports mismatch | Sources outside the Kubernetes group can override results |
| Change ConfigMap timeout to `very-fast` | Binding to `Duration` fails | Source conflict and type conversion are two different error layers |

The scenario adding a dummy API key to the ConfigMap is especially important: the application can start, the value is non-blank, yet data-source policy has been violated. A ConfigMap entry does not become a secret store simply because it shares a key name with a Secret.

For the run removing route from the ConfigMap, the runner error is expected because the runner still compares against the initial fixture. To get a PASS line for the new fixture, update the test's expectation intentionally; do not relax the check until every value is accepted.

If results differ from expectations, check step by step: the exact Pod, additional sources, prefixes, profiles, and how the bean was constructed. Do not modify RBAC or source ordering based on a log not tied to the instance under investigation.

## 8. Designing to Avoid Implicit Conflicts

### 8.1. Prefer Clear Key Ownership

For the example application, an appropriate policy is:

| Key Group | Owning Source | Rule |
| --- | --- | --- |
| `payment.base-url`, `payment.timeout` | ConfigMap | Non-credential operational values |
| `payment.api-key` | Secret | No duplicate in ConfigMap or default value in JAR |
| `payment.route` | ConfigMap | Remove duplicate in Secret after finishing the duplicate-key experiment |

This is a design decision of the example, not a rule Kubernetes enforces automatically. The development team can lint manifests pre-deployment to catch secret keys appearing in the wrong source. When inventorying, use consistent canonical key names, such as kebab-case; different spellings that bind to the same field can still cause semantic conflicts.

If an intentional override is needed, document which key may be overridden, which source owns the winning value, and how to verify it. Do not use a broad ConfigMap to accidentally override credentials across multiple services.

### 8.2. Using Prefixes When Both Values Must Coexist

Suppose both a public route and a private route must be retained in the configuration model. You can add per-source prefixes instead of having two values compete for the same key. In section 4's configuration, replace **the two `sources` lists** with:

```yaml
# Under spring.cloud.kubernetes.config
sources:
  - name: payment-public
    explicitPrefix: shared
```

```yaml
# Under spring.cloud.kubernetes.secrets
sources:
  - name: payment-private
    explicitPrefix: credentials
```

Keep the remaining API enablement flags, namespace, and settings unchanged. The two snippets belong at two different locations, not one YAML document containing two `sources` keys at the same level.

With the current dataset:

| Key Before Prefix | From ConfigMap | From Secret |
| --- | --- | --- |
| `payment.base-url` | `shared.payment.base-url` | Absent |
| `payment.timeout` | `shared.payment.timeout` | Absent |
| `payment.api-key` | Absent | `credentials.payment.api-key` |
| `payment.route` | `shared.payment.route` | `credentials.payment.route` |

This **changes the effective key name**, rather than inverting precedence order. The old bean with prefix `payment` will not automatically find keys under `shared.payment` or `credentials.payment`. Split into two configuration types, register them, and inject them into the respective consumers. The baseline runner must also be replaced with checks for the two new beans.

Another option is `useNameAsPrefix: true`, using the resource name as the prefix. `explicitPrefix` is set per `sources` item and takes precedence over the name-based strategy. Prefix mechanisms, declared source order, and profile-specific sources are described in [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/configmap-propertysource.html).

Prefixes only solve property key namespacing. They do not encrypt data, do not change RBAC permissions, and do not guarantee two sources will not collide if the deployer deliberately picks the same prefix.

### 8.3. Distinguishing Intra-Group Order from Inter-Group Order

If configuring multiple named ConfigMaps in `config.sources`, list order matters: later sources override duplicate keys from earlier sources per 3.1 documentation rules. This is a different situation from ConfigMap-versus-Secret precedence.

For example, the list `[payment-common, payment-production]` can express the intent to have production configuration override common configuration. Do not apply this rule by moving the `secrets` block below the `config` block in YAML. For label-selected sources, avoid relying on returned result order to establish override policy for critical data; explicit names or prefixes make the design easier to verify.

## 9. Mechanisms Easily Confused with Spring Cloud Kubernetes

### 9.1. Environment Variables and Process Arguments

In the Config Data path in use, environment variables, Java system properties, and command-line arguments are sources that can override imported configuration data. The `PAYMENT_ROUTE=from-env` example explains why the bean receives a value appearing in neither the ConfigMap nor the Secret of this lesson. See [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/features.html#features.external-config).

Therefore, investigating by inspecting only the two Kubernetes resources is insufficient. Inspect container configuration and how the JVM is launched as well, without dumping the entire environment when it may contain secrets.

### 9.2. `envFrom` Has Its Own Value Selection Rules

When Kubernetes creates environment variables from multiple `envFrom` entries, later sources win on variable name collisions; explicit `env` entries override same-named variables from `envFrom`. This is a container API rule, not Spring Cloud Kubernetes's “ConfigMap beats Secret” rule. See [Kubernetes Pod API: envFrom](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/).

The following illustrative snippet is a configuration delivery approach **different** from the API-reading baseline:

```yaml
envFrom:
  - configMapRef:
      name: payment-env-public
  - secretRef:
      name: payment-env-private
```

If both of these environment resources contain `PAYMENT_ROUTE`, the later Secret entry supplies the winning variable. Reversing the order of the two entries changes the result at the `envFrom` layer. This example uses environment-variable-style keys; do not take the dotted-key baseline manifest verbatim and assume every environment injection method behaves identically.

If you both load via the API and inject the same configuration via environment variables, the application has two paths receiving values. Document which path is designed as the effective source; do not merely reorder API sources when the winning value actually resides in `systemEnvironment`.

### 9.3. Volumes and Config Tree

Mounting a Secret/ConfigMap as files and using Spring Boot Config Tree is another option. Determine the path, import syntax, and precedence rules of that file-reading approach. Do not carry over the default precedence of the two Kubernetes PropertySources to every mounted file setup. Using separate directories helps prevent data mixing before Spring starts binding.

### 9.4. Lists and Complex Objects

“Merging configuration” does not mean combining every structure element-by-element. Spring Boot has specific rules for collections: configuration lists across multiple sources are replaced by the higher-precedence source rather than concatenated into a longer list. For Maps or nested objects, verify each key and actual binding results. Refer to [Merging Complex Types](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/features.html#features.external-config.typesafe-configuration-properties.merging-complex-types).

To avoid false assumptions in this lesson, the baseline uses only scalar fields. When extending to endpoint lists or credential sets, design dedicated data and tests instead of extrapolating from a single-string example.

## 10. Updating Configuration and Concluding the Investigation

### 10.1. Updating Two Resources Is Not a Single Transaction

ConfigMap and Secret may be modified at two different times. There is no general guarantee that the application will simultaneously see a new URL from the ConfigMap and a new API key from the Secret just because they share the `payment` prefix.

When two values must move together, use versioned resource names and switch the deployment's `sources` configuration to a pre-prepared pair. This should be reflected in release configuration and verified on new Pods; do not just update a marker in one source and conclude the pair is synchronized.

In the hands-on exercise, restart/rollout triggers a fresh load. Modifying a Secret does not automatically guarantee running beans and consumers receive the new value. Configuration Watcher provides a refresh notification mechanism according to deployment configuration, yet it does not change precedence order between the two sources or create a joint transaction across two resources. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/spring-cloud-kubernetes-configuration-watcher.html).

If the Secret changes while the same key is still overridden by the ConfigMap, a fresh load can still receive the ConfigMap value as before. Before investigating the watcher, determine whether that change can affect the effective key.

### 10.2. Fault Isolation Table

| Symptom | Check Next |
| --- | --- |
| Has URL and timeout, but API key is missing | `secrets.enableApi`, read permissions, Secret name, namespace, and required fields |
| API key non-empty but suspected wrong source | Same-named key in ConfigMap, environment, and launch arguments |
| Route remains the ConfigMap copy after editing Secret | Precedence rules and duplicate keys before looking at load timing |
| Old bean fails to bind after enabling prefix | Property path after prefix and bean prefix |
| 403 error when reading sources | ServiceAccount of the exact Pod, Role, RoleBinding, and denied API verb |
| Source has value but bean receives default | Bean registration path, prefix, overriding sources, and fallback values |
| Key removed from one source yet app still runs | Key still present in another source or has a default |
| One replica logs PASS while errors persist | Pod UID, image, startup time, and results of remaining replicas |

If the application already exposes management endpoints for inspecting configuration, cross-check source names and origins with values masked. Do not publicly expose endpoints containing `Environment` or all beans just to find the winning source. Observability only needs to identify keys and sources, without disclosing secret contents.

### 10.3. Evidence Needed After the Practice

A complete verification run identifies the namespace, Pod, ServiceAccount, and selected resources; proves the Spring-managed bean receives all distinct fields from both sources; and shows the duplicate `payment.route` key resolves according to the documented precedence.

Negative tests must distinguish missing keys, empty keys, type-mismatched values, and valid values from the wrong source. Finally, select a key-ownership or prefix policy for real deployments, document how to verify the source of critical properties, and keep secret data out of logs. That is the basis for predictable configuration merging that remains debuggable as the system evolves.
