# Handling Missing Secrets or Missing Required Keys

In the **Secret** chapter of the **Spring Cloud Kubernetes** module, reading a Secret object is not enough to conclude that the application can serve traffic. The Secret might not exist yet, reside in the wrong namespace, lack a key, hold an empty value, or contain expired credentials. Each scenario needs an appropriate handling strategy.

This lesson establishes a policy for `payment-service` running in the `payments-dev` namespace. The service needs two properties—`payments.gateway.username` and `payments.gateway.token`—to process payments. Both properties are mandatory: the application must not substitute a shared account or skip authentication when configuration is missing.

The goal is to pinpoint where the error occurs, prevent the application from accepting work when configuration is incomplete, and provide diagnostic information without leaking secret values.

## 1. Classifying Scenarios Before Choosing How to Handle Them

| Scenario | Example | Policy for Mandatory Payment Functionality |
|---|---|---|
| Secret does not exist yet | `payment-gateway` not created yet | Stop startup or wait with bounded retries per design |
| Wrong source selected | Reading wrong namespace or wrong name | Report source configuration error; fix deployment declaration |
| Missing read permission | Kubernetes API returns 403 | Fix RBAC for the right identity; do not replace with empty config |
| Secret exists but lacks key | Missing `payments.gateway.token` | Reject startup with the missing key name |
| Key has empty value | Token is an empty string or whitespace-only | Reject per property contract |
| Malformed value | Unreadable certificate file | Report format error without printing contents |
| Valid format but unusable | Gateway returns 401 | Handle authentication failure and credential update workflow |

The policies in the table are design choices for the example. A secondary feature, such as sending marketing newsletters, can be disabled when its Secret is missing. Core payment functionality requires a stricter contract.

Distinguish three verification levels:

1. **Source present:** the target configuration object or file is located.
2. **Configuration complete:** all required keys exist with acceptable values.
3. **Usable:** credentials are actually accepted by the target system.

Passing an earlier level does not automatically guarantee the next level.

## 2. Identifying Which Layer Is Reading the Secret

There are two common deployment paths with different failure behaviors:

| Data Delivery Path | Component Reading the Secret | When Can Failures Appear? |
|---|---|---|
| Pod uses `secretKeyRef` or Secret volume | Kubernetes/kubelet prepares container data | Before the Java process starts |
| Spring Cloud Kubernetes calls API to build PropertySource | Kubernetes client inside the application | During Spring configuration loading |

With a non-optional Secret reference in a Pod, Kubernetes requires the Secret to exist; referencing a specific key also requires that key to exist. `optional: true` allows skipping an absent reference. This option does not automatically supply a valid default value for the application. [Optional Secrets in Kubernetes](https://kubernetes.io/docs/concepts/configuration/secret/#optional-secrets).

The example below is a **container fragment** inside a Deployment, for receiving the token via an environment variable:

```yaml
env:
  - name: PAYMENTS_GATEWAY_TOKEN
    valueFrom:
      secretKeyRef:
        name: payment-gateway
        key: payments.gateway.token
        optional: false
```

If the Secret or key is absent, the container may remain in a waiting state such as `CreateContainerConfigError`; with a Secret volume, a `FailedMount` event may appear. When Java has not started yet, editing `spring.cloud.kubernetes.secrets.fail-fast` cannot resolve container preparation errors.

Conversely, if the Pod does not reference the Secret in `env`/volumes and the application reads via the API, the container may start and then the application fails. These two approaches are distinct deployment options; there is no need to enable both just to check the same token.

## 3. Understanding the Exact Limits of `fail-fast`

The Spring examples in this lesson use **Spring Cloud Kubernetes 3.3.x**, **Fabric8**, a **compatible Spring Boot 3.x**, and the **Config Data** mechanism as the baseline. The dependency for loading Secrets is:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

Manage versions using a Spring Cloud BOM compatible with your project's Spring Boot version. Do not add DiscoveryClient or LoadBalancer starters just to handle missing Secrets.

In `application.yaml`:

```yaml
spring:
  application:
    name: payment-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: true
        enable-api: true
        name: payment-gateway
        namespace: payments-dev
        include-profile-specific-sources: false
        fail-fast: true
        retry:
          enabled: false
```

This configuration explicitly enables reading Secrets via the API and disables ConfigMaps in the example. `retry.enabled: false` keeps focus on a single load attempt and the error received; retry policy is discussed separately later.

`fail-fast: true` instructs Spring to fail when loading a source encounters an error. This operates at the configuration-reading layer, not as a list of mandatory business keys. [Secret PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

One detail deserves special attention at the **3.3.0** milestone: name-based source handling can return an empty source when the Secret is not found; that branch does not necessarily throw an exception to trigger `fail-fast`. [NamedSourceData 3.3.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/NamedSourceData.java).

Therefore, do not build the contract “stop the application if a mandatory Secret is missing” around a single flag alone. You must also validate the application's required properties.

Similarly, changing to `optional:kubernetes:` does not declare any key as mandatory, does not create a token, and does not replace data validation. This lesson uses `spring.config.import`; do not mix this mechanism with legacy bootstrap. [Kubernetes PropertySource and Config Data](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

## 4. Declaring the Data Contract and Validating at Bean Creation

The sample Secret below contains only dummy data for the lab:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: payment-gateway
  namespace: payments-dev
type: Opaque
stringData:
  payments.gateway.username: payment_lab
  payments.gateway.token: demo-only-token
```

The example's contract:

- Both `payments.gateway.username` and `payments.gateway.token` must be present.
- Empty or whitespace-only values are invalid.
- Error messages contain only property names.
- Never trim whitespace or alter token contents to force validity.
- Never supply default tokens for deployment environments.

A direct implementation is creating a bean holding the credentials after checking configuration. Place the class below in a package within the application's component scan scope:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Lazy;
import org.springframework.core.env.Environment;
import org.springframework.util.StringUtils;

@Configuration(proxyBeanMethods = false)
public class GatewayConfiguration {

    @Bean
    @Lazy(false)
    public GatewayCredentials gatewayCredentials(Environment environment) {
        String username = environment.getProperty("payments.gateway.username");
        String token = environment.getProperty("payments.gateway.token");

        List<String> missing = new ArrayList<>();

        if (!StringUtils.hasText(username)) {
            missing.add("payments.gateway.username");
        }
        if (!StringUtils.hasText(token)) {
            missing.add("payments.gateway.token");
        }

        if (!missing.isEmpty()) {
            throw new IllegalStateException(
                    "Missing required configuration or empty value: "
                            + String.join(", ", missing));
        }

        return new GatewayCredentials(username, token);
    }

    public static final class GatewayCredentials {

        private final String username;
        private final String token;

        private GatewayCredentials(String username, String token) {
            this.username = username;
            this.token = token;
        }

        public String getUsername() {
            return username;
        }

        public String getToken() {
            return token;
        }

        @Override
        public String toString() {
            return "GatewayCredentials[redacted]";
        }
    }
}
```

The bean is created eagerly, rather than deferring validation until the first payment request. `@Lazy(false)` states this requirement directly on the bean. The component calling the gateway should inject `GatewayCredentials` via its constructor so client creation depends on validated configuration.

If only the token is missing, the message looks like:

```text
Missing required configuration or empty value: payments.gateway.token
```

If the Secret is absent and no other source provides the two properties, the message lists both names. Do not include read values in exceptions, logs, or health details.

You can use `@ConfigurationProperties` combined with validation to organize larger configurations. When choosing that approach, still control error messages and rejected values so secret information does not appear in diagnostic logs.

### Checking `Environment` Does Not Prove Data Origin

The Java example checks the **effective** configuration in the Spring `Environment`. An environment variable, launch argument, or other configuration source can supply the same keys.

If deployment requirements mandate that data comes from a specific Secret, in addition to checking properties you must control overriding sources and verify the Secret's name/namespace. Do not let dummy values in `application.yaml` mask a missing secret source.

Example that easily masks errors:

```java
// Do not use this dummy value for a required token.
String token = environment.getProperty(
        "payments.gateway.token", "demo-only-token");
```

In the snippet above, a “non-empty” check still passes even when the Secret has not been created.

## 5. Choosing to Stop, Wait, or Disable a Feature

### 5.1. Stopping Startup When Required Configuration Is Missing

This is the policy of the Java sample above. It fits when the deployment system can guarantee the Secret is prepared before the application.

The deployment flow should be:

```mermaid
flowchart TD
    A["Create or sync Secret"] --> B["Confirm exact namespace and all keys"]
    B --> C["Deploy payment-service"]
    C --> D{"Effective configuration complete?"}
    D -->|Yes| E["Initialize client and finish startup"]
    D -->|No| F["Stop with missing key names"]
    E --> G["Readiness permits receiving traffic"]
```

If using a controller to sync secrets from an external vault, creating the sync request resource does not mean the target Secret already exists. The pipeline must wait for the sync condition and verify the target Secret's contract before deploying the application.

When configuration is wrong and the application exits repeatedly, Kubernetes may place the container in `CrashLoopBackOff`. Increasing restart counts cannot fix a wrong Secret name or missing key.

### 5.2. Bounded Waiting When the Secret Will Appear Later

Some systems create Secrets asynchronously after the Pod is created. If waiting is permitted, define it explicitly:

| Decision | Policy Example |
|---|---|
| Maximum wait time | 60 seconds for the credential preparation phase |
| Re-read cadence | Bounded backoff with jitter across Pods |
| Serving state | Do not accept payments while waiting |
| Success condition | Source re-read succeeds and all required keys are present |
| Timeout exceeded | Stop startup or enter a designed error state |
| Observability | Log error code, source name, and attempt count; do not log token |

This is a policy example, not automatic behavior of the configuration in section 3. To wait, the system needs a mechanism that genuinely re-reads the source: a pipeline waiting on sync, a separate preparation step, or a configuration loader designed for it.

Do not put an infinite `while` loop inside a bean constructor, and do not report readiness as successful before the payment client is created. The validation sample in section 4 chooses **fail immediately** and does not implement a waiting mode.

### 5.3. Missing Secret for an Optional Feature

Suppose the service also has a feature to send reports to a partner, and this feature can be disabled while payments keep working. In that case:

- Use an explicit feature-enablement flag.
- When the flag is off, do not initialize that client and do not require that feature's credentials.
- When the flag is on, validate full configuration before allowing usage.
- If degraded operation is permitted, return feature-unavailable status per the API contract.

Do not use a default token or silently fall back to unauthenticated mode. `optional: true` in the Pod only ignores an absent reference; the application must still enforce its feature policy.

Also do not turn off `fail-fast` for all configuration loading just to ignore errors in a secondary feature if doing so loses control over mandatory payment configuration.

## 6. Retries Must Match the Root Cause

| Root Cause | Can Retrying Resolve It Automatically? | Remediation |
|---|---|---|
| Timeout, API temporarily unreachable | Possibly | Bounded retry with wait-time monitoring |
| Secret currently being synced | Possibly, if re-reading occurs | Order deployment steps or wait for source with timeout |
| 403 due to RBAC | Usually no | Fix Role/RoleBinding and ServiceAccount |
| Wrong namespace or wrong name | No, if config does not change | Fix the selected source |
| Missing business key | No, if Secret does not change | Fix data and re-verify contract |
| Token rejected by gateway | Not just by re-calling | Verify credentials and rotation procedure |

Spring Cloud Kubernetes 3.3 includes a retry mechanism for loading sources. When using it, enable `fail-fast`, include the supporting dependencies per the docs, and configure `retry.*` appropriately. Loader retries handle source-loading errors; they do not replace key validation in business beans. [PropertySource retry configuration 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

Specifically, if a missing Secret only yields an empty source, there may be no exception to trigger retries. [Handling non-existent source names](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ConfigUtils.java).

When budgeting startup time, add up the timeout of each API call, backoff intervals between attempts, and application initialization time. Counting only the number of retries does not tell you total actual wait time.

## 7. Coordinating Startup, Readiness, and Liveness

For an application that needs payment credentials before serving:

- **Startup:** gives the application a bounded window to complete initialization.
- **Readiness:** allows receiving traffic only when the application can serve per contract.
- **Liveness:** detects process states that require restarting; avoid depending directly on external gateway health.

Spring Boot Actuator provides health groups for readiness and liveness. Custom checks are not automatically included in the readiness group; if using background waiting, integrate configuration readiness state into this group or manage `ApplicationAvailability` accordingly. [Kubernetes Probes in Spring Boot 3.5](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

If the application already includes Actuator, you can enable the probe endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

Place the snippet below in container configuration, assuming the application uses HTTP port 8080 and Actuator serves on the same port:

```yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 5
  failureThreshold: 24
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 5
  failureThreshold: 1
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
```

The numbers are examples that should be tuned to your startup budget. The startup probe delays the other probes until it succeeds; it does not create Secrets or compensate for missing keys. [Configuring startup, readiness, and liveness probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

With the eager-validation bean example, missing properties cause startup to fail. With a background-waiting design, the HTTP server may already be running while configuration is not yet ready; readiness must reflect that state.

## 8. Diagnosing Without Printing Secret Contents

### 8.1. Checking Pod Status and Events

The commands below are examples for a lab cluster:

```shell
kubectl get pods -n payments-dev -l app=payment-service

kubectl get events -n payments-dev --field-selector involvedObject.kind=Pod --sort-by=.metadata.creationTimestamp

kubectl get secret payment-gateway -n payments-dev -o name
```

Observe whether the failure occurs before or after Java starts. Having no application logs can simply mean the container has not started because a Secret reference is invalid.

If the container started and exited, take the actual Pod name from the previous output and inspect logs, including the previous run's logs after a restart:

```shell
kubectl logs <pod-name> -n payments-dev -c payment-service

kubectl logs <pod-name> -n payments-dev -c payment-service --previous
```

The container name must match the Deployment. The goal is finding missing key names and error types, not raising log levels to print the entire Environment.

### 8.2. Checking the Exact Identity Reading the API

```shell
kubectl auth can-i get secrets/payment-gateway -n payments-dev --as=system:serviceaccount:payments-dev:payment-service

kubectl auth can-i list secrets -n payments-dev --as=system:serviceaccount:payments-dev:payment-service
```

The client may need `list` to load resources across a namespace; checking only `get` is not enough for every reading approach. The user running `--as` needs impersonation permission. Also check which ServiceAccount the Pod actually uses; your personal machine's kubeconfig permissions do not represent in-Pod permissions.

### 8.3. Printing Only Key Names When Checking Structure

The command below uses a go-template to print only key names inside `data`:

```shell
kubectl get secret payment-gateway -n payments-dev -o go-template='{{range $key, $value := .data}}{{printf "%s\n" $key}}{{end}}'
```

The command does not print values, yet still executes a read request against the Secret object; use it in an authorized session. Do not treat output formatting as an API permission-restriction mechanism.

If the Secret stores an `application.yaml` file instead of flat keys, the object's key list shows only the filename. Distinguish Secret object structure from Spring properties parsed after the file contents are processed.

Do not run `kubectl get secret -o yaml`, Base64-decode values, or expose the `env` endpoint just to prove a token is present. Diagnostic evidence should cover the namespace, source name, missing key names, API-calling identity, and timestamp of the error.

## 9. Recovering After the Secret Is Added

After fixing the source or adding keys, determine how data is delivered to the application:

| Data Delivery Path | What to Do to Recover |
|---|---|
| Container not running due to missing required `secretKeyRef`/volume | Check whether kubelet re-read the source and the container started |
| Environment variable of a running container | Recreate container/roll out per procedure to pick up new values |
| Secret volume of a running container | Check whether file data updated and whether the app re-reads files |
| Spring Cloud Kubernetes loading PropertySource at startup | Restart or use the designed configuration update mechanism |
| Credentials held inside a client | Ensure the client is recreated or updated appropriately |

Environment variables sourced from a Secret do not change automatically inside a running container. Secret volumes have an update mechanism, yet an application that reads values once does not automatically update already-created configuration objects. [Distributing credentials using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

With the immutable `GatewayCredentials` example in section 4, do not assume updating the Secret alone causes the bean to receive the new token. If using Configuration Watcher or refresh, design both the bean lifecycle and dependent clients.

If the Secret was missing due to wrong deployment ordering, fix the pipeline so future deployments do not repeat the failure. If a key was missing due to a schema change, coordinate the application version and secret data version.

## 10. Practicing Missing-Configuration Scenarios

Execute in a lab environment with dummy data; do not use production Secrets. Prepare the application with the API configuration from section 3, the validation class from section 4, and corresponding read permissions.

| Trial | Input Condition | Expected Outcome |
|---|---|---|
| 1 | `payment-gateway` not created yet, no overriding values | Fails to complete startup; reports both missing property names |
| 2 | Secret contains only `username` | Reports missing `payments.gateway.token` |
| 3 | Token present but empty value | Rejected per value contract |
| 4 | All dummy data present | Passes config validation; does not yet prove auth with a real gateway |
| 5 | Secret complete but ServiceAccount lacks permissions | Identifies source access error; not masked by a default token |
| 6 | Secret missing but env var supplies token | Observes that `Environment` check passes thanks to another source |
| 7 | Change token while container is running | Cross-check delivery path and update mechanism; do not assume auto-pickup |
| 8 | Missing Secret for a disabled secondary feature | Core service continues operating per chosen policy |

In trial 6, also supply the remaining required properties and then inspect the configuration source; the result demonstrates the limit of mere presence checks.

Record the error code, source name, missing key names, and Pod/readiness status. For the payment example, the passing criterion is that the application accepts no transactions when mandatory configuration is not ready, while operators know whether to fix the source, access permissions, or key contract. Do not include token values in practice results.
