# Controlling duplicate requests, sender origin, and path scope

Webhooks allow a configuration repository to notify the system when changes occur. When a Git provider sends a push event to Spring Cloud Config Monitor, Config Server can identify affected applications and publish a refresh event over Spring Cloud Bus. This mechanism shortens configuration distribution time, but because a webhook is an external HTTP request, it must be controlled for authenticity, duplication, and impact scope.

A webhook may be redelivered if the provider does not receive a timely response. Multiple commits may arrive close together; payloads may include files outside configuration scope; and a forged request may attempt to trigger a wide refresh. Therefore, the webhook endpoint should follow the principles of **verify sender first, check scope next, handle idempotently, and refresh only authorized applications**.

## 1. Webhook flow in Config architecture

With Spring Cloud Config Monitor, Config Server receives payloads from the Git provider at the commonly used `/monitor` endpoint. Monitor parses change details from the payload, identifies relevant paths, and creates refresh notifications for matching applications. When combined with Spring Cloud Bus, notifications are distributed through the broker to Config Clients.

```mermaid
flowchart TD
    G[Git provider] -->|Webhook push| W[Gateway / Webhook verifier]
    W -->|Authenticated and scope-filtered| M[Config Server Monitor]
    M -->|Refresh event| B[Spring Cloud Bus]
    B --> R[(RabbitMQ or Kafka)]
    R --> C1[Config Client A]
    R --> C2[Config Client B]
    C1 -->|Fetch new Environment| S[Config Server]
    C2 -->|Fetch new Environment| S
    S --> Repo[(Config repository)]
```

Each component has distinct responsibilities:

- **Git provider:** sends notifications about the repository, branch/ref, commit, and changed files.
- **Webhook verifier/gateway:** verifies signatures or tokens, restricts sender origins, filters events, and enforces idempotency policy.
- **Config Server Monitor:** interprets the payload according to supported providers/extractors and determines refresh notifications.
- **Spring Cloud Bus:** distributes events to nodes participating in the Bus.
- **Config Client:** queries Config Server using its own application, profile, and label.

Webhooks are not configuration storage and do not replace Git. The payload only signals that a change occurred; clients still fetch data from their configured configuration source.

## 2. Installing Config Monitor and Bus

Config Server requires the monitor library to receive and parse webhooks. If refresh events should propagate to multiple instances, Config Server and participating clients must include the Bus starter matching the organization's broker.

Maven example:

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

If using Kafka, replace `spring-cloud-starter-bus-amqp` with `spring-cloud-starter-bus-kafka`. Use a Spring Cloud BOM compatible with your Spring Boot version to manage Config, Monitor, Bus, and Stream binder versions.

Config Clients need the corresponding Bus starter if they are expected to receive events. Clients still need `spring-cloud-starter-config` to fetch configuration. Installing monitor on the server alone does not automatically connect clients to the broker.

The monitor endpoint is typically invoked via HTTP POST at `/monitor`. This is a Config Monitor endpoint, not the Actuator `env` or `refresh` endpoint. The path may differ if the application configures a context path or different routing; verify the actual mapping in your running version.

## 3. Why must webhooks be idempotent?

Git providers typically deliver webhooks with at-least-once semantics. If a provider sends a request and does not receive a response before timing out, it may resend the same delivery. Duplicate requests can also arise from network retries, gateway retries, or manual redeliveries.

If every received webhook triggers a refresh, a single change can produce multiple nearly identical refresh waves. Consequences may include:

- Many clients calling Config Server simultaneously within a short window.
- Unnecessary events flooding the broker.
- Noisy logs and metrics, making it hard to distinguish a single change from multiple retries.
- Repeated mass refreshes placing unnecessary load on applications.

Idempotency means that reprocessing the same delivery produces no unintended side effects. For webhooks, identify each delivery before publishing a refresh and persist a processing record so duplicate requests can be answered safely.

## 4. Using delivery IDs to detect duplicate requests

Prefer using the unique delivery identifier sent by the provider in headers. For example, GitHub provides `X-GitHub-Delivery`; `X-GitHub-Event` indicates the event type. Other providers have their own headers and rules, so consult the documentation of the provider being integrated.

A deduplication key can consist of:

```text
provider + repository + delivery-id
```

If a provider lacks a stable delivery ID, you can construct a key from repository, event type, ref, commit SHA, and normalized path set. This fallback key must be designed carefully because two valid events can share a commit while having different purposes or scopes.

Store delivery IDs in a shared data store such as a database or Redis using a unique constraint/atomic insert and an appropriate retention period. Do not rely solely on an in-memory `HashSet` inside one Config Server instance: with multiple replicas, each instance has separate memory and the same delivery could be processed multiple times across different nodes.

High-level processing flow:

1. Verify the request and read the delivery ID.
2. Create a delivery record in `RECEIVED` state via an atomic operation.
3. If the ID is already in `COMPLETED` state, return a 2xx response and do not emit another refresh.
4. If the ID is already `PROCESSING`, do not spawn a parallel job; return a response matching gateway/provider conventions.
5. If it is a new delivery, validate the payload, identify affected applications, and persist the job to a durable queue/outbox.
6. A worker processes the job, emits the refresh, and then updates the state to `COMPLETED` or `FAILED`.

Never mark a delivery `COMPLETED` before the job is durably persisted. If the process crashes after recording completed but before emitting the event, webhook retries would be discarded and the refresh could be lost. The inbox/outbox pattern or a durable queue closes this gap.

## 5. Responding properly so providers do not retry indefinitely

The webhook handler should acknowledge quickly once the request is verified and the job is durably persisted. Do not hold the HTTP request open waiting for all clients to finish refreshing, as that can take long enough to trigger provider timeouts.

Common response conventions:

| Scenario | Suggested response | Reason |
|---|---|---|
| Valid delivery, persisted to queue/outbox | `2xx` | Provider knows the request was accepted |
| Delivery ID already processed completely | `2xx` | Duplicate request was already handled previously |
| Invalid signature/token | `401` or `403` | Reject unauthenticated request |
| Event or repository not in allowlist | `403` or policy-defined rejection response | Disallow out-of-scope impact |
| Malformed payload | `400` | Provider or webhook configuration needs fixing |
| Transient error before durable persistence | `5xx` | Allows provider to retry per policy |

Specific status codes should align with the Git provider and gateway. What matters is returning success only after the delivery is durably accepted; if persistence fails and cannot be processed later, return an error so the provider can retry.

## 6. Verifying sender origin with signatures or tokens

Never trust a request merely because it calls `/monitor`. Endpoints can be discovered or called from sources other than your Git provider. Authenticate the request before allowing it to generate a refresh event.

Common approaches:

- **HMAC signature:** provider signs the raw request body using a webhook secret; the server recomputes the signature and compares.
- **Shared secret token:** provider sends a token in a dedicated header; the server compares it against a securely stored secret.
- **mTLS or gateway authentication:** gateway validates client certificates or credentials before forwarding requests.
- **IP allowlist:** accept only from published provider IP ranges as an additional defense layer.

With GitHub, you can verify `X-Hub-Signature-256` using HMAC-SHA256 over the exact raw body. Signatures must be compared in constant time; do not parse JSON and re-serialize it before computing HMAC because the byte sequence will differ from the original payload.

Illustrative Java example of a signature verification function using JDK 17:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class WebhookSignatureVerifier {

    private WebhookSignatureVerifier() {}

    public static boolean verifyGitHub(byte[] rawBody,
                                       String signatureHeader,
                                       String secret) throws Exception {
        if (signatureHeader == null || !signatureHeader.startsWith("sha256=")) {
            return false;
        }

        byte[] supplied;
        try {
            supplied = HexFormat.of().parseHex(
                signatureHeader.substring("sha256=".length()));
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (supplied.length != 32) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        byte[] expected = mac.doFinal(rawBody);
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

This is only the signature verification piece, not a complete webhook controller. Secrets must be retrieved from a secret manager, never hard-coded or committed to Git. Enforce secret length/policy, body size limits, and safe exception handling. For GitLab or other providers, use the headers and algorithms specified by that provider's documentation; do not apply GitHub's algorithm across all platforms.

Do not assume Spring Cloud Config Monitor automatically verifies every webhook signature type. If your version or extractor does not perform the authentication checks your system requires, place a verifier at the API gateway/reverse proxy or in a protective layer directly in front of the monitor endpoint.

## 7. Combining IP allowlists and repository checks

An IP allowlist reduces exposure, but should never be the sole authentication mechanism:

- Provider IP ranges can change; an update process from official sources is required.
- Proxies or load balancers can make the source address seen by the application differ from the true client address.
- `X-Forwarded-For` is only trustworthy when overwritten and properly configured by trusted proxies; never accept arbitrary values from the Internet.
- A valid source IP can still deliver events for the wrong repository if credentials or webhook secrets are misconfigured.

After verifying the signature/token, validate additional payload metadata:

- Repository must match the allowlisted repositories.
- Provider/event type must be in the registered event types, such as `push`.
- Ref must be an allowed branch or tag, such as `refs/heads/main`.
- If the payload includes an organization/project/installation ID, verify the expected tenant or organization.
- Commit SHA and repository URL must be consistent with the registered source when provided.

Never use a repository name supplied by the payload to dynamically construct clone/fetch URLs or access arbitrary backends. Allowed repositories must come from system allowlist configuration.

## 8. Restricting event and branch scope

Not every event from a Git provider should refresh configuration. Subscribe webhooks only to necessary events and apply additional filtering server-side.

Example policy:

| Condition | Handling |
|---|---|
| `push` event to `refs/heads/main` | Inspect allowed configuration files and publish corresponding refresh |
| Push to a feature branch | Ignore on production Config Server |
| Release tag created | Process only if release workflow requires it and label/tag is allowlisted |
| Pull request opened/closed | Typically do not refresh production since changes are not merged yet |
| Repository outside allowlist | Reject |
| Event contains no relevant configuration files | Record as ignored, do not publish refresh |

Event names and ref representations depend on the provider. For example, GitHub uses the `X-GitHub-Event` header and `ref` payload field; other providers may use different fields or headers. Normalize to an internal model after authentication.

## 9. Restricting changed file paths

Push payloads typically list added, modified, or removed files. Only paths within configuration scope should trigger refreshes.

Example repository structure:

```text
config-repo/
├── application.yml
├── application-production.yml
├── order-service.yml
├── order-service-production.yml
├── inventory-service.yml
├── inventory-service-staging.yml
└── docs/
    └── README.md
```

A path policy may specify:

- `application.yml` and `application-*.yml`: shared configuration, may affect multiple applications.
- `order-service.yml` and `order-service-*.yml`: configuration for `order-service`.
- `inventory-service.yml` and `inventory-service-*.yml`: configuration for `inventory-service`.
- `docs/**`, test files, or documentation: do not trigger refreshes.

This is the system's mapping convention. How Spring Cloud Config Monitor interprets payloads and turns file paths into application names depends on the extractor/provider and version. Test shared files, application-specific files, profile-specific files, and files in subdirectories before enabling production.

### Normalizing and validating paths

Before matching against an allowlist, normalize paths according to repository rules:

1. Accept only relative paths inside the repository.
2. Normalize path separators to `/`.
3. Reject empty paths, absolute paths, `..` segments, null bytes, and traversal patterns.
4. Never concatenate payload paths into filesystem paths to read arbitrary files.
5. Match against configured allowlists or patterns; never evaluate globs supplied by the payload.
6. Translate valid paths into applications/profiles via a controlled mapping table.

For example, `../secrets/prod.yml`, `/etc/passwd`, or `order-service/../../other.yml` must be rejected before being used in any refresh decision.

## 10. Identifying affected applications

Refresh scope should reflect actual configuration scope:

| Changed file | Expected scope | Notes |
|---|---|---|
| `application.yml` | Many or all applications using shared config | Verify Config Server's actual client scope |
| `application-production.yml` | Applications using the production profile and inheriting shared config | Refresh only affected clients per policy |
| `order-service.yml` | `order-service` | No need to refresh `inventory-service` if it does not use this source |
| `order-service-production.yml` | `order-service` with production profile | Identify the exact served profile |
| `docs/README.md` | No applications | Ignore |

Do not default every change to a fleet-wide broadcast refresh. A file specific to `order-service` should stay scoped to that application if your extractor and routing policy support it. Shared files like `application.yml` have broader scope and require a careful rollout workflow.

When multiple paths change in a single delivery, merge the set of affected applications before emitting events. A commit editing three files for the same application only needs one refresh request for that application, not three separate events.

## 11. Combining deduplication, coalescing, and stale-event protection

These three techniques solve three distinct problems:

- **Deduplication:** eliminates redeliveries of the exact same delivery.
- **Coalescing/debounce:** merges multiple valid deliveries arriving close together into one refresh wave to reduce load.
- **Ordering/stale-event guard:** prevents older or delayed events from regressing a release workflow into an unintended state.

For example, a push containing three consecutive commits to `main` may generate multiple webhooks in quick succession. The system can record every delivery ID, then coalesce by repository + ref + application set within a short window. During handling, clients query the current label they are configured to use.

Note: a webhook only signals change; a commit SHA in the payload does not automatically become the label requested by Config Clients. If a client pins an older tag or commit, a refresh will keep fetching that older label until deployment config changes. When using a mutable branch, Config Server must see the branch's new head before clients refresh.

Never use the payload timestamp as the sole proof of commit ordering. Compare commits/refs against the source repository or check the current head. If an older event arrives late, the refresh action should still cause clients to read the current authoritative source, rather than checking out an arbitrary commit from the payload.

## 12. Configuring and securing the `/monitor` endpoint

The monitor endpoint should be restricted to the exact path and HTTP method. For example, place a reverse proxy/API gateway in front to:

- Accept only `POST` to `/monitor`.
- Verify signatures/tokens before forwarding.
- Enforce request body size limits and timeouts.
- Restrict IPs to the provider's official ranges as an additional layer.
- Rate-limit by repository or credential.
- Forward the exact raw body and required verified headers.
- Avoid logging request bodies or signatures/secrets in access logs.

If using Spring Security directly, define dedicated rules protecting the monitor endpoint to avoid accidentally exposing administrative paths. CSRF policy must match webhook authentication: requests from providers do not carry browser session cookies, yet CSRF should not be disabled across the entire application just to let webhooks work.

For webhook endpoints, signature verification must run over the raw body before the payload is trusted. If the gateway verifies on the server's behalf, the link between the gateway and Config Server must also be secured so external clients cannot spoof authenticated headers.

## 13. Example internal processing policy

The following pseudocode illustrates the processing order. This is architectural logic, not a specific Spring Cloud Config Monitor API:

```text
handleWebhook(request):
    rawBody = readBodyWithSizeLimit(request)
    verifyProviderSignature(request.headers, rawBody)

    event = parseJson(rawBody)
    requireAllowedEventType(request.headers, event)
    requireAllowedRepository(event.repository)
    requireAllowedRef(event.ref)

    deliveryId = getProviderDeliveryId(request.headers)
    if deliveryId is already completed:
        return 2xx

    paths = normalizeAndValidateChangedPaths(event)
    applications = mapPathsToAllowedApplications(paths)
    if applications is empty:
        recordIgnoredDelivery(deliveryId)
        return 2xx

    persistInboxAndRefreshOutbox(deliveryId, event, applications)
    return 2xx
```

Downstream workers read the outbox, coalesce nearby refreshes if needed, publish events over the Bus, and update processing state. If the broker experiences a transient failure, workers retry the durable job; the webhook provider does not need to resend a payload that was already safely accepted.

## 14. Observability and auditing

Webhooks are a critical entry point in configuration distribution. Log enough metadata for investigation while avoiding secrets:

- Provider and event type.
- Normalized repository and allowed ref.
- Delivery ID, commit SHA, and receipt timestamp.
- Count of changed paths and mapped application set.
- Signature/token validation outcome and allow/deny decision.
- Deduplication, queue/outbox, and refresh emission status.
- Correlation ID linking webhook, Bus event, and client refresh.

Do not log full raw payloads, webhook secrets, Authorization headers, HMAC signatures, or configuration values. If payloads must be stored for auditing, enforce access controls, encryption, retention limits, and sensitive-field redaction.

Metrics to track include accepted/rejected deliveries, duplicate count, queue depth, time from webhook to refresh, Bus publish errors, and clients failing to acknowledge refreshes. Alert on unusual webhook bursts or a single repository generating excessive events.

## 15. Testing security and scope scenarios

Before putting webhooks into production, test at least these cases:

| Scenario | Expected outcome |
|---|---|
| Valid signature, valid repository/ref/path | Record delivery and emit refresh within allowed scope |
| Invalid or missing signature | Reject, do not create Bus event |
| Same delivery ID sent twice | Process business logic only once; duplicate returns idempotent response |
| Two replicas receive same delivery concurrently | Atomic deduplication allows only one job to be created |
| Repository outside allowlist | Reject, no refresh |
| Push to disallowed branch | Ignore or reject per policy |
| Only docs files changed | No refresh emitted |
| `order-service-production.yml` changed | Refresh only applications/profiles within mapped scope |
| `application.yml` changed | Apply defined and tested global scope |
| Path contains `../` or absolute path | Reject prior to mapping |
| Broker temporarily unavailable | Durably persisted job is retried; no lost delivery |
| Older event arrives after newer event | Does not revert clients to an unintended older label |

Beyond endpoint tests, confirm Config Server actually serves the right application/profile/label and that target clients completed the refresh. An accepted webhook does not guarantee configuration was successfully applied across the entire fleet.

## 16. Common issues

| Symptom | Common cause | Resolution |
|---|---|---|
| One push triggers multiple refreshes | Provider retries while system does not deduplicate | Use delivery ID, atomic store, and inbox/outbox |
| Forged requests trigger refreshes | Monitor endpoint unauthenticated or gateway trusts arbitrary headers | Verify HMAC/token, restrict sources, and validate repository |
| Valid webhook refreshes too many applications | Changed paths not filtered or shared file has wide scope | Map paths to applications/profiles and apply allowlists |
| Docs changes also trigger refreshes | Overly broad path patterns | Allow only defined configuration files |
| One event processed on multiple replicas | Deduplication stored only in local memory | Use shared state store with atomic operations |
| Provider retries continuously | Handler times out or returns 5xx despite accepting job | Persist job fast, return 2xx after persistence; process asynchronously |
| Event accepted but no refresh occurs | Crash between state recording and publish, or broker failure | Use durable outbox, retry worker, and processing state |
| Client refreshes but gets stale config | Config Server has not fetched new commit or client pins old label | Verify head/label and Config Server response before emitting event |
| Untrusted source IP header | Trusting `X-Forwarded-For` from Internet requests | Trust forwarded headers only from properly configured trusted proxies |

## 17. Webhook deployment checklist

- [ ] Subscribe only to necessary events on the Git provider.
- [ ] The `/monitor` endpoint accepts requests only through a gateway or protected authentication layer.
- [ ] HMAC signatures or shared tokens are verified according to the exact provider.
- [ ] Raw body is used for HMAC verification; signature comparison is constant-time.
- [ ] Repository, organization/project, event type, and ref are allowlisted.
- [ ] Delivery IDs are stored atomically and shared across replicas.
- [ ] Refresh jobs are durably persisted before returning success.
- [ ] Changed paths are normalized, traversal-checked, and allowlist-matched.
- [ ] Shared files and application/profile files have clear refresh scopes.
- [ ] Multiple paths in the same delivery are grouped by affected application.
- [ ] Appropriate coalescing/rate limiting and late-event handling are in place.
- [ ] Logs exclude raw payloads, secrets, signatures, and sensitive config values.
- [ ] Metrics cover duplicates, rejected events, queues, Bus publishes, and client refreshes.
- [ ] Tested against invalid signatures, replays, out-of-scope paths, broker failures, and multiple replicas.

## 18. Learning outcomes

After this lesson, learners should be able to:

- Explain the Git webhook → Config Monitor → Spring Cloud Bus → Config Client flow.
- Design idempotency using delivery IDs and a shared state store.
- Verify sender origin with HMAC/shared tokens and properly combine IP allowlists.
- Validate repository, event type, and branch/ref before accepting a refresh.
- Normalize and constrain changed paths, prevent path traversal, and map files to applications/profiles.
- Distinguish deduplication, coalescing, and late-event handling.
- Design HTTP responses, queues/outboxes, auditing, and monitoring for webhooks.
- Test to ensure a single delivery affects only the intended applications within allowed scope.

**Self-check:** The Git provider sends the same delivery twice for `order-service-production.yml` on branch `main`; meanwhile, another request arrives with a valid signature but from a repository outside the allowlist and containing the path `../secrets.yml`. Describe the verification order, how to deduplicate the first delivery, the decision for the invalid repository/path, and how to ensure only `order-service` is refreshed.
