# Distinguishing successful webhook receipt from client configuration application

When a new commit is pushed to the Git repository holding configuration, GitHub, GitLab, or another Git provider can send a webhook to Spring Cloud Config Server. Config Server receives the notification, determines which applications may be affected, and publishes a refresh signal. Next, the Config Client must receive the signal, re-fetch configuration, and update components inside the application.

Each step is a separate stage in the processing chain. A Git provider reporting a successful webhook only confirms that the endpoint received and handled the request on Config Server's side. It does not prove that the broker distributed the event, that every client received the event, that clients fetched the new commit, or that running beans are using the new values. Confirming that configuration is genuinely applied requires checking all the way down to individual instances and application behavior.

## 1. Learning objectives

After this lesson, you will be able to:

- Describe the entire flow from Git push, webhook, Config Server, and message broker to Config Client.
- Distinguish successful webhook delivery, published refresh events, client event receipt, and applied configuration.
- Explain the roles of `spring-cloud-config-monitor`, the `/monitor` endpoint, and Spring Cloud Bus.
- Understand how Config Server maps changed file paths to applications needing a refresh.
- Recognize the impact of repository `refresh-rate`, mismatched repository URLs, and webhook path limits.
- Secure webhooks with Git provider signatures or tokens.
- Verify event sending/receipt, `Environment` reload, rebinding, and refresh-scoped beans.
- Build an end-to-end verification workflow and troubleshoot cases where a webhook succeeds yet clients still use old configuration.

## 2. Four states that must not be confused

When someone says "the webhook ran," identify precisely which stage is meant:

| State | What is confirmed | What is not yet confirmed |
| --- | --- | --- |
| Webhook accepted | Config Server received the request and passed configured request checks | Config Server selected the right application or emitted an event |
| Refresh event published | Config Server instructed the Bus or HTTP notifier to notify target clients | Every instance received the event or fetched new configuration |
| Client received event | Instance received/acked the event or its refresh endpoint was invoked | Client fetched the new commit and every bean updated |
| Configuration applied | Instance holds new effective values and relevant behavior reflects them | Other instances also finished, unless all of them were verified |

A successful HTTP response from `/monitor` is endpoint-side evidence. A Bus acknowledgment is evidence that an instance received the event. Neither replaces checking `Environment`, beans, or actual post-refresh behavior.

## 3. Overall flow from Git to applications

Spring Cloud Config supports webhooks from providers such as GitHub, GitLab, Gitea, Gitee, Gogs, and Bitbucket. When a repository changes, the provider sends an HTTP POST to Config Server's `/monitor` endpoint. The `spring-cloud-config-monitor` dependency provides monitor integration; when Spring Cloud Bus is enabled on Config Server, monitor can emit refresh events over the Bus. If the Bus is unavailable, supporting versions can use an HTTP notifier when a `DiscoveryClient` is present.

```mermaid
sequenceDiagram
    participant Git as Git provider
    participant Monitor as Config Server /monitor
    participant Server as Config Server
    participant Repo as Git repository/cache
    participant Bus as Spring Cloud Bus / broker
    participant Client as Config Client instances
    participant Bean as Bean / application behavior
    Git->>Monitor: POST webhook (push, changed paths)
    Monitor->>Monitor: Validate signature/token
    Monitor->>Monitor: Extract paths and target applications
    Monitor->>Repo: Expire refresh interval if repository matches
    alt Spring Cloud Bus available and enabled
        Monitor->>Bus: Publish RefreshRemoteApplicationEvent
        Bus-->>Client: Deliver event to matching instances
    else HTTP notifier available
        Monitor->>Client: POST refresh endpoint via DiscoveryClient
    end
    Client->>Server: Request current configuration
    Server->>Repo: Fetch/read current commit
    Repo-->>Server: Return configuration files
    Server-->>Client: Return Environment/property sources
    Client->>Client: Refresh Environment and scoped targets
    Client->>Bean: Next call uses refreshed target/configuration
```

Each step must be tracked individually:

1. Git provider creates a delivery for the push event.
2. Config Server authenticates the request and reads the payload.
3. Monitor identifies changed file paths and potentially affected applications.
4. If the corresponding Git repository is recognized, Config Server expires that repository's refresh interval.
5. Config Server sends a refresh notification via Spring Cloud Bus or the HTTP notifier depending on what is available.
6. Client receives the notification and initiates configuration refresh.
7. Client fetches new property sources from Config Server, updates `Environment`, and runs appropriate rebind/refresh mechanisms.
8. Beans or resources requiring recreation are refreshed; application behavior is verified.

Success at one step does not automatically prove the next step succeeded.

## 4. Preparing Config Server to receive webhooks

Config Server needs the `spring-cloud-config-monitor` dependency to provide the monitor endpoint. If using Spring Cloud Bus, Config Server also needs the Bus dependency and a binder matching the broker.

Maven dependency example for Config Server using RabbitMQ:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-server</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-monitor</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-bus-amqp</artifactId>
    </dependency>
</dependencies>
```

Spring Cloud dependencies should be managed via a Spring Cloud BOM compatible with the Spring Boot line in use. If using Kafka, use the corresponding Bus starter and Kafka binder instead of AMQP.

Config Server also needs its Git backend, broker connection, and provider webhook secrets configured. Condensed configuration example:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          refresh-rate: 60
        monitor:
          github:
            webhook-secret: ${CONFIG_GITHUB_WEBHOOK_SECRET}
          gitlab:
            webhook-secret: ${CONFIG_GITLAB_WEBHOOK_SECRET}
```

The example illustrates only the relevant properties. Secret values must be provided from a secret manager or platform secret mechanism; never commit real secrets to Git. Properties should be cross-checked against the exact Spring Cloud Config version your project uses.

## 5. Configuring the webhook in the Git provider

In the Git provider's repository settings, create a webhook with a URL pointing to Config Server's monitor endpoint:

```text
https://config-server.example.internal/monitor
```

Choose push events or the event types matching your configuration update workflow. If the team only wants configuration updates after commits merge into a release branch, configure webhooks and branch rules so events correspond to approved changes.

Items to verify:

- The URL is reachable from the provider's webhook infrastructure.
- The TLS certificate is valid.
- The provider sends the right event type, such as `push`.
- The webhook secret or token matches Config Server's configuration.
- Any reverse proxy preserves the raw request body and required signature headers.
- The endpoint has appropriate access restrictions while still accepting requests from the provider.
- Provider delivery logs can be queried by timestamp, delivery ID, or commit SHA.

Do not subscribe to webhooks from all branches if Config Server should only ingest release configuration. You can restrict events or branches at the provider, or enforce commit/label checks in your deployment pipeline.

## 6. How does Config Server determine which applications to refresh?

Webhook payloads typically contain a list of commits and changed file paths. Config Server uses a path extraction mechanism to determine potentially affected applications.

By default, identification rules rely on configuration filenames:

- `order-service.yml` or a configuration file named `order-service` directs notifications to `order-service`.
- `payment-service-prod.yml` targets the `payment-service` application.
- `application.yml` is shared configuration, so changes can affect all applications.
- Files not recognized as configuration may not trigger a refresh for any application.

Example repository:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── order-service.yml
├── order-service-prod.yml
├── payment-service.yml
└── payment-service-prod.yml
```

If a commit modifies only `order-service-prod.yml`, monitor can send a refresh notification to `order-service`. If `application.yml` changes, multiple applications using shared configuration may be refreshed.

If your repository layout or naming convention does not fit default rules, you can customize `PropertyPathNotificationExtractor`. This extension point accepts request headers and body and returns a list of changed paths. Any customization must be tested to avoid missing applications or broadcasting refreshes too broadly.

## 7. Ignoring files that do not need refresh and limiting path count

A configuration repository may contain documentation, scripts, deployment manifests, or resources that do not affect Config Clients. There is no need to emit refreshes simply because those files change.

You can configure `ignored-paths` with a list of regular expressions:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          ignored-paths:
            - "docs/.*"
            - "docker/.*"
            - "scripts/.*"
```

Expressions are matched against the full webhook path. Paths matching any expression are excluded before Config Server determines which applications need to refresh.

By default, Config Server processes at most 20 paths in a single notification. You can change this with:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          max-paths: 50
```

If a webhook contains more paths than the limit, excess paths are not processed and Config Server logs a warning. When the provider reports a successful delivery yet an application does not refresh, check the path count and this warning log.

Do not raise the limit arbitrarily. Consider the number of affected applications and the cost of broadcasting refreshes across the system.

## 8. How repository refresh-rate affects when new commits are fetched

Webhooks and Git fetching are related but distinct operations. Config Server can use `refresh-rate` to limit how frequently it fetches a repository from remote.

When a webhook payload identifies a configured Git repository, Config Server expires that repository's refresh interval before notifying applications. The next configuration request can fetch the new commit without waiting for the `refresh-rate` window to elapse.

If the payload lacks a repository URL or the URL does not match the configured repository, Config Server may still notify applications without expiring the repository's refresh interval. When clients fetch configuration, Config Server may continue serving its current local clone until the refresh interval permits a fetch.

Example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          refresh-rate: 120
```

Suppose Config Server just fetched the repository and is still inside the 120-second cooldown window. If the webhook contains a URL matching the repository, the interval can be expired so the next configuration fetch pulls immediately. If the URL is not recognized, clients may receive configuration from the old local clone until the interval expires.

Therefore, when a webhook is accepted and the Bus event reached clients yet clients still receive stale values, check:

- Whether the payload contains repository URL information.
- Whether the URL in the payload matches the Git backend's host and repository path.
- Whether the provider uses HTTPS or SSH while Config Server declares the URL in the other format.
- Whether Config Server logs show the repository was recognized and its refresh interval expired.
- What the current `refresh-rate` is; negative values may disable fetching depending on backend policy.

Current documentation describes flexible URL matching across HTTPS and SSH, ignoring protocol, credentials, SSH username, and port; still verify that the payload contains the matching host/repository path.

## 9. Notification mechanisms: Spring Cloud Bus or HTTP notifier

After identifying target applications, Config Server must notify clients.

### Spring Cloud Bus

When the Bus is enabled on both Config Server and client applications, Config Server publishes `RefreshRemoteApplicationEvent` over the message broker. Clients participating in the Bus receive the event and execute refresh.

Key conditions:

- Config Server has the Bus dependency and a working binder.
- Clients have the Bus dependency and broker connectivity.
- Instances have distinct Bus IDs and matching destinations.
- Broker, credentials, network, and consumer subscriptions are healthy.

If the Bus is enabled only on Config Server and missing on clients, clients cannot receive events through the Bus flow as expected.

### HTTP notifier

In versions supporting the HTTP notifier, when Spring Cloud Bus is unavailable, Config Server can automatically use the HTTP notifier if `DiscoveryClient` is on the classpath. Config Server discovers instances of affected applications and sends a POST to each instance's refresh endpoint.

The default endpoint is:

```text
/actuator/refresh
```

Endpoints can be customized per application:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          http:
            endpoints:
              orders: /management/refresh
              inventory: /actuator/custom-refresh
```

Target applications must expose the configured endpoint and permit Config Server to call it. When the Bus is available and enabled, the Bus notifier takes precedence. This behavior depends on version; check the reference documentation for your release train.

## 10. Client receiving a refresh event does not mean beans use new values

After receiving a notification, Spring Cloud Config Client executes the appropriate refresh routine to re-fetch configuration and update `Environment`. However, how beans update depends on how they consume configuration.

For example:

- `Environment` may contain the new values after refresh.
- `@ConfigurationProperties` beans can be rebound through Spring Cloud's supported mechanism.
- `@RefreshScope` beans have their old target evicted from scope; a new target is typically created on the next invocation through the proxy.
- Ordinary singleton beans that captured primitive or object values via constructor injection may retain old values.
- Certain resource types or non-refreshable beans may require a restart or instance rollout.

Therefore, a "received refresh event" log only confirms the event arrived. Inspect `Environment`, bean state, and actual behavior before concluding the client has applied the configuration.

## 11. Securing webhooks with secrets or signatures

The `/monitor` endpoint can trigger refreshes across many applications. If unauthorized callers can send requests, they can trigger continuous refreshes or out-of-process configuration changes. Therefore, authenticate webhooks.

In current Spring Cloud Config documentation, the validation filter is enabled by default. Once a secret is configured for a provider, requests missing or carrying an invalid signature/token are rejected with HTTP 403. If no secrets are configured, the monitor endpoint rejects incoming webhooks; configure a secret for each provider your team intends to accept.

Example:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          github:
            webhook-secret: ${CONFIG_GITHUB_WEBHOOK_SECRET}
          gitlab:
            webhook-secret: ${CONFIG_GITLAB_WEBHOOK_SECRET}
```

Different providers use different mechanisms:

| Provider | Verification mechanism | Common header |
| --- | --- | --- |
| GitHub | HMAC-SHA256 over raw request body | `X-Hub-Signature-256` |
| GitLab | Direct secret token comparison | `X-Gitlab-Token` |
| Bitbucket | HMAC-SHA256 per provider settings | `X-Hub-Signature` |
| Gitea | HMAC-SHA256 | `X-Gitea-Signature` |
| Gogs | HMAC-SHA256 | `X-Gogs-Signature` |

Other providers may have their own mechanisms. Configure secrets on both the provider and Config Server in the exact format supported by your version's documentation.

Protective principles:

- Use separate secrets per webhook/provider if supported by the platform.
- Store secrets in a secret manager or protected environment variables.
- Never commit secrets to Git or write secrets to logs.
- Use HTTPS and verify TLS.
- Preserve the raw body when a reverse proxy forwards HMAC-signed requests.
- Rotate secrets if compromise is suspected.
- Never disable the validation filter just to make a webhook work; fix the signature or header configuration instead.

## 12. Configuring Bus event and acknowledgment tracing

Spring Cloud Bus supports event tracing to observe sent events and instance acknowledgments. You can enable:

```yaml
spring:
  cloud:
    bus:
      trace:
        enabled: true
```

When tracing is enabled and a suitable `TraceRepository` is present, traces can record:

- Event type, such as `RefreshRemoteApplicationEvent`.
- Event ID.
- Origin instance.
- Destination.
- `sent` signal.
- `ack` signals from service instances.

Example trace details may look similar to:

```json
{
  "type": "RefreshRemoteApplicationEvent",
  "id": "c4d374b7-58ea-4928-a312-31984def293b",
  "origin": "config-server:8888",
  "destination": "orders:**",
  "signal": "spring.cloud.bus.ack"
}
```

This is an illustrative example, not a fixed response across every version. How traces are exposed and queried depends on Spring Boot/Spring Cloud Bus versions and Actuator configuration. Expose trace endpoints only to authorized operators.

An ACK confirms an instance received the event via the Bus mechanism. It does not confirm the instance fetched the right commit, rebound every bean, or passed business checks. Even after an ACK, verify refresh outcomes on the client.

## 13. Verifying that configuration was applied

Verify end to end layer by layer.

### Layer 1: Git provider sent the webhook

- Open the delivery log in GitHub/GitLab/Bitbucket.
- Confirm the event is `push` or the configured event.
- Note the delivery ID, commit SHA, branch, and timestamp.
- Check the HTTP response from `/monitor`.
- If the response is 401/403, check authentication and secrets.
- If the response is 404, check the URL, reverse proxy, and context path.
- If the response is 5xx or times out, check Config Server logs and Git/broker connectivity.

### Layer 2: Config Server recognized the change properly

- Check monitor logs for the request and provider.
- Confirm the payload includes the expected changed paths.
- Confirm paths were not excluded by `ignored-paths`.
- Check the `max-paths` limit.
- Confirm paths mapped to the right applications.
- If the payload includes a repository URL, verify it matches the Git backend so the refresh interval expires.
- Query Config Server's API by application/profile/label to confirm new values are readable.

Example checking configuration for `orders`:

```bash
curl http://config-server:8888/orders/prod/main
```

Config Server's response confirms the current configuration source on the server side. However, this response does not prove running clients have loaded those values.

### Layer 3: Event was published and clients received it

- Check event publication logs on Config Server.
- Check broker status, queues/topics, consumers, and connection errors.
- If using Bus tracing, look up the event ID, origin, destination, sent, and ACK.
- Confirm every expected instance has an ACK or event-receipt log.
- If using the HTTP notifier, confirm discovery found all instances and POSTs to refresh endpoints succeeded.

### Layer 4: Clients reloaded configuration

- Check client logs to confirm refresh event processing.
- Check for errors calling Config Server or parsing YAML/property sources.
- Verify effective values in `Environment` via a secured diagnostic endpoint or internal instrumentation.
- Never expose real secrets in logs or verification responses.

### Layer 5: Beans and application behavior changed

- Verify configuration-dependent beans rebound or recreated.
- For `@RefreshScope`, invoke through the proxy after refresh so the new target is instantiated.
- Check connection pools, HTTP clients, caches, or resources with custom lifecycles.
- Execute a business request proving the new behavior is active.
- Repeat verification across all replicas, not only the instance that received a webhook or emitted an event.

## 14. Scenario: webhook returns success but application still uses old configuration

Suppose a team changes:

```yaml
orders:
  pricing:
    max-discount-percent: 15
```

to:

```yaml
orders:
  pricing:
    max-discount-percent: 20
```

GitHub delivery logs report the webhook succeeded, yet the `orders` API still caps discounts at 15%. Do not conclude the webhook refreshed configuration based solely on delivery status.

Investigate in order:

1. **Provider:** confirm the webhook was sent after the commit containing value 20, not an older commit.
2. **Monitor:** confirm Config Server accepted the signature, received the right changed path, and did not ignore it.
3. **Repository:** confirm the path mapped to the right application; if multiple repositories exist, confirm the payload URL matches the active repository.
4. **Fetch:** query Config Server's endpoint and check that it returns 20. If it still returns 15, check branch/label, `refresh-rate`, repository URL, and local clone.
5. **Notification:** verify Bus event sent/ack or that the HTTP notifier called each instance's refresh endpoint.
6. **Client:** confirm every instance received the event and had no errors re-fetching configuration.
7. **Bean:** check whether the bean is `@RefreshScope`, rebound, or requires a restart.
8. **Behavior:** verify the service actually uses the new value in a business request.

Example investigation table:

| Observation | Possible conclusion | Next step |
| --- | --- | --- |
| Provider reports 2xx but Config Server has no monitor log | Request may have hit wrong endpoint or logging is insufficient | Check proxy, access logs, and webhook URL |
| Config Server logs 403 | Invalid signature/token or missing secret | Compare provider secret and headers; keep validation enabled |
| Config Server receives path but has no target application | Path did not match mapping rule or was ignored | Check filename, extractor, and `ignored-paths` |
| Event sent but no ACK | Client not connected to Bus, wrong destination, or consumer error | Check broker, Bus ID, and client logs |
| ACK present yet Config Server API still returns old value | Repository has not fetched new commit or wrong label | Check `refresh-rate`, repository URL, and label |
| Server returns new value, client `Environment` stays old | Client has not refreshed or cannot reach Config Server | Check event receipt, client logs, and network |
| New `Environment` yet bean still uses old value | Bean does not rebind/refresh or retains old state | Check `@RefreshScope`, rebinding, and lifecycle |
| Some replicas update, others do not | Notification or refresh failed on some instances | Check ACKs and effective values per replica |

## 15. Avoiding false conclusions from a single check

Several situations give the impression the system updated before completion:

- **Checking only the `/monitor` response:** confirms the endpoint processed the request, not that clients applied it.
- **Checking only that the broker has a message:** the message may not have been processed by consumers yet.
- **Checking only the ACK:** the instance received the event, but may fail when fetching configuration or recreating beans.
- **Calling only the Config Server API:** confirms the server serves new config, not that clients loaded it.
- **Checking only one replica:** other replicas may have missed the event or failed.
- **Checking only `Environment`:** some beans may hold stale state or be non-refreshable.
- **Testing only one business request:** the load balancer may route the request to an updated replica while another replica remains stale.

For critical configuration, establish a post-refresh verification check capable of querying individual instances or using metrics/version markers to confirm rollout status.

## 16. Managing retries, duplicate deliveries, and transient failures

Webhook providers may retry when the endpoint times out or returns an error. A single commit can also produce multiple deliveries depending on event settings. Thus, one change may lead to multiple refresh notifications.

Key principles:

- Design refresh handling to be safely repeatable without business side effects.
- Never run payments, email sending, or transactional data updates inside logic triggered on every bean refresh.
- Record delivery ID, commit SHA, and event ID to correlate logs across provider, Config Server, and clients.
- Avoid system-wide refreshes when only one application changed.
- Set appropriate timeouts and retries for the broker/HTTP notifier; avoid aggressive retries that cause overload.
- When receiving multiple webhooks for the same commit, accept safe repeated refreshes or apply deduplication in a dedicated integration layer.
- Alert when Config Server receives a webhook without emitting an event or without receiving client ACKs within the expected window.

A webhook is a change notification signal, not a guarantee that all clients have converged. Reconciliation or periodic checks are needed if the system requires strong consistency.

## 17. Production webhook deployment checklist

- [ ] Config Server includes `spring-cloud-config-monitor` and `/monitor` is operational.
- [ ] Provider is configured with the exact URL, event, and secret.
- [ ] Webhook validation is enabled and secrets are stored outside Git.
- [ ] TLS and reverse proxies preserve request bodies and signature headers.
- [ ] `ignored-paths` does not accidentally exclude configuration files.
- [ ] `max-paths` is sufficient for commit sizes and warnings are monitored.
- [ ] Payload URL matches the Git repository so the refresh interval expires properly.
- [ ] `refresh-rate` fits update latency requirements and Git load.
- [ ] Config Server and clients both participate in the Bus if using Bus notifications.
- [ ] If using the HTTP notifier, `DiscoveryClient` is present and clients securely expose refresh endpoints.
- [ ] Destination/event mapping targets the intended applications and instances.
- [ ] Logging/tracing covers webhooks, events sent, ACKs, and client refreshes.
- [ ] Post-refresh checks verify effective values and application behavior.
- [ ] A mechanism exists to detect replicas that have not applied configuration.
- [ ] Procedures exist for handling duplicate deliveries, broker failures, and configuration rollbacks.

## 18. References

- [Spring Cloud Config — Push Notifications and Spring Cloud Bus](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-bus.html)
- [Spring Cloud Bus — Configuration and Event Tracing](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/configuration.html)
- [Spring Cloud Bus — Addressing Instances](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/addressing.html)
- [Spring Cloud Config — Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html)
