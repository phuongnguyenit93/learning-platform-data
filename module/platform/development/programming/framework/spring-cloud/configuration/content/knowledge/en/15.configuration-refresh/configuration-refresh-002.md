# Calling POST `/actuator/refresh` and Reading Changed Keys

When configuration in the Config Server is updated, a running Config Client does not automatically reload the values just because Git has a new commit. You can instruct an instance to re-read configuration using the Actuator `POST /actuator/refresh` endpoint. This endpoint refreshes the instance's Spring `Environment` and returns the list of property keys detected as changed.

The returned list confirms which keys the refresh process detected as different. It is not a list of beans that were recreated, nor does it prove that every component using those keys has applied the new values. After calling the endpoint, you must also inspect the Environment, the beans, and the actual application behavior.

## 1. Refresh Flow of a Config Client

A refresh typically goes through the following steps:

1. The operations team updates configuration in the backend that the Config Server reads, such as committing a change to Git.
2. The Config Server can retrieve the new configuration version for the matching application, profile, and label.
3. An HTTP `POST` request is sent to the `/actuator/refresh` endpoint of a Config Client.
4. The client refreshes its `Environment`, re-reads configuration sources according to the Config Client mechanism in use, and compares properties before and after.
5. Spring Cloud publishes configuration change events and refreshes refresh-scoped beans.
6. The client returns the list of keys detected as changed.

```mermaid
sequenceDiagram
    participant Git as Config Repository
    participant Server as Config Server
    participant Client as Config Client
    participant Bean as Refreshable Bean
    Git->>Server: Commit new configuration
    Client->>Client: POST /actuator/refresh
    Client->>Server: Re-read application/profile/label
    Server-->>Client: Environment and property sources
    Client->>Client: Compare Environment before/after
    Client->>Bean: EnvironmentChangeEvent / refresh scope
    Client-->>Client: List of changed keys
```

The endpoint only refreshes the instance receiving the request. If there are five instances of the same service, calling the endpoint on one instance does not mean the other four instances are refreshed as well. You can call each instance individually or use Spring Cloud Bus to broadcast the event to multiple clients.

## 2. Application Prerequisites

The Config Client needs Spring Cloud Config Client and Spring Boot Actuator. With Maven, the main dependencies are typically:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

Manage Spring Boot and Spring Cloud versions with compatible BOMs. Spring Cloud Config Client brings Spring Cloud Context into the dependency graph in standard setups; if the project organizes dependencies manually, ensure the module providing the refresh endpoint is on the classpath.

With Spring Boot 2.4 and later, clients typically declare Config Data import in `application.yml`:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://config-server:8888"
  profiles:
    active: prod
  cloud:
    config:
      label: main
```

The application name, profile, and label must point to the exact configuration set that was changed. If the client uses `optional:configserver:`, ensure fallbacks are sufficiently safe when the Config Server is unreachable. The legacy bootstrap mechanism may have different declarations; follow the exact configuration for the Spring Boot/Spring Cloud version in use.

## 3. Exposing the `refresh` Endpoint via Actuator

By default, Actuator does not expose all endpoints over HTTP. Declare the required endpoints in `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

If the application uses a dedicated management port or base path, the target URL changes. For example:

```yaml
management:
  server:
    port: 9001
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,refresh
```

With this configuration, the endpoint is located at `http://localhost:9001/manage/refresh` instead of `/actuator/refresh` on the application port. Check `management.server.port`, `management.endpoints.web.base-path`, and network settings before calling it.

Expose only the required endpoints. Do not use `include: "*"` in production without a security policy and a specific operational reason.

## 4. Sending the POST Request

Once the Config Server serves the new configuration version, send a request to the target Config Client instance.

With curl:

```bash
curl -i -X POST "http://localhost:8080/actuator/refresh"
```

With PowerShell:

```powershell
Invoke-RestMethod `
    -Method Post `
    -Uri "http://localhost:8080/actuator/refresh"
```

If the endpoint is protected by HTTP Basic in a test environment, pass credentials via environment variables rather than hardcoding passwords directly in scripts:

```bash
curl -i -X POST \
  -u "$CONFIG_ADMIN_USER:$CONFIG_ADMIN_PASSWORD" \
  "http://localhost:8080/actuator/refresh"
```

In an environment with Spring Security, the caller needs permissions granted for this endpoint. Depending on the security configuration, a POST may also require a CSRF token. If you receive `401`, check authentication; if you receive `403`, check authorization rules and the CSRF policy. Do not disable CSRF globally just to make the refresh endpoint work; configure a scoped exception for management endpoints according to the application's security architecture.

## 5. Reading the Response: Which Keys Changed?

When refresh succeeds, the endpoint typically returns a JSON array of keys detected as changed in the `Environment`. For example:

```json
[
  "orders.timeout",
  "feature.checkout-enabled",
  "message.welcome"
]
```

You can interpret the output as follows:

| Key | Meaning in this example |
|---|---|
| `orders.timeout` | The order timeout value changed |
| `feature.checkout-enabled` | The checkout enable/disable state changed |
| `message.welcome` | The welcome message content changed |

The items are property key names, usually in dot-separated hierarchical form. The endpoint returns the set of changed keys, not their full new values. To inspect current values, check the Environment on the client side or use a secured diagnostic mechanism.

### 5.1. Empty Response

If the response is:

```json
[]
```

then the refresh did not detect any keys differing from the previous Environment state. Common reasons include:

- The Config Server still returns the same values because the change was not committed or the server has not seen the new version yet.
- The client is using a different label from the one that was updated.
- The change was written to a file or repository not belonging to the application/profile requested by the client.
- A higher-precedence source still provides the same effective value.
- A previous refresh already loaded the change, so the subsequent call finds no further differences.

An empty response alone does not prove that the request failed. If the HTTP status is successful, check metadata and property sources to determine which configuration set the client is reading.

### 5.2. The Response Is Not the Number of Refreshed Beans

For example, a response with three keys does not mean three beans were recreated. One bean may use multiple keys; one key may be used by multiple beans; a regular bean may not be updated even though the Environment changed. This list describes property differences, not an inventory of bean lifecycle events.

## 6. Example Configuration Change from Git to Client

Suppose Git contains the file `order-service-prod.yml`:

```yaml
orders:
  timeout: 3s

feature:
  checkout-enabled: false
```

The client is running with application `order-service`, profile `prod`, and label `main`. The operations team updates the file:

```yaml
orders:
  timeout: 5s

feature:
  checkout-enabled: true
```

After committing, first check that the Config Server returns the new values:

```bash
curl "http://localhost:8888/order-service/prod/main"
```

If the server still returns `3s` and `false`, do not conclude that client refresh is broken yet. Check the Git ref, fetch/clone status, cache, and server-side property sources. Only when the server response shows `5s` and `true`, call refresh on the client:

```bash
curl -i -X POST "http://localhost:8080/actuator/refresh"
```

The response may be:

```json
[
  "orders.timeout",
  "feature.checkout-enabled"
]
```

Next, inspect the client-side values via Actuator `env` in a secured environment or through an internal endpoint that returns only non-sensitive data. Finally, exercise the business functionality to confirm the timeout and feature flag have taken effect.

## 7. What Gets Updated After Refresh?

Refresh updates the `Environment`, but how beans receive the new values depends on how they are created and bound.

### 7.1. Beans with `@RefreshScope`

Beans annotated with `@RefreshScope` are accessed through a proxy. When the refresh scope is refreshed, the current target is evicted from the cache; the next access creates a new target with the current configuration.

Example:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RefreshScope
public class CheckoutController {

    @Value("${feature.checkout-enabled:false}")
    private boolean checkoutEnabled;

    @GetMapping("/checkout/status")
    public String status() {
        return checkoutEnabled ? "enabled" : "disabled";
    }
}
```

After refresh, the next call to `/checkout/status` goes through the proxy and can create a new target to read the current value. Do not apply `@RefreshScope` indiscriminately: recreating beans can open/close resources, lose internal state, or cause disruptions if the bean's lifecycle is unsuitable.

### 7.2. `@ConfigurationProperties` Beans

Spring Cloud Context supports rebinding appropriately managed configuration beans when an Environment change event occurs. Example:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders")
public class OrderProperties {

    private Duration timeout = Duration.ofSeconds(3);

    public Duration getTimeout() {
        return timeout;
    }

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }
}
```

Register the bean via `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. Verify the binding style, rebindability, and validation constraints according to the Spring Boot/Spring Cloud version. For immutable, constructor-bound configurations, or beans that have already passed values into another library, do not assume they will update automatically.

### 7.3. Regular Singleton Beans

A singleton using `@Value` in a constructor or field usually retains the value injected when the bean was created. An Environment change does not re-run the constructor and does not reassign that field. If a component needs hot updates, design it with refresh scope, a suitable rebinding mechanism, or a dedicated reconfiguration API. If there is no safe way to update it at runtime, restart the instance.

## 8. Limitations of Refresh

Not all configurations can be changed within a running process. The following changes typically require a restart or redeploy:

- Server port or socket bind address already opened.
- SSL context, certificates, or listeners initialized only at startup.
- Bean creation conditions and auto-configuration evaluated when the ApplicationContext was initialized.
- Thread pools, connection pools, or HTTP clients without a safe reconfigure API.
- Process/container environment variables, JVM arguments, or deployment manifests provided at instance creation.
- Changes to source code, dependencies, or application images.

Before using refresh for a key, identify which beans and resources consume that key. If only the Environment changes while the underlying resource retains the old value, choose a restart/redeploy instead of repeatedly calling refresh.

## 9. Post-Refresh Verification

A verification workflow can be performed in order:

1. **Check the source:** call the Config Server and confirm the exact application, profile, label, and new values.
2. **Call refresh:** send POST to the target instance and record the HTTP status and changed keys response.
3. **Read the Environment:** check key properties on the client via Actuator `env` or a secured internal tool.
4. **Verify beans:** confirm that `@RefreshScope` targets are recreated or `@ConfigurationProperties` beans have rebound.
5. **Verify business behavior:** invoke the functionality that uses the configuration and observe actual behavior.
6. **Verify other instances:** confirm all replicas have received the change if the goal is to update the entire service.

Do not log secrets or include them in diagnostic responses. When verifying a credential, check only presence/absence or safe metadata; do not print actual values.

## 10. Securing the Refresh Endpoint

`POST /actuator/refresh` can change application behavior. Unauthorized callers could alter feature flags, timeouts, or service integration settings. Therefore:

- Expose the `refresh` endpoint only if genuinely needed.
- Restrict access using a management network, authentication, and authorization.
- Grant refresh permissions only to authorized operational roles.
- Use HTTPS/TLS when calling over the network.
- Do not expose the management port to the public Internet.
- Audit who called refresh, when, on which instance, and the outcome; avoid logging secret values.
- Handle CSRF with a narrow scope appropriate to the endpoint's authentication mechanism.

If using Spring Security, configure specific permissions for management endpoints in `SecurityFilterChain`. Avoid stripping all security just so a curl POST succeeds. Depending on the version and configuration, Actuator endpoints may require dedicated access permissions and a CSRF token.

## 11. Common Errors and Troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| `404 Not Found` | Endpoint not exposed, wrong base path, or wrong management port | Check `management.endpoints.web.exposure.include`, `base-path`, `management.server.port` |
| `401 Unauthorized` | Missing or invalid authentication credentials | Check authentication mechanism and operational role credentials |
| `403 Forbidden` | Insufficient permissions or POST blocked by CSRF | Check authorization rules and CSRF policy for the endpoint |
| `405 Method Not Allowed` | Called with GET instead of POST, or proxy blocks the method | Use `POST` and check reverse proxy/gateway |
| Response `[]` | Environment detected no different keys | Check Config Server response, application/profile/label, and new commit |
| Keys in response, but bean unchanged | Bean does not support refresh/rebind or copied value into a resource | Check scope, binding, and bean lifecycle |
| One instance updates, others do not | Refresh called on only one replica | Call each instance or deploy Spring Cloud Bus |
| Refresh fails while fetching config | Config Server unreachable or backend error | Check client logs, URL, connectivity, and server response |

## 12. When Is Spring Cloud Bus Needed?

The `/actuator/refresh` endpoint affects only the instance receiving the POST. In multi-replica systems, manually calling each instance makes it hard to ensure all receive the change. Spring Cloud Bus can broadcast refresh events through a message broker so clients participating in the bus refresh their Environments together.

Bus does not replace verifying the outcome on each instance. Each client must still be able to reach the Config Server, and beans still need to support rebinding or refresh scope. If a change requires recreating sockets, connection pools, or beans that cannot safely refresh, perform a rolling restart/redeploy.

## 13. Refresh Operations Checklist

- The new configuration has been committed or published to the right backend.
- The Config Server returns the new values for the right application/profile/label.
- The client uses the correct Config Server URL and label.
- The `refresh` endpoint is intentionally exposed and protected by authentication/authorization.
- The request uses HTTP POST to the right management port/base path.
- HTTP status and the list of changed keys have been recorded.
- Environment, beans, and business behavior have been verified.
- Remaining replicas have been refreshed or scheduled for restart/redeploy.
- A configuration rollback plan is in place if the change causes errors.

`POST /actuator/refresh` is the operation that instructs a Config Client to re-read configuration and report the keys detected as changed. Use the key list as a diagnostic signal, then verify the Environment, beans, and actual functionality. Combined with endpoint protection, per-instance monitoring, and a restart plan for non-hot-reloadable properties, the refresh workflow becomes far more controllable and safe.
