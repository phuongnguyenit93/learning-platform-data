# Fail-Fast and Retry When a Source Cannot Be Read

## Objectives and Scope

In the **Config Data Loading** chapter of the **SPRING_CLOUD_KUBERNETES** module, a Spring application can retrieve configuration from a ConfigMap or Secret during startup. If the Kubernetes API is not yet reachable, the ServiceAccount lacks permissions, or the configuration source name is wrong, the application needs deterministic behavior: either continue with approved fallback configuration, or stop after a bounded number of attempts.

This lesson helps you:

- Distinguish source-reading errors from missing or invalid configuration values.
- Configure fail-fast and retry per Kubernetes source type.
- Estimate wait durations and coordinate with probes and container restart mechanisms.
- Verify behavior using logs from the exact process, Pod state, and controlled failure scenarios.

The test requires only configuration loading features and corresponding RBAC permissions. DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher serve other needs in the module; do not enable them to fix startup Config Data loading failures.

## 1. Four Mechanisms Solve Four Different Questions

| Mechanism | Question solved | Limit to remember |
| --- | --- | --- |
| Kubernetes source fail-fast | When reading the source raises an error, does the app halt startup? | Does not automatically check every required business key |
| Kubernetes source retry | Should a failed read operation be retried within the current process? | Does not fix namespace, RBAC, or bad data on its own |
| `optional:` in Config Data | Should a location/resource treated as nonexistent be skipped? | Not a directive to ignore all exceptions |
| Application configuration validation | Are the final values complete and valid for the app to operate? | Post-load validation errors are not automatically retried by the source loader |

**Fail-fast can pair with retry.** When retry is properly enabled, read failures are retried within the chosen budget; if they still fail, startup terminates with an error. Thus, fail-fast does not necessarily mean exiting immediately after the very first HTTP request.

Decision flow for a required source:

~~~mermaid
flowchart TD
    A[Start loading source] --> B{Read succeeded?}
    B -->|Yes| C[Bind and validate configuration values]
    C --> D{Data valid?}
    D -->|Yes| E[Continue startup]
    D -->|No| F[Fail with validation error]
    B -->|No| G{Fail-fast active?}
    G -->|No| H[Continue per loader error handling]
    H --> C
    G -->|Yes| I{Retry active and attempts left?}
    I -->|Yes| J[Wait backoff]
    J --> A
    I -->|No| K[Fail with source read error]
~~~

The diagram depicts this lesson's policy, not an assertion that every error or every missing source maps to the exact same exception type.

## 2. Classify Errors Before Choosing a Policy

| Symptom | Recoverable solely by waiting and retrying? | Action needed |
| --- | --- | --- |
| Timeout, brief connection drop | Possibly | Bounded retry, while checking network and client timeouts |
| API returns server error or overload | Possibly | Backoff and total time cap; inspect control plane health |
| HTTP 401 | Usually requires fixing authentication | Check token, client config, and credential provisioning |
| HTTP 403 / Forbidden | Usually requires fixing authorization | Check ServiceAccount, namespace, Role, and RoleBinding |
| Expected ConfigMap/Secret not found | Usually requires fixing name or deployment order | Confirm source exists; check how the implementation handles absent sources |
| Malformed YAML, value fails type conversion | Usually requires fixing data | Fix contents and redeploy valid configuration |
| Source readable, but required key missing | Requires adding or fixing source | Use validation to block running with incomplete data |

A persistent error can become transient if an external system is fixed while the application is retrying. However, configuring retry does not guarantee the loader classifies errors and retries only transient ones. You may see 403 repeated until the budget runs out; that will not make a RoleBinding appear on its own.

For critical configuration such as connection details or business processing limits, choose an explicit fail-stop policy when valid data cannot be obtained. Continue only when fallback data has been defined, verified, and approved for that specific environment.

## 3. Place Policy Settings Where They Can Be Read Before Remote Sources

Settings for locating sources, error handling, and retry must be available before reading that source. Put them in configuration packaged with the application, container environment variables, or appropriate startup arguments.

Do not place `fail-fast`, retry counts, or namespace exclusively inside the unreadable ConfigMap itself. When an error happens before loading contents, values inside that source cannot govern the failing operation.

This lesson uses Config Data import:

~~~yaml
spring:
  config:
    import: "kubernetes:"
~~~

Do not additionally enable legacy bootstrap for the same loading path. Spring Cloud Kubernetes documentation specifies choosing Config Data or bootstrap, never both simultaneously. See [Kubernetes PropertySource implementations — 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

This is also why a business method annotated with `@Retryable`, an `ApplicationRunner`, or a loop inside a controller cannot fix a Config Data error that occurs before the application context finishes building.

## 4. Illustrative Configuration for ConfigMap

### 4.1. Version Scope and Dependencies

The dependency snippet below illustrates **Spring Cloud Kubernetes 3.3.x** using Fabric8. Use the Spring Cloud BOM compatible with your application's Spring Boot version; do not assign independent versions to individual libraries manually. If your project uses another branch, cross-check that branch's documentation, especially retry/AOP dependencies.

In a hands-on Spring Boot web project, the dependencies needed for the example include:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.retry</groupId>
    <artifactId>spring-retry</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-aop</artifactId>
</dependency>
~~~

For the illustrated branch, documentation requires enabling fail-fast and having retry/AOP dependencies to use retry. Declaring `retry.enabled=true` alone is insufficient if required components are missing. See [ConfigMap PropertySource — fail-fast and retry, version 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

### 4.2. Application Local Configuration

The application is named `config-demo`, running in the lab namespace `config-lab`:

~~~yaml
spring:
  application:
    name: config-demo
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        name: config-demo
        namespace: config-lab
        include-profile-specific-sources: false
        fail-fast: true
        retry:
          enabled: true
          max-attempts: 4
          initial-interval: 1000
          multiplier: 2.0
          max-interval: 4000
      secrets:
        enabled: false
      discovery:
        enabled: false

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true

logging:
  level:
    org.springframework.cloud.kubernetes: DEBUG
    org.springframework.retry.support.RetryTemplate: DEBUG
~~~

Only one ConfigMap is specified so the test run is easy to trace. Secrets are disabled in this run so errors from another source do not muddy results. Neither Configuration Watcher nor a reload mechanism is enabled.

In production environments, keep verbose logging enabled only during active investigation. Never log the entire Environment or Secret contents to prove source loading.

### 4.3. ConfigMap Containing Business Data

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: config-demo
  namespace: config-lab
data:
  catalog.region: "ap-southeast"
  catalog.timeout-ms: "1500"
~~~

This ConfigMap holds values used by the application. Settings controlling how it is read remain in the application's local configuration.

## 5. Validate Data After Loading

In a Java 17+ project using Jakarta Validation, declare validated configuration:

~~~java
package example.configdemo;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "catalog")
public record CatalogProperties(
        @NotBlank String region,
        @Min(100) @Max(10000) int timeoutMs) {
}
~~~

Register the configuration type and add a marker after successful binding:

~~~java
package example.configdemo;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableConfigurationProperties(CatalogProperties.class)
public class ConfigDemoApplication {
    private static final Logger log =
            LoggerFactory.getLogger(ConfigDemoApplication.class);

    public static void main(String[] args) {
        SpringApplication.run(ConfigDemoApplication.class, args);
    }

    @Bean
    ApplicationRunner configurationMarker(CatalogProperties properties) {
        return args -> log.info(
                "CONFIG_BOUND region={} timeoutMs={}",
                properties.region(), properties.timeoutMs());
    }
}
~~~

In the example, missing `catalog.region` or an out-of-range timeout causes configuration bean creation to fail. Do not add defaults for these two keys during the test, because defaults could mask a case where the source did not supply data.

The `CONFIG_BOUND` marker shows the bean bound and passed the constraints above; it does not substitute for application-wide Ready status, nor does it prove the sole source of the values was the ConfigMap. Higher-precedence environment variables or arguments could supply the same keys. Before testing source failures, verify there are no overrides such as `CATALOG_REGION` or `CATALOG_TIMEOUTMS`.

Constraints are checked on the **final values**. If business requirements demand proving provenance or configuration version, add a corresponding verification mechanism; value validation does not verify provenance on its own. Binding rules and source ordering are covered in [Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

## 6. How Long Does Retry Actually Wait?

### 6.1. Reading the Parameters Correctly

| Parameter under `spring.cloud.kubernetes.config.retry` | Illustrative value | Meaning in the test run |
| --- | ---: | --- |
| `enabled` | `true` | Allows retry when other activation conditions are met |
| `max-attempts` | `4` | Up to four executions total, including the initial attempt and up to three retries |
| `initial-interval` | `1000` | Initial wait interval, in milliseconds |
| `multiplier` | `2.0` | Multiplies the wait interval by a factor of two |
| `max-interval` | `4000` | Maximum wait cap per backoff step, in milliseconds |

With the illustrative policy when every read fails:

~~~text
Attempt 1 fails -> wait 1 second
Attempt 2 fails -> wait 2 seconds
Attempt 3 fails -> wait 4 seconds
Attempt 4 fails -> attempts exhausted, propagate error

Total backoff = 1 + 2 + 4 = 7 seconds
~~~

There is no retry sleep after the final attempt. The duration of each call itself is not included in those seven seconds.

In the illustrated branch's Config Data mechanism, retry wraps the locator operation, not a promise that one attempt always maps to exactly one HTTP request to the API. If there are multiple sources, profiles, or underlying HTTP client retries, the number of API requests and log lines can differ from the attempt count. How retry wraps the locator is shown in [ConfigDataRetryableConfigMapPropertySourceLocator — official source](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/3.3.x/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ConfigDataRetryableConfigMapPropertySourceLocator.java).

### 6.2. Calculate a Startup Budget

You can estimate for a simple sequence of operations:

~~~text
Total time ≈ sum of attempt durations
              + total backoff
              + remaining application initialization time
~~~

For example, assuming each attempt finishes in at most two seconds, with four attempts, seven seconds total backoff, and five seconds for remaining initialization:

~~~text
4 × 2 + 7 + 5 = 20 seconds
~~~

This is an illustrative calculation under the stated assumptions, not a hard deadline guaranteed by `max-attempts`. You must bound connect/read timeouts of the exact Kubernetes client in use. An attempt making multiple API requests, unbounded timeouts, or nested retries can make total time much longer.

With multiple ConfigMaps and Secrets, measure the entire startup process instead of multiplying a fixed formula and treating it as exact. Leave headroom for slow nodes, TLS handshakes, and control plane load.

## 7. Distinguish `optional:`, Absent Sources, and Read Errors

A Spring Boot-level Config Data example:

~~~properties
spring.config.import=optional:file:/etc/app/extra.properties
~~~

The `optional:` prefix permits ignoring a location considered nonexistent. It does not mean accepting broken YAML, validation errors, or arbitrary network/auth errors. General rules are in Optional Locations of [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

Likewise, do not treat:

~~~properties
spring.config.import=optional:kubernetes:
~~~

as a substitute for configuring `spring.cloud.kubernetes.config.fail-fast` or `spring.cloud.kubernetes.secrets.fail-fast`. Its effect also depends on what exception the Kubernetes implementation propagates up to Config Data. Specifically, a Kubernetes API 403 exception does not become a location-not-found error merely by adding `optional:`.

The converse also requires care: `spring.config.import=kubernetes:` without `optional:` **does not automatically guarantee every expected named ConfigMap exists and every key is supplied**. The loader may read the API successfully yet receive a dataset lacking the intended source. For example, the Fabric8 implementation in the 3.3 branch has a path producing empty data when no matching ConfigMap exists; that differs from an API request raising an error. See [Fabric8ConfigUtils — official source](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/3.3.x/spring-cloud-kubernetes-fabric8-config/src/main/java/org/springframework/cloud/kubernetes/fabric8/config/Fabric8ConfigUtils.java).

Consequences for testing:

- Use an actual read error, such as a controlled 403 in the lab, to verify loader fail-fast and retry.
- Use a source missing keys or containing invalid data to verify validation separately.
- If failing to find a source does not raise a loader error, loader retry will not wait around until the business key appears.

## 8. Secrets Have Their Own Policy and Loading Path

If the application genuinely reads Secrets via the Kubernetes API, enable that reading path and configure the matching namespace, source name, and permissions. A separate template for Secrets:

~~~yaml
spring:
  cloud:
    kubernetes:
      secrets:
        enabled: true
        enable-api: true
        name: config-demo-credentials
        namespace: config-lab
        fail-fast: true
        retry:
          enabled: true
          max-attempts: 4
          initial-interval: 1000
          multiplier: 2.0
          max-interval: 4000
~~~

`config.fail-fast` and `config.retry.*` do not automatically set policies for Secrets. If both sources are needed, declare policies for both `config` and `secrets`. In the illustrated branch, the Secret API path is disabled by default; setting fail-fast while leaving the API path disabled does not test reading Secrets via the API. See [Secrets PropertySource — 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

If a Secret is mounted as files and the application uses `configtree:`, check filesystem Config Data behavior, file read permissions, and volume mounting. If Kubernetes cannot start the container due to a missing mount source or required environment reference, Spring has not started yet to execute retries. The Kubernetes retry properties above do not govern every way a Secret enters a Pod.

In the main exercise, keep `secrets.enabled=false`; do not create real Secrets just to test retry, and do not print sensitive values to logs.

## 9. RBAC and Probes for the Lab Environment

### 9.1. One Permitted Identity and One Denied Identity

Assume the `config-lab` namespace has been created specifically for practice. Illustrative RBAC resources:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-demo
  namespace: config-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-denied
  namespace: config-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: config-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-demo-reader
  namespace: config-lab
subjects:
  - kind: ServiceAccount
    name: config-demo
    namespace: config-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-reader
~~~

The `config-demo` Deployment must run an image containing the code and configuration above, use `serviceAccountName: config-demo`, carry label `app=config-demo`, and allow the client to authenticate to the Kubernetes API.

The Role grants read access only to ConfigMaps in the lab namespace. The Fabric8 3.3 read path can list ConfigMaps in the namespace and filter by name; granting only `get` for a single name is not guaranteed to suffice. On other versions, check the actual API calls before finalizing permissions. Do not add Secret permissions or cluster-admin permissions to work around a ConfigMap error.

The `config-denied` ServiceAccount exists only to produce an error in the test run. Do not assume that name always lacks permissions: verify it is not indirectly granted permissions by another RoleBinding or ClusterRoleBinding.

If the operator account has impersonation permission, test:

~~~powershell
kubectl auth can-i list configmaps -n config-lab --as=system:serviceaccount:config-lab:config-demo
kubectl auth can-i list configmaps -n config-lab --as=system:serviceaccount:config-lab:config-denied
~~~

Expected results are `yes` and `no`, respectively. If the command denies impersonation, have an authorized administrator check; that denial is not yet proof of the application's permissions.

### 9.2. Allow Startup Time Without Serving Traffic Early

The probe section to merge into the practice web container:

~~~yaml
ports:
  - name: http
    containerPort: 8080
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
~~~

This is a container fragment, not a full Deployment. With the illustrative settings, the startup probe allows roughly 120 seconds across its check cycle; choose your budget based on measured startup time.

The startup probe protects the startup window before liveness/readiness begin checking on their schedules. Readiness governs whether the Pod is eligible to receive traffic through a Service; liveness can trigger container restarts. See [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

A startup probe does not keep a process alive if the application itself exits due to fail-fast. Once the application has valid configuration, do not make liveness depend on continuous Kubernetes API reachability just to re-read configuration unnecessarily.

## 10. Verify with Controlled Test Runs

The operations below target the lab namespace and deployed sample Deployment. They are not instructions to disrupt the control plane. Keep one replica for easy observation and revert overrides between test runs.

### Run A — Successful Read

Run with ServiceAccount `config-demo`, a valid ConfigMap, and the initial retry configuration. Inspect:

~~~powershell
kubectl -n config-lab rollout status deployment/config-demo
kubectl -n config-lab get pods -l app=config-demo
kubectl -n config-lab logs deployment/config-demo --timestamps --tail=200
~~~

Expect `CONFIG_BOUND region=ap-southeast timeoutMs=1500`, application startup completion, and a Ready Pod. No retries should appear when reading succeeds.

### Run B — Read Error, Fail-Fast Enabled, Retry Disabled

Keep `fail-fast=true`, disable retry via override, and switch the ServiceAccount:

~~~powershell
kubectl -n config-lab set env deployment/config-demo SPRING_CLOUD_KUBERNETES_CONFIG_RETRY_ENABLED=false
kubectl -n config-lab set serviceaccount deployment/config-demo config-denied
~~~

Both commands mutate the Pod template; start collecting results only after confirming the new Pod reflects the final configuration. Expect a Forbidden error from reading the ConfigMap, no `CONFIG_BOUND` in the failed startup, and startup failing to complete.

Do not use a very short interval or a single log line as sole proof. Even with source retry disabled, the underlying Kubernetes client still has its own connection and timeout behavior.

### Run C — Read Error, Retry Enabled Without Permission Recovery

Keep the denied ServiceAccount and re-enable retry:

~~~powershell
kubectl -n config-lab set env deployment/config-demo SPRING_CLOUD_KUBERNETES_CONFIG_RETRY_ENABLED=true
~~~

With the local configuration of four attempts, observe bounded retries followed by startup failure. Correlate timestamps, retry logs, and the final exception within **the same container run**. Do not count container restarts as Spring retry attempts.

### Run D — Recover Permissions While the Same Process Is Retrying

To make manual timing manageable, use a dedicated budget for this run:

~~~powershell
kubectl -n config-lab set env deployment/config-demo SPRING_CLOUD_KUBERNETES_CONFIG_RETRY_MAXATTEMPTS=6 SPRING_CLOUD_KUBERNETES_CONFIG_RETRY_INITIALINTERVAL=5000 SPRING_CLOUD_KUBERNETES_CONFIG_RETRY_MAXINTERVAL=10000
~~~

The multiplier remains 2.0. If all attempts fail, total backoff alone is `5 + 10 + 10 + 10 + 10 = 45` seconds, excluding read durations. As soon as failed attempts appear in the new container, grant permission via a temporary RoleBinding in another terminal:

~~~powershell
kubectl -n config-lab create rolebinding retry-lab-recovery --role=config-reader --serviceaccount=config-lab:config-denied
~~~

If the permission change takes effect before attempts run out, a subsequent read can succeed. The verification criterion is **the same Pod UID and the same container run** transitioning from read error to `CONFIG_BOUND` and then Ready—not a restarted container succeeding in a brand-new startup.

This simulates recovery of an external condition. It does not mean ordinary 403 errors resolve themselves. If attempts exhaust before permission is granted, record it as a startup failure; treat a later restart only as a new startup run.

### Run E — Readable Source with Invalid Values

Restore the permitted ServiceAccount, then in the lab ConfigMap set `catalog.region` to an empty string or `catalog.timeout-ms` to `50`. Start a new Pod to reload data.

Expect a bind/validation error and no success marker. Do not expect source-read retry to loop just because a business bean fails validation afterward. Restore valid data in the ConfigMap and restart for the final verification pass.

### How to Read Logs and Status Properly

First get the name and UID of the new Pod to observe:

~~~powershell
kubectl -n config-lab get pods -l app=config-demo -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,RESTARTS:.status.containerStatuses[0].restartCount'
~~~

Then use the exact Pod name shown, replacing `POD_NAME` in the commands:

~~~powershell
kubectl -n config-lab logs POD_NAME --timestamps --tail=300
kubectl -n config-lab describe pod POD_NAME
kubectl -n config-lab logs POD_NAME --previous --timestamps --tail=300
~~~

`--previous` has data only when the container had an earlier run whose logs are still retained. If a Pod has multiple containers, select the application container with `-c`. During a rolling update, an old Ready Pod can keep the Deployment serving even while the new Pod repeatedly fails; do not deduce the new version started successfully solely from overall service availability.

A results table should capture:

| Run | Pod UID / container run | Active policy | Root error | Retry progression | Final outcome |
| --- | --- | --- | --- | --- | --- |
| A | Record actual | Readable | None | No retry needed | Bound and Ready |
| B | Record actual | Fail-fast, retry off | Forbidden | No source-layer retry | Startup failed |
| C | Record actual | Bounded retry | Forbidden | Budget exhausted | Startup failed |
| D | Record actual | Retry, permission restored | Forbidden then readable | Succeeded before budget exhausted | Same process continued |
| E | Record actual | Readable, validation on | Invalid value | No retry for this validation error | Startup failed |

These are the expected outcomes of the experiment design, not pre-executed measurements.

### Restore the Environment After Error Runs

Return the Deployment to the original ServiceAccount, remove retry overrides to revert to packaged configuration, and delete the temporary RoleBinding created earlier:

~~~powershell
kubectl -n config-lab set serviceaccount deployment/config-demo config-demo
kubectl -n config-lab set env deployment/config-demo SPRING_CLOUD_KUBERNETES_CONFIG_RETRY_ENABLED- SPRING_CLOUD_KUBERNETES_CONFIG_RETRY_MAXATTEMPTS- SPRING_CLOUD_KUBERNETES_CONFIG_RETRY_INITIALINTERVAL- SPRING_CLOUD_KUBERNETES_CONFIG_RETRY_MAXINTERVAL-
kubectl -n config-lab delete rolebinding retry-lab-recovery --ignore-not-found
kubectl -n config-lab rollout status deployment/config-demo
~~~

Restore valid ConfigMap data before the final confirmation run. Editing a ConfigMap does not automatically guarantee a running process reloaded it; in runs without reload enabled, restart Pods via the lab deployment workflow to confirm the new configuration.

## 11. Common Misconceptions

| Misconception | Resolution |
| --- | --- |
| Enabling `retry.enabled` yet seeing no backoff | Check fail-fast, dependencies, and that policy settings are available before import |
| Using `spring.cloud.config.retry.*` for Kubernetes | Use `spring.cloud.kubernetes.config.retry.*`; the former belongs to the Spring Cloud Config Server client |
| Enabling ConfigMap fail-fast and expecting Secrets to behave identically | Declare Secret policy separately if the Secret reading path is used |
| Missing ConfigMap yet seeing no read error | Check empty-source behavior and use validation on required keys |
| Retrying 403 for a very long time | Fix RBAC; shrink retry budget if it only prolongs a static configuration error |
| Only increasing `max-attempts` when startup still gets killed | Cross-check API timeouts, startup probe, rollout deadline, and nested retries |
| Counting `CrashLoopBackOff` as Spring retries | Distinguish kubelet restarts from attempts inside one application run |
| Expecting Configuration Watcher to fix an unstarted context | Fix initial loading; Watcher handles config changes under its own mechanism and conditions |
| Providing local defaults for everything so Pods stay Ready | Use fallbacks only when business allows; verify final data and operational signals |

In particular, after a container exits due to fail-fast, the Pod's restart policy can keep restarting it. Each run gets a fresh retry budget. Bounded retry in Spring therefore does not mean the Pod as a whole tries to start only a bounded number of times over its lifetime.

If many replicas start simultaneously, identical backoff schedules can produce synchronized bursts of API calls. Choose reasonable budgets, pace rollouts, and measure real load. If jitter or custom exception classification is needed, use mechanisms supported by your library version; do not invent a configuration property that does not exist in the running version.

## 12. Completion Criteria

You have verified the policy when you have evidence for both success and failure paths:

1. Identified the exact ConfigMap/Secret, namespace, and API vs. filesystem read path.
2. Confirmed fail-fast/retry policy is effective before source reading begins.
3. Demonstrated that failed reads are retried finitely or not retried as configured.
4. Distinguished attempt count, API requests, and container restart count.
5. Demonstrated that missing or invalid required values are blocked by validation.
6. Aligned startup duration with probes and confirmed the Pod becomes Ready only after the app meets serving prerequisites.
7. Restored permissions, data, and overrides in the lab environment.

A production-ready policy must state how long an application is willing to wait, which recoverable errors merit waiting, and when to halt so operators can fix the root cause. Choosing the right Spring Cloud Kubernetes features begins with that evidence.