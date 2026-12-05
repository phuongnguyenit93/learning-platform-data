# Startup Sequence from Configuration Loading to Serving Readiness

## Lesson Objectives

A Pod already shows the `Running` status, yet the first request still fails. Another deployment has no Java logs because a Secret does not exist yet. There are also cases where Spring has printed the "Started" line, yet a data preparation task is still running.

Those symptoms belong to different phases. When integrating Spring with Kubernetes, you need to know **who is responsible for each step and what evidence proves the application is ready to receive traffic**.

In this lesson, you will:

- Trace the path from container preparation, ConfigMap and Secret loading, and Spring initialization to readiness.
- Distinguish Kubernetes state from the internal state of the application.
- Choose the appropriate place for configuration validation and mandatory startup tasks.
- Build an example observable via logs, probes, EndpointSlice, and requests through a Service.
- Identify the failing step without arbitrarily increasing timeouts.

The example uses **Spring Boot 3.5.x and Spring Cloud Kubernetes 3.3.x with Fabric8 Config**, via a compatible Spring Cloud BOM. This serves as a baseline for consistent configuration loading; do not mix the example with the legacy bootstrap mechanism or another library branch.

## 1. There Are Multiple Levels of "Started"

| Observation Level | What Is Confirmed | What Is Not Yet Confirmed |
| --- | --- | --- |
| Pod is created | The API server accepted the object | Whether the Pod has a node or the container is running |
| Container is running | The process inside the container has started | Whether Spring has read all required configuration |
| HTTP port is open | A connector can accept connections | Whether business preparation tasks have completed |
| Spring reports ready | The application has passed its startup conditions | Whether the kubelet has observed a successful readiness probe |
| Pod Ready | The Pod's Ready condition satisfies current requirements | Whether every routing component has updated immediately |
| Request via Service succeeds | The tested access path is currently working | Whether every API and every dependency are working |

`Running` is a Pod phase, not the result of a business check. Containers can be starting or restarting during this phase. Kubernetes separately describes phases, container states, and conditions in [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

Even `1/1 Ready` only reflects the configured check condition. If readiness only returns a constant success, Kubernetes does not automatically know that the application is missing a mandatory rule set.

## 2. General Sequence and Responsible Actors

```mermaid
flowchart TD
    A[Deployment creates Pod] --> B[Scheduler selects node]
    B --> C[Kubelet prepares image, network, volumes, and container]
    C --> D[Standard init containers complete if present]
    D --> E[JVM process and SpringApplication start]
    E --> F[Prepare Environment and load Config Data]
    F --> G[Bind configuration, create beans, refresh context]
    G --> H[ApplicationStartedEvent and liveness CORRECT]
    H --> I[ApplicationRunner and CommandLineRunner]
    I --> J[ApplicationReadyEvent then readiness ACCEPTING_TRAFFIC]
    J --> K[Readiness probe succeeds]
    K --> L[Pod Ready and endpoint information is updated]
    L --> M[Request through Service]
```

The diagram models the dependency milestones of a typical web application. Node-side preparation and probe mechanisms can operate concurrently; not every internal operation runs strictly sequentially in a single line.

In particular, the startup probe is run by the kubelet while the container begins running. If this probe is configured, the kubelet does not run standard liveness and readiness probes until the startup probe succeeds.

Kubernetes manages running the process and observing results. Spring Boot manages reading configuration, building the application, and publishing availability. Spring Cloud Kubernetes provides the necessary integrations, such as reading ConfigMaps via the API. There is no single Spring event that simultaneously changes every state in Kubernetes.

## 3. Before the JVM Runs: Configuration Can Already Block the Container

The kubelet must prepare the resources referenced by the Pod. A Secret mounted as a volume or referenced via `secretKeyRef` is not created by a Spring bean.

If a mandatory Secret does not exist yet, the container may not even start. In that case, the right investigation approach is to inspect Pod Events and container status; looking for an application stack trace will not help if Java has not started.

### Init Containers Handle Pod-Level Preparation

Standard init containers run before the application container, in declaration order, and must complete successfully. They are suitable for preparing shared files or performing a bounded Pod-level check. See [Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/).

However:

- An init container successfully checking a dependent service does not guarantee that service will still be available when requests arrive.
- An unbounded wait loop can keep the Pod in the init phase for a very long time.
- If every replica performs the same data-mutating operation, you must consider idempotency and coordination mechanisms.

Do not move all business initialization into an init container. Work that needs application beans, bound configuration, or application libraries usually fits better in the Spring lifecycle.

### Two Ways of Receiving Configuration Sit on Opposite Sides of the JVM Milestone

| Delivery Method | Component Reading the Kubernetes Resource | When the Application Accesses the Data |
| --- | --- | --- |
| Environment variables from ConfigMap/Secret | Kubelet prepares values for the container | Available in the process environment |
| Files from ConfigMap/Secret volume | Kubelet prepares the volume | Spring or application code reads files after startup |
| ConfigMap via Spring Cloud Kubernetes API | Kubernetes client inside the application | During the configuration loading phase |
| Values packaged in the image | Spring Boot reads from the classpath | During the configuration loading phase |

This choice determines where failures occur. A missing mandatory Secret volume can block before Java starts; failing to read a ConfigMap via the API can cause an error after Java has started.

## 4. Load Configuration Before Using It to Create Beans

Spring Boot prepares the `Environment` from sources such as configuration files, environment variables, and command-line arguments. With Config Data, imports are processed during the configuration preparation phase, before regular application beans are created.

For Spring Cloud Kubernetes 3.3, use:

```yaml
spring:
  config:
    import: "kubernetes:"
```

A matching implementation on the classpath and the information needed to locate the right resource are required. Do not use both the `spring.config.import` path and legacy bootstrap at the same time for the same Kubernetes PropertySource loading process; the [PropertySource 3.3 documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html) clearly states that these two approaches must be chosen separately.

### 4.1. Source-Lookup Configuration Must Be Available from the Start

The application needs to know:

- Whether Kubernetes Config integration is enabled.
- The application name or ConfigMap name to read.
- The namespace.
- Client settings and ServiceAccount identity when using the API.
- The error-handling policy for configuration read failures.

Do not put all the "how to find the ConfigMap" settings inside the very ConfigMap the application does not yet know how to read. In the example, the application name and import reside in `application.yaml` packaged with the image; the namespace is injected via the Downward API.

Following Spring Cloud Kubernetes naming precedence, `spring.cloud.kubernetes.config.name` can specify an explicit name; otherwise, the application name is an important input. See [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

### 4.2. A Value in a Resource Is Not Necessarily the Final Value

A configuration property can be declared in multiple sources. For example, `SERVER_PORT` in the process environment can override `server.port` from Config Data.

Therefore, when investigating, distinguish between:

```text
Value stored in the ConfigMap
    → whether the source has been imported
    → profiles and overriding sources
    → final value in the Environment
    → value bound into the bean
```

Do not conclude "the ConfigMap is wrong" just because a bean receives an unexpected value. First check the actual sources and deployment configuration. When logging for troubleshooting, select only non-sensitive properties such as a configuration version identifier; never print the entire Environment or objects containing tokens.

## 5. Secret Mount and configtree Are Two Separate Steps

The example chooses:

- Non-sensitive ConfigMap data read by Spring Cloud Kubernetes via the API.
- Secret mounted as files by Kubernetes.
- Spring Boot reading the file tree using `configtree:`.

If there is a file:

```text
/etc/app-secrets/app.client-token
```

then the import:

```yaml
spring:
  config:
    import:
      - "kubernetes:"
      - "configtree:/etc/app-secrets/"
```

allows the filename to become the property name `app.client-token`. This import omits `optional:` because the example treats the Secret directory as mandatory. File-name mapping is described in [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files.configtree).

The application's ServiceAccount does not need permission to read Secrets via the Kubernetes API just to read a Secret that the kubelet has already mounted properly into the container. File permissions and volume configuration must still match the user running the process.

This is also why the example disables Spring Cloud Kubernetes's Secrets PropertySource: the Secret already flows through the file and Boot Config Data path, so an extra API read path is unnecessary. The [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html) documentation distinguishes reading from a mount versus reading via the API and recommends considering access permissions.

A successful file mount does not prove Spring imported the right path, that keys are named properly, or that values are semantically valid. Those conditions must still be verified in the binding and validation step.

## 6. Binding, Validation, and Initializing Mandatory Resources

Once configuration sources are available, Spring creates beans according to their dependencies and lifecycles. Do not assume that all constructors run first and then all `@PostConstruct` methods run as two separate application-wide passes.

Errors that commonly surface in this phase include:

- Missing properties required for binding.
- Incorrect data types.
- Validation failures.
- A bean failing to create a mandatory resource.
- Auto-configuration needing a connection or component initialization that the environment has not provided.

### Fail-Fast for Reading Does Not Replace Business Validation

`spring.cloud.kubernetes.config.fail-fast=true` helps fail startup when reading a ConfigMap encounters an error according to implementation behavior. It does not automatically verify that every business property exists and is valid.

For example, successfully reading an empty ConfigMap is not enough to know whether `app.order-code-pattern` is valid. Validation and domain-level checks are still needed.

In the lab, three mandatory properties are used:

```java
package com.example.orders;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app")
public record StartupProperties(
        @NotBlank String releaseId,
        @NotBlank String orderCodePattern,
        @NotBlank String clientToken) {
}
```

The record is registered from the application class:

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(StartupProperties.class)
public class OrderApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
```

`spring-boot-starter-validation` is on the classpath so that the constraints take effect. Here the token is only checked to be non-blank; that does not verify whether the token can authenticate against an external system.

Do not log `StartupProperties` directly: the generated `toString()` method on the record may include the token field.

## 7. Startup Tasks Sit Before the Ready Milestone

In the standard Spring Boot startup flow:

```text
Refresh ApplicationContext
    → ApplicationStartedEvent
    → LivenessState.CORRECT
    → ApplicationRunner and CommandLineRunner
    → ApplicationReadyEvent
    → ReadinessState.ACCEPTING_TRAFFIC
```

These milestones are described in [SpringApplication 3.5](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.application-events-and-listeners).

Tasks required before serving requests can be executed using a runner with a clear duration and failure policy. If the runner throws an exception, startup fails. If it returns while work has been handed off to another thread that has not finished, Spring Boot does not automatically know to wait for that thread.

The example needs to compile the order-code recognition pattern before serving requests. One bean both performs the preparation step and exposes the readiness condition:

```java
package com.example.orders;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import java.util.regex.Pattern;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("startupGate")
public class StartupGate implements ApplicationRunner, HealthIndicator {

    private static final Logger log =
            LoggerFactory.getLogger(StartupGate.class);

    private final StartupProperties properties;
    private final long labDelayMs;
    private final AtomicReference<Pattern> compiled = new AtomicReference<>();

    public StartupGate(
            StartupProperties properties,
            @Value("${lab.warmup-delay-ms:0}") long labDelayMs) {
        this.properties = properties;
        this.labDelayMs = labDelayMs;
    }

    @Override
    public void run(ApplicationArguments args) throws Exception {
        if (labDelayMs < 0 || labDelayMs > 30_000) {
            throw new IllegalArgumentException("Invalid lab warmup delay");
        }

        log.info("WARMUP_BEGIN releaseId={}", properties.releaseId());
        Pattern candidate = Pattern.compile(properties.orderCodePattern());

        // Only creates an observation window in the lab; no delay by default.
        if (labDelayMs > 0) {
            TimeUnit.MILLISECONDS.sleep(labDelayMs);
        }

        compiled.set(candidate);
        log.info("WARMUP_DONE releaseId={}", properties.releaseId());
    }

    public boolean initialized() {
        return compiled.get() != null;
    }

    public boolean matches(String code) {
        Pattern pattern = compiled.get();
        return pattern != null && pattern.matcher(code).matches();
    }

    @Override
    public Health health() {
        return initialized()
                ? Health.up().build()
                : Health.outOfService().build();
    }
}
```

Compiling a regex is local, bounded work. The delay in the example only highlights the gap between "Spring has started" and "preparation is done"; it is not how warmup should be structured in production.

If you replace it with database or external service calls, the client needs bounded timeouts and retries. An external probe does not automatically interrupt a hanging network call inside a runner.

### When Do You Need to Keep a Separate Readiness Condition?

In the synchronous example, the runner already makes Boot wait before publishing readiness. `startupGate` is added so the business condition appears explicitly in health checks and to illustrate how to hold the readiness gate if asynchronous initialization is introduced later.

When using asynchronous initialization, you must manage failure, cancellation, and timeout states as well. Do not simply publish a `REFUSING_TRAFFIC` event inside `ApplicationReadyEvent` and expect it to stay that way: Boot still publishes `ACCEPTING_TRAFFIC` after that event in the standard startup flow.

## 8. Which Conditions Do Probes Expose and Check?

The three probe types have different behaviors:

| Probe | Operational Question | Reaction After Exceeding Failure Threshold |
| --- | --- | --- |
| Startup | Has the container passed its chosen startup condition yet? | The container may be restarted |
| Liveness | Is the process still in a workable state? | The container may be restarted |
| Readiness | Should traffic be routed to the Pod right now? | The Pod is not marked ready to receive regular traffic |

When a startup probe is present, it blocks running the other two probes until it succeeds. Details are in [Kubernetes Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

The application uses Actuator to expose check groups. Lab configuration:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,startupGate
  endpoints:
    web:
      exposure:
        include: health
```

Readiness succeeds only when both Boot's readiness state and the `startupGate` condition are healthy. Do not put every health indicator into readiness merely because it exists.

In the example, Actuator and the API share port 8080. If a separate management port is used, you must consider the case where probes succeed while the business port is not working. Probe groups and how they are exposed on the main port are described in [Actuator Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

Liveness should reflect internal health. Tying it to a failing external service can cause replicas to restart simultaneously. For readiness, including an external dependency in the check should be based on actual serving capability, fallback mechanisms, and the blast radius of that dependency.

**Readiness does not automatically block requests sent directly to the application port.** It is a signal to the infrastructure. Direct access paths, services publishing unready endpoints, or alternative routing can bypass this check. Critical APIs still need to handle uninitialized state intentionally.

## 9. Assembling the Deployment Example

The snippets below are learning material to put into a lab project, not commands that have already been run on a cluster.

### 9.1. Application Components

The project includes the following dependencies, with versions managed by an appropriate BOM:

```xml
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
```

`application.yaml` packaged with the application:

```yaml
server:
  port: 8080

spring:
  application:
    name: order-service
  config:
    import:
      - "kubernetes:"
      - "configtree:/etc/app-secrets/"
  cloud:
    kubernetes:
      client:
        namespace: ${POD_NAMESPACE}
      config:
        name: order-service
        namespace: ${POD_NAMESPACE}
        fail-fast: true
        retry:
          enabled: false
      secrets:
        enabled: false

management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,startupGate
  endpoints:
    web:
      exposure:
        include: health
```

The lab disables retry for reading the ConfigMap to make the first failure easier to observe. In production, if retry is enabled, the total call duration and backoff must be accounted for in the startup budget. Retry mechanisms and their dependencies are version-dependent; do not copy Spring Cloud Config Server properties onto Kubernetes Config.

Add a small API to test the business path:

```java
package com.example.orders;

import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class OrderValidationController {

    private final StartupGate gate;
    private final StartupProperties properties;

    public OrderValidationController(
            StartupGate gate, StartupProperties properties) {
        this.gate = gate;
        this.properties = properties;
    }

    @GetMapping("/orders/validate")
    public Map<String, Object> validate(@RequestParam String code) {
        if (!gate.initialized()) {
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE, "Startup is incomplete");
        }
        return Map.of(
                "valid", gate.matches(code),
                "releaseId", properties.releaseId());
    }
}
```

The API does not return the token. The Java classes in the example belong to the same application package, and each public class resides in its corresponding file in the practice project.

### 9.2. Namespace, Configuration Data, and Read Permissions

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: startup-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-service
  namespace: startup-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-service
  namespace: startup-lab
data:
  application.yaml: |-
    app:
      release-id: lab-r1
      order-code-pattern: "[A-Z]{3}-[0-9]{6}"
---
apiVersion: v1
kind: Secret
metadata:
  name: order-credentials
  namespace: startup-lab
type: Opaque
stringData:
  client-token: example-token-for-lab-only
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-config-reader
  namespace: startup-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-config-reader
  namespace: startup-lab
subjects:
  - kind: ServiceAccount
    name: order-service
    namespace: startup-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-config-reader
```

The Secret value above is dummy data for the lab only. The Role allows reading ConfigMaps in the test namespace without granting permissions to read Secrets or modify resources. Check how the client actually queries resources before narrowing permissions further; an implementation that reads via listing may need `list` even if you only care about a single ConfigMap.

### 9.3. Deployment and Service

Replace the placeholder image with the image you built for the application, then deploy the resources to the lab cluster.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: startup-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      serviceAccountName: order-service
      containers:
        - name: app
          image: registry.example.com/learning/order-service:lab
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: LAB_WARMUP_DELAY_MS
              value: "15000"
          volumeMounts:
            - name: credentials
              mountPath: /etc/app-secrets
              readOnly: true
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 60
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 3
            successThreshold: 1
      volumes:
        - name: credentials
          secret:
            secretName: order-credentials
            items:
              - key: client-token
                path: app.client-token
---
apiVersion: v1
kind: Service
metadata:
  name: order-service
  namespace: startup-lab
spec:
  selector:
    app: order-service
  ports:
    - name: http
      port: 8080
      targetPort: http
```

Here the startup probe calls **liveness**, so it can succeed right after the context finishes initializing, while the runner is still waiting in the warmup phase. Readiness continues to fail during that window. Therefore, the startup probe budget is not the deadline for completing all business work.

`60 × 2 = 120` seconds is a nominal budget for configuring the startup check window in the example, not an exact guarantee of total Pod creation time. It does not include time spent waiting on scheduling, pulling the image, or waiting for a Secret before the container runs.

There is no need to insert a large `initialDelaySeconds` just to mask all phases. Probes should check the actual state, with budgets grounded in measured data.

## 10. From Spring Readiness to Traffic Through the Service

Once Boot has published accepting traffic and `startupGate` has completed, HTTP readiness can return success. The kubelet still has to invoke the probe and update the Pod status.

Pod addresses and conditions are reflected through the Service's EndpointSlice. Routing or proxy components must observe that update. See [EndpointSlices and endpoint conditions](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

An EndpointSlice may already contain a Pod address with `ready: false`; therefore, merely checking that "an EndpointSlice object exists" is not enough.

For this standard Service example, `publishNotReadyAddresses` is not enabled. If you intentionally publish unready addresses for a specific use case, recognize that it constitutes a different discovery contract.

### Where Do DiscoveryClient and LoadBalancer Fit?

Calling via a Kubernetes Service DNS name may not need Spring Cloud Kubernetes DiscoveryClient. If a client uses DiscoveryClient to fetch Pod lists and then uses Spring Cloud LoadBalancer, there is an additional client-side sync or cache step, depending on implementation and configuration.

Consequently:

- Boot does not have to register with Eureka for a Pod to appear in this Service.
- Enabling DiscoveryClient does not replace Pod readiness.
- Clients that select Pods themselves must respect readiness status.
- Requests going directly to a Pod IP differ from requests going through the Service path under test.

Kubernetes-native service discovery is described by Spring at [Discovery via Service and DNS](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-kubernetes-native.html). Add client-side discovery or load-balancing integration only when the application genuinely requires it.

## 11. Observing the Sequence on the Lab Cluster

### Step 1: Watch Kubernetes-Level States

After deploying the example yourself:

```powershell
kubectl get pods -n startup-lab -l app=order-service -w
```

In another window:

```powershell
kubectl logs -n startup-lab -l app=order-service --prefix=true --timestamps=true --tail=100 --max-log-requests=10 -f
```

And observe endpoint information:

```powershell
kubectl get endpointslices -n startup-lab -l kubernetes.io/service-name=order-service -w -o yaml
```

With the 15-second lab delay, look for the window between `WARMUP_BEGIN` and `WARMUP_DONE`. During this interval, the container may be running and liveness already succeeding, while readiness has not passed yet.

Log streaming by selector picks the Pods present when the command starts; if a Pod is replaced, restart the command or collect logs by the new Pod name so nothing is missed.

### Step 2: Check a Pod Directly

In PowerShell:

```powershell
$pods = kubectl get pods -n startup-lab -l app=order-service -o json | ConvertFrom-Json
$podName = $pods.items[0].metadata.name

kubectl port-forward -n startup-lab "pod/$podName" 18080:8080
```

In another window, once HTTP is active:

```powershell
curl.exe -i http://localhost:18080/actuator/health/liveness
curl.exe -i http://localhost:18080/actuator/health/readiness
```

During the preparation window, liveness may return 200 while readiness returns 503. Earlier on, HTTP is not open yet so connections may fail. Upon completion, readiness should return 200.

If you miss the observation window because the Pod has already finished starting, trigger a new rollout in the lab and observe again. `port-forward` is a diagnostic tool for the direct path to a Pod; it does not prove that the Service is routing properly.

### Step 3: Check via the Service from an In-Cluster Client

Using a client Pod with an HTTP tool in the lab namespace, call:

```text
GET http://order-service:8080/orders/validate?code=ABC-123456
```

Once the system is ready, the expected result is:

```json
{
  "valid": true,
  "releaseId": "lab-r1"
}
```

You can use any client available in the learning environment; the example does not assume the application container includes a shell or curl.

Record both the readiness status and the Service request result. When multiple replicas exist, include the Pod identifier in server logs to see which replica handled the request; do not infer that all replicas are ready from a single successful call.

### An Illustrative Timeline

```text
00.0s  Pod is created
03.0s  Container starts running
04.0s  ConfigMap and Secret are loaded
08.0s  Context refreshed; liveness is eligible to succeed
08.1s  WARMUP_BEGIN
23.1s  WARMUP_DONE
23.2s  Boot passes the ready milestone
24.0s  Kubelet receives a successful readiness probe
24.4s  Matching endpoint is observed by relevant components
25.0s  Request through Service succeeds
```

These are synthetic numbers for reading the sequence, not default timings for Spring or Kubernetes.

For real measurements, define the start markers clearly:

```text
T_container_to_ready = t_PodReady - t_container_started
T_pod_to_service    = t_first_service_success - t_pod_created
```

These two quantities differ because the latter also includes Kubernetes preparation time and access-path latency. Synchronize clocks if subtracting timestamps from different nodes or log sources.

## 12. Testing Failures at the Exact Phase

Make one change at a time in the lab, then restore the configuration to a valid state before the next run.

| Test Change | Phase to Observe | Expected Takeaway |
| --- | --- | --- |
| Reference a non-existent Secret | Kubelet container/volume preparation | There may be no Java logs yet; check Events |
| Remove a Secret key required by a volume | Volume preparation | Failure can occur before the JVM starts |
| Remove the RoleBinding for reading the ConfigMap | Config Data loading via API | Inspect permission errors and the startup cause chain |
| Delete `app.release-id` from its only source | Binding and validation | Must not silently fall back to a dummy config ID |
| Set an invalid regex | Rule-compilation runner | The application fails to complete startup |
| Increase preparation time within lab bounds | Runner and readiness | Pod is not Ready yet while the process may still be alive |
| Misconfigure the Service selector | Post-readiness | Pod may be Ready but the Service selects no matching backend |

When deleting a property to test validation, make sure no valid value remains in another overriding or default source. Otherwise, the test does not verify what you intended to test.

Basic diagnostic commands:

```powershell
kubectl describe pod <pod-name> -n startup-lab
kubectl logs <pod-name> -n startup-lab -c app --timestamps
kubectl logs <pod-name> -n startup-lab -c app --previous --timestamps
kubectl get configmap order-service -n startup-lab -o yaml
kubectl get endpointslices -n startup-lab -l kubernetes.io/service-name=order-service -o yaml
```

Replace `<pod-name>` with the actual name. `--previous` is useful when the container has restarted and the previous log is still retained. Do not read or print Secret contents just to confirm the application is not Ready; inspect reference names, keys, and error messages as needed.

## 13. Avoiding Designs That Make Startup Order Hard to Control

### Loading Mandatory Configuration Too Late

If you wait until `ApplicationReadyEvent` to fetch configuration needed for beans or connections, many components have already been created with earlier values. Reassigning a variable does not automatically reconfigure already-built resources.

Place mandatory configuration in the early loading path, then validate it before allowing the application to serve traffic.

### Asynchronous Initialization Without Holding the Readiness Condition

A runner that merely submits work to an executor and returns can allow Boot to publish readiness while data is still unprepared. Choose one of two clear approaches:

- Wait with a bounded timeout inside the runner for mandatory work.
- Maintain a readiness health indicator that reflects true state and thoroughly manages initialization failures.

Do not use a fixed sleep interval to guess when a dependent service will be ready.

### Circular Waiting Between Applications

If A is Ready only when B is Ready, and B is Ready only when A is Ready, the whole group may never serve traffic. Check which dependencies are genuinely mandatory for requests and which can use runtime retries or fallbacks.

Similarly, do not require a Pod to become the leader before allowing it to become Ready if the leader-election algorithm requires candidates to be Ready first.

### Treating Runtime Configuration Changes as a Fresh Startup

ConfigMaps passed via environment variables do not automatically update values inside a running process. Volume files can be updated according to kubelet mechanics, but Spring does not automatically rebind every bean just because a file changed. See [ConfigMap update behavior](https://kubernetes.io/docs/concepts/configuration/configmap/).

Configuration Watcher detects changes and triggers the designed refresh path. It does not replace initial configuration loading, and a refresh does not mean every runner, migration, or already-created resource will re-run as in a clean startup. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

The configuration record and compiled `Pattern` in the lab are not designed for hot updates. To test a new configuration in this example, redeploy the application and observe the full startup chain again.

## 14. Criteria for Evaluating a Successful Startup

For this example, the following evidence is required:

1. The container actually starts and does not enter unexpected restart loops.
2. The ConfigMap is read from the correct namespace; the Secret is mounted and imported from the correct path.
3. Mandatory properties bind and pass validation.
4. `WARMUP_DONE` is logged for the deployed configuration ID.
5. Readiness returns success and the Pod reaches the Ready condition.
6. The Service selects the right Pods and the business validation request returns the expected result.

If a condition is not met, find the last milestone with evidence and investigate the step immediately after it. Increasing timeouts will not fix a misreferenced Secret, missing RBAC permissions, or an invalid regex.

### Self-Check Questions

- **Why are there no Java logs when a Secret is missing?**  
  Because the resource the kubelet uses to prepare the container may not be ready yet, so the process has not been started.

- **Why is the "Started" log line not enough to confirm the Pod is serving?**  
  Runners, readiness probes, and Service path updates are still separate milestones that must be observed.

- **Do you need to grant API permissions to read Secrets when using a Secret mount and Boot configtree?**  
  Not for that approach alone; the process reads mounted files and does not call the API to read the Secret itself.

- **If liveness succeeds while the runner is still executing, is the configuration wrong?**  
  Not necessarily. The process can be alive while not yet eligible to receive traffic; readiness is what guards serving status.

- **Are DiscoveryClient and Spring Cloud LoadBalancer required for this example?**  
  No. Kubernetes Services and DNS already provide the required access path. Add extra features only when there is a specific requirement.

Understanding this sequence helps you tie failures to the exact phase and allow a Pod to receive traffic only once its serving conditions have been proven.
