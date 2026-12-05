# Distinguishing Git Repository Updates from Client Application Refreshes

## 1. Three Commonly Confused Stages

In a Spring Cloud Config system, configuration changes do not flow directly from Git into the variables used inside an application. There are three distinct stages:

1. **Git repository update**: the operator commits and pushes changes to a branch or tag of the configuration repository.
2. **Config Server picks up the new revision**: the server fetches the remote repository and updates the working copy/cache it uses to build the `Environment`.
3. **Config Client reloads configuration**: the client application sends a new request to the Config Server, updates the Spring `Environment`, and refreshes the beans that support refreshing.

These three stages can occur at different times. Successfully pushing a commit only proves that Git has received the change. It does not automatically guarantee that the Config Server has fetched the new commit, and it certainly does not automatically update beans inside running clients.

For example, the Payments team changes `payment.timeout` from `5s` to `8s` and pushes to the `main` branch. The Config Server may still hold an old clone/cache. Even after the server fetches the new revision, a running `order-service` still holds the value loaded at startup until the client refreshes or restarts according to the deployment workflow.

## 2. Data Flow from Git to Running Beans

```mermaid
flowchart LR
    G[(Git repository)] -->|commit / push| R[Remote branch or tag]
    R -->|fetch per refresh-rate| S[Config Server working copy / cache]
    S -->|GET application / profile / label| C[Config Client Environment]
    C -->|rebind / invalidate scope| B[Beans in application]
    U[POST actuator refresh or Bus event] --> C
```

Each component has its own responsibility:

| Component | What it does | What does not happen automatically |
|---|---|---|
| Git | Stores the new revision after commit/push. | Does not notify all running clients directly. |
| Config Server | Fetches Git and builds `Environment` by application/profile/label. | Does not automatically mutate the Spring `Environment` inside running clients. |
| Config Client | Re-fetches property sources, updates `Environment`, and rebinds or refreshes eligible beans. | Cannot safely update every object or resource in the application. |
| Spring Cloud Bus | Broadcasts events so multiple clients refresh together. | Does not replace Git, the Config Server, or the client's refresh mechanism. |

When investigating why a change has not taken effect, identify which stage it stopped at rather than only checking whether the commit has appeared in Git.

## 3. Stage 1: Updating the Git Repository

Suppose the repository has the file `payment-service-prod.yml`:

```yaml
payment:
  timeout: 5s
  retry-count: 2
```

The operations team updates it to:

```yaml
payment:
  timeout: 8s
  retry-count: 3
```

After reviewing, committing, and pushing to the `main` branch, Git has stored the new revision. You can verify this via the commit history or by viewing the file directly on the Git provider.

At this stage, confirm:

- The exact repository the Config Server reads from has been updated.
- The commit was pushed to the exact branch or tag the client requests.
- The file's application and profile match the request, e.g., `payment-service` and `prod`.
- Whether the client uses a moving label such as `main`, or pins a fixed tag/commit.

If the client uses the label `release-2026-11`, which is an immutable tag, pushing additional commits to the `main` branch does not change the tag's contents. For the client to receive the new configuration, you must create/release a new label or proactively update the client's label according to the release policy.

Git is a versioned storage source. It is not an application refresh channel. A new commit does not automatically send commands to Spring Boot processes.

## 4. Stage 2: Config Server Fetches Git and Updates Cache

The Config Server reads the repository via its Git backend. For remote repositories, the server typically maintains a local clone and fetches updates according to the `refresh-rate` policy.

Example configuration:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          default-label: main
          basedir: ${CONFIG_GIT_BASEDIR:/var/cache/config-server}
          clone-on-start: true
          refresh-rate: 0
```

Meaning of these properties:

- `uri`: the source repository on the Git server.
- `default-label`: the default branch when a request does not specify a label.
- `basedir`: local location to store the clone/cache of the remote repository.
- `clone-on-start`: instructs the server to clone the repository on startup to catch certain connection or permission errors early.
- `refresh-rate`: minimum interval between repository fetch updates, in seconds.

With `refresh-rate: 0` (the default), the Config Server fetches from Git on each configuration request. With a positive value, the server may serve from the previously fetched clone until the configured interval elapses; therefore, changes on the remote may not appear immediately in the next response.

For example, if `refresh-rate: 60`, the server may continue returning content from the already-fetched revision until the next Git refresh. A client request during that window may not receive the new commit yet.

`refresh-rate` controls how the Config Server updates its Git copy. It does not control how often the Config Client refreshes. These two mechanisms are independent.

### Checking Whether the Config Server Sees the New Revision

Call the endpoint by application/profile/label:

```text
GET http://config-server:8888/payment-service/prod/main
```

The `Environment` response shows the application, profile, label, and property sources the server is providing. Locate the key `payment.timeout` and confirm the value is `8s`. If the server still returns `5s`, check the repository URI, label, fetch timing, `refresh-rate`, Git permissions, and backend logs.

Do not keep calling refresh on the client if the Config Server still returns the old revision. Resolve the fetch/cache stage on the server first.

## 5. Stage 3: Client Re-fetches Configuration

The Config Client typically fetches remote configuration during startup. Example with Config Data:

```yaml
spring:
  application:
    name: payment-service
  profiles:
    active: prod
  config:
    import: "configserver:${CONFIG_SERVER_URI}"
  cloud:
    config:
      label: main
```

After startup, the client has an `Environment` consisting of property sources loaded from the Config Server and other Spring Boot sources. If Git changes, the `Environment` inside the running process does not automatically know about the new revision.

To reload configuration, you can:

- Call the refresh endpoint on each client.
- Publish a Spring Cloud Bus event so multiple clients refresh.
- Restart the client so it fetches the new configuration during its next bootstrap.

The choice depends on the number of instances, how quickly the update is needed, and whether beans can be safely changed at runtime.

## 6. Refreshing a Single Client with Actuator

The client application needs Spring Boot Actuator and the Spring Cloud Context refresh endpoint. Example configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

Once the Config Server returns the new revision, send a `POST` request to the client:

```bash
curl -X POST http://payment-service:8080/actuator/refresh
```

The refresh endpoint instructs the client to reload configuration from the declared sources. This process updates the `Environment`, recomputes related properties, and returns the list of refreshed keys depending on the framework version. It does not mean every Java object in the process is automatically reconstructed.

A few notes:

- This is an endpoint on the **Config Client**, not an endpoint on the Git provider.
- The client must call the Config Server again; therefore, the server must see the new revision beforehand.
- Refresh must be protected with authentication, authorization, and network restrictions.
- Expose only the necessary endpoints; do not expose all Actuator endpoints publicly.
- If there are multiple instances of the same service, calling the endpoint on one instance refreshes only that instance.

## 7. Which Beans Receive New Configuration?

Spring Cloud Context supports two commonly used mechanisms:

### `@ConfigurationProperties`

Beans bound with `@ConfigurationProperties` can be rebound upon refresh. Example:

```java
@Validated
@ConfigurationProperties(prefix = "payment")
public class PaymentProperties {
    private Duration timeout = Duration.ofSeconds(5);
    private int retryCount = 1;

    public Duration getTimeout() {
        return timeout;
    }

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }

    public int getRetryCount() {
        return retryCount;
    }

    public void setRetryCount(int retryCount) {
        this.retryCount = retryCount;
    }
}
```

After refresh, properties managed by the rebinder can receive new values. However, if the bean has already created an HTTP client, connection pool, or internal structure based on the old values, rebinding the fields does not automatically reconfigure that resource. Logic to update or recreate the resource safely is required.

### `@RefreshScope`

For beans that need to be recreated when configuration changes, you can use `@RefreshScope`:

```java
@Component
@RefreshScope
public class PaymentGatewaySettings {
    @Value("${payment.timeout:5s}")
    private Duration timeout;

    public Duration timeout() {
        return timeout;
    }
}
```

Refresh scope holds a proxy and evicts the current target bean on refresh. When the bean is accessed again, a new target is created with the current configuration. Thus, recreation happens lazily on the next access, not necessarily at the exact moment the POST refresh is sent.

Not every bean belongs in `@RefreshScope`. If re-instantiating the bean has side effects, opens connections, or consumes resources, evaluate its lifecycle and the ability to close old resources. Some beans or infrastructure components may require an application restart for changes to apply safely.

## 8. When Is a Restart Required Instead of a Refresh?

Refresh updates the Spring `Environment` and refresh-capable beans. It cannot guarantee that every configuration will be applied dynamically.

Changes that may require a restart or a dedicated deployment process include:

- HTTP ports, bind addresses, or listener configurations read when the web server starts.
- Changes to thread pool or executor structures that the underlying library does not support updating safely.
- Changes to datasources, connection pools, or third-party clients if the running object has no reconfigure mechanism.
- Changes to configurations initialized once in static fields, non-refreshable singletons, or components that only read properties in their constructor.
- Changes requiring new bean creation/auto-configuration or dependency wiring.

For example, `payment.timeout` read solely within a refresh-scoped bean can be updated after refresh. But if the timeout was passed into an SDK client at initialization and the SDK has no API to change the timeout, the application needs to recreate the client or restart according to the appropriate workflow.

Before enabling refresh in production, classify each property:

| Configuration category | Expected behavior |
|---|---|
| Value read on every request | Can receive the new value after the `Environment` refreshes. |
| Rebindable `@ConfigurationProperties` | Bean can receive new values; verify dependent resources. |
| `@RefreshScope` bean | Target is evicted and recreated on next access. |
| Infrastructure configuration read only at startup | Usually requires a restart or a dedicated reconfigure mechanism. |
| Secret/credential used to establish connections | Requires rotating active connections or resources via a safe procedure. |

## 9. Refreshing Multiple Instances with Spring Cloud Bus

With multiple instances, calling `/actuator/refresh` on each instance individually is hard to manage. Spring Cloud Bus uses a message broker such as RabbitMQ or Kafka to broadcast refresh events to applications connected to the Bus.

Overall architecture:

```mermaid
flowchart LR
    O[Operator / deployment pipeline] -->|POST busrefresh| A[Bus-enabled client]
    A --> Q[(RabbitMQ / Kafka)]
    Q --> C1[order-service instance 1]
    Q --> C2[order-service instance 2]
    Q --> C3[payment-service instance 1]
    C1 --> S[Config Server]
    C2 --> S
    C3 --> S
```

Clients need the appropriate Bus dependency and broker connection configuration. Once the Bus endpoint is exposed and secured, send:

```bash
curl -X POST http://config-client:8080/actuator/busrefresh
```

The event is transmitted via the broker so applications/instances participating in the Bus process the refresh. Events can be routed to a specific service or group of instances using supported destinations.

Bus only broadcasts the refresh notification. Each client must still re-fetch configuration from the Config Server, so if the server has not fetched the new Git revision yet, clients may all receive the old values again. Bus also does not replace checking which beans support refreshing or which components require a restart.

## 10. Automating with Git Webhooks

Spring Cloud Config Monitor can receive webhooks from Git providers via the `/monitor` endpoint. Upon receiving a repository change notification, the monitor identifies the affected applications and broadcasts a refresh event over Spring Cloud Bus if the system has Bus configured.

Typical flow:

1. A developer merges and pushes a commit to Git.
2. The Git provider sends a webhook to Config Server Monitor.
3. The Config Server processes the payload and identifies applications whose configuration changed.
4. Monitor broadcasts a refresh event via the Bus.
5. Clients receive the event, call back to the Config Server, and update their configuration.

Webhooks reduce manual steps, but must be configured with the proper provider, endpoint, networking, authentication, and event filtering policy. Do not leave the monitor endpoint publicly open without authentication or sender restrictions. Also verify that the Config Server already has the new revision before clients refresh; if the server cache is stale, adjust the refresh policy or corresponding sync mechanism.

Webhooks, Bus, and client refresh are three distinct links in the chain. The webhook notifies of a change, Bus distributes the event, and the Config Client performs the configuration reload.

## 11. Labels Determine Which Revision Is Reloaded

Refresh does not automatically change the label a client requests. If a client uses:

```yaml
spring:
  cloud:
    config:
      label: main
```

then each time it re-fetches configuration, the client continues requesting the `main` branch. When the branch gets a new commit and the Config Server fetches that revision, the client can receive the new content.

If the client uses a tag:

```yaml
spring:
  cloud:
    config:
      label: config-release-2.4.0
```

then refresh continues reading tag `config-release-2.4.0`. If the tag does not change, the content does not change either. To adopt a new release configuration, update the label to the new tag according to the release workflow.

With multiple repositories or composite backends, ensure sources have compatible revisions/labels. One repository having a `main` branch does not mean all component repositories are at the same commit or share the same content.

## 12. Safe Configuration Release Workflow

A practical workflow may include:

1. **Review changes**: create a pull request, validate YAML/schema, required keys, and affected applications/profiles.
2. **Merge or tag**: record the commit SHA and release label.
3. **Wait for Config Server sync**: check fetch/cache, `refresh-rate`, and Git access permissions.
4. **Verify server endpoint**: call `/{application}/{profile}/{label}` and confirm property sources, values, and revision.
5. **Controlled refresh**: call `/actuator/refresh`, `/actuator/busrefresh`, or trigger the webhook per the chosen workflow.
6. **Verify clients**: check bound values, logs, metrics, and business behavior.
7. **Restart when needed**: redeploy instances with properties that cannot be safely updated by refresh.
8. **Rollback**: revert to a known-good commit/tag, ensure Config Server fetches the rollback revision, then refresh clients.

Release in batches or via canary if the change impacts multiple services. For keys related to security, payments, connectivity, or resource limits, require explicit post-refresh verification.

## 13. Example Troubleshooting When Clients Still Use Old Values

Suppose Git already has `payment.timeout: 8s`, but the client still uses `5s`. Check in order:

| Step | Check | If incorrect |
|---|---|---|
| 1 | Has the file been committed/pushed to the right repository? | Complete merge/push and verify branch/tag. |
| 2 | Is the client requesting the right application/profile/label? | Fix application name, profile, or label. |
| 3 | Does the Config Server endpoint return `8s` yet? | Check Git URI, fetch, `refresh-rate`, cache, and server logs. |
| 4 | Has the client refreshed or restarted yet? | Call the refresh endpoint or redeploy. |
| 5 | Does the client Environment contain `8s` yet? | Check property sources and local/env/CLI overrides. |
| 6 | Are beans using the new value yet? | Check rebinding, `@RefreshScope`, or resources needing recreation. |

Isolating failures step by step prevents repeatedly invoking Bus while the Config Server still serves stale configuration, or restarting the entire system when the issue is simply a local property source overriding the remote one.

## 14. Securing Refresh Endpoints

Refresh endpoints can alter the behavior of running services. You must:

- Expose `refresh`, `busrefresh`, or `monitor` only when truly required.
- Enable authentication and authorization for users or service accounts permitted to trigger refreshes.
- Restrict endpoints to a management network or through a gateway with appropriate policies.
- Do not log webhook payloads or configuration responses containing secrets to unprotected logs.
- Audit who triggered the refresh, timestamp, application/instance, and outcome.
- Avoid allowing any arbitrary client to refresh all services without appropriate authorization.

## 15. Hands-On Lab

### Step 1: Observe Git Changes

Create a key `demo.refresh-value` in the repository, start the Config Server and Config Client, and record the initial value.

**Expected outcome:** identify the revision and value the client receives on startup.

### Step 2: Commit a New Value

Update the value in Git from `before` to `after`, commit, and push. Call the Config Server endpoint with the matching application/profile/label.

**Expected outcome:** determine when the Config Server sees the new commit; test `refresh-rate: 0` and a positive value.

### Step 3: Refresh a Single Client

Expose Actuator refresh in a test environment, call `POST /actuator/refresh`, and inspect both the Environment and bound beans.

**Expected outcome:** distinguish between the server having the new value and the client having loaded the new value.

### Step 4: Test `@RefreshScope`

Create a bean that reads `demo.refresh-value` with `@Value` and `@RefreshScope`. Call refresh, access the bean again, and observe the target being recreated.

**Expected outcome:** understand refresh scope and the limitations of regular singleton beans.

### Step 5: Refresh Multiple Instances

Run two client instances, configure Spring Cloud Bus with a test broker, and send `POST /actuator/busrefresh`. Verify both instances receive the new revision.

**Expected outcome:** understand that Bus distributes the event while clients still fetch data from the Config Server.

### Step 6: Test Webhooks or Restarts

If the environment has Git webhooks, configure Config Server Monitor and verify the push → monitor → Bus → client flow. Then test a property requiring a restart to identify refresh boundaries.

**Expected outcome:** establish a release and verification workflow suited to each type of configuration.

## 16. Self-Check

1. Why do Git commits/pushes not automatically refresh running client applications?
2. What operation must the Config Server perform after a remote branch gets a new commit?
3. Which stage does `refresh-rate` control, and how does it differ from client refresh?
4. How do you verify that the Config Server returns the new revision before calling client refresh?
5. Is `POST /actuator/refresh` called on the server or the client?
6. How do `@ConfigurationProperties` and `@RefreshScope` differ in how they update?
7. Why do some changes still require an application restart?
8. How does Spring Cloud Bus help when running multiple instances?
9. What roles do Git webhooks, Bus, and client refresh each perform?
10. If a client pins an immutable tag, does refresh automatically switch to a new tag?
11. What should be checked when a client continues using the old value?

Upon completing this lab, learners can distinguish Git changes, Config Server cache updates, and Config Client Environment refreshes; choose between single-instance refresh, Bus, webhooks, or restarts; and verify that changes have genuinely taken effect in the application.

## References

- [Spring Cloud Config – Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html): Git repositories, clone/cache, and `refresh-rate`.
- [Spring Cloud Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html): Config Data import and how clients fetch configuration.
- [Spring Cloud Commons – Application Context Services](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html): `/actuator/refresh`, `@RefreshScope`, and bean refreshing.
- [Spring Cloud Bus](https://docs.spring.io/spring-cloud-bus/reference/): distributing refresh events via a message broker.
- [Spring Cloud Config – Push Notifications and Spring Cloud Bus](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-spring-cloud-bus.html): Config Monitor, webhooks, and refresh events.
