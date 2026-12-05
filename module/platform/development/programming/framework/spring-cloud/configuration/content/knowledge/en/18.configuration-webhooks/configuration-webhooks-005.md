# Integrating GitHub or GitLab and verifying webhooks by version

When configuration in Git changes, Spring Cloud Config Server can receive webhooks from GitHub or GitLab to notify applications that need to refresh. Webhooks automate the detection of new commits, but the HTTP request itself is only a signal: Config Server must parse the payload, identify affected applications, route an event through Spring Cloud Bus or send HTTP refreshes to clients, and protect the endpoint from forged requests.

The integration must be verified against the exact Spring Cloud Config version you are running. How `/monitor` is enabled dates back to earlier versions, but secret verification mechanisms and notifier options have changed. In particular, older releases have webhook authentication vulnerabilities disclosed by Spring in 2026. Do not copy configuration from newer documentation and apply it to an older server without checking the release notes and security advisories.

## 1. Webhook flow from Git to applications

A basic flow consists of these steps:

```text
Developer pushes commit
        |
        v
GitHub / GitLab creates webhook delivery
        |
        v
POST https://config.example.com/monitor
        |
        v
Config Server verifies secret/signature
        |
        v
spring-cloud-config-monitor parses payload
        |
        v
Finds changed configuration files
        |
        v
Maps files to applications to refresh
        |
        v
Spring Cloud Bus or HTTP notifier
        |
        v
Config Client refreshes Environment and supported beans
```

Webhooks do not replace the Git backend. The commit must be pushed to the repository that Config Server reads from. A webhook only notifies that a change occurred; Config Server and clients still must obtain the contents of the new commit. If Config Server has not fetched the commit yet, clients may refresh and receive stale configuration.

## 2. Components needed on Config Server

Config Server needs the `spring-cloud-config-monitor` dependency to handle webhooks. Maven example, omitting individual versions when the project manages Spring Cloud via a BOM:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-config-server</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-config-monitor</artifactId>
</dependency>
```

The Config Server application still needs `@EnableConfigServer` enabled and the Git backend configured as usual. When integrating with Spring Cloud Bus, add the corresponding binder, such as RabbitMQ:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bus-amqp</artifactId>
</dependency>
```

Or use Kafka if the system operates on Kafka:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bus-kafka</artifactId>
</dependency>
```

Config Client applications must also participate in the Bus if they are to receive `RefreshRemoteApplicationEvent` over the broker. Having the Bus on Config Server without the Bus on clients means events will not reach clients via the Bus mechanism.

In current versions that support the HTTP property-path notifier, Config Server can send HTTP refreshes directly to each client when the Bus is absent. This mechanism requires a `DiscoveryClient` on the classpath, and clients must expose the appropriate refresh endpoint. Choosing a notifier is covered in Section 7; do not assume every older version shares this behavior.

## 3. The `/monitor` endpoint and routing

By default, webhooks send an HTTP `POST` to:

```text
https://config.example.com/monitor
```

If Config Server is deployed under a context path, Config Server prefix, or reverse proxy prefix, the webhook URL must include those exact path segments. For example, if the server uses context path `/platform`, the public endpoint may be `/platform/monitor`.

The path must be reachable from the Git provider's webhook infrastructure. If Config Server lives only inside a private network, a controlled ingress/gateway is needed to receive webhooks and forward requests to the server. Do not expose the entire Config Server API to the Internet merely to receive a single notification endpoint.

## 4. Configuring a webhook on GitHub

In the GitHub repository holding configuration:

1. Open **Settings → Webhooks → Add webhook**.
2. Set Payload URL to `https://config.example.com/monitor`.
3. Select content type `application/json`.
4. Enter a high-entropy random secret in the Secret field.
5. Select `Just the push event` if you only need refreshes when commits are pushed.
6. Save the webhook and use Recent Deliveries to inspect requests and responses.

GitHub sends a `POST` with a JSON payload containing repository metadata and a list of commits. The `X-GitHub-Event` header indicates the event type; for push events, the value is `push`. A push payload contains lists of added, modified, or removed files per commit. Spring Cloud Config uses this path information to determine which applications need to refresh.

GitHub signs the raw request body using HMAC-SHA256. The signature is sent in the header:

```text
X-Hub-Signature-256: sha256=<hex-digest>
```

Config Server versions with webhook secret validation support the property:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          github:
            webhook-secret: ${CONFIG_GITHUB_WEBHOOK_SECRET}
```

`CONFIG_GITHUB_WEBHOOK_SECRET` must match the exact secret entered in GitHub's webhook settings. Supply the value via a secret manager or deployment platform environment variable; never commit secrets to the configuration repository.

The signature is computed over the raw body. If a reverse proxy or middleware reads and re-serializes the JSON before forwarding, the body bytes may change and the signature will no longer validate. Preserve the original request body and verification headers when proxying.

## 5. Configuring a webhook on GitLab

In the GitLab project or group holding configuration:

1. Open **Settings → Webhooks**.
2. Enter URL `https://config.example.com/monitor`.
3. Configure a Secret token using the compatible mechanism supported by your Config Server.
4. Enable `Push events`; only enable other events if their handling is clearly defined.
5. Save the webhook and click Test to send a Push Hook.
6. Inspect Recent events to check the request, response, status, and response time.

GitLab sends the event header:

```text
X-Gitlab-Event: Push Hook
```

With the traditional Secret token, GitLab sends the token value in:

```text
X-Gitlab-Token: <secret-token>
```

Config Server versions supporting webhook secret validation use the property:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          gitlab:
            webhook-secret: ${CONFIG_GITLAB_WEBHOOK_SECRET}
```

`CONFIG_GITLAB_WEBHOOK_SECRET` must match the Secret token configured on the webhook. This is the GitLab verification method described in current Spring Cloud Config documentation.

### Note for GitLab 19.0 and later: signing tokens

GitLab 19.0 introduced signing tokens following the Standard Webhooks specification. When using a signing token, GitLab sends the `webhook-id`, `webhook-timestamp`, and `webhook-signature` headers; an HMAC-SHA256 signature is computed over a string combining the message ID, timestamp, and raw body. This mechanism is stronger than passing a Secret token directly in `X-Gitlab-Token`.

However, the webhook verification table in Spring Cloud Config 5.0.x/5.1.x currently documents GitLab using `X-Gitlab-Token` and does not list `webhook-signature` as a built-in verification mechanism. Therefore, do not assume that merely enabling a GitLab signing token enables Config Server to verify the request.

If direct compatibility with Config Server's built-in validator is needed, retain the Secret token so GitLab sends `X-Gitlab-Token` and configure `gitlab.webhook-secret` on Config Server. GitLab allows using a signing token alongside a Secret token during transition, though Config Server continues validating via the supported `X-Gitlab-Token` header. If security policy mandates using only Standard Webhooks signing tokens, place a dedicated gateway/receiver in front to verify `webhook-signature` before forwarding notifications to Config Server, or use an integration confirmed to support that mechanism.

## 6. How does Config Server determine which applications to refresh?

`spring-cloud-config-monitor` uses a `PropertyPathNotificationExtractor` to turn headers and payload into a list of changed file paths. The default extractor supports payloads from GitHub, GitLab, and several other providers. It does not refresh every application unconditionally; Config Server matches paths against application names.

Examples:

| Changed file in Git | Targeted application |
|---|---|
| `order-service.yml` | `order-service` |
| `order-service-prod.yml` | `order-service` |
| `inventory-service-prod.yml` | `inventory-service` |
| `application.yml` | All applications |

Application-named files narrow the refresh scope. `application.*` files are shared configuration; modifying them can affect multiple applications and result in a broader broadcast.

If your repository uses custom directory layouts or naming rules, inspect the actual paths sent by the webhook. You can customize `PropertyPathNotificationExtractor` when the payload or mapping rules do not fit. The interface accepts HTTP headers and payload and returns the list of changed paths; customizing the extractor must be accompanied by tests using real GitHub/GitLab payloads.

### Ignoring files that do not need refreshes

Non-configuration paths can be excluded using regular expressions:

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
```

Each expression is matched against the full webhook path. Ignored paths are excluded before determining which applications need to refresh.

Config Server processes at most 20 paths per notification by default. You can raise this limit with:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          max-paths: 50
```

If a payload contains more paths than the limit, remaining paths are not processed and the server logs a warning. Set the limit according to realistic change sizes to avoid overload from large payloads.

## 7. From webhook to client: Spring Cloud Bus or HTTP notifier

### Option A: Spring Cloud Bus

When Spring Cloud Bus is enabled on both Config Server and Config Clients, monitor sends `RefreshRemoteApplicationEvent` to targeted applications. The broker can be RabbitMQ or Kafka depending on the binder.

Flow:

```text
GitHub/GitLab webhook
        |
        v
Config Server /monitor
        |
        v
PropertyPathNotificationExtractor
        |
        v
RefreshRemoteApplicationEvent
        |
        v
RabbitMQ / Kafka
        |
        v
Config Clients receive event
        |
        v
Refresh Environment / refresh-aware beans
```

For the Bus to work, you need:

- `spring-cloud-config-monitor` on Config Server.
- The Bus starter and broker configuration on Config Server.
- The Bus starter and matching broker configuration on clients that need to receive events.
- Network, credentials, and broker topology permitting server/client publish and subscribe.
- Application IDs/destinations set properly when events need to be scoped per service.

If the Bus is only on Config Server or only on clients, events cannot complete the route. The webhook may be received, yet applications will not refresh.

### Option B: HTTP property-path notifier

Spring Cloud Config 5.1.0 documentation describes an HTTP notifier used automatically when Spring Cloud Bus is unavailable. The notifier looks up application instances via `DiscoveryClient` and sends a `POST` to each instance's refresh endpoint. A Discovery Client implementation must be on the classpath, and clients must expose the corresponding endpoint.

The default endpoint is:

```text
/actuator/refresh
```

Per-application endpoints can be configured:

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

Or `refresh-endpoint` metadata can be supplied on `ServiceInstance`. Per-application endpoint configuration takes precedence over instance metadata. Target clients must expose the chosen endpoint and protect it with authentication/authorization.

This HTTP notifier is documented in 5.1.0; do not assume older releases have identical behavior just because they have `/monitor`. For 4.3.x or 5.0.x, check the documentation for your exact minor version and dependency graph before designing a Bus-less setup.

## 8. A webhook does not mean Git fetch has completed

When Config Server receives a notification, it identifies the affected repository and applications. In 5.1.0 documentation, if the payload contains a repository URL matching the configured Git URI, Config Server can expire that repository's `refresh-rate` so the next configuration request fetches the new commit immediately without waiting for the refresh interval to elapse.

Repository URL matching is performed by host and repository path; protocol, credentials, SSH username, and port do not determine the match in current documentation. GitHub payloads typically contain `repository.clone_url` or `repository.ssh_url`; GitLab contains `project.git_http_url` or `project.git_ssh_url`.

On versions lacking notification-driven refresh-interval expiration, Git update behavior depends on `spring.cloud.config.server.git.refreshRate` and how the repository is fetched. If `refreshRate` is greater than 0, there may be a delay before the new commit appears in Config Server responses. Do not equate a successful webhook response with clients being guaranteed to receive the new commit.

## 9. Verifying webhook secrets and securing `/monitor`

The `/monitor` endpoint can trigger configuration refreshes. If outsiders can invoke the endpoint without verification, they can trigger forged refreshes, load the broker/clients, or cause unscheduled configuration reads. Therefore, verify webhooks at the receiving layer, use TLS, and restrict access paths.

In Spring Cloud Config versions supporting webhook secret validation, the built-in mechanism is described as follows:

| Provider | Verification method | Header | Config Server property |
|---|---|---|---|
| GitHub | HMAC-SHA256 over raw request body | `X-Hub-Signature-256: sha256=<hex>` | `spring.cloud.config.server.monitor.github.webhook-secret` |
| GitLab | Plaintext secret token match | `X-Gitlab-Token` | `spring.cloud.config.server.monitor.gitlab.webhook-secret` |

Example declaring both secrets via environment variables:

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

If no webhook secret is configured, versions with the validation filter enabled by default will reject incoming webhooks. Configure the secret for every provider the server should accept. When a secret is invalid or missing, the endpoint returns `403 Forbidden`.

Do not disable validation globally in production. `validation-filter-enabled: false` disables the filter; `validation-enabled: false` disables validation for a provider while still processing events; `enabled: false` disables the provider integration entirely. These options are only suitable for controlled testing or when an upstream gateway layer already verifies requests under a reviewed security design.

Beyond secret validation:

- Expose the webhook endpoint only over HTTPS.
- Restrict source networks at the ingress/firewall when possible, without substituting IP allowlists for signatures/secrets.
- Configure appropriate request body size limits and rate limits.
- Never log `X-Gitlab-Token`, signatures, or sensitive raw payloads.
- Separate `/monitor` access permissions from config-reading APIs and Actuator endpoints.
- Monitor delivery counts, HTTP status codes, latency, and emitted refresh events.
- Design for safe duplicate handling; webhooks may be redelivered on provider timeouts or manual operator redeliveries.

## 10. Verifying versions and security patches

Webhook secret validation does not appear in every release's documentation. For example, Spring Cloud Config 4.3.4 documentation describes `/monitor` and the Bus without listing webhook secret validation. Documentation for 5.0.7 and 5.1.0 includes a Webhook Secret Validation section with the GitHub/GitLab properties shown above.

Spring published CVE-2026-47837 regarding unauthenticated webhook requests to `/monitor`. The advisory lists affected ranges and fixes as follows:

| Spring Cloud Config branch | Affected versions | Fix noted in advisory |
|---|---|---|
| 5.0.x | 5.0.0 to 5.0.4 | 5.0.5 (OSS) |
| 4.3.x | 4.3.0 to 4.3.4 | 4.3.5 (Enterprise Support Only) |
| 4.0.x to 4.2.x | 4.0.0 to 4.2.8 | 4.2.9 (Enterprise Support Only) |
| 3.1.x | 3.1.14 and earlier | 3.1.15 (Enterprise Support Only) |

Advisory CVE-2026-59315 also notes the version ranges above as affected by a denial-of-service vulnerability via monitor payloads along with the corresponding fixes. For OSS deployments, prioritize upgrading to a patched release on a supported branch; at the time of writing, Spring Cloud Config 5.0.7 and 5.1.0 document webhook validation. For enterprise branches, follow the vendor's support matrix and patch releases.

Do not check only the version of `spring-cloud-config-server`. Inspect the actual version of `spring-cloud-config-monitor` in the dependency tree/runtime classpath; avoid pulling mismatched versions of server and monitor. Use a Spring Cloud BOM compatible with your project's Spring Boot version rather than overriding individual modules without checking the release train.

After upgrading, verify with positive and negative tests:

- GitHub webhook with the valid secret is accepted.
- GitHub request missing or having an invalid `X-Hub-Signature-256` is rejected.
- GitLab request with the valid `X-Gitlab-Token` is accepted.
- GitLab request missing or having an invalid token is rejected.
- Unauthenticated payloads do not generate refresh events.
- Provider and server use the same secret after secret rotation.

## 11. Inspecting deliveries and refresh results

### Inspecting from GitHub

Under **Settings → Webhooks → Recent Deliveries**:

1. Select a delivery with event `push`.
2. Confirm the URL and HTTP method is `POST`.
3. Check request headers for `X-GitHub-Event: push` and `X-Hub-Signature-256`.
4. Inspect Config Server's response status and body.
5. If it failed, use Redeliver after fixing the endpoint or secret.

### Inspecting from GitLab

Under **Settings → Webhooks → Recent events**:

1. Select a Push Hook delivery.
2. Check `X-Gitlab-Event` and `X-Gitlab-Token` if using a Secret token.
3. Inspect request/response details and HTTP status.
4. Use Test → Push events to resend a test event.
5. Verify the webhook has not been auto-disabled due to consecutive failures.

### Inspecting on Config Server and clients

Monitor Config Server logs to confirm the request reached `/monitor`, the extractor recognized the paths, target applications were identified, and the notifier was invoked. If using the Bus, check broker publish/subscribe activity and client logs receiving `RefreshRemoteApplicationEvent`. If using the HTTP notifier, verify `DiscoveryClient` found instances and client refresh endpoints returned success responses.

Finally, query Config Server's Environment API and Actuator `env`/`configprops` on clients to confirm values changed. A 2xx webhook HTTP response only proves the endpoint received/processed the request; it does not prove every bean in the application refreshed successfully.

## 12. Common error codes

| Outcome | Possible cause | Resolution |
|---|---|---|
| `2xx` but clients have not updated config | Webhook received, but Bus/client notifier did not run, Git has not fetched the new commit, or bean does not support refresh | Check monitor logs, broker/`DiscoveryClient`, Git refresh, and client values |
| `403 Forbidden` | Missing/wrong webhook secret or mismatched signature/token | Compare secret on provider and Config Server; check whether a proxy altered the raw body |
| `404 Not Found` | Wrong URL, context path, Config Server prefix, or proxy route | Call the exact `/monitor` path over the public route and inspect rewrites |
| `400 Bad Request` | Payload/event does not match a format supported by the extractor | Check event type, content type, and payload; check extractor/version |
| `5xx` | Error processing monitor, broker, Git backend, or notifier | Inspect stack trace, Git URI, broker, and client endpoints |
| Timeout | Slow Config Server/gateway response or overloaded backend | Offload heavy processing asynchronously if using a custom receiver; check Git fetch and broker |
| Some applications refresh, others do not | File path did not match application or was excluded by `ignored-paths` | Check path list and mapping rules |
| GitLab auto-disables webhook | Multiple consecutive deliveries returned errors or timed out | Fix endpoint, secret, TLS, and response latency; send a test event to re-enable |

## 13. Production deployment checklist

| Check | Passing criteria |
|---|---|
| Version | Config Server and config-monitor run patched versions; BOM and Spring Boot are compatible |
| Dependencies | `spring-cloud-config-monitor` present; Bus binder or `DiscoveryClient` matches chosen notifier |
| URL | Webhook points to exact HTTPS URL, context path/prefix, and ingress route |
| Events | Only Push events enabled if target is configuration commit changes |
| Secret | GitHub HMAC or GitLab token configured to match provider |
| GitLab signing token | Compatible header mechanism confirmed; do not assume `webhook-signature` is supported by built-in validator |
| Payload | Extractor accurately identifies changed file paths and target applications |
| Scope | `ignored-paths` and `max-paths` match repository structure |
| Notifier | Bus present on server/clients or HTTP notifier has `DiscoveryClient` and refresh endpoints |
| Git freshness | Config Server fetches new commits; `refresh-rate` does not cause unexpected stale reads |
| Security | `/monitor` verifies secrets, restricts networks, enforces TLS, rate-limits, and sanitizes logs |
| Observability | Delivery history, request IDs, monitor logs, Bus/notifier metrics, and client value checks in place |
| Recovery | Procedures ready for secret rotation, webhook redelivery, and configuration commit rollback |

## 14. Key takeaways

- `spring-cloud-config-monitor` provides notification intake at `/monitor`; webhooks are typically HTTP `POST`.
- GitHub push uses `X-GitHub-Event: push`; GitLab push uses `X-Gitlab-Event: Push Hook`.
- By default, the extractor uses changed file paths to identify applications; `application.*` files can impact all applications.
- `ignored-paths` excludes files that do not need refreshes; `max-paths` processes up to 20 paths per notification by default.
- `RefreshRemoteApplicationEvent` over the Bus requires the Bus on both Config Server and Config Clients.
- The HTTP property-path notifier is documented in 5.1.0 when the Bus is unavailable; it requires `DiscoveryClient` and client refresh endpoints.
- GitHub uses HMAC-SHA256 in `X-Hub-Signature-256`; Config Server's built-in GitLab validation uses `X-Gitlab-Token`.
- Do not assume the newer GitLab Standard Webhooks signing token is supported by the built-in validator unless your release documentation lists that header.
- Upgrade away from versions affected by CVE-2026-47837 and CVE-2026-59315; verify the exact `spring-cloud-config-monitor` artifact version.
- A 2xx webhook response does not guarantee beans updated their values; verify Git fetch, event delivery, and client-side Environment/beans.

Webhooks turn a configuration commit into an automated refresh signal. A reliable integration simultaneously requires the right endpoint, payload extractor, notifier, Git freshness, and provider identity verification. Verify against the exact versions of Spring Cloud Config and GitLab/GitHub you operate; this prevents a webhook that looks active on paper from failing to refresh clients or exposing a monitor endpoint to forged requests.

## References

- [Spring Cloud Config 5.1 — Push Notifications and Spring Cloud Bus](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-bus.html)
- [Spring Cloud Config 5.0 — Push Notifications and Spring Cloud Bus](https://docs.spring.io/spring-cloud-config/reference/5.0/server/push-notifications-and-bus.html)
- [Spring Cloud Config 4.3 — Push Notifications and Spring Cloud Bus](https://docs.spring.io/spring-cloud-config/reference/4.3/server/push-notifications-and-bus.html)
- [Spring Security Advisory CVE-2026-47837 — Monitor endpoint webhook validation](https://spring.io/security/cve-2026-47837/)
- [Spring Security Advisory CVE-2026-59315 — Config Monitor denial of service](https://spring.io/security/cve-2026-59315/)
- [GitHub Docs — Validating webhook deliveries](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries)
- [GitHub Docs — Webhook events and payloads](https://docs.github.com/en/webhooks/webhook-events-and-payloads)
- [GitLab Docs — Webhooks and signing tokens](https://docs.gitlab.com/user/project/integrations/webhooks/)
