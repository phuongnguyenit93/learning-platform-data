# Distinguishing a Running Application from Successfully Loaded Configuration

## 1. A Running Process Is Not Necessarily Ready to Serve

In a Spring Cloud Config system, a Spring Boot application can start up successfully at the JVM level without having enough configuration to handle business logic. Conversely, an application that has loaded and validated configuration can continue serving with its current configuration even if the Config Server temporarily loses connectivity.

Therefore, separate three distinct questions:

1. **Liveness**: is the process alive and able to continue operating?
2. **Configuration state**: has the application loaded the required configuration and validated its values?
3. **Readiness**: is the instance eligible to receive traffic at this moment?

These three states are related but not synonymous. Using a single health check to answer all three questions can trigger mass restarts during a Config Server outage or allow an under-configured instance into the load balancer.

## 2. Liveness, Readiness, and Startup Probes

Spring Boot Actuator provides health groups for Kubernetes:

| State/Probe | Question | Platform Action |
|---|---|---|
| Liveness | Is the application still running and making progress? | On repeated failure, the platform may restart the container. |
| Readiness | Can the application safely accept and process traffic? | On failure, the Pod is removed from Service endpoints until ready. |
| Startup | Has the application finished initial startup? | While the startup probe has not succeeded, liveness/readiness are not yet used to restart the container or route traffic. |

Liveness should reflect internal process health: whether the event loop/thread pool is active and the application is not deadlocked or stuck. It should not directly depend on Config Server, Consul, databases, brokers, or external services.

Readiness reflects serving capability. If the application requires valid `orders.max-items` and `orders.timeout` before handling requests, readiness should remain unready until that configuration is loaded and passes validation.

The startup probe is for slow-starting applications—for example, those that must load remote configuration, populate initial caches, or initialize resources. It prevents Kubernetes from prematurely failing liveness during the permitted startup window.

## 3. Why Not Include Config Server in Liveness?

Suppose 30 `order-service` instances are running. Config Server loses connectivity for 20 seconds, while the instances still hold valid configuration in the Spring `Environment` and can still reach the database.

If liveness calls Config Server to check:

1. Config Server loses connectivity.
2. Liveness fails across all 30 instances simultaneously.
3. Kubernetes restarts the containers.
4. All new instances bootstrap together and call Config Server.
5. The newly recovered Config Server gets hit by another massive wave of requests.

The health check turns a brief dependency outage into a restart storm. When Config Server recovers, the restarts triggered by liveness can continue overloading the system.

For liveness, check only conditions the process can recover from via a restart. If Config Server or Consul is temporarily unavailable while the application still holds valid configuration, restarting the process usually does not fix the root cause.

## 4. What Does Successfully Loaded Configuration Mean?

Do not check only a boolean flag such as `configLoaded=true`. Configuration state should capture at least:

- Whether the configuration source was reached or a fallback source was selected.
- Required properties exist.
- Data types and value ranges passed validation.
- The application is using the expected application name, profile, and label/revision.
- Timestamp of the latest successful load.
- Whether the latest refresh succeeded or failed.
- If using fallback/last-known-good, which mode the application is in and whether the snapshot is still permitted for use.

Example of a safe observable status snapshot:

```json
{
  "loaded": true,
  "valid": true,
  "source": "spring-cloud-config",
  "application": "order-service",
  "profiles": ["prod"],
  "label": "release-2026-11",
  "revision": "8b4c1f2",
  "loadedAt": "2026-11-27T09:30:00Z",
  "lastRefresh": "SUCCESS",
  "mode": "REMOTE"
}
```

This is status metadata, not property content. Never include passwords, tokens, private keys, or sensitive configuration values in the health response.

## 5. Required vs. Optional Config Data Imports

With Spring Boot Config Data, a Config Client can declare a Config Server source using `spring.config.import`.

### Required Source

```yaml
spring:
  config:
    import: "configserver:https://config.internal"
```

When a required import cannot be processed, startup can fail. This is the right choice when missing central configuration prevents the application from operating safely.

If the application does not finish starting, the Actuator server may not have opened its HTTP port yet for Kubernetes to call the health endpoint. A startup probe cannot make a required Config Data import succeed while Config Server remains unavailable.

### Optional Source

```yaml
spring:
  config:
    import: "optional:configserver:https://config.internal"
```

`optional:` lets the application continue processing other configuration sources when Config Server is unavailable according to Config Data rules. By itself, it does not prove the application has all required properties to run.

If the application needs `orders.max-items` but it is missing from local files or other sources, an optional import may delay missing-config detection until binding/validation or business execution. Therefore, validate required properties before readiness transitions to `UP`.

## 6. Validation Distinguishes "Downloaded" from "Usable"

A successful Config Server response does not guarantee the values are suitable for the application. YAML can be syntactically valid yet miss a key; a numeric value can be out of range; the endpoint can return the wrong profile or label.

Use `@ConfigurationProperties` with Jakarta Bean Validation to check configuration during binding:

```java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.time.Duration;

@Validated
@ConfigurationProperties(prefix = "orders")
public record OrdersProperties(
        @NotNull Duration requestTimeout,
        @Min(1) int maxItemsPerRequest) {
}
```

If `orders.request-timeout` is missing or `orders.max-items-per-request` is less than 1, binding/validation must report an error per application configuration. Properties can be registered via `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`.

Validation should focus on values affecting request serving: endpoints, timeouts, limits, modes, schema names, or feature policies. Avoid validating by printing the entire Environment, which risks leaking secrets.

## 7. Tracking Configuration State with a Custom Health Indicator

Spring Boot lets you create a custom `HealthIndicator`. For remote configuration, the indicator should read the **local snapshot state** updated by the loading/validation component, rather than calling Config Server every time Kubernetes polls readiness.

Example structure:

```java
import java.time.Instant;

public record ConfigSnapshot(
        boolean loaded,
        boolean valid,
        String revision,
        Instant loadedAt,
        String mode,
        String reasonCode) {
}
```

Health indicator:

```java
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("configuration")
public class ConfigurationHealthIndicator implements HealthIndicator {

    private final ConfigState configState;

    public ConfigurationHealthIndicator(ConfigState configState) {
        this.configState = configState;
    }

    @Override
    public Health health() {
        ConfigSnapshot snapshot = configState.current();

        if (snapshot == null || !snapshot.loaded() || !snapshot.valid()) {
            return Health.down()
                    .withDetail("reason", snapshot == null
                            ? "not-loaded" : snapshot.reasonCode())
                    .build();
        }

        return Health.up()
                .withDetail("mode", snapshot.mode())
                .withDetail("revision", snapshot.revision())
                .withDetail("loadedAt", snapshot.loadedAt())
                .build();
    }
}
```

`ConfigState` is an application-managed component storing the latest snapshot after loading and validation complete. The illustration assumes `current()` returns a thread-safe snapshot across concurrent readers; an `AtomicReference<ConfigSnapshot>` can be used for atomic snapshot updates.

Do not place URLs with credentials, tokens, passwords, exception messages containing response bodies, or property values into `Health` details. Return only approved public metadata.

## 8. Adding Configuration State to the Readiness Group

Example enabling health probes and adding the `configuration` health indicator to readiness:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      group:
        readiness:
          include: readinessState,configuration
```

When probes are enabled, Spring Boot exposes the `liveness` and `readiness` groups. With `add-additional-paths: true`, `/livez` and `/readyz` can be exposed on the main application HTTP port, which is convenient for Kubernetes probes without routing through a separate management port.

In the example, default liveness relies solely on process liveness state. The readiness group includes Spring Boot's readiness state and the configuration health indicator. If the configuration indicator returns `DOWN`, the readiness group is not `UP`, so the instance receives no traffic.

Do not blindly add the `configServer` health indicator to readiness. If Config Server loses connectivity after the application has already loaded valid configuration, readiness does not necessarily need to drop. Add a dependency to readiness only if the instance genuinely cannot serve requests when that dependency is unavailable.

## 9. Configuration State Should Have Multiple Levels

In production, a binary state may not suffice. You can model states such as:

| State | Meaning | Suggested Readiness |
|---|---|---|
| `NOT_LOADED` | Configuration source has not been loaded or bootstrap is incomplete. | `DOWN` |
| `VALIDATING` | Checking required properties and value ranges. | `DOWN` |
| `READY_REMOTE` | Current remote configuration loaded and validated. | `UP` |
| `READY_FALLBACK` | Using permitted local/last-known-good configuration. | `UP` or `DEGRADED` per policy |
| `REFRESH_FAILED_USING_OLD` | Latest refresh failed, but the previous snapshot remains valid. | Can stay `UP` while alerting |
| `INVALID_NEW_CONFIG` | New configuration failed validation. | Keep old snapshot if rollbackable; never apply invalid snapshot |
| `STALE_EXPIRED` | Old snapshot exceeded the maximum age permitted by policy. | `DOWN` or `OUT_OF_SERVICE` |

Readiness is a business/operational decision. For example, a catalog read service may continue with a stale configuration snapshot for 15 minutes; a service handling access control or credential rotation may need to stop accepting traffic immediately when the new policy cannot be confirmed.

Define clear freshness policies per configuration group. Do not apply a single staleness threshold across timeouts, feature flags, authorization policies, and secrets.

## 10. Config Server Down After Startup Does Not Mean Config Client Is Unready

Suppose `order-service` has:

- Fetched configuration from `main` or a release tag.
- Successfully bound `OrdersProperties`.
- Created the required beans.
- Connected to the database and dependencies needed to serve requests.

Then Config Server loses connectivity. The application can still process requests using the `Environment` already loaded in memory. If readiness is defined as "Config Server must respond immediately at all times," all instances could be pulled from traffic even though they are functioning properly.

An appropriate policy is typically:

- Readiness depends on whether a current configuration snapshot exists and remains valid.
- Track Config Server connectivity and the age of the last successful refresh separately.
- If the snapshot exceeds the freshness limit or a mandatory security change has not been applied, transition readiness down per policy.
- When Config Server recovers, refresh in a controlled manner and verify the new values.

This separates "ability to serve using loaded configuration" from "ability to fetch new configuration right now." Both indicators matter, but they drive different decisions.

## 11. Distinguishing Config Server Health from Config Client Readiness

The two endpoints belong to two different processes:

| Endpoint | Question Answered |
|---|---|
| Config Server `/actuator/health` | Is the server running and are the components checked by its health indicators healthy? |
| Config Client `/actuator/health/liveness` | Is the client process still alive? |
| Config Client `/actuator/health/readiness` | Is the client instance eligible to receive traffic? |
| Config Client custom `configuration` indicator | Has local configuration been loaded and validated successfully? |

Config Server health `UP` does not prove a client received the right application/profile/label. Likewise, Config Server health `DOWN` does not necessarily mean clients with previously loaded configuration must stop serving immediately.

For Config Server using a Git backend, repository health checks can be configured separately. However, repository checks may also generate requests or rely on cache. Distinguish server health, Git backend health, and the config snapshot state inside each client.

## 12. Verifying Revision, Profile, and Configuration Source

A client can load successfully yet receive the wrong profile or label. For instance, a production app accidentally activates `dev`, or the label points to an old tag.

Record the following metadata after each load:

- `spring.application.name`.
- List of active profiles.
- Config Server URI/cluster identifier, without credentials.
- Requested label/branch/tag.
- Returned revision/commit SHA if available.
- Timestamp of successful load and latest refresh.
- Mode `REMOTE`, `LOCAL_FALLBACK`, or `LAST_KNOWN_GOOD`.
- Validation result and count of checked required properties.

A Config Server Environment response may contain `name`, `profiles`, `label`, `version`, `state`, and `propertySources`. Applications can use platform-provided revision/label metadata to expose status, but should not log full property sources.

## 13. Configuring Kubernetes Probes

Example Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      containers:
        - name: app
          image: example/order-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
```

The numbers are examples for an application with relatively long startup. `failureThreshold × periodSeconds` determines how long a probe can fail before Kubernetes takes the corresponding action; account for timeouts and actual initialization duration.

If the application cannot open its web server until a required Config Data import succeeds, the startup probe cannot reach the endpoint during that time. In that case, configure retries/deadlines on the Config Client and an appropriate container startup budget. Probes do not replace retry policies.

## 14. Handling Refresh Failures After the Application Is Ready

When Config Server has a new revision but a client refresh fails, avoid equating a refresh error with a dead process.

A safe workflow:

1. Keep the active configuration snapshot if it remains valid and within its allowed lifetime.
2. Record `lastRefresh=FAILED`, timestamp, active revision, and a secret-scrubbed error code.
3. Trigger an alert if the freshness policy window is exceeded.
4. Retry refresh with bounds, backoff, and jitter; avoid continuous broadcasts.
5. When loading new configuration, validate it before replacing the active snapshot.
6. Switch to the new revision only after validation succeeds and beans/resources can apply it safely.
7. If refresh fails or the new configuration is invalid, continue with the old snapshot within policy limits or drop readiness.

Do not assume every framework refresh mechanism provides a global transaction or automatic rollback for every bean. For applications requiring strong guarantees, design explicit validation and configuration transition steps; some changes still require a restart/rollout.

## 15. Preventing Health Endpoints from Exposing Configuration

Actuator `env`, `configprops`, and health details can leak property sources, internal endpoints, or sensitive configuration if exposed improperly.

Recommendations:

- Expose only `health`, `info`, and genuinely needed endpoints.
- Do not expose `env` or `configprops` publicly.
- Use `show-details: when-authorized` if health details are needed.
- Return approved revision, profile, and timestamp metadata; do not return property values.
- Protect management endpoints with authentication/authorization and network policies.
- Do not log Config Server responses or the full Spring `Environment`.

Example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: when-authorized
```

## 16. Common Pitfalls

| Symptom | Cause | Remediation |
|---|---|---|
| Process is alive but incoming requests fail due to missing properties | Liveness checks only the JVM; required configuration was not checked. | Add binding/validation and a configuration health indicator to readiness. |
| Mass pod restarts when Config Server goes down | Liveness calls Config Server or external dependencies. | Use liveness only for internal state; monitor config availability separately. |
| Optional import lets app start, yet readiness is UP despite missing properties | Missing validation/config state indicator. | Mark unready until required properties are valid. |
| Config Server health UP while client uses wrong profile | Server health does not verify a specific client's request. | Check application/profile/label/revision in client metadata. |
| Config Server down while old instances keep serving | Instances hold an in-memory snapshot. | Can be valid; enforce freshness policy and track last successful load. |
| Refresh failure immediately drops readiness DOWN | Health is tied directly to the current Config Server connection attempt. | Base readiness on the active snapshot and stale policy; separate refresh health from serving readiness. |
| Readiness UP even though new config is invalid | Health indicator checks only loaded state, not validation. | Validate before marking a snapshot valid. |
| Health endpoint leaks configuration contents | Overly broad exposure of `env`, `configprops`, or health details. | Restrict endpoints and sanitize metadata. |
| Startup probe does not help app start | Required Config Data import fails before the web server opens its port. | Configure retry/deadlines or deliberate fallback; probes cannot fix bootstrap failures. |

## 17. Production Observability Checklist

- [ ] Liveness does not depend directly on Config Server, Consul, databases, or brokers.
- [ ] Startup probe has a time budget compatible with bootstrap/retries.
- [ ] Readiness transitions to UP only after required configuration binds and validates.
- [ ] Optional imports have explicit fallbacks and validation for required properties.
- [ ] Configuration state records source, profile, label/revision, and load timestamp.
- [ ] Config Server availability and client config readiness are measured separately.
- [ ] Refresh failures do not automatically restart processes while the old snapshot remains valid.
- [ ] Separate freshness policies exist for standard config, security policies, and secrets.
- [ ] New configuration is validated before being applied to beans/resources.
- [ ] Health endpoints return no secrets or property values.
- [ ] Alerts exist for missing config, invalid config, stale snapshots, refresh failures, and wrong revisions.
- [ ] Drills are conducted for Config Server unavailability both at startup and post-startup.

## 18. Hands-On Lab

### Step 1: Create an Application with Required Configuration

Declare `OrdersProperties` with `requestTimeout` and `maxItemsPerRequest`, and enable validation. Run the application when Config Server is healthy and when one property is missing.

**Expected result:** confirm the application does not mark configuration valid if a required key is missing.

### Step 2: Compare Required and Optional Imports

Stop Config Server, then run with `configserver:` and `optional:configserver:` in turn. Observe startup behavior and verify that `optional:` does not automatically supply missing values.

**Expected result:** distinguish import policy from config validation.

### Step 3: Add a Configuration Health Indicator

Create `ConfigState` storing `loaded`, `valid`, `revision`, `loadedAt`, and `mode`. Create a `HealthIndicator` that reads the local snapshot without calling Config Server on every probe.

**Expected result:** readiness reflects loaded and validated configuration.

### Step 4: Configure Health Groups

Enable Actuator probes, add `configuration` to readiness, and keep liveness based solely on `livenessState`. Call `/actuator/health/liveness` and `/actuator/health/readiness`.

**Expected result:** when configuration is missing, readiness is DOWN while liveness remains UP.

### Step 5: Simulate a Post-Startup Outage

Start with valid configuration, then stop Config Server. Verify the instance keeps serving with its current snapshot and track the refresh failure separately.

**Expected result:** avoid restarting instances merely because Config Server is temporarily unavailable.

### Step 6: Simulate Invalid New Configuration

Push a revision with a value outside the validation range. Trigger a refresh and verify the application does not mark the new snapshot valid; check the policy to retain the old snapshot or drop readiness.

**Expected result:** distinguish successful download from valid and safely applied configuration.

### Step 7: Test Kubernetes Probes

Deploy startup/readiness/liveness probes in a lab cluster. Temporarily pause Config Server and observe whether Pods suffer mass restarts or only lose readiness according to policy.

**Expected result:** probes are used for their intended purposes without causing a restart storm.

## 19. Self-Check

1. What question distinguishes liveness from readiness?
2. Why should Config Server not be called inside a liveness probe?
3. Under what circumstances can a running process be unready to receive traffic?
4. How does `configserver:` differ from `optional:configserver:`?
5. Why does an optional import not guarantee complete configuration?
6. What errors does `@ConfigurationProperties` validation help detect?
7. Which state should a configuration health indicator read, and why should it avoid calling the remote server on every probe?
8. When Config Server goes down after startup, when can an instance remain readiness UP?
9. When must stale configuration cause readiness to go DOWN?
10. How does Config Server health differ from Config Client readiness?
11. Why can a startup probe not fix a required Config Data import failure occurring before the HTTP server opens its port?
12. Which metadata should be tracked to confirm the right application/profile/label/revision?
13. How should refresh failures be handled without restarting all instances at once?
14. Why should health endpoints not return property values or secrets?

Upon completing this lab, you will be able to separate process liveness, configuration load/validation status, and traffic readiness; design a health indicator reflecting the actual configuration snapshot; and prevent restart storms when Config Server is temporarily unavailable.

## References

- [Spring Boot – Actuator: Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes): liveness, readiness, startup, and health groups.
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): Config Data imports and external configuration sources.
- [Spring Boot – Configuration Metadata and Validation](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.validation): binding and validating `@ConfigurationProperties`.
- [Spring Cloud Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html): Config Data imports, fail-fast, and client configuration.
- [Kubernetes – Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): kubelet behavior on probe success and failure.
