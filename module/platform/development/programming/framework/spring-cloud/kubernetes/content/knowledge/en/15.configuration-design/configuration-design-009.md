# Validating Configuration Before Deploying to a Cluster

In the **Configuration Design** chapter of the **SPRING_CLOUD_KUBERNETES** module, a configuration change is ready for deployment only when evidence exists on both sides: Kubernetes accepts the resources and the Spring application interprets the supplied data properly. Creating a ConfigMap successfully does not prove the timeout uses the right unit, the profile matches the environment, or DiscoveryClient has sufficient permissions to read resources.

This lesson builds a pre-deployment validation pipeline, from rendered manifests to the application's configuration contract, access permissions, and policies on the target cluster. The pipeline also helps decide whether reading ConfigMaps via the Kubernetes API, DiscoveryClient, Spring Cloud LoadBalancer, or Configuration Watcher is genuinely needed.

After this lesson, you will be able to:

- Distinguish syntax checks, Kubernetes schema checks, Spring binding checks, and operational conditions.
- Validate the actual final configuration after merging sources and overlays.
- Write automated checks for required configuration, value bounds, and cross-property relationships.
- Use server dry-run and diff for their intended purposes, understanding both results and limitations.
- Define deployment gate criteria with traceable evidence.

## 1. Configuration Must Pass Multiple Validation Layers

Suppose the team wants to change the payment-system call timeout. Three different errors can occur:

1. Deployment YAML has an indentation error.
2. The manifest is valid, yet `orders.client.read-timeout` is misspelled as `read-timeuot`.
3. Spring binds cleanly, yet the client is built using a different default, or the URL points to the wrong environment.

Each error needs its own detection method.

| Validation Layer | Question It Must Answer | Example Errors Detectable |
| --- | --- | --- |
| Syntax and rendering | Does the final file parse, with no remaining placeholders? | Unsubstituted template variable, malformed YAML |
| Kubernetes schema | Are fields, data types, and API versions valid? | `replicas` placed under wrong key, `ConfigMap.data` contains a number |
| Cross-resource references | Do names, keys, namespaces, and selectors match? | Deployment mounts a non-existent ConfigMap |
| Spring contract | Does data bind into the right types and pass validation? | Negative timeout, missing URL, misspelled key |
| Permissions and admission | Is the intended identity allowed to perform the operation? | Pipeline cannot patch, application cannot watch |
| Behavior and lifecycle | Which values do consumers actually use, and when do edits take effect? | Mounted file changed yet bean still retains old configuration |

Never extrapolate results at one layer to cover all layers. A check should claim only what it directly observed.

```mermaid
flowchart TD
    A["Configuration sources and environment values"] --> B["Render one candidate"]
    B --> C["Check schema and references"]
    B --> D["Extract application data"]
    D --> E["Parse, bind, and validate with application code"]
    C --> F["Check permissions, admission, and diff"]
    E --> F
    F --> G["Sufficient evidence for trial deployment"]
    G --> H["Smoke test and post-deployment observation"]
```

In the diagram, the final step still requires real execution. Pre-deployment checks catch errors earlier; they do not replace observing Pods after deployment.

## 2. Lock the Inputs: Validate the Exact Artifact Being Deployed

Before running tools, identify a concrete input set:

| Input | What Must Be Recorded |
| --- | --- |
| Application code | Commit and corresponding image |
| Libraries | Java, Spring Boot, Spring Cloud BOM, and Spring Cloud Kubernetes if used |
| Environment | Context, namespace, profile, and target cluster API version |
| Configuration | ConfigMap revision, Secret references, and loading mechanism |
| Update mode | Pod rollout, controlled reload, or resource rotation |
| Validation tools | Versions of renderer, validator, and schema bundle |

Select a compatible version combination per project and lock it in your build workflow. The Java snippets below illustrate Java 17 or later and Spring Boot 3.5.x; the Configuration Watcher section references Spring Cloud Kubernetes 3.3.x documentation. That is the example's scope, not a requirement to upgrade every application to a newer version.

If using Helm or Kustomize, render with the environment's exact values or overlay, then inspect the output. A chart that lints cleanly can still render an incorrect Secret name under a specific values set.

Generate one single candidate artifact, compute its hash, and reuse that exact artifact in downstream steps. If a pipeline re-renders after validation with a different environment variable, prior check results no longer represent the payload shipped to the cluster.

Paths such as `k8s.yaml` and `build/application.yaml` in this lesson are files the learner prepares in their practice project; they are not pre-installed assets.

## 3. Baseline Example: Volume-Based Configuration, No Kubernetes API Needed in Java

The `orders-api` service calls a payment backend. The example chooses mounting the ConfigMap as a file and letting Spring Boot read it at startup. The application does not yet need DiscoveryClient or a watcher for this configuration path.

File `k8s.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config-r1
  namespace: orders-staging
data:
  application.yaml: |-
    server:
      port: 8080
    orders:
      client:
        config-revision: orders-r1
        base-url: https://payments.staging.example.test
        connect-timeout: 500ms
        read-timeout: 2s
        max-attempts: 2
    management:
      endpoints:
        web:
          exposure:
            include: health
      endpoint:
        health:
          probes:
            enabled: true
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: orders-staging
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.test/training/orders-api:candidate
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: staging
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: file:/etc/orders/application.yaml
          volumeMounts:
            - name: app-config
              mountPath: /etc/orders
              readOnly: true
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
      volumes:
        - name: app-config
          configMap:
            name: orders-config-r1
            items:
              - key: application.yaml
                path: application.yaml
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: orders-staging
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

Namespace `orders-staging` is assumed to exist. The image and hostname in the example are illustrative values: replace the image with a real built artifact, and replace the backend with a staging address or appropriate test stub. Never conclude a hostname is reachable just because it looks like a valid URL.

The application requires `spring-boot-starter-web`, `spring-boot-starter-actuator`, and `spring-boot-starter-validation`; Java tests also use `spring-boot-starter-test`. Versions are managed by the project's Spring Boot parent/BOM. The sample does not configure security blocking health endpoints; if the application includes Spring Security, verify probe access permissions accordingly.

`SPRING_CONFIG_ADDITIONAL_LOCATION` adds an external configuration source. A concrete path without `optional:` indicates the file is mandatory; verify both that the mount succeeds and that Spring finds the exact file. [Spring Boot: external configuration file locations](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files).

In the sample, `automountServiceAccountToken: false` is appropriate because the application reads volume files rather than calling the Kubernetes API itself. If you add features requiring API calls, revisit this setting along with authentication and permissions.

## 4. Validating Rendered Manifests

The practice commands below use Bash. Install and pin tool versions in your test environment; do not assume every CLI version behaves identically.

### 4.1. Producing the Candidate Artifact

For directly authored manifests like the sample:

```bash
mkdir -p build
cp k8s.yaml build/rendered.yaml
sha256sum build/rendered.yaml
```

With Helm or Kustomize, replace the copy command with your project's rendering step. Never append another manifest set after computing the hash while still relying on earlier check results.

Inspect the resource list, namespaces, images, and configuration names in the output. A placeholder check must match your project's template syntax; grepping for a generic word is not enough to prove templating finished cleanly.

### 4.2. Kubernetes Schema

The example below assumes the lab cluster runs Kubernetes `1.34.0`; substitute your target version and prepare the matching schema bundle:

```bash
kubeconform -strict -summary -kubernetes-version 1.34.0 build/rendered.yaml
```

Strict mode detects out-of-schema fields and duplicate keys. For CRDs, supply schemas matching the installed CRD versions; missing schemas must be categorized clearly rather than turning unvalidated resources into passing results via blanket ignores. Kubeconform checks schema structure and does not replace API server validation and admission. [Official kubeconform documentation](https://github.com/yannh/kubeconform).

If completely offline validation is required, pre-stage schemas in the test environment. Fetching schemas over the network at runtime differs from a zero-network step.

Example Kubernetes error detectable here:

```yaml
data:
  MAX_ATTEMPTS: 2
```

`ConfigMap.data` requires string values, so use `"2"` when representing a key directly. However, the entire `data.application.yaml` entry in the sample is a multiline string; Kubernetes does not understand business constraints nested inside it. [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

### 4.3. Checking Cross-Resource References Separately

Verify at least these relationships on the candidate artifact:

| Relationship | Expected Result in Sample |
| --- | --- |
| Deployment → ConfigMap | `orders-config-r1` in the same namespace |
| Volume item → key | `application.yaml` exists |
| Volume mount → Spring | File appears at `/etc/orders/application.yaml` |
| Deployment → ServiceAccount | `orders-api` in `orders-staging` |
| Service selector → Pod label | Matching `app: orders-api` |
| Service targetPort → container port | Matching name `http` |
| Probe → application | Health paths exist on port 8080 |

A pipeline can index objects by `kind / namespace / name` and verify references within the same candidate artifact. For pre-existing resources outside the candidate, maintain a dependency inventory or perform controlled queries against the target environment.

The API server accepting a Deployment does not guarantee that the referenced ConfigMap exists, the Service selects Pods, or the image can be pulled. Those relationships require additional evidence.

## 5. Extracting and Validating the Configuration Spring Will Read

### 5.1. Extracting Data from the Final Output

Use Mike Farah `yq` v4 to extract the exact sample ConfigMap:

```bash
yq eval -r 'select(.kind == "ConfigMap" and .metadata.name == "orders-config-r1" and .metadata.namespace == "orders-staging") | .data."application.yaml"' build/rendered.yaml > build/application.yaml
test -s build/application.yaml
```

In a real pipeline, assert that exactly one object matched and that the key is a string. `test -s` only checks that the file is non-empty; it does not replace checking object counts or YAML validity.

Do not hand-write a separate `application-test.yaml` that merely resembles deployment config and validate only that file. The very mistake you are hunting may sit in the values or overlay generating the actual artifact.

### 5.2. Expressing the Contract with Types and Validation

File `OrderClientProperties.java`, package `com.example.orders`:

```java
package com.example.orders;

import java.net.URI;
import java.time.Duration;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(
        prefix = "orders.client",
        ignoreUnknownFields = false
)
@Validated
public record OrderClientProperties(
        @NotBlank String configRevision,
        @NotNull URI baseUrl,
        @NotNull Duration connectTimeout,
        @NotNull Duration readTimeout,
        @Min(1) @Max(3) int maxAttempts
) {

    @AssertTrue(message = "base-url must be an HTTPS URL without user info")
    public boolean isBaseUrlAllowed() {
        if (baseUrl == null) {
            return true;
        }
        return "https".equalsIgnoreCase(baseUrl.getScheme())
                && baseUrl.getHost() != null
                && baseUrl.getUserInfo() == null;
    }

    @AssertTrue(message = "timeouts must satisfy the client timeout budget")
    public boolean isTimeoutBudgetValid() {
        if (connectTimeout == null || readTimeout == null) {
            return true;
        }
        return !connectTimeout.isNegative()
                && !connectTimeout.isZero()
                && connectTimeout.compareTo(Duration.ofSeconds(10)) <= 0
                && readTimeout.compareTo(connectTimeout) >= 0
                && readTimeout.compareTo(Duration.ofSeconds(30)) <= 0;
    }
}
```

Register the class via `@EnableConfigurationProperties(OrderClientProperties.class)` on the application configuration or an appropriate scan mechanism. The consumer creating the HTTP client must inject this bean and use its values; creating a bean solely for validation while the client reads other constants misses behavioral bugs.

`@Validated` paired with a Bean Validation implementation enforces constraints while binding configuration. The conditions in the sample reflect the application's chosen contract: HTTPS URL, positive connect timeout up to 10 seconds, read timeout from connect timeout up to 30 seconds, and 1 to 3 attempts. [Spring Boot: ConfigurationProperties validation](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.validation).

`ignoreUnknownFields = false` rejects unbindable keys under the `orders.client` prefix, such as `read-timeuot`. It does not validate every key across the entire Spring environment; other prefixes need their own contracts or checks. [ConfigurationProperties API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/context/properties/ConfigurationProperties.html).

Both validation methods return `true` when relevant fields are `null` so `@NotNull` handles reporting missing values. They do not treat missing values as valid.

This URL rule is also not an allowlist of permitted endpoints. If staging must strictly never call production, validate hosts against an environment catalog and enforce corresponding network controls. HTTPS only checks a URL structural requirement.

### 5.3. Running Binding Tests Against Extracted Data

File `OrderClientConfigurationTest.java`:

```java
package com.example.orders;

import java.io.IOException;
import java.io.UncheckedIOException;

import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.ImportAutoConfiguration;
import org.springframework.boot.autoconfigure.validation.ValidationAutoConfiguration;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.env.YamlPropertySourceLoader;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;

import static org.assertj.core.api.Assertions.assertThat;

class OrderClientConfigurationTest {

    private ApplicationContextRunner candidate(String... overrides) {
        return new ApplicationContextRunner()
                .withInitializer(context -> {
                    try {
                        var sources = new YamlPropertySourceLoader().load(
                                "rendered-candidate",
                                new FileSystemResource("build/application.yaml")
                        );
                        if (sources.size() != 1) {
                            throw new IllegalArgumentException(
                                    "this test expects one YAML document"
                            );
                        }
                        context.getEnvironment()
                                .getPropertySources()
                                .addLast(sources.get(0));
                    } catch (IOException ex) {
                        throw new UncheckedIOException(ex);
                    }
                })
                .withUserConfiguration(BindingConfiguration.class)
                .withPropertyValues(overrides);
    }

    @Test
    void acceptsRenderedCandidate() {
        candidate().run(context -> {
            assertThat(context).hasNotFailed();
            var settings = context.getBean(OrderClientProperties.class);
            assertThat(settings.configRevision()).isEqualTo("orders-r1");
            assertThat(settings.connectTimeout()).hasMillis(500);
            assertThat(settings.readTimeout()).hasSeconds(2);
            assertThat(settings.maxAttempts()).isEqualTo(2);
        });
    }

    @Test
    void rejectsAnInvalidTimeoutBudget() {
        candidate(
                "orders.client.connect-timeout=3s",
                "orders.client.read-timeout=1s"
        ).run(context -> assertThat(context).hasFailed());
    }

    @Test
    void rejectsAnUnknownPropertyUnderTheContractPrefix() {
        candidate(
                "orders.client.read-timeuot=2s"
        ).run(context -> assertThat(context).hasFailed());
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(OrderClientProperties.class)
    @ImportAutoConfiguration(ValidationAutoConfiguration.class)
    static class BindingConfiguration {
    }
}
```

`YamlPropertySourceLoader` loads the extracted YAML into a property source for testing. The example intentionally restricts input to a single YAML document with no profile-activated documents. [YamlPropertySourceLoader API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/env/YamlPropertySourceLoader.html).

Run from the project root after the extraction step, for example using the project's Maven Wrapper:

```bash
./mvnw -Dtest=OrderClientConfigurationTest test
```

All three tests must pass: the valid candidate binds cleanly, while both invalid candidates are rejected. Assertions on revision and expected values belong to the illustrative `orders-r1` dataset; when changing datasets, update approved expectations accordingly.

This is a configuration contract test, not a full application run. Manually adding a property source does not fully replicate Config Data imports, active profiles, container environment variables, Secrets, Spring Cloud Kubernetes API mechanisms, or real HTTP client creation. You still need a startup/smoke test using the candidate image and deployment-equivalent configuration delivery.

Do not make a successful HTTP call to a stub using default timeouts and conclude the new configuration took effect. Behavioral tests should create conditions capable of distinguishing old and new values, such as a stub responding slower than the expected timeout.

## 6. Checking Source Precedence and Requiredness

A property can appear in packaged files, mounted files, environment variables, and command-line arguments. In Spring Boot's standard precedence order, environment variables and command-line arguments can override configuration files; therefore, audit every source injected into the real image. [Spring Boot: PropertySource order](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

For example, `ORDERS_CLIENT_MAXATTEMPTS=3` can override `orders.client.max-attempts: 2` in a file. Under Spring Boot's environment-variable naming rules, dots become underscores and hyphens are removed. Check the actual bound result rather than visually comparing names alone.

A small inventory table helps catch unintended overrides:

| Property | Expected Source | Evidence to Collect |
| --- | --- | --- |
| `orders.client.base-url` | Staging ConfigMap | Bound value or host check masking sensitive data |
| `orders.client.max-attempts` | Staging ConfigMap | No unplanned env/argument overrides |
| Backend credentials | Secret or approved secret source | Correct reference, key exists, never print value |
| Profile | Pod environment | Active profiles of the test process |
| Config loading mode | Startup setup | Files/API/imports actually used |

If choosing Spring Cloud Kubernetes Config Data, verify `"kubernetes:"` import, source selection, namespace, and API identity per your exact version. Never enable legacy bootstrap and Config Data import simultaneously "just to be sure it loads." [Spring Cloud Kubernetes 3.3: PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

Distinguish two conditions: whether the source exists and whether mandatory data is valid. A source marked optional can be absent while loading continues, yet application-level mandatory constraints still must block startup when required data is missing.

## 7. Validating Secrets and Permissions Under the Right Identity

### 7.1. Secrets: Validate References Without Creating Extra Secret Copies

When adding a Secret, verify namespace, name, required keys, and consuming workloads. For example, a `secretKeyRef` naming the right Secret with the wrong key can still prevent containers from starting.

Base64 in `Secret.data` is not security encryption. Avoid putting Secret values into test reports, public artifacts, diffs, or shell logs. Schema validation can use dummy data in unprivileged CI; verifying real references must happen in an authorized environment. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

For external secret sources or secret sync controllers, also verify that target resources have actually been provisioned. A valid controller manifest alone does not prove secret data is ready.

### 7.2. Deployment Pipelines and Application ServiceAccounts Have Distinct Roles

Pipelines need permissions to create or update deployment resources. The application needs only the API permissions required by features it actually enables. For the volume-mount sample, there is no need to grant `orders-api` API read access to ConfigMaps solely so it can read mounted files.

If your real design reads ConfigMaps via the API, verify permissions under the intended ServiceAccount identity. Example for operators with impersonation permissions:

```bash
kubectl --context staging-lab -n orders-staging auth can-i get configmaps/orders-config-r1 --as=system:serviceaccount:orders-staging:orders-api
kubectl --context staging-lab -n orders-staging auth can-i list configmaps --as=system:serviceaccount:orders-staging:orders-api
kubectl --context staging-lab -n orders-staging auth can-i watch configmaps --as=system:serviceaccount:orders-staging:orders-api
```

Expected results depend on how the library accesses the API; do not require all three commands to return `yes` for every application. `auth can-i` tests authorization only; it does not prove the object exists, the token is mounted, or network/TLS connectivity from the Pod works. The `--as` flag requires impersonation permissions. [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

If permissions are granted via groups, include appropriate `--as-group` flags during impersonation; changing username alone may not fully represent the real identity. When in doubt, verify with the real authentication flow in an authorized test environment.

Do not switch a Role to wildcards just because one check was denied. With `resourceNames`, named `get` requests and `list/watch` streams have different requirements; clients must use a name field selector when needed. Confirm the library's actual API requests before tightening permission boundaries. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

## 8. Server Dry-Run Against the Target Cluster

After local checks, use the designated deployment identity and context:

```bash
kubectl --context staging-lab -n orders-staging apply --server-side --field-manager=orders-delivery --dry-run=server --validate=strict -f build/rendered.yaml
```

This sends the request to the API server for validation without persisting changes. Match the exact apply method and field manager used by your real deployment pipeline; if your project uses another mechanism, adjust the test accordingly. Avoid using `--force-conflicts` solely to silence a field-ownership error that should be resolved. [kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/).

Server dry-run runs validation and admission applicable to the request and requires the same permissions as the real operation. Admission webhooks must support dry-run properly; unsupported or unreachable webhook errors must be reported clearly. [Kubernetes API: dry-run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run).

In this lesson, "before deploying to a cluster" means before persisting deployment changes. Server dry-run still connects and sends payloads to the cluster; it is not an offline check.

Scope notes:

- Target namespaces and required CRDs must already exist. Dry-running a Namespace does not create a real Namespace for subsequent resource requests.
- A manifest bundle does not simulate a cluster that already has every dependency provisioned.
- Dry-running a Deployment creates no actual Pods. Policies or webhooks triggered only upon Pod creation may need an extra check.
- No containers run to test image pulls, scheduling, DNS, Secret mounts, or backend reachability.

When Pod-level admission checks are needed, the platform team can additionally dry-run a representative Pod constructed from the template. A trial rollout is still required to test the full controller chain and runtime behavior.

Never treat a passing `dry run` as proof that the application is ready to receive traffic.

## 9. Reviewing Diffs and Assessing Impact

Use the same candidate artifact and apply method:

```bash
kubectl --context staging-lab -n orders-staging diff --server-side --field-manager=orders-delivery -f build/rendered.yaml
```

`kubectl diff` exits with `0` when there are no differences, `1` when differences exist, and greater than `1` on errors. Pipelines must distinguish "changes present to inspect" from "unable to compute diff"; never swallow all errors with `|| true`. [kubectl diff](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_diff/).

When reviewing diffs, focus on the operational impact of each change:

| Difference | What to Confirm |
| --- | --- |
| ConfigMap name referenced by Deployment changed | Pod template changed; rollout plan is appropriate |
| Only contents of same-named ConfigMap changed | Does a consumer apply mechanism exist, or is an explicit rollout needed? |
| `server.port` or management port changed | Are Services, probes, and ingress/routing paths synchronized? |
| Profile changed | Have active beans, imports, and configuration sources changed? |
| API permissions expanded | Do they match exact needed features, namespaces, and resources? |
| Referenced Secret changed | Is the new source ready and the rotation plan clear? |

Diff output can contain configuration data or secrets. Print and store raw diff contents only in appropriately restricted channels; routine reports should record resource names, revisions, and sanitized outcomes.

If live state changes after dry-run/diff, earlier results no longer guarantee `apply` will succeed. Run these steps close to deployment time and handle actual conflicts instead of assuming checks "locked" the cluster.

## 10. Validating the Spring Cloud Kubernetes Features Actually Enabled

For each feature, record both its justification and its verification evidence:

| Feature | Pre-Deployment Question | Appropriate Evidence |
| --- | --- | --- |
| ConfigMap via files | Is this sufficient for startup configuration? | Mounted files, load path, and valid binding |
| ConfigMap/Secret via API | Why is API needed instead of files? | Accurate source/namespace, right permissions, clear error handling |
| DiscoveryClient | Does the app need instance lists? | Target services, permissions for exact implementation, lab discovery results |
| Spring Cloud LoadBalancer | Which client actually uses it? | Requests flow through right client, service ID, and empty-instance behavior |
| Configuration Watcher | Which properties are allowed to change at runtime? | Detection flow, notification, reload, validation, and consumer adoption |
| Health probes | Which conditions do probes measure? | Reachable path/port and appropriate failure response |

If an application calls a single Service over Kubernetes DNS, evaluate whether DNS and the Service already meet the requirement before adding instance-list queries inside Java.

For Configuration Watcher 3.3.x, verify source labels, watched namespaces, notification targets, watcher permissions, and your chosen HTTP or Spring Cloud Bus route. Reading updated volume files and refreshing beans are two separate steps; the watcher documentation also notes accounting for volume propagation latency. [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

A meaningful test must prove the consumer received the new configuration, not merely that the watcher emitted an event. Do not take a configuration record bound at startup and assume it refreshes automatically; design and test lifecycles for the exact bean and client types in use.

The sample in this lesson does not implement a refresh mechanism. When changing bound configuration for the sample, the default plan is creating a new configuration version, updating the Pod template reference, and rolling out.

## 11. Deployment Gate Criteria and Evidence

A validation report should tie directly to the exact candidate, for example:

```text
applicationRevision: <application commit>
imageReference: <image identified for this deployment>
renderedManifestSha256: <hash of the candidate>
configurationRevision: orders-r1
targetContext: staging-lab
targetNamespace: orders-staging

manifestSchema: PASS
resourceReferences: PASS
applicationBinding: PASS
negativeConfigurationCases: PASS
requiredPermissions: PASS
serverDryRun: PASS
diffReview: PASS
runtimeSmoke: NOT_RUN
```

This is a report template, not an executed run. Keep `runtimeSmoke: NOT_RUN` accurate to its meaning: eligible for a trial deployment if process allows, not yet sufficient to declare the application healthy in the cluster.

Block deployment if any of these conditions occur:

- The manifest is invalid or lacks required schemas without a valid alternative check.
- Application configuration fails binding/validation or values are unexpectedly overridden.
- Required sources, names/keys, or cross-resource relationships cannot be verified.
- Required permissions are missing, overly broad permissions are unexplained, or the tested identity is unknown.
- Admission failures or apply conflicts remain unresolved.
- It is unclear whether the change requires a rollout or can apply in-process.
- The artifact about to be deployed differs from the artifact that was validated.

With multiple replicas, also plan for the transition window where Pods run different revisions. A single valid candidate in isolation does not prove two configuration versions can safely serve side by side during transition.

After a trial deployment, verify Pod startup, readiness, accepted configuration, and a minimal business request. Readiness governs receiving traffic via the Service, while liveness detects conditions needing process restart; do not wire every external dependency failure into liveness. [Kubernetes: configure probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Spring Boot provides health groups for liveness/readiness; paths must match the actual Actuator port. The sample explicitly enables probes for testing convenience, yet the default readiness group does not automatically prove every business backend works. [Spring Boot: Kubernetes probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

## 12. Practice: Placing Errors at the Right Layer

Start with a valid configuration, run the validation steps, then introduce one variant at a time. Do not combine multiple errors in a single run.

| Variant | Layer Expected to Catch It | Expected Outcome |
| --- | --- | --- |
| Move `replicas` to the wrong key | Kubernetes schema | Rejected before deployment |
| Rename key to `read-timeuot` | Strict prefix binding | Test context fails |
| Set connect `3s`, read `1s` | Cross-property validation | Candidate rejected |
| Misspell ConfigMap name in volume | Reference check | Reports source mismatch even if Deployment passes schema |
| Add env overriding max attempts | Source audit and smoke test | Detects effective value differs from file |
| Use a non-existent image | Image check or trial rollout | Do not claim dry-run checked image pull |
| Edit only the sample's ConfigMap | Lifecycle check | Recognizes a rollout plan is needed to rebind |
| Remove watch permission on an API-watch design | Identity and API-flow check | Detects exact missing permission; do not grant wildcards |

For each run, record the candidate, detecting tool, evidence, and what remains unverified. A sound configuration validation pipeline tells operators clearly which conditions are satisfied and which checks still need confirmation before changes begin affecting workloads.
