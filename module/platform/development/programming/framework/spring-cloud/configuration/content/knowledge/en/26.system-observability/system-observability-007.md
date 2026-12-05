# Monitoring Bus, Webhooks, and Clients Missing Changes

In a system using Spring Cloud Config, a configuration commit may need to be distributed to dozens of Config Clients. A webhook from the Git provider notifies Config Server that the repository changed; Config Server publishes a `RefreshRemoteApplicationEvent` over Spring Cloud Bus; clients receive the event and reload configuration. Each link in this chain can fail independently. A successfully sent webhook does not prove the broker delivered the event, and an event acknowledged by a client does not prove every bean is using the new values.

To detect clients that missed changes, track the entire flow from Git to the application: webhook delivery, signature verification, repository revision, published events, broker delivery, per-instance ACKs, and effective configuration state after refresh. Git remains the source of truth; the Bus is only a notification mechanism telling clients when to re-read that source.

## Learning Objectives

After this lesson, you will be able to:

- Describe the webhook flow from Git provider to Config Server and Spring Cloud Bus.
- Configure `spring-cloud-config-monitor` and webhook secrets.
- Understand how Config Server maps changed files to target applications for refresh.
- Track outbound events and ACKs from individual Bus instances.
- Distinguish webhook accepted, event delivered, refresh completed, and configuration in effect.
- Diagnose clients missing events due to broker, destination, Bus ID, or config fetch failures.
- Build periodic reconciliation and catch-up refresh workflows for drifted instances.

## 1. Flow from Commit to Effective Configuration

Suppose operations updates `catalog-service-prod.yml` in Git. The Git provider sends a webhook to Config Server's `/monitor` endpoint. Config Server authenticates the webhook, determines affected applications, and publishes a `RefreshRemoteApplicationEvent`. The broker delivers the event to matching clients. Each client re-fetches configuration from Config Server and updates `Environment` and refresh-capable beans.

```mermaid
flowchart TD
    A[Configuration commit in Git] --> B[Git provider sends webhook]
    B --> C[Config Server /monitor]
    C --> D{Valid signature?}
    D -->|No| E[HTTP 403 and audit]
    D -->|Yes| F[Identify repository and file paths]
    F --> G[Select target applications]
    G --> H[RefreshRemoteApplicationEvent]
    H --> I[Broker: RabbitMQ or Kafka]
    I --> J[Config Client A]
    I --> K[Config Client B]
    I --> L[Config Client C]
    J --> M[Reload Environment and refresh beans]
    K --> N[Reload Environment and refresh beans]
    L --> O[Reload Environment and refresh beans]
    M --> P[Reconcile revision and status]
    N --> P
    O --> P
```

Each step produces its own evidence:

| Step | Evidence to Track |
|---|---|
| Git push | Commit SHA, repository, and list of changed files. |
| Webhook | Delivery ID, timestamp sent, target URL, and HTTP status. |
| Config Server monitor | Valid signature, extracted paths, and target applications. |
| Bus publish | Event ID, event type, origin, and destination. |
| Bus consumer | Per-instance ACK or consume errors. |
| Client refresh | Refresh logs, `EnvironmentChangeEvent`, and config fetch errors. |
| Application effect | Safe revision marker, health, and behavior of config-dependent beans. |

Do not collapse all of these into a single "webhook succeeded" status. That covers only one segment of the flow.

## 2. Enabling Webhook Monitor in Config Server

To receive webhooks from Git providers, Config Server needs the `spring-cloud-config-monitor` dependency. When Spring Cloud Bus is enabled on Config Server, this dependency provides the `/monitor` endpoint to receive repository change notifications.

Maven example:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-config-monitor</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bus-amqp</artifactId>
</dependency>
```

This example uses RabbitMQ as the broker; if your system uses Kafka, substitute `spring-cloud-starter-bus-kafka` and configure the corresponding binder. Config Clients must also participate in Spring Cloud Bus to receive `RefreshRemoteApplicationEvent`; enabling Bus on Config Server alone is insufficient.

The webhook URL is configured at the Git provider, for example:

```text
https://config.example.internal/monitor
```

Select push events appropriate for the configuration repository. With GitHub, push webhooks typically send a POST JSON payload and header `X-GitHub-Event: push`. GitLab, Gitea, Gogs, Gitee, and Bitbucket use their own payloads/headers; Config Monitor supports these common providers depending on the Spring Cloud Config version.

## 3. Securing Webhooks with Secrets and Signatures

The `/monitor` endpoint can trigger refreshes across many applications, so never treat it as an open public POST endpoint. Config Server supports verifying webhook signatures or tokens per provider.

Example configuration sourcing secrets from a secret manager or environment variables:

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

| Provider | Verification Method | Common Header |
|---|---|---|
| GitHub | HMAC-SHA256 over raw request body | `X-Hub-Signature-256` |
| GitLab | Plain secret token value | `X-Gitlab-Token` |
| Bitbucket | HMAC-SHA256 | `X-Hub-Signature` |
| Gitea | HMAC-SHA256 | `X-Gitea-Signature` |
| Gogs | HMAC-SHA256 | `X-Gogs-Signature` |

Config Server requires a secret configured for each provider you want to accept. If no webhook secret is configured, `/monitor` rejects webhooks; invalid signatures or tokens return HTTP 403. Never disable validation filters just to make webhooks work.

Webhook secrets must be stored outside Git, granted minimal read permissions, and rotated per policy. Combine HTTPS, Git provider IP allowlists where available, rate limiting, and audit logging. Never log raw request bodies or full signatures.

## 4. Mapping Changed Files to Applications in Config Server

By default, Config Monitor derives which application to refresh from changed file paths. For example:

| Changed File | Targeted Application |
|---|---|
| `foo.properties` | Application `foo`. |
| `catalog-service.properties` | Application `catalog-service`. |
| `application.yml` | All applications, as this is shared configuration. |

Default rules work well for repositories naming files after applications. If a repository uses a complex layout—such as `services/catalog/prod/application.yml`—test the actual path extractor rather than assuming directory names automatically map to the right application.

You can customize the logic using `PropertyPathNotificationExtractor`. This strategy receives HTTP headers and the request body, then returns a list of changed file paths. From that list, Config Server determines which applications to notify. When customizing, test shared files, application-specific files, deleted/renamed files, and multi-commit webhooks.

### Ignoring Paths That Do Not Require Refresh

You can configure regex patterns to ignore files that do not affect runtime:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          ignored-paths:
            - "docs/.*"
            - "docker/.*"
            - "\.github/.*"
```

Regexes match against the full webhook path. Ignored paths are excluded from determining which applications need a refresh. Add patterns only when certain those files have no impact on runtime configuration.

According to current documentation, Config Server processes at most 20 paths per notification by default. This limit can be changed via `spring.cloud.config.server.monitor.max-paths`. If a payload contains more paths than the limit, remaining paths are skipped and a warning is logged. When repositories modify many files in a single commit, monitor this warning so applications do not silently miss notifications.

## 5. Repository URLs and `refresh-rate`

When a webhook payload matches a known Git repository, Config Server can expire that repository's `refresh-rate` before sending notifications. Subsequent configuration requests can then fetch the new commit immediately instead of waiting out the regular refresh interval.

Repositories are matched by URLs in the payload—for example GitHub's `repository.clone_url` or `repository.ssh_url`, or GitLab's `project.git_http_url` or `project.git_ssh_url`. Config Server compares host and repository path against the configured URL; matching tolerates differences in protocol, credentials, SSH username, and port, and ignores leading/trailing slashes and a trailing `.git` suffix.

If the payload has no matching URL, Config Server may still broadcast notifications to applications derived from file paths, without expiring the repository's refresh interval. Refreshed clients may then re-read the stale local clone until the refresh interval expires.

Investigate this scenario by checking:

- Repository URL in Config Server configuration.
- Repository URL in the webhook payload.
- Repository matching and Git fetch logs.
- Git backend `refresh-rate`.
- Commit SHA returned by the Environment API after the webhook.

Do not conclude Config Server fetched the new commit merely because an event was published. If the repository failed to match, clients can be notified yet still read old configuration.

## 6. Config Server Publishing `RefreshRemoteApplicationEvent`

After authenticating the webhook and identifying target applications, Config Server publishes `RefreshRemoteApplicationEvent`. The event carries routing metadata so matching Config Clients receive the notification. Clients then re-fetch `Environment` from Config Server.

Events flow over the Bus only when Spring Cloud Bus is enabled on both Config Server and client applications. If Config Server lacks the Bus starter or a client does not join the Bus, the webhook may be accepted while that client never receives the Bus event.

Minimum checks:

- Config Server has `spring-cloud-config-monitor` and a Bus binder.
- Config Server connects to the broker successfully.
- Config Client has the matching Bus starter and connects to the same broker/destination.
- `spring.cloud.bus.id` is unique per instance.
- The event destination matches the IDs of the target clients.

If Bus is unavailable, Config Monitor can use an HTTP notifier when `DiscoveryClient` is on the classpath. The HTTP notifier discovers service instances and POSTs to each instance's refresh endpoint; this defaults to `/actuator/refresh` and can be customized per service. This is a different mechanism from Bus and requires target clients to expose the refresh endpoint. Identify which notifier your system uses before investigating.

## 7. Tracking Sent Events and ACKs

Spring Cloud Bus supports tracing `RemoteApplicationEvent`s. Enable tracing:

```yaml
spring:
  cloud:
    bus:
      trace:
        enabled: true

management:
  endpoints:
    web:
      exposure:
        include: health,info,bustrace
```

In current versions, traces are read at `/actuator/bustrace`. Some older versions use different endpoints or trace integrations; check documentation for your exact release train. The trace endpoint exposes internal operational details, so expose it only on the management network and require authentication.

A trace record may look like:

```json
{
  "timestamp": "2026-11-27T10:15:30Z",
  "origin": "config-server:8888",
  "signal": "spring.cloud.bus.sent",
  "type": "RefreshRemoteApplicationEvent",
  "id": "9a0f2b1c-4a11-4c22-9d22-5c8c2a1d1e10",
  "destination": "catalog-service:**"
}
```

Commonly observed signals:

| Signal | Meaning |
|---|---|
| `spring.cloud.bus.sent` | Instance published the event onto the Bus. |
| `spring.cloud.bus.ack` | Instance received the event and emitted an ACK. |

Traces can be collected from `TraceRepository`; the current default is `InMemoryTraceRepository` if present, or applications can supply a custom implementation. In-memory storage is not durable audit storage: data is lost on restart and bounded in capacity. For production systems, forward required metadata to a centralized logging/tracing platform or implement a persistent repository.

An ACK proves an instance received the event under Bus mechanics. It does not prove Config Server returned the new revision, every bean rebound cleanly, or business behavior is using the new values. Additional checks are required at Config Client and the application level.

## 8. Comparing Expected ACKs Against Live Instances

To detect clients that missed an event, you need to know which set of instances should have received it. Obtain that set from your orchestrator, service registry, or deployment inventory, then compare against ACKs by event ID and destination.

Example reconciliation table:

| Instance | In Inventory? | ACK Received? | Outcome |
|---|---:|---:|---|
| `catalog-service:8081:pod-a` | Yes | Yes | Event received; check refresh result. |
| `catalog-service:8081:pod-b` | Yes | No | Investigate broker, ID, destination, or instance health. |
| `catalog-service:8081:pod-c` | Yes | Yes | Event received; check revision marker. |
| `catalog-service:8081:pod-d` | No longer running | No | Exclude from expected ACK set if cleanly scaled down. |

Do not count total ACKs blindly against a static replica count. Autoscaling can add or remove instances mid-broadcast. Capture the inventory snapshot when the event is emitted, tie it to the event ID, and reconcile surviving instances within a defined time window.

`spring.cloud.bus.id` must be unique. If multiple instances share the same ID, routing and reconciliation become ambiguous. Destinations can also target a single service or pattern; compare ACKs against the exact intended target set rather than the whole fleet.

## 9. Why Do Clients Miss Changes?

Common causes:

| Stage | Cause | Symptom |
|---|---|---|
| Git provider | Webhook not sent, wrong URL, or delivery retried/failed | Provider reports failed delivery or no delivery record exists. |
| `/monitor` | Wrong secret, invalid signature, or endpoint blocked | HTTP 403, 404, or timeout on webhook delivery. |
| Path mapping | File did not map to expected application or was ignored | Config Server accepts webhook without generating expected destination. |
| Repository fetch | URL mismatch left `refresh-rate` unexpired; Git fetch failed | Event published yet Environment API still returns old version. |
| Bus publisher | Bus disabled on Config Server or broker publish failed | Missing `spring.cloud.bus.sent`. |
| Broker | Credentials, ACLs, topic/queue, network, or consumer lag | Event published yet clients do not ACK. |
| Bus routing | Wrong destination or duplicate Bus IDs | Subset of instances misses the event. |
| Config Client | Missing Bus starter, client offline, or unsubscribed | Instance present in inventory without an ACK. |
| Refresh | Client receives event yet Config Server is unreachable | ACK present, but refresh logs show errors or revision stays unchanged. |
| Bean lifecycle | Bean does not support rebind/refresh or retains copied values | Environment updates yet application behavior still uses old values. |

Separating "did not receive the event" from "received it but failed to apply it" is the most important step in triage.

## 10. Verifying Config Client Loaded the New Revision

After a client ACKs the event, verify it can fetch the right configuration. Call the Environment API directly on each Config Server replica using the matching application, profile, and label:

```bash
curl -H "Accept: application/json" \
  https://config-a.internal:8888/catalog-service/prod/release-2026-11-27
```

Inspect `label`, `version`, and `propertySources`. If Config Server returns the new commit while the client still uses old values, focus investigation on the client: refresh requests, Config Server access permissions, bind errors, `@RefreshScope`, `@ConfigurationProperties`, or singleton beans holding stale state.

Include a non-sensitive release marker in configuration, such as:

```yaml
config:
  release:
    id: catalog-prod-2026-11-27.2
```

Applications can record this marker post-refresh in logs, metrics, or a secured internal endpoint. Markers let you reconcile effective configuration revisions without logging the entire `Environment`. Never use secrets, tokens, or sensitive values as markers.

When tracking bean state post-refresh, record safe status fields like revision markers, successful refresh count, and latest refresh timestamp. Never log passwords or entire `PropertySource`s.

## 11. Distinguishing Config Server Fetch from Bus Refresh

A webhook does not necessarily fetch the repository immediately upon receipt. With a Git backend, the notification may simply expire the repository's refresh interval; the subsequent configuration request fetches the new revision. Track these separately:

1. Did the webhook reach Config Server?
2. Did the repository URL match and expire the refresh interval?
3. Did Config Server fetch the new commit?
4. Was the Bus event published?
5. Did clients receive and reload configuration?

If step 3 has not occurred, even a successful client refresh may load old configuration. If step 3 succeeded without step 4, inspect the Bus publisher. If step 4 succeeded while an instance did not ACK, inspect the broker and that client.

In deployments with multiple Config Server replicas, inspect `version` on each replica. If servers return different revisions for the same label, synchronize Git fetches/repository caches before issuing another fleet-wide refresh.

## 12. Retries, Duplicate Webhooks, and Repeated Events

Git providers or proxies may re-send webhooks when responses are lost or time out. A single push can also contain multiple commits and many changed files. Systems should tolerate duplicate or closely spaced notifications.

Guidelines:

- Store delivery IDs and commit SHAs to correlate redeliveries.
- Do not assume webhooks are delivered exactly once.
- Coalesce closely spaced changes when release workflows allow to avoid continuous refreshes.
- Refreshes should pull the latest state from Config Server/Git rather than treating the webhook payload as a direct configuration source.
- Keep event handlers and listeners safe for repeated execution.
- Track refresh counts per application and completion durations.

If a webhook is processed twice, clients may refresh twice. This adds minor load but should not corrupt state. If refresh listeners trigger custom side effects, design them to be idempotent and avoid non-repeatable actions inside listeners.

## 13. Catch-Up Refresh for Clients That Missed Events

Bus events prompt clients to synchronize promptly; never treat them as the sole guarantee that every instance stays in sync. Maintain a reconciliation workflow for missing ACKs or drifted revision markers.

Catch-up refresh workflow:

1. Snapshot running instance inventory and the release's target revision.
2. Compare event ID/destination against each instance's ACK.
3. Verify Config Server replicas return the target revision.
4. For instances missing an ACK, confirm they are alive and connected to the broker.
5. Send a targeted refresh to that instance/service or call its local refresh endpoint per runbook.
6. Verify the revision marker and health after refresh.
7. If an instance remains drifted, perform a controlled restart or drain it from traffic until synchronized.
8. Record reconciliation outcomes in the release record.

Do not re-broadcast across the entire Bus just because one instance missed an ACK. Destination-targeted refreshes reduce load and avoid unnecessary churn on already updated clients.

If an instance was offline while an event was broadcast, whether it receives missed messages on return depends on the broker, binder, and subscription topology. Do not assume every Bus setup retains events for offline instances. When an instance restarts, verify it reads the current label/revision and run catch-up refreshes if needed.

## 14. Alerts and SLOs for the Change Flow

Alerts can be structured per stage:

| Metric | Suggested Alert | Meaning |
|---|---|---|
| Webhook delivery failure | Consecutive delivery errors or no delivery after release | Git provider cannot reach Config Server. |
| `/monitor` 401/403/5xx | Sudden spike or threshold breach | Secret/signature, security, or server errors. |
| Repository revision lag | Config Server not serving target SHA past deadline | Git fetch/cache not updated. |
| Bus publish failure | Publish errors or missing sent trace | Config Server failed to emit event. |
| ACK coverage | ACK ratio below target inventory past deadline | Clients failed to receive event. |
| Client refresh failure | Refresh or Environment fetch errors | Client received event yet failed to load config. |
| Revision marker mismatch | Instances still reporting old marker post-rollout | Clients have not applied target release. |
| Broker backlog/consumer lag | Queue depth or lag exceeds threshold | Broker or consumers falling behind. |

An SLO can measure elapsed time from commit merge until 99% of target instances report the new revision marker. Explicitly define the target instance set, time window, scale-down exclusions, and refresh success criteria. Never use webhook 2xx count as the sole SLO.

## 15. Runbook for Investigating a Missed Client

Suppose release `catalog-prod-2026-11-27.2` was published, yet `catalog-service:pod-b` still reports the old marker.

| Step | Check | If Failing |
|---|---|---|
| 1 | Are the Git commit and changed file paths correct? | Fix commit/paths or cut a new release. |
| 2 | Did webhook delivery reach `/monitor` and return 2xx? | Check URL, network, provider delivery logs, and webhook secret. |
| 3 | Did Config Server recognize the right paths and application? | Check extractor, ignored paths, and `max-paths`. |
| 4 | Does Config Server return the new version? | Check repository URL matching, `refresh-rate`, and Git fetch. |
| 5 | Is there a `spring.cloud.bus.sent` trace for the event ID? | Check Bus activation on Config Server and broker publishing. |
| 6 | Did Pod B ACK the same event ID? | Check Bus ID, destination, broker ACLs/lag, and consumer connection. |
| 7 | Did Pod B log a successful refresh? | Check Config Server access, profile/label, and bind errors. |
| 8 | Did the marker change? | Check bean lifecycles; run a catch-up refresh or controlled restart. |

After resolution, record the event ID, commit SHA, Config Server version, instance ID, and final outcome. Automate reconciliation where possible while keeping step-by-step evidence inspectable by humans.

## 16. Key Takeaways

- `spring-cloud-config-monitor` provides `/monitor`; Spring Cloud Bus must be enabled on both Config Server and Config Clients.
- Webhook secrets are configured per provider; requests with invalid signatures/tokens are rejected.
- By default, Config Monitor maps file paths to applications; `application.*` files can affect all applications.
- `ignored-paths` skips files that do not require refresh; `max-paths` processes up to 20 paths per notification by default.
- Matching repository URLs in payloads can expire `refresh-rate`; unmatched payloads may still emit events while repositories have not yet fetched new commits.
- `spring.cloud.bus.trace.enabled=true` with `bustrace` exposure lets you observe sent events and ACKs per instance.
- ACKs prove an instance received the event under Bus mechanics, not that beans applied new configuration.
- Reconcile ACKs against instance inventory, event IDs, and destinations; Bus IDs must be unique.
- Git is the source of truth; webhooks and Bus are notification signals, so reconciliation is needed for clients that miss events.
- Track safe revision markers, broker lag, refresh failures, and convergence time; never log secrets or full `Environment` dumps.

End-to-end observability distinguishes rejected webhooks, unfetched repositories, events never reaching the broker, missed client deliveries, and unapplied bean configurations. Combining traces, ACKs, revision markers, and periodic reconciliation lets operations teams catch drifted instances and bring them to the target revision without refreshing the entire fleet.

## References

- [Spring Cloud Config – Push Notifications and Spring Cloud Bus](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-bus.html)
- [Spring Cloud Bus – Configuration and Tracing](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/configuration.html)
- [Spring Cloud Bus – Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html)
