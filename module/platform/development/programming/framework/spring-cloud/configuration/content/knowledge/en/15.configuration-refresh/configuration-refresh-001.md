# Lifecycle of Repository Changes, Environment Reloading, and Bean Updates

When a team changes configuration in Git, a running Spring Boot application does not automatically receive the new values just because a commit has been pushed. Spring Cloud Config distributes configuration through multiple steps: the repository stores the new version, the Config Server reads that version, the Config Client requests an Environment reload, and Spring updates the beans that support refreshing.

Understanding this lifecycle helps pinpoint exactly where a change is stopping. A successful request to the Config Server does not prove that beans in the application have received the new values; nor does a property appearing in the Environment mean that every previously created singleton object will update itself.

## 1. Four Stages of a Configuration Change

A runtime configuration change can be divided into four stages:

1. **Source change:** the team updates the configuration file, reviews, and commits to the repository.
2. **Distribution:** the Config Server reads the appropriate version by application, profile, and label, then returns the Environment to the client.
3. **Environment reload:** the Config Client performs a refresh to fetch the property sources again and update the in-process Environment.
4. **Bean update:** Spring publishes change events, rebinds supported configuration beans, and refreshes `@RefreshScope` beans.

```mermaid
flowchart TD
    A[Modify configuration file] --> B[Review and commit to Git]
    B --> C[Config Server reads matching label]
    C --> D[Config Client requests refresh]
    D --> E[Reload remote property sources]
    E --> F[Update Spring Environment]
    F --> G[EnvironmentChangeEvent]
    G --> H[Rebind ConfigurationProperties]
    G --> I[Invalidate RefreshScope cache]
    I --> J[RefreshScope bean recreated on access]
    H --> K[Application uses new values]
    J --> K
```

These stages can fail independently. For example, Git already has a new commit, but the Config Server is still reading an old cache; the Config Server already returns the new value, but the client has not called refresh; or the Environment has changed, but a singleton using `@Value` still retains the old value.

## 2. Stage 1: Changing the Configuration Repository

Suppose `order-service` is pulling configuration from Git:

```yaml
# order-service-production.yml
checkout:
  timeout: 2s
  max-retries: 2
```

The Commerce team wants to increase the timeout to `5s`. The change is made through a pull request, review, and commit:

```yaml
checkout:
  timeout: 5s
  max-retries: 2
```

After merging, the repository already contains the new content. However, you need to check which label the client is requesting:

- If the client uses a mutable branch like `main`, the new commit can become the served version after the Config Server updates its clone/fetch according to the Git backend policy.
- If the client uses a release tag or an immutable commit SHA, a new commit on `main` does not change the old label. To receive the new configuration, a new label must be released and the client's deployment configuration updated according to the process.

This is why you must record the application, profile, and label when investigating. Simply knowing that the repository has a new commit is not enough to conclude that the client will receive that commit.

## 3. Stage 2: Config Server Reads and Distributes Configuration

The Config Client requests configuration by application name, profile, and label. For example:

```text
/{application}/{profile}/{label}
```

With `order-service`, profile `production`, and label `main`, the Config Server finds the corresponding property sources in the backend and returns the Environment to the client.

The Config Server does not always fetch Git immediately in the same way. Clone update behavior depends on backend configuration, such as `refresh-rate`, as well as cache state and the Spring Cloud Config version. Therefore, after committing, verify that the Config Server actually returns the new content by making a request with the exact application/profile/label.

Example metadata verification request:

```bash
curl --fail --silent --show-error \
  "https://config.example.internal/order-service/production/main"
```

In production, the endpoint requires authentication and TLS. The Environment response may contain internal configuration or secrets; do not print the entire body to CI logs or shared terminals. Only inspect metadata, property sources, and necessary non-sensitive keys.

Important: the Config Server returning new configuration does not mean the running Config Client has automatically picked it up. Without a refresh trigger, the client usually continues using the Environment loaded at startup.

## 4. Stage 3: Config Client Reloads the Environment

With Spring Cloud Config Client, a common way to instruct an application to reload configuration is the Spring Cloud Context Actuator `refresh` endpoint. This endpoint performs an in-process refresh on the client: it re-fetches configuration from supported sources, updates the Environment, and publishes the relevant events.

The application needs the corresponding Actuator and Config Client dependencies. With Gradle:

```groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-config'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

For Spring Cloud to manage versions consistently, use a Spring Cloud BOM compatible with the project's Spring Boot version. `spring-cloud-starter-config` provides the Config Client/Spring Cloud Context components; Actuator provides the HTTP endpoint infrastructure.

Configuration example:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:https://config.example.internal"

management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

The example above illustrates exposing the endpoint. In real environments, you must enable authentication, authorization, and network access restrictions for the refresh endpoint. Expose only the necessary endpoints; do not expose management endpoints publicly to the Internet.

After the Config Server returns the new configuration, send a POST request to the endpoint of the target instance:

```bash
curl --fail --silent --show-error \
  --request POST \
  "https://order-service.internal/actuator/refresh"
```

If the system uses tokens or mTLS, include the authentication mechanism according to deployment standards. Do not place real tokens directly in commands recorded in shell history or logs. Because the refresh endpoint mutates application state, do not use GET and do not invoke it from untrusted sources.

The refresh response typically lists the keys detected as changed. This list helps observe the result, though it does not replace verifying the beans or business behavior. If the response is empty, there may have been no changed keys in that refresh; you should also verify that the Config Server returned the right label and property sources.

## 5. Environment Changes and `EnvironmentChangeEvent`

When the refresh finishes reloading the configuration sources, Spring Cloud Context updates the Environment in the application. The keys whose values changed are used to publish an `EnvironmentChangeEvent`.

Components listening to this event can react to the change:

- Update beans managed by the `@ConfigurationProperties` rebinding mechanism.
- Update certain built-in configurations, such as logging levels when corresponding logging properties change.
- Invalidate the `RefreshScope` cache so that beans in this scope are recreated when needed.

The Environment is where Spring looks up properties. Updating the Environment does not automatically mutate every Java field that was previously assigned a value. How a bean receives its configuration determines whether it sees the new value.

## 6. `@ConfigurationProperties` Beans Are Rebound

`@ConfigurationProperties` groups properties under the same namespace into a strongly typed object. Spring Cloud Context has a mechanism for rebinding supported configuration beans when the Environment changes.

Example:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "checkout")
public class CheckoutProperties {

    private Duration timeout = Duration.ofSeconds(2);
    private int maxRetries = 2;

    public Duration getTimeout() {
        return timeout;
    }

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }

    public int getMaxRetries() {
        return maxRetries;
    }

    public void setMaxRetries(int maxRetries) {
        this.maxRetries = maxRetries;
    }
}
```

Register the bean with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`:

```java
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrderApplication {
}
```

A service can receive this bean via constructor injection:

```java
import java.time.Duration;

import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final CheckoutProperties properties;

    public CheckoutService(CheckoutProperties properties) {
        this.properties = properties;
    }

    public Duration requestTimeout() {
        return properties.getTimeout();
    }
}
```

When `checkout.timeout` is updated and the bean is successfully rebound, the service reading properties from the bean will see the new value. Be sure to test the exact bean type and registration style in the Spring Cloud version in use; immutable or constructor-bound structures have their own refresh limitations and may require recreating the bean or restarting the application.

## 7. `@RefreshScope` Beans Are Recreated on Access

For a bean that needs to be recreated after configuration changes, you can use `@RefreshScope`. Spring places a proxy in front of the bean. When the refresh scope is refreshed, the current target is evicted from the cache; the next call through the proxy creates a new target and injects the new configuration values.

Example:

```java
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class CheckoutPolicy {

    @Value("${checkout.timeout:2s}")
    private Duration timeout;

    public Duration timeout() {
        return timeout;
    }
}
```

In this example, `CheckoutPolicy` is accessed through a proxy. After the refresh scope is invalidated, the next access instantiates a new target with the current `checkout.timeout` value in the Environment.

Do not add `@RefreshScope` to every bean mechanically. Recreating beans can open/close resources, alter internal state, or affect in-flight requests. Apply it only to beans whose lifecycle can be safely recreated and test the behavior when the target is re-instantiated.

## 8. `@Value` in a Singleton Does Not Change Automatically

A regular singleton may read a property with `@Value` at initialization time:

```java
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class CheckoutPolicy {

    @Value("${checkout.timeout:2s}")
    private Duration timeout;
}
```

After the Environment changes, the injected field in this singleton is not automatically reassigned just because the key in the Environment has a new value. You can use `@RefreshScope` for suitable beans, switch to `@ConfigurationProperties` with supported rebinding, or design a component that reads values from dynamic configuration sources in a controlled way.

This is a common reason why the refresh endpoint returns success yet the application still runs with the old value: the Environment has changed, while the bean is holding a copy of the value injected at startup.

## 9. Not Every Change Can Be Hot-Applied

Refresh is suited for properties where the application and beans can accept changes at runtime. Some changes require reinitializing major components or restarting the application.

| Type of change | Common handling approach |
|---|---|
| Timeout or business limits in `@ConfigurationProperties` supporting rebinding | Refresh and verify the bean has received the new value |
| Property in a `@RefreshScope` bean | Refresh scope; target is recreated on next access |
| `@Value` field in a regular singleton | Does not change automatically; switch to a suitable refresh model or restart |
| `spring.config.import`, Config Server URI, or Config Data source structure | Usually requires restart to re-run the source loading process |
| Active profiles or profile selection changes | Usually requires restart because profiles affect Environment construction |
| Stateful DataSource/pool or connection client | Must evaluate safe close/open and recreation; many cases warrant a controlled restart |
| Bean structure or application wiring changes | Restart/deploy a new application version |

Do not treat refresh as a mini restart. Refresh updates the Environment and supported beans; it does not re-run the entire ApplicationContext creation process like a restart does.

## 10. End-to-End Lifecycle Example from Git to Bean

Suppose `order-service` is running with `checkout.timeout=2s` in Git. The `CheckoutPolicy` bean is annotated with `@RefreshScope`.

**Step 1 — update Git:** the team changes the value to `5s`, reviews, and merges the commit into the branch the client uses.

**Step 2 — verify Config Server:** call the `order-service/production/main` endpoint using an authorized identity and confirm that the non-sensitive key `checkout.timeout` has the new value.

**Step 3 — trigger refresh on client:** send a POST to `/actuator/refresh` on the `order-service` instance.

**Step 4 — inspect Environment and bean:** confirm the refresh completed; invoke the business flow or an appropriate internal health/diagnostic check to verify that the new `CheckoutPolicy` target uses the `5s` timeout.

**Step 5 — monitor:** check logs, metrics, timeout errors, and checkout behavior. If an issue occurs, revert the commit or re-select the previous label, then refresh/restart as appropriate.

This lifecycle can be summarized in a table:

| Milestone | Required evidence | If not yet achieved |
|---|---|---|
| Git is updated | Identifiable commit/label | Check pull request, branch, and tag |
| Config Server returns new version | Environment response matches app/profile/label | Check Git fetch/cache and backend |
| Client has refreshed | Refresh request succeeded with result | Check endpoint, access permissions, and client logs |
| Environment has new value | Target key exists in Environment | Check property sources and precedence order |
| Bean uses new value | Bean is rebound or refresh-scope target is recreated | Check configuration injection style and bean lifecycle |
| Application behaves correctly | Metrics, logs, and business tests pass | Rollback or restart according to plan |

## 11. Single Instance or Entire Fleet?

The `/actuator/refresh` endpoint affects the client process that receives the request. If a service has 10 replicas, calling the endpoint on one replica does not mean the other 9 replicas are refreshed as well.

In a multi-instance system, you can:

- Call refresh on each instance through a secured internal management mechanism.
- Use Spring Cloud Bus to broadcast refresh events to instances registered with the bus.
- Use a rollout/restart workflow if the change requires reinitializing the application.

Spring Cloud Bus is a mechanism for distributing events to multiple nodes; it neither replaces the need for the Config Server to have the new configuration nor guarantees that every bean can be hot-applied. You must account for event routing, the broker, security, and confirming that each instance processed the event.

## 12. Security and Operations for the Refresh Endpoint

The refresh endpoint can alter the application's configuration state. Unauthorized actors could trigger configuration reloads or place load on the Config Server/backend. Therefore:

- Expose the refresh endpoint only when genuinely needed.
- Enforce authentication and authorization for operational or automation identities.
- Restrict access via a management network, service mesh, or API gateway.
- Use HTTPS and proper certificate management.
- Audit who called refresh, when, target instance, outcome, and correlation ID.
- Do not log the entire Environment or secrets during post-refresh checks.
- Apply rate limits or an orchestration workflow to avoid unintended simultaneous refreshes.

Do not use an unauthenticated public endpoint as a configuration deployment mechanism. If fleet-wide refresh is needed, design a workflow with approvals, scope control, and observability.

## 13. Common Issues and Diagnostics

| Symptom | Common cause | Resolution |
|---|---|---|
| Git has a new commit, but Config Server returns old value | Client uses a different label, server has not fetched, or backend caches per refresh policy | Check application/profile/label, commit, and Git backend refresh settings |
| Config Server returns new value, but application still uses old value | Client has not called refresh or refreshed the wrong instance | Call the right client endpoint and verify the result |
| `/actuator/refresh` returns 404 | Endpoint lacks dependency, is not exposed, or wrong base path | Check Actuator, Spring Cloud Context, and endpoint mapping |
| Refresh returns success, but `@Value` field remains stale | Singleton bean kept the value injected at creation | Use `@RefreshScope`, `@ConfigurationProperties` rebinding, or an appropriate restart |
| Refresh-scope bean fails on next access | Bean's constructor or resources cannot be re-initialized | Check dependencies, lifecycle, and resource open/close logic |
| Only some replicas have the new value | Only one instance was refreshed or the event did not reach other nodes | Check each replica or use Bus/controlled rollout |
| Profile/import changes have no effect | Refresh does not re-run full Config Data bootstrap | Restart/redeploy with the new profile or import |
| Refresh increases errors or latency | Many beans recreated simultaneously or backend hit with burst requests | Limit scope, roll out in batches, and monitor resources |

When investigating, follow this order: verify commit/label, check Config Server, check the refresh request on the client, check the Environment, and finally check the bean. This helps identify which stage has not completed rather than changing multiple layers at once.

## 14. Checklist for a Refresh Operation

Before refreshing production, confirm:

- [ ] Git changes have been reviewed and identified by commit/tag.
- [ ] Client uses the correct application, profile, and label.
- [ ] Config Server returns the new property sources.
- [ ] Changed keys and the beans using them have been identified.
- [ ] Beans have an appropriate rebinding or refresh scope mechanism.
- [ ] Changes do not require a restart due to impact on profiles, imports, or application structure.
- [ ] The refresh endpoint is protected and called only on intended instances.
- [ ] There is a strategy to handle all replicas, via per-node refresh, Bus, or rollout.
- [ ] Metrics/logs are available to verify post-change behavior.
- [ ] Previous commit/label and a rollback plan are ready.

## 15. Learning Objectives

After this lesson, learners should be able to:

- Describe the lifecycle from repository changes to Config Server, Config Client Environment, and beans.
- Explain why a Git commit does not automatically update a running application.
- Distinguish between Environment refresh, `@ConfigurationProperties` rebinding, and `@RefreshScope` bean recreation.
- Explain why `@Value` in a singleton usually does not update automatically after refresh.
- Invoke and secure the `/actuator/refresh` endpoint properly.
- Identify changes that require a restart rather than a refresh.
- Determine how to refresh a single instance or an entire fleet and verify the outcome.
- Diagnose issues across each stage of the lifecycle.

**Self-check:** Git changed `checkout.timeout` from `2s` to `5s`, the Config Server returns the new value, yet an `order-service` instance still uses `2s`. Check in order: the label, the refresh request, the Environment, how the bean injects the property, and whether that instance uses `@RefreshScope` or `@ConfigurationProperties`. Explain why refreshing one replica does not automatically update the remaining replicas.
