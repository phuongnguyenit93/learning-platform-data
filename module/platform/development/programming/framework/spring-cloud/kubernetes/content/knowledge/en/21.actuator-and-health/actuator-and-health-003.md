# Choosing Components for Application Health Groups

In the **Actuator and Health** chapter of the **SPRING_CLOUD_KUBERNETES** module, selecting components for a health group is an operational decision: the check outcome determines whether Kubernetes keeps sending traffic, stops sending traffic, or restarts the container. Lumping every indicator into a single group can turn an outage in one shared service into an outage across all Pods.

This lesson builds a strategy for selecting groups in a Spring application integrated with Kubernetes via DiscoveryClient, ConfigMap, Secret, and Spring Cloud LoadBalancer. Configuration Watcher is considered in its role of updating configuration; the application's own health signal still needs to reflect each instance's actual ability to serve.

After this lesson, you can:

- Distinguish overall health, health groups, and individual component health.
- Choose components for `liveness`, `readiness`, and diagnostic groups based on the intended action.
- Identify when a database, cache, discovery, or Kubernetes API should genuinely affect readiness.
- Write an indicator that checks the currently active configuration and place it in the right group.
- Predict outcomes during RBAC errors, connection loss, or failed configuration updates.

The configuration and Java examples in this lesson use **Spring Boot 3.5.x**, **Spring Cloud Kubernetes 3.3.x**, and Java 17 or newer. Your project should pick a compatible Spring Cloud release train, manage versions via the project BOM, and include `spring-boot-starter-actuator`. The database example assumes the application already has a JDBC `DataSource` so Actuator registers the `db` contributor. When using another version or a reactive application, verify the actual API and registered contributors before applying.

## 1. Start From the Action Taken When a Group Reports Failure

A health group gathers a subset of registered health contributors, aggregates their statuses, and exposes a view through its own endpoint. A group does not create database connections on its own, does not enable Spring Cloud features, and does not configure probes in Kubernetes.

With the default base path:

| Address | Question to Answer | Consumer |
| --- | --- | --- |
| `/actuator/health` | What status are contributors reporting overall? | Monitoring systems and operators |
| `/actuator/health/liveness` | Is the instance in a healthy liveness state to keep running? | Kubelet, if configured as the liveness probe |
| `/actuator/health/readiness` | Should the instance receive new requests? | Kubelet, if configured as the readiness probe |
| `/actuator/health/dependencies` | What issues are the selected dependencies experiencing? | Operators or internal monitoring |

`dependencies` is a custom group name chosen for this lesson. There is no rule forcing a custom group to become a probe.

Design example: an e-commerce application uses PostgreSQL to write orders and Redis to accelerate catalog reads. If Redis fails while direct database reads still work, putting Redis in readiness can wipe out working read capability. When PostgreSQL fails, consider which functions the application can still serve before deciding to pull the whole Pod from traffic.

**Every component added to a group must come with an explanation: does this failure warrant triggering the action of whoever reads this group?**

## 2. Separating Liveness, Readiness, and Diagnostics

### 2.1. Liveness: Avoid Using Restarts to Cure External Failures

A shared database losing connectivity is rarely fixed by restarting all application instances en masse. Therefore, the baseline choice in this lesson is to put only `livenessState` in liveness. Dependencies such as the Kubernetes API, database, Redis, message brokers, and external HTTP services are evaluated elsewhere.

Note that `livenessState` reflects the availability state managed by Spring Boot or explicitly updated by the application. It is not an automatic detector for every deadlock, business logic bug, or resource leak. HTTP checks on the serving port help catch unresponsive cases, though they also do not prove all processing flows are healthy.

### 2.2. Readiness: Evaluate the Instance's Ability to Serve

The baseline choice is to keep `readinessState`, then add only conditions truly required by the application's serving contract. A sensible addition could be that a mandatory rule set has not yet been loaded into memory, or that an instance-local dependency is unusable.

If all replicas share a dependency on one database and all pull themselves out of traffic when it fails, the system may be left with zero available backends. That may be intentional for a write-only transactional service, but unsuitable for a service that can still serve cached data or other features. Your decision should explicitly state the expected behavior when all instances become unready.

### 2.3. Diagnostics: Retain Signals to Explain Incidents

The diagnostic group can include database, disk space, discovery, and Kubernetes info if the corresponding contributors exist. This group's status may be `DOWN` while readiness remains `UP`: a secondary feature is degraded, yet the instance still qualifies to serve its committed workload.

Separating groups keeps failures visible to monitoring. Omitting Redis from readiness does not mean suppressing Redis alerts.

This split aligns with the semantics of application availability; you can read and update availability state through the official [Spring Boot ApplicationAvailability](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/availability/ApplicationAvailability.html) API.

## 3. Component Selection Matrix

The table below is a **design recommendation for the scenarios discussed in this lesson**, not a default checklist for every application.

| Component or Signal | Liveness | Readiness | Diagnostics | Considerations |
| --- | --- | --- | --- | --- |
| `livenessState` | Yes | No need to repeat | Can view via separate group | Availability signal dedicated to staying alive |
| `readinessState` | No | Yes | Can view via separate group | Preserves lifecycle-based readiness semantics |
| Database required for all requests | No | Conditional | Yes | Weigh shared failure and all-replicas-unready risk |
| Redis with working fallback | No | Usually no | Yes | Do not remove an instance that can still serve |
| Required configuration loaded and valid | No | Possibly yes | Yes | Check currently active data; avoid mandatory API calls per probe |
| Kubernetes API used only to watch changes | No | Usually no | Monitor separately | Losing control plane does not necessarily break in-flight or served requests |
| DiscoveryClient with usable instance list | No | Per data freshness policy | Yes | Verify real routing capability and bounds on stale data |
| Pod metadata provided by Spring Cloud Kubernetes | No need to add | Do not add just because it says Kubernetes | Useful | Metadata does not prove database or business flows work |
| `diskSpace` on mandatory write path | Do not include mechanically | Conditional | Yes | Restarting does not reliably free a full volume |
| Configuration Watcher running in a separate workload | No | Not directly | Monitor that workload | Watcher failure and an app running valid config are distinct states |

Before adding a component, answer four questions:

1. Does this component serve all requests or only one feature?
2. Is the failure local to this instance or shared across replicas?
3. Does the application have a fallback, preloaded data, or deferred processing?
4. Should failure stop traffic, raise an alert, or trigger a restart? Does that action actually fix the problem?

If you cannot answer yet, keep the signal in the diagnostic group first and define a concrete serving policy.

## 4. Picking the Exact Contributor ID

`include` and `exclude` lists use **IDs registered in the health registry**. Do not arbitrarily use Maven dependency names, Kubernetes Service names, or Java class names.

Common examples in the lesson's assumed environment:

| Component | ID Used in Group |
| --- | --- |
| JDBC DataSource health contributor | `db` |
| Disk space check | `diskSpace` |
| Liveness availability | `livenessState` |
| Readiness availability | `readinessState` |
| Bean explicitly named `criticalConfig` in the example below | `criticalConfig` |

`management.health.diskspace.enabled` is the toggle key for the indicator, whereas the ID placed in a group is typically `diskSpace`. Do not assume the spelling of both key types is always identical.

In a development environment or over secured management access, inspect the `components` list in the health response or query the health registry. For composite contributors, inspect their child structure as well. Record the exact IDs for the active profile; classpath or profile changes can make a contributor appear or disappear.

Spring Boot supports selecting members via `include` and `exclude`, including nested child paths of a composite. By default, configuring a non-existent member causes group membership validation to fail at startup. See syntax and behavior in [Spring Boot: Health Groups](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.health.groups).

For probes, explicitly list allowed members. For example, `include: "*"` means adding a new starter can unexpectedly pull a new health check into operational decisions. Using `exclude` on an open set carries a similar risk.

Do not set `management.endpoint.health.validate-group-membership=false` merely to hide an invalid ID error. If local runs lack a database while Kubernetes environments have one, declare groups per profile as appropriate.

## 5. Baseline Configuration for a JDBC Application

Suppose the application has `db` and `diskSpace`. The configuration below keeps probes lean, while placing those two contributors in the `dependencies` diagnostic group:

```yaml
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      show-details: never
      show-components: never
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
        dependencies:
          include: "db,diskSpace"
          show-details: when-authorized
          show-components: when-authorized
          roles: ops
```

This design exposes:

- `/actuator/health/liveness` and `/actuator/health/readiness` for the two availability groups.
- `/livez` and `/readyz` as additional paths on the main serving port.
- `/actuator/health/dependencies` for the diagnostic group.

`probes.enabled=true` ensures the example does not depend on whether the local environment is detected as Kubernetes. Additional paths are an Actuator feature; you do not need Spring Cloud Kubernetes installed just to get liveness/readiness. See [Spring Boot: Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

`show-details`, `show-components`, and `roles` control visibility of health content. They **do not create admin accounts, assign roles, or replace Spring Security access rules**. Configure HTTP security so kubelet can reach the two probe endpoints without login, and restrict the diagnostic group under your governance policy. Do not open all of Actuator just to work around a `401` on a probe.

In this example, the root endpoint may still report `DOWN` due to `db`. That does not make `/readyz` fail as long as `db` is not in readiness. Therefore, do not swap `/readyz` for `/actuator/health` in the manifest without re-evaluating membership.

## 6. When Should You Add the Database to Readiness?

Consider `order-writer`, a service that only accepts database writes, has no queueing mechanism, and provides no useful capability when storage is unreachable. The development team intentionally wants instances to stop receiving new requests when the database is unusable.

In that design, replace the readiness member list with:

```properties
management.endpoint.health.group.readiness.include=readinessState,db
```

The line above replaces the value for the same key from the previous example. Do not define two different values for the same key and rely implicitly on configuration load order.

Before applying this, settle the following conditions:

- If the shared database fails, accept the possibility that all replicas become unready.
- Clients or gateways behave properly when no healthy backend remains.
- The database health check has a finite timeout; check overhead does not exhaust the connection pool.
- The probe recovers once the database comes back without requiring an application restart.
- Acquiring a database connection is not treated as proof that all business transactions succeed.

For an application that combines cached reads, an order-status page, and new order writes, pulling the whole Pod when writes fail sacrifices working capabilities. Alternatives include basing readiness on minimum serving capability, returning controlled errors for write operations, or splitting workloads with different serving contracts.

This is a service-contract decision. There is no universal rule that every JDBC application must add `db` to readiness.

## 7. Putting Spring Cloud Kubernetes in Its Proper Role

### 7.1. Pod Health Does Not Replace Business Flow Health

Spring Cloud Kubernetes provides a contributor reporting Pod and runtime environment information, such as namespace, service account, node, and Pod address. When you do not need this contributor, disable it with:

```properties
management.health.kubernetes.enabled=false
```

Information scope and configuration keys are described in [Spring Cloud Kubernetes 3.3: Pod Health Indicator](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/pod-health-indicator.html).

In this lesson's design, that contributor helps identify which instance is failing. Do not infer that it verifies read access to every ConfigMap/Secret, database connectivity, or downstream calls through LoadBalancer. Nor should Pod metadata fields be used to prove every container in the Pod is healthy.

Only add this contributor to a group after confirming its actual ID and status semantics in your client/version. If you disable the contributor, remove it from any group that explicitly lists that ID.

### 7.2. Discovery and LoadBalancer: Check What You Actually Need to Know

A health check asking whether DiscoveryClient works does not guarantee calls to `inventory-service` will succeed. Conversely, a brief loss of Kubernetes API connectivity does not necessarily break calls already using a loaded instance list.

Suppose `order-api` calls `inventory-service` via Spring Cloud LoadBalancer. When choosing readiness checks, distinguish:

- Zero valid instances for a mandatory downstream service.
- Instances exist, yet all connections to them fail.
- Discovery updates fail, while existing data still satisfies the freshness policy.
- Discovery fails for a service not used by the current request.

Do not blindly write `include: loadBalancer` assuming such a contributor exists out of the box. Configure only real IDs or an application-provided business indicator. Also avoid health checks that chain across an entire microservice call tree: a failure at the leaf can freeze traffic across multiple upstream tiers at once.

Spring Cloud Commons includes a DiscoveryClient-based health indicator. Per its documentation, it may call `getServices()`; `spring.cloud.discovery.client.health-indicator.use-services-query=false` switches to `probe()`. This changes the query pattern, though actual check depth still depends on the client implementation. See [Spring Cloud Commons: Health Indicators](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html#_health_indicators).

### 7.3. RBAC: A Permission Error Needs a Clear Blast Radius

Suppose a service account lacks permissions to read a ConfigMap via the API. Separate two phases:

1. **Startup:** if mandatory configuration has never been loaded, the instance is not qualified to serve. It may fail startup or hold readiness unready, depending on your config-loading policy.
2. **Steady state:** if the application still holds valid configuration and is permitted to continue using it, a refresh failure is an alerting signal; do not automatically turn it into a liveness failure.

Once stale data exceeds its allowed lifetime, readiness can transition to unavailable under an explicit policy. Status should reflect the active data and its safety bounds.

Investigate `403` errors by exact namespace, service account, resource, and operation needed by the client. Do not grant `cluster-admin` just to make a health check turn green. Kubelet calling HTTP on a Pod is also distinct from the Pod service account's RBAC permissions to read Kubernetes resources.

### 7.4. ConfigMap, Secret, and Configuration Watcher

With ConfigMap or Secret, the useful readiness question is: **does the application currently hold a valid configuration set to process requests?** This differs from whether the API server just answered a read request.

Configuration Watcher runs in a separate workload and can fail while applications continue serving with valid configuration. Monitor the watcher process, notification delivery results, and applied configuration versions to detect stalled updates. Do not treat the mere existence of a watcher as proof that every instance applied the new version.

You do not need discovery, a watcher, or API-based Secret reads if the application only needs Kubernetes Service DNS and mounted config files. Picking Spring Cloud Kubernetes features strictly by deployment need reduces both failure surface and the number of health checks you have to interpret.

## 8. Example Indicator Checking Active Configuration

Suppose the application requires a valid set of business rules before accepting traffic. Use a local indicator to record the outcome after configuration loading, validation, and application complete.

The example below explicitly names the bean `criticalConfig`, so groups reference that exact ID:

```java
package example.health;

import java.util.concurrent.atomic.AtomicReference;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("criticalConfig")
public final class CriticalConfigHealthIndicator implements HealthIndicator {

    private record Snapshot(boolean usable, String reasonCode) {
    }

    private final AtomicReference<Snapshot> snapshot =
            new AtomicReference<>(new Snapshot(false, "NOT_LOADED"));

    public void markApplied() {
        snapshot.set(new Snapshot(true, "APPLIED"));
    }

    public void markUnavailable() {
        snapshot.set(new Snapshot(false, "NO_USABLE_CONFIG"));
    }

    @Override
    public Health health() {
        Snapshot current = snapshot.get();
        if (current.usable()) {
            return Health.up().build();
        }
        return Health.outOfService()
                .withDetail("reasonCode", current.reasonCode())
                .build();
    }
}
```

This is a complete indicator class, yet **it does not include the pipeline that loads and applies configuration**. Your application's configuration loader must inject this bean and invoke the appropriate method:

- Call `markApplied()` only after validation succeeds and the new configuration has been put into active use.
- If an update fails while the previous version remains valid by policy, retain the previous version and keep the usable state; report the update failure via separate logs/metrics.
- Call `markUnavailable()` if no valid configuration exists or the active version has exceeded its allowed lifetime. A transient refresh error does not automatically equate to this state.
- If freshness is required, add the last successful apply timestamp and expiration check logic. The minimal example above does not check configuration age.

The reload mechanism must keep applied data and the usable signal ordered consistently, especially when concurrent reloads are possible. The indicator only reads a tiny snapshot; it does not fetch a ConfigMap or Secret on every kubelet health poll.

Include this component by replacing the readiness value with:

```properties
management.endpoint.health.group.readiness.include=readinessState,criticalConfig
```

Thus, Spring Boot reporting lifecycle readiness is not enough if mandatory configuration is not yet usable. If the earlier design also requires the database, the list becomes `readinessState,criticalConfig,db` after accepting the consequences of database checks.

The `HealthIndicator.health()` contract returning a `Health` object is documented at [Spring Boot: HealthIndicator API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/health/HealthIndicator.html). Using `OUT_OF_SERVICE` in the example expresses that the instance is currently ineligible to serve without implying it needs to be restarted.

Do not log Secret values, connection strings containing passwords, or configuration contents in health details. A fixed reason code like `NOT_LOADED` is usually sufficient for a probe signal; deep diagnostics belong on an appropriate administrative channel.

## 9. Binding the Right Groups to Kubernetes Probes

The snippet below is a **container configuration fragment** inside a Deployment, not a complete manifest. It uses the main serving port and the two additional paths enabled in the Spring Boot configuration:

```yaml
ports:
  - name: http
    containerPort: 8080

startupProbe:
  httpGet:
    path: /livez
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36

livenessProbe:
  httpGet:
    path: /livez
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 2
```

In this design, the startup probe allows roughly 180 seconds to reach success; that is an approximate startup budget derived from period and failure count, not an exact timer guarantee. Base thresholds on actual application startup times.

Per Kubernetes behavior, the startup probe holds off liveness/readiness until startup succeeds; enough liveness failures restart the container; readiness failures mark the container unready and affect the Pod's Ready condition. Readiness does not trigger restarts by itself. See [Kubernetes: Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

The startup probe targets `/livez`, so it does not verify that business configuration has finished loading. Once startup succeeds, readiness containing `criticalConfig` still blocks traffic if configuration is not yet valid. This fits when you want the process to keep waiting for configuration rather than crash-looping.

These thresholds are an illustrative starting point. If a dependency check takes three seconds while `timeoutSeconds` is two, kubelet can treat the probe as failed before the application responds. Set real timeouts on HTTP clients, drivers, and connection pools; slow-health log thresholds do not replace those timeouts.

If using a dedicated `management.server.port`, prefer keeping probe paths on the application port to observe whether the main serving listener accepts connections. An administrative port that still responds does not prove the business port is accepting requests.

## 10. Group Status and HTTP Codes Must Serve the Same Policy

Kubelet HTTP probes decide based on HTTP status codes, not by parsing the JSON `status` string for domain semantics. For standard Actuator configuration:

| Health Status | Default HTTP Code |
| --- | --- |
| `UP` | `200` |
| `DOWN` | `503` |
| `OUT_OF_SERVICE` | `503` |
| `UNKNOWN` | `200` unless custom-mapped |

Do not return `UNKNOWN` when the intent is to pull an instance from traffic. Likewise, do not invent a custom status like `STALE` assuming kubelet will treat it as an error.

If you introduce custom statuses, define both aggregation order and HTTP mapping. When declaring custom HTTP mappings, preserve desired mappings for `DOWN` and `OUT_OF_SERVICE`; do not add a new status while accidentally dropping existing error mappings. Relevant properties can be checked in [Spring Boot: Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

In the `criticalConfig` example, using `OUT_OF_SERVICE` avoids needing a new status. When readiness fails, you may observe this minimal response with HTTP `503`:

```json
{"status":"OUT_OF_SERVICE"}
```

This is the expected outcome by design, not evidence that the application must restart. Operational meaning depends on which probe reads that endpoint.

## 11. Verifying Choices with Controlled Failure Scenarios

Suppose the final configuration in a test environment is:

```text
liveness     = livenessState
readiness    = readinessState,criticalConfig
dependencies = db,diskSpace
```

The application uses Redis with a fallback, the database is monitored via the diagnostic group, and the serving contract allows continuing to accept requests that remain servable when the database fails. Those are the assumptions of this scenario; do not apply them to the write-only `order-writer`.

Use the following verification cases in the test environment:

| Scenario | Expected Outcome Under This Design | What to Verify |
| --- | --- | --- |
| Mandatory config not yet loaded | `/readyz` returns `503`; `/livez` may already be `200` | No new business traffic arrives; process retains a chance to load config |
| Valid config applied successfully | Readiness turns `200` once all other members are ready | Pod becomes ready after probe success threshold |
| Redis fails, fallback works | Both probes retain state per their selected members | Cache error still emits metrics/alerts; real requests still succeed |
| Database fails | `dependencies` group reports failure; readiness does not flip solely for that failure | Per-API behavior matches the published contract |
| Kubernetes API temporarily unreachable, old config still valid | No restart solely due to API error | Discovery/refresh error logs/metrics exist; stale-data bounds are respected |
| Config update has invalid data, old version still usable | Keep old version and stay ready | New version is not reported as successfully applied |
| Active config is no longer permitted | `criticalConfig` reports `OUT_OF_SERVICE`, readiness fails | Loader/monitor called `markUnavailable()` per policy |
| Health group uses a non-existent ID | Startup blocked by default membership validation | Fix ID or profile instead of arbitrarily disabling validation |

To observe HTTP responses of a single instance in the test environment, port-forward directly to the Pod:

```powershell
# Replace POD_NAME with the actual Pod in the demo namespace.
kubectl -n demo port-forward pod/POD_NAME 18080:8080

# Run the following commands in another terminal.
curl.exe -i http://localhost:18080/livez
curl.exe -i http://localhost:18080/readyz
curl.exe -i http://localhost:18080/actuator/health/dependencies

kubectl -n demo get pods -w
kubectl -n demo describe pod POD_NAME
```

Accessing the `dependencies` group must respect application security; supply administrative credentials via the provisioned mechanism if required. Port-forwarding does not bypass Spring Security. Port-forwarding also does not replicate kubelet's network path completely, so inspect probe events and Pod conditions rather than relying solely on `curl`.

Record HTTP status codes, failing components, Ready transitions, and restart counts. Do not draw conclusions solely from a green root endpoint or a `Running` Pod phase.

## 12. Common Design Mistakes

| Practice | Possible Consequence | Adjustment |
| --- | --- | --- |
| Using `/actuator/health` for both liveness and readiness | Failure of a non-critical dependency triggers restarts and stops traffic | Split groups by operational action |
| Putting every indicator into liveness | Cascading restarts when a shared dependency fails | Keep liveness local and meaningful for restarts |
| Removing `readinessState` when adding custom checks | Loss of Spring Boot lifecycle availability signals in the group | Keep `readinessState` and append custom conditions |
| Checking only Pod metadata | Kubernetes details appear while business flows remain broken | Pick signals based on the serving contract |
| Reading Secrets via API on every probe | Extra query load, API server dependency, and RBAC exposure | Check valid active config; monitor refresh separately |
| Having an indicator call all downstream services | Higher latency and multi-tier cascading failures | Bound checks and avoid recursive check chains |
| Disabling a contributor without updating `include` | Membership validation failure or stale group config | Update groups alongside classpath/profile changes |
| Treating `roles: ops` as complete HTTP security | Endpoints may remain unintentionally exposed | Configure access control, network rules, and visibility separately |
| Lowering `failureThreshold` expecting faster detection | Probes become noise-sensitive and flap Pod state | Measure latency and choose timeouts/thresholds by SLO |

A solid health group configuration must answer three things: which members decide the outcome, which failure triggers which action, and how the application recovers once the root cause clears. With Spring Cloud Kubernetes, keep clear boundaries between instance health, Kubernetes data-refresh health, and business dependency health.
