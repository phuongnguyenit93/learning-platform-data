# Changes to application.yml and their impact scope on clients

## 1. Why do changes to application.yml have a broad scope?

In Spring Cloud Config's Git backend, `application.yml` is the shared base configuration file. Config Server returns this property source to client applications served from that repository. Therefore, when a commit modifies `application.yml`, its potential impact scope is wider than modifying an application-specific file such as `order-service.yml`.

For example, a repository has:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── order-service.yml
├── order-service-prod.yml
├── payment-service.yml
└── payment-service-prod.yml
```

`application.yml` provides shared default values for clients. `application-prod.yml` provides shared configuration for clients using the `prod` profile. The `order-service*.yml` and `payment-service*.yml` files provide configuration dedicated to their respective applications.

As a result, changing a key in `application.yml` can affect multiple services. However, not every application necessarily changes behavior: a client might not use that key, might override it with its own configuration, or might not read from the same repository/label/search path.

## 2. Which clients receive application.yml?

For file-based EnvironmentRepositories such as Git, SVN, and native, resources whose names start with `application` are shared across client applications. Common files include:

| File | Configuration scope |
|---|---|
| `application.yml` | Shared default values for all applications served from the repository. |
| `application-dev.yml` | Shared values for applications requesting the `dev` profile. |
| `application-prod.yml` | Shared values for applications requesting the `prod` profile. |
| `order-service.yml` | Default values specific to `order-service`. |
| `order-service-prod.yml` | Values specific to `order-service` under the `prod` profile. |
| `payment-service-prod.yml` | Values specific to `payment-service` under the `prod` profile. |

The actual sharing scope is constrained by the following conditions:

- The client must be served by Config Server from the repository containing that file.
- The request must use a label/revision that includes the change.
- The file must reside in a location searched by the backend, including `search-paths` if configured.
- The profile and configuration name requested by the client must cause that property source to be included in `Environment`.
- The client must perform a new configuration fetch after the change if it was already running.

If Config Server routes each application to a separate Git repository, `application.yml` in the Orders repository is not automatically shared with clients using the Payments repository. Always identify the actual repository selected for each application.

## 3. How are shared and specific configurations merged?

Suppose `application.yml` contains:

```yaml
platform:
  http:
    connect-timeout: 3s
    read-timeout: 10s
  logging:
    audit-enabled: true
```

`order-service-prod.yml` contains:

```yaml
platform:
  http:
    read-timeout: 6s

orders:
  reservation-timeout: 8s
```

When `order-service` requests the `prod` profile, shared configuration supplies default values. Application-specific configuration can override keys with the same name and add business-specific keys. Logical result:

| Key | Final value from Config Server | Source |
|---|---:|---|
| `platform.http.connect-timeout` | `3s` | `application.yml` |
| `platform.http.read-timeout` | `6s` | `order-service-prod.yml` overrides shared value `10s` |
| `platform.logging.audit-enabled` | `true` | `application.yml` |
| `orders.reservation-timeout` | `8s` | `order-service-prod.yml` |

Config Server's rule is that application/profile-specific files can override properties from shared files. Active profiles also affect which files are loaded; when multiple profiles are active, profile ordering must be checked in the request and actual property sources.

A change in `application.yml` only affects keys that a client still inherits from the shared file. If `order-service-prod.yml` already overrides `platform.http.read-timeout`, changing that key in the shared file does not alter the final value for `order-service` under the `prod` profile.

## 4. Do not confuse the repository's application.yml with Config Server's own file

Two files can share the exact same name yet have completely different scopes:

| Location | Who reads it? | Impact |
|---|---|---|
| `config-server/src/main/resources/application.yml` or server deployment file | Spring Boot Config Server at startup | Runtime configuration of Config Server itself, such as HTTP port, Git URI, security, and Actuator. |
| `config-repo/application.yml` | Config Server reading from Git when handling requests | Shared property source returned to Config Clients. |
| `order-service/src/main/resources/application.yml` | Spring Boot of `order-service` | Local and bootstrap configuration of `order-service` itself. |

When referring to changing `application.yml` in this article, we mean the file inside the **Git repository served by Config Server**. Editing Config Server's runtime file does not mean changing the shared configuration sent to clients.

For example, changing `server.port` in `config-repo/application.yml` only configures the `server.port` property for clients receiving that file. It does not change the HTTP port Config Server listens on. Config Server's port must be configured in the server's own runtime Environment.

## 5. Which labels carry application.yml changes to clients?

Config Clients request configuration by application, profile, and label:

```text
GET /{application}/{profile}/{label}
```

For example:

```text
GET /order-service/prod/main
GET /payment-service/prod/main
```

If both requests use the same repository and the `main` label, changes in `application.yml` on `main` can be returned to both applications when they re-fetch configuration.

If `order-service` pins the label `release-2.3.0` while `payment-service` uses `main`, a new commit on `main` only affects configuration fetches from clients using `main`. The client using the older tag continues reading the revision pointed to by that tag.

Webhooks do not change a client's label automatically. They notify that a change occurred and prompt the client to re-fetch configuration using its current application/profile/label. To deliver new configuration to a client pinning a tag, you must create a new tag/revision and update the client's label per release procedure.

## 6. Webhook scope when application.yml changes

Spring Cloud Config Monitor can receive webhooks from Git providers via the `/monitor` endpoint. With `spring-cloud-config-monitor` and Spring Cloud Bus enabled on Config Server, this endpoint receives the push payload, identifies changed file paths, and publishes `RefreshRemoteApplicationEvent` to potentially affected applications.

Under default behavior:

- Application-named files, such as `order-service.yml`, target the `order-service` application.
- `application.yml` is shared configuration and therefore targets all applications.
- `application-prod.yml` also belongs to profile-scoped shared configuration; the event may target applications broadly because the file is shared, while each client only uses it if the profile matches.

For example, a commit editing only `order-service-prod.yml` has a narrower notification scope. A commit editing `application.yml` can cause Config Monitor to emit a refresh event for all applications served from that configuration source.

Event scope and the scope of values that actually change are not identical. Monitor notifies broadly because it does not know which applications use each individual key; once a client re-fetches configuration, each application's final values still depend on its profiles and application-specific overrides.

## 7. Conditions for a webhook to actually refresh clients

A webhook does not directly mutate the `Environment` inside a client process. The processing chain consists of:

```mermaid
flowchart LR
    G[Git push changing application.yml] --> W[Git provider webhook]
    W --> M[Config Server /monitor]
    M --> E[RefreshRemoteApplicationEvent]
    E --> B[(Spring Cloud Bus)]
    B --> C1[Client A refresh]
    B --> C2[Client B refresh]
    B --> C3[Client C refresh]
    C1 --> S[Config Server re-fetches Environment]
    C2 --> S
    C3 --> S
```

For the Bus path to work:

- Config Server needs the `spring-cloud-config-monitor` dependency to provide `/monitor`.
- Spring Cloud Bus must be enabled on Config Server.
- Clients must join the same Bus and have broker connectivity.
- Clients must have an appropriate refresh mechanism; beans typically need `@RefreshScope` or `@ConfigurationProperties` rebinding to update values at runtime.

Current Spring Cloud Config documentation specifies that `RefreshRemoteApplicationEvent` is only transmitted when the Bus is enabled on both Config Server and the client applications. If the Bus is unavailable, Config Server can use an HTTP notifier when a `DiscoveryClient` is present; the notifier discovers instances of affected applications and calls each instance's refresh endpoint. Clients must expose the configured refresh endpoint, `/actuator/refresh` by default.

Therefore, before configuring a webhook, determine whether the system uses the Bus or the HTTP notifier. Do not assume that merely registering the `/monitor` URL in the Git provider will cause all clients to update automatically.

## 8. Config Server must see the new commit before clients re-read

A timely webhook can still produce stale results if Config Server has not updated its local clone/cache of the Git repository.

For webhooks whose payload identifies the repository URL, current Config Server versions can expire the corresponding repository's `refresh-rate` before sending notifications. This enables the next configuration request to fetch the new commit instead of waiting for the normal refresh interval to elapse.

If the payload does not identify the repository—for example, a notification containing only paths or missing the repository URL—Config Server may still send events to applications without expiring the repository's refresh interval. In that case, clients may refresh while Config Server still serves the old revision until the next fetch.

Safe procedure:

1. Confirm the webhook receives the right payload and authenticates successfully.
2. Verify the repository URL in the payload matches the Git URI Config Server uses.
3. Call the configuration endpoint by application/profile/label to confirm the updated `application.yml` is present.
4. Observe the Bus event or HTTP refresh notifier.
5. Verify clients loaded the new values and beans are using them.

## 9. When application.yml changes but not every client should be affected

Because `application.yml` is shared, you should not put every service's configuration into it. Only place values with genuinely shared meaning there, such as:

- Default logging conventions.
- Default timeouts for shared libraries.
- Jackson or serialization settings sharing a common policy.
- Platform feature flags used across multiple applications.
- Non-sensitive shared metadata.

Service-specific values should live in application-specific files. For example:

```text
application.yml                 # shared defaults
application-prod.yml            # shared defaults for production
order-service.yml               # order-service-specific configuration
order-service-prod.yml          # production overrides for order-service
payment-service.yml             # payment-service-specific configuration
payment-service-prod.yml        # production overrides for payment-service
```

If only a subset of applications needs to share configuration, you can specify additional configuration names via `spring.cloud.config.name`, such as `order-service,platform-http`. This lets a group of clients opt into a shared file set as needed without placing every property in the global `application.yml`.

If multiple applications use different repositories, consider application-based routing or composite repositories. Never use a global file to deliver secrets or single-client configuration to all other clients.

## 10. Controlling webhook scope with ignored paths and max paths

Configuration repositories sometimes also contain documentation, deployment scripts, or files that do not affect runtime. Config Server Monitor supports ignoring paths that should not trigger refreshes:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          ignored-paths:
            - "docs/.*"
            - "scripts/.*"
            - "\.github/.*"
          max-paths: 50
```

`ignored-paths` is a list of regular expressions matched against the full paths in the webhook. Paths matching an expression are excluded before Config Server determines which applications need to refresh.

Per current documentation, Config Server processes up to 20 paths in a single notification by default. `max-paths` allows changing this limit. If a payload contains more paths than the limit, remaining paths are not processed and the server logs a warning.

Do not add broad ignore expressions such as `.*application.*` without understanding the impact: you could accidentally ignore the very shared configuration file that needs to trigger refreshes. After adjusting ignore rules, test the webhook with both a shared file change and an application-specific file change to verify scope.

## 11. Securing the /monitor webhook

The `/monitor` endpoint can trigger refreshes across many applications. If an outsider can send forged webhooks, they can cause continuous refreshes, increase load on Config Server/the broker, or trigger resource recreation inside clients.

Spring Cloud Config Monitor supports webhook authentication using a secret shared with the Git provider. Example for GitHub:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          github:
            webhook-secret: ${GITHUB_CONFIG_WEBHOOK_SECRET}
```

GitLab has its own property:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          gitlab:
            webhook-secret: ${GITLAB_CONFIG_WEBHOOK_SECRET}
```

Providers sign payloads using their own mechanisms—for example, GitHub uses HMAC-SHA256 in the `X-Hub-Signature-256` header, while GitLab sends a token in `X-Gitlab-Token`. Configure the matching provider type and secret. Per current documentation, webhooks without a configured secret are rejected; never disable validation just to make a test webhook succeed.

Beyond signature verification:

- Use HTTPS for the webhook endpoint.
- Restrict network access if the Git provider supports IP allowlists or via a gateway.
- Do not log raw payloads containing sensitive data or secrets.
- Secure the Bus/broker endpoints and client refresh endpoints.
- Monitor failed webhooks, invalid signatures, and abnormal notification rates.

## 12. Cases where application.yml changes but clients do not receive new values

| Symptom | Cause to check | Resolution |
|---|---|---|
| Git has a new commit but Config Server endpoint still returns old values | Server has not fetched yet, `refresh-rate` has not expired, webhook did not match repository, or wrong label is used. | Check payload repository URL, label, fetch/cache, and endpoint. |
| Config Server returns new values but clients stay stale | Client has not received event or has not called refresh; Bus/HTTP notifier is inactive. | Check Monitor, Bus, `DiscoveryClient`, and refresh endpoint. |
| Some clients update, others do not | Client uses a different repository, label, profile, or config name; instance is offline or not on the Bus. | Check actual requests and per-instance status. |
| Client receives event but final value does not change | Application/profile-specific file overrides the shared key. | Check property sources and precedence order. |
| Client is not refreshed after shared file changes | Payload lacks expected changed path, extractor did not recognize it, or path was ignored. | Check payload, `PropertyPathNotificationExtractor`, and `ignored-paths`. |
| Webhook returns HTTP 403 | Secret or signature invalid, or provider secret not configured. | Verify secret on both sides and signature header. |
| Only part of the commit's files generate events | Notification exceeded `max-paths` or paths were ignored. | Check warnings, adjust limit, and review ignore rules. |
| Refresh succeeds but application behavior stays the same | Bean does not support rebind/`RefreshScope`, or resource requires restart. | Check `@ConfigurationProperties`, `@RefreshScope`, and resource lifecycle. |

## 13. Safe workflow for changing application.yml

Because of its wide scope, changes to the shared file should be reviewed and released carefully:

1. **Assess impact**: list applications, profiles, repositories, and labels that may receive `application.yml`.
2. **Find overrides**: inspect application/profile files to see which applications override the modified key.
3. **Evaluate type and semantics**: changing data types, timeout units, default values, or key names can cause client binding failures.
4. **Review**: require approval from the platform owner and relevant service teams.
5. **Automated checks**: YAML parsing, schema validation, required keys, and secret scanning.
6. **Controlled merge**: record commit SHA, branch/tag, and release timestamp.
7. **Verify Config Server**: confirm endpoints for representative application/profile combinations return the expected new values.
8. **Trigger webhook**: verify `/monitor` receives the right payload and publishes events to the expected scope.
9. **Verify clients**: check event delivery, refresh, property binding, and business health.
10. **Rollback**: revert the commit or switch back to the previous label; confirm Config Server sees the rollback revision before refreshing clients.

For high-risk changes, you can roll out in an application-specific file first to test, then promote to a shared value in `application.yml`. Do not use this approach if it alters semantics or creates two hard-to-sync configuration sources; clearly define a post-release cleanup step for the test file.

## 14. Hands-on lab

### Step 1: Create three clients sharing a repository

Create `order-service`, `payment-service`, and `inventory-service`, all requesting configuration from the same Config Server, profile `dev`, label `main`. Create `application.yml` with the key `platform.demo-value`.

**Expected outcome:** confirm all three clients receive the shared property source.

### Step 2: Create a per-client override

Set `platform.demo-value` in `payment-service-dev.yml` to a different value. Call the endpoint for all three applications.

**Expected outcome:** understand that the shared file is inherited by all, while an application-specific file can override the value for one client.

### Step 3: Modify application.yml

Commit and push a new value in `application.yml`. Call the endpoint for each application/profile/label and compare property source values.

**Expected outcome:** identify which clients actually receive the new value and which ones remain overridden.

### Step 4: Enable Config Monitor

Add `spring-cloud-config-monitor`, enable Spring Cloud Bus on Config Server and clients, and configure the Git provider webhook pointing to `/monitor` with a secret. Make a commit modifying only `application.yml`.

**Expected outcome:** confirm monitor publishes an application-wide event matching the shared file.

### Step 5: Compare shared vs. application-specific files

Make a commit modifying only `order-service-dev.yml`, then compare the event target with the `application.yml` change.

**Expected outcome:** recognize the difference between system-wide refresh and application-targeted refresh.

### Step 6: Test ignored paths and webhook errors

Add a documentation directory to `ignored-paths`, then test webhooks with both a documentation file and a configuration file. Test an invalid secret in a test environment.

**Expected outcome:** confirm unrelated files do not trigger refreshes and forged webhooks are rejected.

## 15. Self-check

1. Why does `application.yml` in the Git backend have a broader scope than `order-service.yml`?
2. Which clients receive `application-prod.yml`?
3. Why does changing `application.yml` not necessarily change the final value for every application?
4. How does `application.yml` on Config Server's classpath differ from the file of the same name in the Git repository?
5. How does the label affect whether a client receives a new commit?
6. By default, how does Config Monitor route changes to `application.yml` versus application-specific files?
7. What conditions are required for `RefreshRemoteApplicationEvent` to be transmitted over the Bus?
8. When does Config Server use an HTTP notifier instead of the Bus?
9. Why can a webhook emit an event yet clients still receive an older revision?
10. What do `ignored-paths` and `max-paths` control?
11. Why must webhooks be authenticated with a secret/signature?
12. What should be checked before and after modifying a shared configuration file?

Upon completing the lab, learners can predict the impact scope of `application.yml` changes, distinguish shared from application-specific configuration, configure webhooks to notify the right applications, and verify that clients have actually received and applied the new values.

## References

- [Spring Cloud Config – Sharing Configuration With All Applications](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/sharing-configuration-with-all-applications.html): sharing scope of `application*` files in Git/SVN/native repositories.
- [Spring Cloud Config – Push Notifications and Spring Cloud Bus](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-bus.html): `/monitor`, file-change routing, Bus/HTTP notifier, ignored paths, max paths, and webhook secret validation.
- [Spring Cloud Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html): application/profile/label and property sources received by clients.
