# Dynamically Updating Logging Configuration and Rate Limits

In Spring Boot operations, certain parameters need to change while an application is running. An operations team may temporarily raise a log level to `DEBUG` to investigate an issue, then revert it to `INFO`. A service may also need to lower or raise request limits according to live traffic without rebuilding the image.

Spring Cloud Config provides centralized configuration; Spring Cloud Context supports refreshing the Environment and beans with compatible lifecycles. Spring Boot Actuator provides an endpoint to manage log levels directly. Combining these mechanisms properly enables controlled configuration changes, while requiring clarity on which state is refreshed, which state is reset, and how to confirm every instance has applied the new values.

This article uses two running examples: changing the log level of the `com.example.orders` package and changing the request limit of `orders-service`. The examples assume Spring Boot 3.x, a compatible Spring Cloud release train, and Java 17 or higher.

## 1. Distinguishing Configuration Refresh from Runtime Operations

Not all runtime changes go through the same mechanism.

| Requirement | Appropriate mechanism | Effect |
| --- | --- | --- |
| Re-fetch configuration from Config Server | `POST /actuator/refresh` | Refreshes a single client's Environment |
| Broadcast refresh to multiple instances | Spring Cloud Bus, typically via `/actuator/busrefresh` | Broadcasts an event so clients refresh together |
| Change log level immediately | Actuator `loggers` endpoint | Updates the logger in the instance's LoggingSystem |
| Refresh beans holding configuration | `@RefreshScope` or rebinding mechanism | Recreates target bean or updates properties |
| Change state external to the application | API of the corresponding system | Updates actual resources, e.g., gateway or distributed rate limiter |

Refresh does not automatically refresh all state in the JVM. The Environment may already have received the new value while a singleton still holds a stale copy of the configuration. Conversely, changing a logger directly takes immediate effect but does not modify the source configuration file in Git.

Therefore, clarify which changes are long-term desired configuration, which are temporary diagnostic actions, and which components must be recreated or updated.

## 2. Placing Logging and Rate Limit Configuration in Config Server

Example `orders-service-prod.yml` file in the Git repository:

```yaml
logging:
  level:
    root: INFO
    com.example.orders: INFO
    com.example.orders.client: WARN

api:
  rate-limit:
    capacity: 100
    refill-period: 1m
```

Meaning:

- The application-wide logger starts at `INFO`.
- The `com.example.orders` package logs at `INFO`.
- The client package is restricted to `WARN`.
- The request limiter has a capacity of 100 tokens and refills over one minute.

Property names and structure can follow the project's internal conventions. What matters is that values have a clearly managed source, are reviewed, and are bound to the appropriate application/profile/label.

The Config Client declares its Config Server connection:

```yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
```

When deploying in containers, the Config Server address must be a hostname reachable by the client on the deployment network; do not use `localhost` unless the server is genuinely in the same network namespace.

After modifying the configuration file, commit to Git and confirm the Config Server returns the right revision. Committing only updates the source; running clients still need a refresh or Bus event.

## 3. Changing Log Levels via the Actuator Loggers Endpoint

Spring Boot Actuator provides the `loggers` endpoint to read and change the log level of a running logger. This endpoint acts directly on the instance's LoggingSystem.

The Actuator dependency is required:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Expose the endpoint in the client configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,loggers,refresh
```

By default, do not expose all Actuator endpoints. Open only the necessary endpoints and protect them with Spring Security, a management network, or an internal gateway.

Read the current log level:

```bash
curl http://localhost:8080/actuator/loggers/com.example.orders
```

Switch the package to `DEBUG`:

```bash
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"configuredLevel":"DEBUG"}' \
  http://localhost:8080/actuator/loggers/com.example.orders
```

You can change a more specific logger to avoid generating excessive logs:

```bash
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"configuredLevel":"TRACE"}' \
  http://localhost:8080/actuator/loggers/com.example.orders.repository
```

When the investigation ends, restore inheritance from the parent configuration by sending `null`:

```bash
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"configuredLevel":null}' \
  http://localhost:8080/actuator/loggers/com.example.orders
```

The GET endpoint returns fields such as `configuredLevel` and `effectiveLevel`. `configuredLevel` is the level explicitly set for the logger; `effectiveLevel` is the actual level after accounting for logger inheritance.

Changing log levels directly via Actuator is very useful when investigating a specific instance. However, this is a runtime change on the instance and is not written back to Git. When the application restarts, the value may revert to the startup configuration.

## 4. Changing Log Levels via Config Server and Refresh

If you want the log level to be reviewable and uniformly applied configuration, update `logging.level` in Git:

```yaml
# orders-service-prod.yml
logging:
  level:
    com.example.orders: DEBUG
    com.example.orders.client: INFO
```

Then:

1. Review and commit the change.
2. Confirm the Config Server returns the new values for the right application/profile/label.
3. Call refresh on the client or broadcast a Bus event.
4. Check the logger via `GET /actuator/loggers/{logger-name}`.
5. After finishing the investigation, commit the restored log level and refresh again.

Spring Cloud Context has a mechanism that listens to `EnvironmentChangeEvent` to update log levels from `logging.level.*` properties via `LoggingRebinder`. As a result, log level changes from the Environment can be applied after refresh without restarting the whole application. Verify behavior on your actual release train and confirm via the `loggers` endpoint, since logger backends, custom configurations, or configuration loading styles can affect the outcome.

You can use Actuator `loggers` for a temporary operation while keeping Git/Config Server as the long-term desired source. If using both, establish clear rules so the next refresh does not unexpectedly overwrite an ongoing investigation or leave overly verbose logging enabled.

Do not leave `DEBUG` or `TRACE` enabled broadly for extended periods. Logs may contain request payloads, user identifiers, headers, or sensitive data; audit log contents, limit logger scope, and bound duration.

## 5. Refreshing a Config Client

The Config Client requires compatible dependencies, typically including Config Client and Actuator. Spring Cloud Context is brought in through the corresponding Spring Cloud dependencies.

Expose the refresh endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh,loggers
```

Once the Config Server returns the new values, send a request:

```bash
curl -X POST http://localhost:8080/actuator/refresh
```

The endpoint typically returns the list of keys changed in the Environment. This request instructs the client to reload remote configuration and publish an environment change event. Supported configuration beans are rebound; `@RefreshScope` beans are marked so old targets are evicted from the cache and recreated on the next access.

Refresh does not mean restarting the process. Threads, connection pools, caches, or stateful objects are not automatically replaced unless they are designed to participate in the refresh lifecycle or have a dedicated update mechanism.

When the endpoint is not exposed or is blocked by security, the request will not succeed. Expose refresh only to authorized operational groups; do not open this endpoint publicly.

## 6. Applying Dynamic Rate Limits with RefreshScope

Request limiting is commonly used in API gateways, filters, or interceptors. Consider a token bucket with a capacity of 100 tokens that refills over time. Changing `capacity` or `refill-period` requires updating the policy used by the rate-limiting component.

You can place a rate limiter bean in `@RefreshScope`. On refresh, the old target bean is evicted; the next call creates a new target with values read from the new Environment.

Example configuration:

```yaml
api:
  rate-limit:
    capacity: 100
    refill-period: 1m
```

An illustrative token bucket implementation:

```java
package com.example.orders.limiter;

import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class LocalRateLimiter {

    private final int capacity;
    private final long refillPeriodNanos;
    private final ConcurrentMap<String, Bucket> buckets =
            new ConcurrentHashMap<>();

    public LocalRateLimiter(
            @Value("${api.rate-limit.capacity:100}") int capacity,
            @Value("${api.rate-limit.refill-period:1m}")
            Duration refillPeriod) {

        if (capacity < 1) {
            throw new IllegalArgumentException(
                    "api.rate-limit.capacity must be greater than 0");
        }
        if (refillPeriod.isZero() || refillPeriod.isNegative()) {
            throw new IllegalArgumentException(
                    "api.rate-limit.refill-period must be greater than 0");
        }

        this.capacity = capacity;
        this.refillPeriodNanos = refillPeriod.toNanos();
    }

    public boolean tryConsume(String clientKey) {
        Bucket bucket = buckets.computeIfAbsent(
                clientKey,
                key -> new Bucket(capacity, refillPeriodNanos));

        return bucket.tryConsume();
    }

    private static final class Bucket {
        private final int capacity;
        private final long refillPeriodNanos;
        private double tokens;
        private long lastRefillNanos = System.nanoTime();

        private Bucket(int capacity, long refillPeriodNanos) {
            this.capacity = capacity;
            this.refillPeriodNanos = refillPeriodNanos;
            this.tokens = capacity;
        }

        private synchronized boolean tryConsume() {
            long now = System.nanoTime();
            long elapsed = now - lastRefillNanos;

            if (elapsed > 0) {
                double refill = (double) elapsed * capacity
                        / refillPeriodNanos;
                tokens = Math.min(capacity, tokens + refill);
                lastRefillNanos = now;
            }

            if (tokens < 1.0) {
                return false;
            }

            tokens -= 1.0;
            return true;
        }
    }
}
```

The bean is injected into a filter or service as a proxy:

```java
@Component
public class OrderRequestGuard {

    private final LocalRateLimiter rateLimiter;

    public OrderRequestGuard(LocalRateLimiter rateLimiter) {
        this.rateLimiter = rateLimiter;
    }

    public boolean allow(String authenticatedClientId) {
        return rateLimiter.tryConsume(authenticatedClientId);
    }
}
```

At the HTTP layer, if `allow(...)` returns `false`, the application can return `429 Too Many Requests` and a `Retry-After` header if an appropriate wait time can be determined. The limiting key should come from an authenticated client identity or a trusted tenant ID, not an arbitrary caller-supplied header.

The example above illustrates the policy refresh mechanism, not a complete rate-limiting library. It stores buckets in memory within a single JVM, the map does not bound key count automatically, and it does not share state across instances.

## 7. Effects to Understand When Refreshing a Rate Limiter

When `LocalRateLimiter` is refreshed, the old target and its bucket map are discarded. The new target creates an empty map; new buckets start full with tokens according to the new capacity. This can cause a sudden burst of allowed requests immediately after refresh.

In addition:

- If the application runs multiple replicas, each replica has its own buckets; the effective limit scales with the number of instances.
- Restarts or refreshes can reset token bucket state.
- A distinct key per caller can cause unbounded map growth without eviction.
- Capacity and refill period changes must be validated to prevent zero, negative, or excessively large values.
- Other beans holding a direct reference to the old object instead of the proxy may continue using the old policy.

For per-tenant or per-API-key limits across multiple instances, use an API gateway or a rate limiter backed by a shared state store such as Redis. When updating policies, define how configuration and bucket state are updated in that system. Do not treat refreshing a local bean as a cluster-wide limit synchronization mechanism.

If you want to preserve bucket state across refreshes, separate policy from state: refresh updates only the policy object, while a shared limiter updates capacity/refill for existing buckets according to defined rules. This approach is more complex because you must decide how to handle existing tokens, buckets exceeding capacity, and in-flight requests. Choose a consistent rule and test it before applying in production.

## 8. Broadcasting Refresh to Multiple Instances with Spring Cloud Bus

When a service has multiple replicas, calling `/actuator/refresh` on each instance is labor-intensive and error-prone. Spring Cloud Bus uses a message broker to broadcast refresh events to applications connected to the Bus.

For example, with RabbitMQ, applications need the dependency:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bus-amqp</artifactId>
</dependency>
```

Broker connection configuration:

```yaml
spring:
  rabbitmq:
    host: rabbitmq
    port: 5672
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
```

Clients must connect to the same broker and have compatible Bus configurations. Expose the endpoint on a secured management endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
```

Once Git has the new configuration and the Config Server can return the new revision, broadcast a refresh event:

```bash
curl -X POST http://localhost:8080/actuator/busrefresh
```

The event is distributed to applications participating in the Bus; each client receiving the event refreshes its Environment and eligible beans. Monitor logs on each instance to confirm the event was received and processed. Bus does not guarantee that beans lacking refresh support will update their state automatically.

Some versions of Spring Cloud Bus support limiting targets via a destination parameter, allowing refresh of a specific service or group of instances rather than everything. Verify syntax and routing behavior for your specific version. Before broadcasting cluster-wide, test on a small group and verify the outcome.

## 9. Testing Logging and Rate Limit Changes

A test workflow can be executed in staging:

1. Record the current log level via `GET /actuator/loggers/com.example.orders`.
2. Record the current rate limit, e.g., capacity of 100 tokens per minute.
3. Commit the new configuration with log level `DEBUG` and capacity 50.
4. Call the Config Server endpoint to confirm application, profile, label, and revision.
5. Send `POST /actuator/refresh` to one instance or broadcast `busrefresh`.
6. Re-read the log level and verify the logger actually applies `DEBUG`.
7. Send requests using the same client key to verify the new limit.
8. Confirm logs contain no secrets and `429` appears accurately when the bucket runs out of tokens.
9. Test refreshing again with the restored configuration and confirm state returns as expected.

You can check the logger:

```bash
curl http://localhost:8080/actuator/loggers/com.example.orders
```

You can verify the Config Server returns the right property sources:

```bash
curl http://config-server:8888/orders-service/prod/main
```

For the rate limiter, do not check only the value in the Environment. Verify the behavior of the component enforcing the limit, because the bean may not have refreshed, another object may hold old state, or the actual limiter may live in an external gateway.

Integration tests should cover at least two scenarios: changing capacity/refill period, refreshing, and verifying the new bean uses the new policy; and verifying token bucket state is handled accurately according to the chosen reset or preserve-state rule.

## 10. Securing Endpoints and Limiting Impact

The `refresh`, `busrefresh`, and `loggers` endpoints can alter running application behavior. If unauthorized callers can invoke them, they could enable overly verbose logging, leak data, or alter request limits.

Measures to apply:

- Expose only required endpoints; do not expose all of Actuator.
- Protect with authentication and role-based operational authorization.
- Restrict access via a management network or internal gateway.
- Audit who changed loggers, configuration keys, timestamps, and target instance scope.
- Do not log passwords, tokens, sensitive headers, or the entire Environment.
- Set a time limit for `DEBUG`/`TRACE` log levels with a clear restoration step.
- Validate rate limits before applying; disallow invalid values.
- Test changes on a single instance or small group before cluster-wide broadcast.
- Monitor request metrics, 429 rate, log volume, and errors after refresh.

If an emergency change via Actuator loggers is needed, record that it is an out-of-band runtime change outside Git and synchronize desired state afterward. Otherwise, the next restart or refresh may revert the application to a log level different from what operators observed.

## 11. Common Errors and Diagnostics

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| POST refresh returns 404 | Endpoint not exposed or Actuator not on classpath | Check dependencies and `management.endpoints.web.exposure.include` |
| POST refresh returns 401/403 | Security policy blocks the caller | Check roles and endpoint protection rules |
| Config Server has new value, but bean stays old | Bean holds state and is outside refresh scope/rebind | Check annotations and bean proxying |
| Log level does not change after refresh | Logger property not applied or custom logger backend | GET Actuator loggers and check LoggingSystem |
| Actuator changed log level, lost on restart | Runtime logger override not saved to configuration source | Commit desired log level to Git if persistence is needed |
| Some replicas did not update config | Bus event did not reach all clients or client disconnected from broker | Check broker, subscriptions, and per-instance logs |
| Rate limit spikes right after refresh | Bucket state was reset and refilled to full capacity | Check limiter lifecycle and preserve/reset state policy |
| Limits differ across replicas | Each JVM maintains its own local buckets | Use a gateway or distributed store if cluster-wide quota is needed |
| Memory grows with client key count | Bucket map has no eviction | Bound cardinality or use a library with cache/expiry |

When investigating, separate three questions: does the Config Server return the new value; has the client updated its Environment; and is the enforcing component using the new policy. Checking in this order isolates failures to the configuration source, the refresh mechanism, or runtime component state.

## 12. Safe Change Workflow

For a log level or rate limit change, the operational workflow should include:

1. Identify target and scope: one logger, one service, or all instances.
2. Determine whether the change is temporary or long-term desired state.
3. Choose Actuator loggers for immediate diagnostics; choose Git/Config Server for reviewed desired configuration.
4. Review rate limit values, upper/lower bounds, and traffic impact.
5. Commit configuration and confirm the Config Server returns the right revision.
6. Refresh one instance or a small group; verify loggers and rate limiter behavior.
7. Expand rollout via Bus if results are valid.
8. Monitor log volume, latency, throughput, and 429 rate.
9. Record runtime changes and restore configuration once the investigation window ends.
10. Record revision, operator, and verification results for auditing.

Dynamic configuration changes reduce restarts and shorten operational response times, but they are only safe when each component has a clear update lifecycle. Actuator loggers change an instance's log level; refresh updates the Environment and refresh-capable beans; Spring Cloud Bus distributes events to multiple clients. For stateful rate limiters, explicitly decide how tokens and active data are handled when policies change. When the configuration source, effective values, and actual behavior are all verified, teams can tune logging and request limits consistently while keeping impact under control.
