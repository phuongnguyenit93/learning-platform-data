# Criteria for Choosing Dynamic Refresh vs. Rolling Restart

In the **Configuration Updates** chapter of the **SPRING_CLOUD_KUBERNETES** module, the key decision is how new configuration enters the application's behavior. Dynamic refresh keeps the running process alive and updates state designed to change. Rolling restart replaces Pods in batches so the application re-initializes with the new configuration.

Both carry costs and both can produce moments where replicas run different configurations. Choose based on resource lifecycles, domain consistency requirements, observability, and rollback paths when an update fails—not merely out of a desire to avoid restarting the JVM.

## 1. Objectives and running scenario

After this lesson, you will be able to:

- Distinguish ConfigMap/Secret updates, Spring property reloading, and applying configuration to serving resources.
- Identify changes suited for dynamic refresh vs. changes requiring application re-initialization.
- Design per-Pod verification, detect configuration drift, and perform verifiable rollbacks.
- Select the exact Spring Cloud Kubernetes parts needed: Config `PropertySource`, Configuration Watcher, `DiscoveryClient`; avoid pulling in Spring Cloud LoadBalancer when the requirement is solely configuration updates.

Suppose `orders-service` has three replicas. Each Pod takes roughly 45 seconds to start and warm up. The operations team wants to raise an order's maximum item limit from 20 to 50. Afterward, they need to rotate database credentials.

Both changes start as configuration data, yet their impacts differ:

- The item limit can be read as an independent policy at the start of each request.
- Database credentials tie into the connection pool, open connections, and when the database engine accepts the new password.

Therefore, do not impose a blanket policy like “every ConfigMap refreshes” or “every Secret restarts” across the whole system. The unit of decision is **a property group sharing a lifecycle and the resources consuming them**.

## 2. Three layers must be crossed before behavior actually changes

```mermaid
flowchart LR
    A["ConfigMap or Secret has new revision"] --> B["App configuration source reads new data"]
    B --> C["Environment and beans receive new value"]
    C --> D["Business flow or client actually uses new value"]
```

Never collapse these layers into a single event:

| Inspection layer | Example evidence | What is not yet proven |
| --- | --- | --- |
| Kubernetes resource | ConfigMap has `revision: r2` | Pod has read `r2` |
| Input source | Mounted file contains `r2`, or API returns `r2` | Spring's effective property changed |
| Spring state | Policy bean returns `r2` | All dependent connections/clients were recreated properly |
| Application behavior | A 30-item order is accepted under `r2` | All replicas have applied it |

A successful ConfigMap update command only confirms the change in Kubernetes. A success response from the refresh endpoint likewise does not replace behavioral verification on every replica.

Include a deployment-team-managed revision in configuration, such as `orders.policy.revision=r2`. `metadata.resourceVersion` tracks Kubernetes resource versions; do not use it as proof that all business components switched to the same configuration.

## 3. Delivery path determines refreshability

| How config enters the app | When the source changes | Consequence when choosing a strategy |
| --- | --- | --- |
| `env` or `envFrom` from ConfigMap/Secret | Running process environment keeps old values | Replace Pods to pick up new values |
| Regular ConfigMap volume | Files sync after a delay | Needs an additional re-read and apply mechanism |
| Mount via `subPath` | Does not receive automatic ConfigMap updates | Change mount style or replace Pods |
| Reading Kubernetes API via Spring Cloud Kubernetes | Can re-fetch data from the API | Verify `PropertySource` and refresh-capable beans |
| Immutable ConfigMap named by revision | Creates a new object instead of editing old data | Update Pod template reference to trigger rollout |

Volume synchronization is eventual; there is no guarantee every file on every Pod changes the moment the API confirms an update. Rules for environment variables, volumes, and `subPath` are documented in [Kubernetes ConfigMap documentation](https://kubernetes.io/docs/concepts/configuration/configmap/).

When using `spring.config.import: "kubernetes:"`, Spring Cloud Kubernetes provides a property source from Kubernetes. Higher-precedence sources, such as environment variables or command-line arguments, can still shadow newly changed values. For example, if `orders.policy.max-items` is overridden by an environment variable, editing the same property in the ConfigMap will not produce the expected result. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

## 4. Mandatory conditions before choosing dynamic refresh

Refresh is a property of application design, not just an infrastructure switch. Choose it only when you can answer all of the following with hands-on evidence.

### 4.1. Does the new value actually reach where it is used?

Trace the path from configuration source down to the final consuming line of code:

```text
ConfigMap -> PropertySource -> Environment -> bean -> internal state -> request
```

A singleton with `@Value` injected at initialization does not automatically mutate its field after a ConfigMap changes. Likewise, a client built from a startup timeout can retain the old timeout even after the configuration object updated.

Spring Cloud Context supports refresh for beans under corresponding mechanisms, where `@RefreshScope` uses a proxy and recreates the target object when accessed after cache invalidation. Never assume putting an annotation on a configuration class automatically applies to every bean inside it. The documentation also notes limits around `HikariDataSource`, removing properties, and AOT/native apps. See [Spring Cloud Context](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html).

For `@ConfigurationProperties` beans, verify binding style, mutability/immutability, bean registration, and your Spring Cloud version. In particular, do not treat a constructor-bound record as proof that an injected instance will automatically receive new values.

### 4.2. Can the resource transition safely under active load?

An order limit captured once at request start is usually straightforward to control. Changing an HTTP client, executor, consumer, or connection pool is harder because you must decide:

- How long do in-flight requests continue using the old resource?
- Is the new resource's connectivity verified before or after publishing?
- Who closes the old resource, and could it accidentally close a resource still used by another thread?
- When creating the new resource fails, is a serving path with the old resource still intact?

If you only update a number without executing the required lifecycle steps, a bean that “received the configuration” can still operate incorrectly.

### 4.3. Are related properties applied together?

Suppose a policy has `min-items`, `max-items`, and `revision`. Do not let a single request read `min-items` before refresh and `max-items` after refresh.

One design approach is constructing an immutable policy object, validating cross-field constraints, and having each request hold a single snapshot. Swapping a snapshot inside one process does not create an atomic transaction across the whole cluster; those are two distinct scopes.

### 4.4. Is invalid configuration blocked before causing disruption?

Type checking alone is insufficient. `max-items=500000` can be valid as an `int` yet trigger query or memory costs beyond serving capacity.

Define value ranges, cross-field constraints, dependency checks, and abort criteria. For critical resources, test configuration in a canary group before broad rollout. Mass refreshes can break every replica simultaneously even without replacing any Pod.

### 4.5. Are applied state measurable and rollback available?

Distinguish at least two facts:

- Desired revision at the configuration source.
- Revision actually used by the application to process requests.

If the system only logs “received event,” that is not enough evidence to conclude refresh succeeded. Whenever any condition above remains unproven, rolling restart is usually a safer starting point—provided rollout settings and health checks are properly designed.

## 5. Selection matrix by change category

The table below gives design recommendations for the lesson scenario; each row still needs verification on your real application.

| Change | Preferred direction | Decision rationale |
| --- | --- | --- |
| UI message, simple order limit | Refresh if snapshot and validation exist | No infrastructure needs recreation |
| Feature flag allowing two behaviors to coexist | Refresh or a dedicated flag-management service | Brief drift across replicas is acceptable |
| HTTP client timeout | Depends on client lifecycle | Changing a property may not change the active client |
| Connection pool size, database URL | Rolling restart, unless a verified pool-swap mechanism exists | Active connections and transactions exist |
| External system credentials | Rotation workflow coordinated with update mechanism | Requires credential overlap window and auth verification |
| Listening port, bean structure, conditional bean wiring | Rolling restart | Tied to application startup |
| Image, libraries, JVM options | Rolling rollout | Requires a new process or container |
| Protocol schema change across services | Phased backward-compatible deployment | Both refresh and rolling can have mixed versions |
| Spring AOT/native app using Context Refresh | Rolling rollout | This refresh mechanism is unsupported for AOT/native |

For logging, you can use the log-level management endpoint if that is the sole need rather than opening a broad refresh workflow. For system-wide rate limits, changing a local variable across three replicas does not guarantee the cluster's aggregate quota; examine the algorithm and where quota state lives.

Spring Cloud LoadBalancer distributes calls on the client side. It does not provide configuration update transactions, does not verify every replica refreshed, and does not replace the Deployment controller.

## 6. Cross-replica consistency: both options have a transition window

The example below illustrates when three Pods apply a new revision during refresh:

| Illustrative moment | Pod A | Pod B | Pod C |
| --- | --- | --- | --- |
| Before change | r1 | r1 | r1 |
| After A processes refresh | r2 | r1 | r1 |
| B applied; C hit an error | r2 | r2 | r1 |
| After C succeeds | r2 | r2 | r2 |

A rolling rollout can also have `r1` Pods and `r2` Pods serving concurrently. Therefore, a requirement that “two fee-calculation rules must never coexist” is not automatically solved by switching from refresh to rolling.

Three design patterns are commonly helpful:

1. **Accept transition:** display policies or low-risk features are allowed to drift within a defined window.
2. **Bind version to business entity:** orders persist the chosen policy revision; subsequent processing uses that same revision rather than re-reading “latest.”
3. **Stage then activate:** distribute new data first, confirm readability across components, and then activate via an appropriate coordination protocol. Adding an `effectiveAt` field alone without controlling clocks, caches, and slow components is insufficient.

If `r1` and `r2` truly cannot serve simultaneously, evaluate blue/green, traffic-gating mechanisms, or a centralized decision point. Define the exact cutover moment and the fate of in-flight requests.

## 7. Option A: refreshing a small, observable policy

This section illustrates the **configuration consumer** and verification steps. Lab prerequisites: a JVM application with Spring MVC, Actuator, Spring Cloud Context, and the `spring-cloud-starter-kubernetes-client-config` starter; dependencies managed via the project's compatible BOM. The application runs in namespace `lab`, with Deployment and Service named `orders-service`.

The Java snippets in this lesson illustrate Spring Boot 3.5.x APIs, pairing with the Spring Cloud 2025.0.x release train per the [official compatibility matrix](https://spring.io/projects/spring-cloud/). When targeting another release, choose its BOM and check that release's APIs. Never mix individual starter versions ad hoc to run the example.

Use a dedicated deployment variant for this section. Do not simultaneously set environment variables overriding `orders.policy.*` keys, and do not mix in configuration from the rolling variant in the next section.

### 7.1. Capturing the policy as an immutable object

Place classes in a package scanned by the Spring Boot application. Example `OrderPolicy` class:

```java
package example.orders;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class OrderPolicy {
    private final PolicySnapshot snapshot;

    public OrderPolicy(
            @Value("${orders.policy.revision}") String revision,
            @Value("${orders.policy.max-items}") int maxItems) {
        if (revision.isBlank()) {
            throw new IllegalArgumentException("policy revision is required");
        }
        if (maxItems < 1 || maxItems > 200) {
            throw new IllegalArgumentException("max-items must be in [1, 200]");
        }
        this.snapshot = new PolicySnapshot(revision, maxItems);
    }

    public PolicySnapshot snapshot() {
        return snapshot;
    }

    public record PolicySnapshot(String revision, int maxItems) {
    }
}
```

An internal endpoint returning only non-sensitive fields for inspection:

```java
package example.orders;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PolicyController {
    private final OrderPolicy policy;

    public PolicyController(OrderPolicy policy) {
        this.policy = policy;
    }

    @GetMapping("/internal/policy")
    public OrderPolicy.PolicySnapshot currentPolicy() {
        return policy.snapshot();
    }
}
```

In real order processing, call `policy.snapshot()` **once at the start of the operation**, hold the result in a local variable, and use that same snapshot for both validation and recording the revision. Calling it multiple times can retrieve snapshots from two different moments.

Validation in the constructor rejects out-of-bounds policies, but it does not create a “try new config, keep old bean on error” transaction. Once refresh invalidates the old object, creating the new object can still fail. To retain the last known good version, design a dedicated snapshot-publication mechanism and test it under load.

### 7.2. Including policy in readiness while keeping liveness independent

To prevent a Pod from appearing ready merely because the JVM is running, add a health indicator checking policy usability:

```java
package example.orders;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component
public class PolicyHealthIndicator implements HealthIndicator {
    private final OrderPolicy policy;

    public PolicyHealthIndicator(OrderPolicy policy) {
        this.policy = policy;
    }

    @Override
    public Health health() {
        try {
            policy.snapshot();
            return Health.up().build();
        } catch (RuntimeException ex) {
            return Health.down().build();
        }
    }
}
```

The health contributor name for the class above is `policy`. For this example, the application configuration is:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "kubernetes:"
  lifecycle:
    timeout-per-shutdown-phase: 25s
  cloud:
    kubernetes:
      config:
        name: orders-service
      secrets:
        enabled: false

server:
  shutdown: graceful

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,policy
```

Do not add `policy` or database status to the liveness group in this example. An unusable policy should stop the Pod from receiving new requests; turning that same error into a reason for continuous restarts can make recovery harder.

`/internal/policy` and management endpoints must stay within controlled access boundaries. Actuator exposure is only one part of endpoint availability; access authorization must also be designed. Never expose `/actuator/refresh`, `/actuator/env`, or `/actuator/configprops` to the public Internet for testing convenience. See [Actuator endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

### 7.3. Provisioning the ConfigMap and testing per Pod

Configuration source for the API variant:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-service
  namespace: lab
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  application.yaml: |-
    orders:
      policy:
        revision: r1
        max-items: 20
```

Spring Cloud Kubernetes supports `application.yaml` content inside a ConfigMap when constructing a `PropertySource`. Naming, profiles, and multiple sources must align with the application. See [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

Before attaching Configuration Watcher, test manually to confirm the application itself updates properly. Keep automatic watchers off during this test to avoid two refresh paths interfering:

1. Verify `/internal/policy` on every Pod returns `r1` and `20`.
2. Update the ConfigMap contents to `revision: r2`, `max-items: 50` using your lab deployment tool. You can use `kubectl -n lab edit configmap orders-service`.
3. Port-forward directly to **one Pod**, invoke refresh, then read the policy again.
4. Repeat for the remaining Pods, recording effective revisions and any errors.

PowerShell example, replacing `POD_NAME` with the actual Pod name. Keep port-forward running in one terminal:

```powershell
kubectl -n lab port-forward pod/POD_NAME 18080:8080
```

In a second terminal, use credentials matching your lab's endpoint protection setup:

```powershell
Invoke-RestMethod -Method Post -Uri 'http://localhost:18080/actuator/refresh'
Invoke-RestMethod -Method Get -Uri 'http://localhost:18080/internal/policy'
```

Expected policy output:

```json
{
  "revision": "r2",
  "maxItems": 50
}
```

Also compare Pod UID, container start time, and restart count before and after to verify this update required no process replacement. The response from `/actuator/refresh` may list changed keys; that list is not cluster-wide business verification.

Calling refresh once through a Service address may reach only a single replica. Calling repeatedly through a Service also does not guarantee touching every Pod because of load balancing, keep-alive connections, and routing policies. Inspect each Pod via a direct target address.

### 7.4. Automate with Watcher only after proving refresh works

Configuration Watcher is an out-of-process component that watches changes and emits refresh notifications via HTTP or Spring Cloud Bus. Over HTTP, it uses `DiscoveryClient` to resolve target instances. For file mounts, account for sync latency; a fixed refresh delay is not proof that the file is fresh on every Pod. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Before enabling it across an entire namespace, verify selectors/labels, application names, ports, and Actuator paths for your deployed release. Never simultaneously enable the legacy in-app reload mechanism “just to be sure updates happen.” The legacy PropertySource Reload feature is marked deprecated; documentation directs users to Configuration Watcher. See [PropertySource Reload](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/propertysource-reload.html).

Role-based permission split:

| Component | Permissions and connectivity to review |
| --- | --- |
| App reading ConfigMap via API | Read access to actually loaded sources, including profile lookups if used |
| Watcher | Read/watch access to selected sources and discovery permissions for resource kinds used by the release |
| App using volumes only | No Kubernetes API read permission needed just to read mounted files |
| Pipeline performing rolling rollouts | Workload modification permissions within deployment scope; never grant this to the app account |

Kubernetes RBAC does not automatically grant permission to call HTTP `/actuator/refresh`. Conversely, permission to call the refresh endpoint does not grant Secret read access via the API. Labels selecting target objects are not RBAC security boundaries. If Secrets do not need refreshing, do not enable Secret watching or reading merely because Watcher is available.

You do not need to add `DiscoveryClient` to every application just because Watcher uses it. Likewise, you do not need to add Spring Cloud LoadBalancer to receive refresh events. Select features based on actual integration flows.

## 8. Option B: rolling rollout with revisioned configuration

This is an **independent** deployment variant from Option A. The application retains the policy and health indicator classes above, but reads a configuration file at startup; it does not declare `kubernetes:` import, does not enable Watcher for this flow, and needs no Kubernetes API read permissions to read mounted files.

### 8.1. Base configuration for the rolling variant

Configuration packaged with the application in this variant:

```yaml
spring:
  application:
    name: orders-service
  lifecycle:
    timeout-per-shutdown-phase: 25s

server:
  shutdown: graceful

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,policy
```

Graceful shutdown and per-phase timeouts help drain in-flight requests as the application stops. Kubernetes' termination grace period must encompass the entire expected shutdown sequence including hooks; `timeout-per-shutdown-phase` is not a total budget across all phases. See [Spring Boot Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html).

### 8.2. Keeping `r1` and `r2` data separate

The two ConfigMaps below have distinct names and are immutable. Namespace `lab` is already created in the lab environment.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-policy-r1
  namespace: lab
immutable: true
data:
  application.yaml: |-
    orders:
      policy:
        revision: r1
        max-items: 20
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-policy-r2
  namespace: lab
immutable: true
data:
  application.yaml: |-
    orders:
      policy:
        revision: r2
        max-items: 50
```

Never mutate `r1` into `r2`'s content. Keep the `r1` object throughout the rollback window so Pods recreated from the old template can still read the exact old data.

### 8.3. Driving Pod replacement with Deployment

Replace the illustrative image with your built application image pullable by the cluster. Initial Deployment referencing `r1`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-service
  namespace: lab
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-service
  template:
    metadata:
      labels:
        app: orders-service
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: app
          image: registry.example.com/training/orders-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: file:/etc/orders/
          volumeMounts:
            - name: policy
              mountPath: /etc/orders
              readOnly: true
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
      volumes:
        - name: policy
          configMap:
            name: orders-policy-r1
---
apiVersion: v1
kind: Service
metadata:
  name: orders-service
  namespace: lab
spec:
  selector:
    app: orders-service
  ports:
    - name: http
      port: 8080
      targetPort: http
```

Durations are illustrative values to calibrate from application measurements. Startup probe budgets startup time; readiness governs traffic acceptance; liveness checks process aliveness. The `policy` health indicator in the readiness group ensures this example actually accesses the policy before marking the Pod ready.

To transition to `r2`, update the **Pod template** so the volume references `orders-policy-r2`. In the lab you can run:

```powershell
kubectl -n lab edit deployment orders-service
```

Update only the reference in this section of `spec.template.spec`:

```yaml
volumes:
  - name: policy
    configMap:
      name: orders-policy-r2
```

Then monitor:

```powershell
kubectl -n lab rollout status deployment/orders-service --timeout=300s
kubectl -n lab get pods -l app=orders-service -o wide
kubectl -n lab rollout history deployment/orders-service
```

In GitOps-managed environments, make the equivalent edit in declarative source control and let the controller apply it rather than editing live and having source control overwrite it back.

Kubernetes triggers a rollout when the Pod template changes. Merely editing a same-named ConfigMap does not trigger a Deployment rollout. `maxSurge` and `maxUnavailable` control Pod replacement pace; `progressDeadlineSeconds` reports a stalled rollout without performing an automatic rollback. See [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

`maxUnavailable: 0` is not a promise of zero failed requests. Account for cluster headroom for surge Pods, readiness accuracy, endpoint removal latency, persistent connections, and client retry logic. If the cluster lacks room for surge Pods, the rollout can stall even while the old app remains healthy.

### 8.4. Verification and rollback

After the rollout completes, inspect every Pod directly via port-forward as in Option A. Confirm `r2` and `50` on all serving Pods, and test actual behavior with orders below and above the limit.

If you need to revert to the immediately preceding Deployment revision:

```powershell
kubectl -n lab rollout undo deployment/orders-service
kubectl -n lab rollout status deployment/orders-service --timeout=300s
```

In this example, the prior revision holds the `orders-policy-r1` reference, so recreated Pods read `r1`. This requires the old ConfigMap, image, and dependencies to still exist. After rollback, still verify every Pod returns `r1` and `20`.

If you previously edited a same-named ConfigMap and only ran `kubectl rollout restart`, `rollout undo` does not restore old ConfigMap contents. You must restore the source data and run an appropriate reload workflow. Deployment history is not a data archive for external ConfigMaps or Secrets.

## 9. Do not confuse shutdown with rolling restart

Configuration Watcher can be configured to invoke the shutdown endpoint instead of refresh. However, that asks the application to exit; it does not update the Pod template for the Deployment controller to execute an ordered rollout. This capability is noted in [Configuration Watcher 3.3 documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

In standard Deployment workloads, when a container process exits, kubelet can restart the container inside the **same Pod** per its restart policy. The Pod UID can remain unchanged while restart count increments. Distinguish this from creating new Pods under a Deployment revision; see [Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

Operational consequence: if every replica receives shutdown simultaneously, you get no sequential replacement pacing merely because the Deployment configured `maxUnavailable: 0`. That setting governs Deployment rolling updates, not shutdown commands sent directly to each application.

A `PodDisruptionBudget` also does not guard against every loss of availability. It primarily limits voluntary disruptions through supported eviction mechanisms; it does not convert app shutdown into a rolling rollout. When updating workloads, rely on the corresponding controller's rollout strategy. See [Disruption Budget](https://kubernetes.io/docs/tasks/run-application/configure-pdb/).

If you decide a new process is required, favor a deployment workflow with observable progress and pause/undo controls rather than broadcasting simultaneous shutdowns.

## 10. Secret rotation requires its own workflow

A Kubernetes Secret is a sensitive data source, not an automatic connection-swapping mechanism for applications. Also distinguish Secrets injected into environment variables, Secrets mounted as files, and applications actively reading the API. Secret volumes have sync latency; mounts using `subPath` do not receive automatic updates. See [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

For example, rotating database credentials should begin with the target system's contract:

1. Create new credentials and keep both old/new credentials active during a transition window if the target system supports overlap.
2. Provision the new Secret version and verify connectivity on a canary group.
3. Refresh resources via a proven mechanism, or roll out in batches to create new pools.
4. Confirm every replica opens new connections cleanly, checking transactions and auth error rates.
5. Revoke old credentials after the agreed overlap period.

If old credentials are revoked before verification, rolling back the application can revert Pods to already-revoked credentials. At that point, “rolling back to the old revision” is no longer a working recovery path.

Observe only non-sensitive revision codes and authentication outcomes; never log Secret values, connection strings containing passwords, or decrypted payloads in logs or diagnostic endpoints. Deciding between refresh and rolling must follow how clients and connection pools consume credentials, not merely the `Secret` resource kind.

## 11. Setting time budgets and success criteria

In operations, break time down into measurable segments:

```text
Convergence time on refresh
  = change detection
  + notification delivery
  + waiting for input source to update
  + load/validate/apply
  + verifying revision across replicas

Rollout time
  = preparing new Pods in batches
  + startup and warm-up
  + passing readiness and stabilization time
  + draining/removing old Pods
  + behavioral verification
```

These expressions decompose latency rather than serving as exact additive formulas for every cluster, since steps can overlap. For instance, a 45-second JVM warm-up makes rolling slower, yet refresh can also recreate clients or caches and push that cost onto the first request.

Before changing configuration, state explicitly:

| Criterion | Example target for the lab |
| --- | --- |
| Target revision | `r2` |
| Scope | Three serving Pods of `orders-service` in `lab` |
| Desired state | All Pods return `r2`, limit `50` |
| Allowed drift | Allow `r1`/`r2` coexistence during the chosen transition window |
| Stop threshold | Readiness failures, invalid policy, or rising business errors |
| Rollback path | Re-apply saved good config or revert Deployment to old immutable reference |

Track counts of replicas on old/new revisions, refresh errors, resource creation failures, readiness, error rates, and business latency. Logging revisions on apply and during key tasks aids root-cause tracing; avoid putting unbounded update codes into metric labels that explode time-series cardinality.

## 12. Evidence-based troubleshooting

| Symptom | First point to check | Appropriate action |
| --- | --- | --- |
| ConfigMap changed, all Pods still use old values | Delivery path and `PropertySource` precedence | Separate env, file mount, and API; remove unintended overrides |
| Only one Pod changed after calling through Service | Which address actually received refresh | Target Pods individually; fix broadcast mechanism |
| Some Pods stay on old revision | Source read error, endpoint error, validation error, or missed event | Compare effective revisions, fix cause, then re-apply targeted |
| Refresh returns success yet client still uses old config | Where client is constructed, cached values, and resource lifecycle | Redesign lifecycle or choose rolling |
| File is new yet `Environment` unchanged | Import/re-read mechanism and refresh timing | Prove new source reloaded; do not arbitrarily inflate delays |
| Rollout stalls indefinitely | Pending Pods, image pull, startup/readiness, quotas, or surge resources | Check events and new Pod logs; pause/undo per procedure |
| Rollout finishes yet behavior is wrong | Does readiness actually check the right business condition? | Confirm revision and operation outcomes; strengthen readiness checks |
| Rollback still uses new configuration | Was a same-named source edited or were old credentials revoked? | Restore proper data/dependencies; do not rely solely on Deployment undo |

## 13. Document decisions before automating

A sufficiently clear deployment decision can be summarized briefly as:

> The `orders.policy` group uses refresh on the JVM app because it is an immutable policy, each request holds one snapshot, and replicas are allowed temporary drift during the transition window. Revisions are observed directly on each Pod. Out-of-bounds configs are rejected; if an apply breaks serving capability, operators restore a good revision and re-verify every replica. Database connection credentials use revisioned Secrets and rolling rollouts because no safe live pool-swap mechanism under load exists yet.

Before enabling automation, practice three cases: valid configuration, out-of-bounds configuration, and one replica missing an update. For rolling, also practice a new Pod failing readiness and confirm the rollback path still has usable old data.

The desired outcome is an update mechanism explainable through resource lifecycles, observable by effective revision, and recoverable on failure. Add Configuration Watcher, `DiscoveryClient`, or another refresh mechanism only when it fulfills a proven application requirement.
