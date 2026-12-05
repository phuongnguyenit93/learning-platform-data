# Startup Loading vs. Detecting and Applying Runtime Changes

In a Spring Cloud Config system, three distinct activities are often mistaken for one: loading configuration when an application starts, detecting that configuration in the central source has changed, and applying new values to a running application. These are three separate stages. Config Client typically loads configuration at startup; a new commit in Git does not automatically alter running instances; and even after a client fetches new configuration, only refresh-capable beans or components can use the new values without a restart.

This lesson places those three stages within the Spring Cloud Config Server and Client architecture, where Git serves as the versioned configuration source and profiles and labels select the distributed configuration set. The goal is to design an update flow that is controllable, observable, and reversible.

After this lesson, you will be able to:

- Describe the flow of fetching configuration from Git through Config Server during Spring Boot startup.
- Distinguish between repository updates, change detection, and refreshing individual Config Clients.
- Choose an update trigger mechanism: manual, polling, or webhooks combined with Spring Cloud Bus.
- Identify which beans require `@RefreshScope`, which can rebind, and when a restart is required.
- Design a workflow for verifying, securing, and rolling back configuration changes.

## 1. Three Stages in the Configuration Lifecycle

Consider an `order-service` that fetches configuration from Config Server. The Git repository may contain a shared `application.yml`, a service-specific `order-service.yml`, and an `order-service-prod.yml` for the production profile. Config Server selects property sources based on the application name, profile, and label requested by the client.

Three stages must be distinguished:

1. **Startup loading:** Config Client contacts Config Server, retrieves property sources for application/profile/label, loads them into the Spring `Environment`, and Spring then instantiates beans and binds configuration.
2. **Change detection:** the system recognizes that Git or the configuration source has a new revision. This requires a separate mechanism such as a webhook, polling, or operator action.
3. **Runtime refresh:** Config Client reloads configuration and publishes a refresh event. Refresh-capable beans are updated or recreated; components that do not support refresh may continue holding old values.

```mermaid
flowchart TD
    G["Git repository: new commit"] --> D["Detect change"]
    D --> T["Trigger refresh"]
    T --> S["Config Server serves new property sources"]
    S --> C["Config Client reloads Environment"]
    C --> R["Refresh event / rebinding"]
    R --> B["Refresh-capable beans use new values"]
    R --> O["Non-refreshable beans keep old values"]
    O --> X["Restart or rolling restart required if change is mandatory"]
    G --> I["Application starts up"]
    I --> S0["Client fetches initial configuration"]
    S0 --> E["Environment and beans are created"]
```

A successful commit only confirms that the configuration source has changed. It does not prove Config Server has seen the new revision, Config Client has loaded that revision, or all beans in the client have applied the new values.

## 2. Loading Configuration at Application Startup

With modern Spring Boot, Config Client can declare Config Server using Config Data import. For example:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: release-2026-11
```

Profiles can be activated via environment variables, command-line arguments, or deployment configuration, for example `SPRING_PROFILES_ACTIVE=prod`. Config Client sends application, profile, and label to Config Server. Conceptually, the lookup endpoint has the form:

```text
/{application}/{profile}/{label}
```

In the example above, Config Server is asked for configuration for `order-service`, profile `prod`, and label `release-2026-11`. A label can be a branch name, tag, or commit supported by the Git backend. A label pointing to a specific commit lets future deployments reproduce the exact configuration set; a label pointing to a moving branch fetches the latest revision the server sees.

The Git repository might contain files such as:

```text
config-repo/
  application.yml
  application-prod.yml
  order-service.yml
  order-service-prod.yml
```

Example `order-service-prod.yml`:

```yaml
order:
  fulfillment:
    endpoint: https://fulfillment.internal
    connect-timeout: 2s
    max-attempts: 3
feature:
  expedited-checkout: false
```

Config Server merges property sources matching the application name and profile. Precedence rules among sources are determined by Spring Boot and Spring Cloud Config override settings. Once the client receives them, Spring adds the properties into `Environment`, binds them to `@ConfigurationProperties`, and resolves `@Value` placeholders as beans are created.

If Config Server is a mandatory dependency, use the import without the `optional:` prefix so the application fails startup when required configuration cannot be fetched. If using `optional:configserver:`, the application can continue starting when the server is unreachable; in that case, ensure local defaults are safe and the application has a way to recognize it is running without remote configuration.

At this stage, configuration is loaded before most business beans are instantiated. Therefore, values used to open ports, establish TLS, initialize connection pools, or select infrastructure are usually needed at startup. Do not assume all such settings can be changed later via refresh.

## 3. Why a Git Commit Does Not Automatically Update Running Clients

Config Server acts as an on-demand configuration provider. Config Client fetches configuration at startup and holds its configuration environment in-process. When a new commit appears in Git:

- Git has stored the new revision.
- Config Server needs to see that revision in its working copy or backend.
- Running Config Clients keep their previously loaded environment until triggered to refresh or restarted.

Config Server uses a server-side copy of the Git repository. How the server synchronizes this copy with the remote repository depends on backend settings, caching, and `refreshRate`. Under common default settings, the server checks for updates when handling requests; if a longer refresh interval is configured, there may be a delay before the new revision is served. Therefore, when verifying a change, confirm the direct response from Config Server already contains the new value before asking clients to refresh.

A simple test is calling Config Server's corresponding configuration endpoint in a test environment, such as:

```text
GET http://config-server:8888/order-service/prod/release-2026-11
```

The response represents the property sources the client will receive. This endpoint can also contain sensitive information, so only access it from authorized networks and identities; do not paste full responses into logs or public tickets.

## 4. Change Detection: Manual, Polling, and Webhooks

Change detection answers the question: *when does the system know it needs to refresh?* Spring Cloud Config does not turn every Git commit into an immediate update across all clients by default. You must choose an explicit trigger mechanism.

### Manual Trigger

Operators or pipelines, after deploying configuration, can call the refresh endpoint on a client, or the Bus endpoint if Spring Cloud Bus is configured. This is simple and easy to control in small environments, but manually operating on individual instances is error-prone as replica counts grow.

### Polling

A scheduler or operational tool can periodically check the revision/configuration version and call refresh when a difference is detected. Polling is easy to implement but introduces periodic latency, generates steady requests, and must avoid having multiple instances detect and trigger refresh simultaneously. If using polling, configure rate limits, timeouts, retry with backoff, and deduplication safeguards.

### Webhooks Combined with Config Monitor and Bus

For systems with many applications, a webhook from the Git provider can notify Config Server when the repository changes. Spring Cloud Config Monitor provides the `/monitor` endpoint to receive webhooks from supported Git platforms. Combined with Spring Cloud Bus, Config Server can broadcast refresh events to affected clients.

High-level flow:

```mermaid
sequenceDiagram
    participant Dev as Change Author
    participant Git as Git provider
    participant Mon as Config Server /monitor
    participant Bus as Message broker
    participant C1 as Config Client A
    participant C2 as Config Client B

    Dev->>Git: Merge configuration commit
    Git->>Mon: Webhook notifies change
    Mon->>Mon: Identify affected applications
    Mon->>Bus: Broadcast RefreshRemoteApplicationEvent
    Bus-->>C1: Deliver refresh event
    Bus-->>C2: Deliver refresh event
    C1->>Mon: Fetch updated configuration
    C2->>Mon: Fetch updated configuration
    C1->>C1: Refresh Environment and supported beans
    C2->>C2: Refresh Environment and supported beans
```

Implementing this flow requires configuring the Config Monitor dependency on Config Server, Spring Cloud Bus on participating components, a supported message broker, and an authenticated webhook endpoint. Config Monitor can map changed filenames to affected applications; modifying shared configuration files like `application.yml` can impact multiple applications. Test file mapping in the actual repository, especially when using subdirectories or multiple filenames.

A webhook is only a signal that the source changed. Clients still must be able to fetch the new configuration from Config Server. If a webhook arrives before Config Server syncs Git, clients may refresh and still receive the old revision. A reliable pipeline should wait until Config Server serves the expected revision before emitting the refresh signal, or perform a post-refresh revision verification step.

## 5. Refresh on the Config Client Side

With Spring Boot Actuator and Spring Cloud Context, a client can expose the `POST /actuator/refresh` endpoint to reload configuration and emit a refresh event within that process. The endpoint must be enabled/exposed according to the application's Actuator configuration. Example minimal configuration in a test environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

Once the endpoint is exposed and protected by appropriate authentication, a refresh operation looks like:

```bash
curl -X POST http://order-service:8080/actuator/refresh
```

The response is typically a list of configuration keys considered to have changed. This response helps verify which changes the client detected, though it does not prove every component outside Spring successfully reconfigured itself.

When a refresh happens, Spring Cloud reloads configuration from Config Server and publishes environment change events. Components integrated with refresh can pick up new values. For instance, `@RefreshScope` beans are recreated when accessed after the scope is refreshed. Some `@ConfigurationProperties` beans are also rebound by Spring Cloud Context; exact behavior depends on how the bean is declared and the library version in use.

### Using @RefreshScope for Beans That Need Recreation

Suppose a client calls a fulfillment service and needs to update the endpoint or timeout without restarting the application:

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class FulfillmentGateway {

    private final URI endpoint;
    private final Duration connectTimeout;

    public FulfillmentGateway(
            @Value("${order.fulfillment.endpoint}") URI endpoint,
            @Value("${order.fulfillment.connect-timeout:2s}") Duration connectTimeout) {
        this.endpoint = endpoint;
        this.connectTimeout = connectTimeout;
    }

    public URI endpoint() {
        return endpoint;
    }

    public Duration connectTimeout() {
        return connectTimeout;
    }
}
```

When the refresh scope is refreshed, the old target bean is evicted from cache. The next access creates a new target and re-resolves placeholders. The bean must be accessed through the Spring-managed proxy; if code holds a reference to an old object created outside Spring or copies the value into a non-refresh-aware place, that place can still hold the stale value.

Do not put `@RefreshScope` on every bean. Only use it on beans that can be safely recreated and genuinely need configuration changes while the process is running. Recreating a bean can disrupt in-flight operations if the design does not properly manage lifecycles and resources.

### Environment, @Value, and @ConfigurationProperties After Refresh

| Access Pattern | Behavior to Understand |
|---|---|
| Calling `Environment.getProperty(...)` each time a value is needed | Can read the new value after Environment is refreshed |
| Storing the `Environment.getProperty` result in a field at initialization | The field retains the old value unless the bean is updated |
| Injecting `@Value` into a standard bean | Placeholders are resolved when the bean is created; the bean does not update automatically |
| Injecting `@Value` into a `@RefreshScope` bean | The target is recreated when the scope refreshes and can receive new values |
| Using `@ConfigurationProperties` | Spring Cloud has a rebinding mechanism on refresh; verify binding style, bean lifecycle, and specific version |

An immutable record or configuration bean constructed via constructor cannot necessarily update individual fields in place. If the application needs the entire configuration object replaced, verify whether the consuming bean is recreated. Write integration tests proving new values travel from Config Server to the exact place they are used.

## 6. Refreshing One Instance vs. Multiple Instances with Spring Cloud Bus

The `/actuator/refresh` endpoint affects the single client instance receiving the request. In a multi-replica cluster, calling that endpoint on one pod does not automatically refresh the other pods.

Spring Cloud Bus connects applications through a message broker, typically RabbitMQ or Kafka. When one application emits a refresh event, Bus forwards the event to registered applications. The Bus refresh endpoint typically takes the form:

```bash
curl -X POST http://config-client:8080/actuator/busrefresh
```

The endpoint must be exposed and protected. The endpoint name and broker configuration must match the Spring Cloud version and deployment infrastructure. When an event is broadcast, receiving clients reload configuration from Config Server and refresh supported beans.

Bus is helpful when a change must be distributed across multiple applications or replicas. However, Bus does not turn refresh into an atomic cluster-wide transaction. Instances may receive events at different times, lose broker connectivity, or fail refresh individually. The system needs to track which instances processed the revision, detect missed instances, and provide a way to retry or trigger catch-up refreshes.

When targeting only a subset of applications, inspect the event routing mechanism and Bus destination naming in use. Never assume every event is always routed to a single application solely from the endpoint name; test with the actual topology and destination configuration.

## 7. Changes That Cannot Be Applied by Refresh Alone

Refresh updates the configuration environment and beans participating in the refresh mechanism. It does not automatically rerun the entire JVM startup process. The following changes usually require a restart or rolling restart, depending on the component and integration:

- HTTP port, bind address, or certain embedded server settings.
- TLS/keystore configuration already loaded into listeners at startup.
- Connection pool creation settings or drivers whose libraries do not support reconfiguration.
- Initialization settings for third-party libraries that do not listen to refresh events.
- Values copied into static fields, self-managed singletons, or caches outside Spring.
- Settings read once during startup hooks.

For example, if you change `server.port` in Git and call refresh, do not expect the listening web server to automatically move to the new port. Plan a rolling restart so new instances start with the new configuration, pass health checks, and receive traffic once ready.

For datasource configuration, changing URLs or credentials may require recreating the connection pool. You must know whether the pool in use supports refresh, how open connections are handled, and how in-flight transactions may be affected. Never push critical infrastructure changes to production solely because the refresh endpoint returned success.

## 8. Governing a Configuration Change Workflow

A controlled operational flow should record the source revision, target recipients, and application outcome.

1. **Create change in Git:** edit the right application/profile file, keep key names stable, and open a pull request for review.
2. **Pre-merge checks:** validate YAML, data types, boundary values, affected profiles, and secrets. Never put plaintext secrets in Git.
3. **Select deployment revision:** decide whether the label is a branch, tag, or commit. For reproducible deployments, prefer immutable labels such as tags or commits.
4. **Verify Config Server:** after merging, verify Config Server serves the right revision and the right application/profile/label.
5. **Detect and trigger:** use manual action, polling, or webhook/Config Monitor with Bus as designed.
6. **Verify clients:** monitor refresh events, changed keys, and per-instance status. Use controlled observability endpoints; mask sensitive values.
7. **Verify behavior:** confirm beans actually use the new value, health checks pass, and metrics/logs show no error spikes.
8. **Roll back when needed:** point the label back to a known-stable revision or create a revert commit, then trigger refresh/restart following the same workflow. Record which instances received the rollback revision.

For high-impact changes, roll out by instance group or environment. You can deploy to staging, observe, and then promote the same configuration revision to production. If using dynamic labels, record the actual commit SHA so you know which content each environment received.

## 9. Securing the Refresh and Observability Flow

Endpoints such as `/actuator/refresh`, `/actuator/busrefresh`, `/monitor`, `env`, and `configprops` can affect applications or reveal configuration information. You should:

- Expose only necessary endpoints, on management networks or internal paths.
- Enforce authentication and authorization; only authorized pipelines or operators may trigger refresh.
- Authenticate webhooks from the Git provider, verify signatures/secrets, and restrict sender sources.
- Secure broker connections and restrict Bus publish/subscribe permissions.
- Use TLS and authentication when Config Clients connect to Config Server.
- Mask secrets in logs, metrics, traces, and diagnostic responses; never dump the entire Environment.
- Log revision, application, profile, label, timestamp, and refresh result without logging secret values.

A refresh event alone should not be treated as sufficient proof that a deployment succeeded. Combine the expected revision, instance state, and post-update functional verification.

## 10. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| Git has a new commit but Config Server returns old values | Server has not fetched the revision or cache/`refreshRate` has not expired | Check Git backend, label, and Config Server endpoint response |
| Config Server returns new values but client still uses old values | Client did not receive refresh trigger or refresh request failed | Check events, Bus, endpoint permissions, and Config Client logs |
| One replica changed, another replica did not | Only local refresh was called or uneven Bus delivery | Check each instance and Bus configuration; issue controlled catch-up refresh |
| Refresh endpoint returns changed keys but behavior did not change | Bean keeps copied values, is not refresh-aware, or library does not support it | Check bean lifecycle, proxy, cache, and perform restart if required |
| Webhook sent but no refresh event occurred | Monitor did not receive payload, failed to map files, or Bus is unconfigured | Check signature, monitor endpoint, path mapping, and broker |
| Refresh causes service errors | Invalid new value or bean recreation failed | Check validation, redacted logs, and roll back revision |
| New and old instances use different configurations | Rollout incomplete or instances use different labels/revisions | Record revision on each instance and complete rollout |

## 11. Self-Check

1. Why does a new commit in Git not automatically update values in the `Environment` of running Config Clients?
2. What is the difference between a webhook and `POST /actuator/refresh`? Which stage does each mechanism address?
3. In a cluster with six replicas, why is calling `/actuator/refresh` on one replica insufficient to ensure the entire cluster is updated?
4. Does a bean using `@Value` in a normal constructor automatically receive new values after refresh? What changes if the bean uses `@RefreshScope`?
5. When should you choose a rolling restart instead of attempting a hot refresh?
6. After a webhook triggers a Bus refresh, what evidence should be collected to confirm every instance received the right revision?

Try this experiment in a development environment: commit a change to `order.fulfillment.connect-timeout`, confirm Config Server returns the new value, and call refresh for one client. Compare a regular bean with a `@RefreshScope` bean. If running multiple replicas, inspect each replica before and after broadcasting a Bus refresh. Finally, test rolling back to the previous revision and verify instances return to the same known-stable configuration.
