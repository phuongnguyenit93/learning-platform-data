# Extending Changed File Detection via PropertyPathNotificationExtractor

When Config Server receives a webhook from a Git provider, the payload typically contains a wealth of information: repository, commit, branch, pusher, and lists of added, modified, or deleted files. Providers do not share a single format. Spring Cloud Config provides **PropertyPathNotificationExtractor** as an extension point to convert webhook headers and payloads into a list of changed file paths.

A custom extractor is useful when webhooks come from an internal CI/CD system, a Git provider without a built-in extractor, or a configuration management system with a proprietary payload. It normalizes input before Config Server determines which applications need refreshing. The extractor returns **file paths**, not an application list directly; inferring destinations is still performed by the monitor endpoint according to Spring Cloud Config's rules.

## Learning Objectives

After this lesson, you will be able to:

- Describe the role of `PropertyPathNotificationExtractor` in the webhook flow.
- Understand the contract between headers, payload, and `PropertyPathNotification`.
- Write an extractor for custom CI/CD or Git provider payloads.
- Register an extractor as a Spring bean and control priority ordering.
- Distinguish returning `null` from returning an empty notification.
- Normalize, filter, deduplicate, and bound the list of file paths.
- Handle added, modified, removed, and renamed files.
- Unit-test an extractor in isolation and integration-test it via `/monitor`.
- Recognize the limitations of inferring application names from filenames.

## 1. Where the Extractor Sits in the Refresh Flow

With Git webhooks and Spring Cloud Bus, the overall flow is as follows:

```mermaid
flowchart TD
    A[Commit configuration to Git] --> B[Git provider or CI sends webhook]
    B --> C[Config Server receives POST /monitor]
    C --> D[PropertyPathNotificationExtractor]
    D --> E[PropertyPathNotification containing file paths]
    E --> F[PropertyPathEndpoint infers application destination]
    F --> G[RefreshRemoteApplicationEvent]
    G --> H[Spring Cloud Bus broker]
    H --> I[Matching Config Client]
    I --> J[Reload Environment and refresh beans]
```

Each component has a specific responsibility:

| Component | Responsibility |
|---|---|
| Git provider/CI | Sends notification about the repository and changed files. |
| /monitor | Receives the HTTP request, headers, and body. |
| PropertyPathNotificationExtractor | Reads a specific webhook format and extracts file paths. |
| PropertyPathNotification | Wraps the list of extracted paths. |
| PropertyPathEndpoint | Converts file paths into destination services/applications and publishes refresh events. |
| Spring Cloud Bus | Distributes events to participating Config Clients on the Bus. |
| Config Client | Reloads configuration from Config Server and applies it according to the application lifecycle. |

The extractor does not clone the Git repository, read file contents, or directly refresh beans. It only normalizes change information into a list of paths for the next step to process.

## 2. The PropertyPathNotificationExtractor Contract

In the current API, the interface resides in package:

```java
org.springframework.cloud.config.monitor
```

The core of the interface looks like this:

```java
public interface PropertyPathNotificationExtractor {

    default PropertyPathNotification extract(
            MultiValueMap<String, String> headers,
            Map<String, Object> payload) {
        return extract(new HttpHeaders(headers), payload);
    }

    PropertyPathNotification extract(
            HttpHeaders headers,
            Map<String, Object> payload);
}
```

The two inputs represent:

- `headers`: HTTP headers of the webhook, such as event type, delivery ID, or signature.
- `payload`: request body deserialized into a map, typically from JSON.

The result is `PropertyPathNotification`, an object wrapping an array of paths:

```java
public class PropertyPathNotification {

    public PropertyPathNotification(String... paths) {
        this.paths = paths;
    }

    private String[] paths;

    public String[] getPaths() {
        return paths;
    }
}
```

One extractor can return multiple paths in a single request. For example, a push modifying three files can produce a notification containing three paths. Config Server then infers application destinations from each path and deduplicates destinations during processing.

Method signatures may differ between older and newer release trains. When implementing, use the interface from the exact version of the `spring-cloud-config-monitor` dependency that Config Server is running; do not copy signatures from an example belonging to a different release train.

## 3. Default Extractors and CompositePropertyPathNotificationExtractor

Spring Cloud Config ships extractors for popular webhook providers such as GitHub, GitLab, Gitea, Gitee, Gogs, and Bitbucket. When a webhook arrives, the system uses a composite extractor to try strategies in order.

How it works:

1. The composite holds a list of `PropertyPathNotificationExtractor` beans.
2. Extractors are ordered according to Spring `@Order`.
3. The composite calls each extractor with the same headers and payload.
4. An extractor returns `null` if it does not recognize or handle the request.
5. The first non-`null` result is selected and evaluation stops.
6. If no extractor handles it, no notification is created.

The composite also includes a simple extractor for payloads containing a `path` field. This field can be a string or a collection of strings, suited for minimal internal webhooks.

Simple payload example:

```json
{
  "path": [
    "catalog-service-prod.yml",
    "inventory-service.yml"
  ]
}
```

A custom extractor should obey the `null` contract described above. If the request does not match its format, return `null` so other extractors get a chance to process it. Do not return an empty notification for every unrecognized request, because a non-`null` result stops the composite before reaching the default extractors.

## 4. When Should You Write a Custom Extractor?

You should extend when existing payloads cannot be handled properly by built-in extractors or the simple extractor. Typical scenarios:

| Scenario | Payload Example | Reason a Custom Extractor Is Needed |
|---|---|---|
| Internal CI/CD | `changes[].path` | Pipeline emits custom webhooks after publishing configuration. |
| Custom Git provider | `commits[].files[].filename` | Field names differ from supported provider schemas. |
| Configuration management system | `artifacts[].relativePath` | Files are stored in a proprietary configuration store. |
| Multiple repositories in one payload | `repositories[].changes[]` | Need to aggregate paths from multiple repositories or projects. |
| Batch changes | `changedFiles` as an array | Need to deduplicate and bound the number of paths. |
| Payload mixing metadata and files | `release.files[]` | Need to select only configuration files and skip logs, docs, and other artifacts. |

Do not write a custom extractor solely to rename a header if a default extractor already handles the payload. Each additional strategy increases the branches that must be tested and maintained.

## 5. Internal CI/CD Payload Example

Suppose a pipeline sends a webhook to Config Server with header `X-Config-Event: config.push` and body:

```json
{
  "repository": "platform-config",
  "revision": "4f2c9a7d8e6b1c0a",
  "changes": [
    {
      "path": "catalog-service-prod.yml",
      "status": "modified"
    },
    {
      "path": "inventory-service.yml",
      "status": "deleted"
    },
    {
      "path": "docs/configuration-guide.md",
      "status": "modified"
    }
  ]
}
```

The extractor needs to:

- Accept only events with the properly formatted `X-Config-Event` header.
- Read the `changes` array.
- Extract the `path` field of each valid item.
- Normalize path separators.
- Keep only configuration files within the allowed scope.
- Deduplicate paths.
- Return a `PropertyPathNotification`.

The expected result is two configuration paths; the Markdown file under `docs/` is ignored.

## 6. Writing a Custom Extractor

The following example uses Java and the current API accepting `HttpHeaders` and `Map<String, Object>`. The class is registered as a Spring bean via `@Component`.

```java
package com.example.configserver.monitor;

import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

import org.springframework.cloud.config.monitor.PropertyPathNotification;
import org.springframework.cloud.config.monitor.PropertyPathNotificationExtractor;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpHeaders;
import org.springframework.stereotype.Component;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class InternalCiNotificationExtractor
        implements PropertyPathNotificationExtractor {

    private static final String EVENT_HEADER = "X-Config-Event";
    private static final String EVENT_NAME = "config.push";
    private static final int MAX_PATHS = 100;

    @Override
    public PropertyPathNotification extract(
            HttpHeaders headers,
            Map<String, Object> payload) {

        if (!EVENT_NAME.equals(headers.getFirst(EVENT_HEADER))) {
            return null;
        }

        Object rawChanges = payload.get("changes");
        if (!(rawChanges instanceof Collection<?> changes)) {
            throw new IllegalArgumentException(
                "config.push payload must contain a changes collection");
        }

        Set<String> paths = new LinkedHashSet<>();

        for (Object item : changes) {
            if (!(item instanceof Map<?, ?> change)) {
                continue;
            }

            Object rawPath = change.get("path");
            if (!(rawPath instanceof String path)) {
                continue;
            }

            String normalized = normalize(path);
            if (normalized != null && isConfigFile(normalized)) {
                paths.add(normalized);
            }

            if (paths.size() > MAX_PATHS) {
                throw new IllegalArgumentException(
                    "Webhook contains too many configuration paths");
            }
        }

        if (paths.isEmpty()) {
            return new PropertyPathNotification();
        }

        return new PropertyPathNotification(
            paths.toArray(String[]::new));
    }

    private String normalize(String path) {
        String normalized = path.trim().replace('\\', '/');

        if (normalized.isEmpty()
                || normalized.startsWith("/")
                || normalized.matches("^[A-Za-z]:.*")) {
            return null;
        }

        for (String segment : normalized.split("/")) {
            if ("..".equals(segment) || ".".equals(segment)) {
                return null;
            }
        }

        return normalized;
    }

    private boolean isConfigFile(String path) {
        return path.endsWith(".yml")
                || path.endsWith(".yaml")
                || path.endsWith(".properties");
    }
}
```

The example illustrates several key decisions:

- Header other than `config.push`: returns `null`, letting another extractor handle it.
- Matching header but body lacks a `changes` collection: malformed schema payload is rejected with an exception so the HTTP layer can translate it into an error response.
- Absolute paths or paths with `.`/`..` segments: rejected.
- Files that are not YAML, YML, or Properties: rejected.
- `LinkedHashSet` preserves encounter order and removes duplicate paths.
- Capping the path count prevents a single webhook from triggering uncontrolled refreshes.
- When valid paths exist, constructs `PropertyPathNotification` with a string array; a valid event with no matching configuration files returns an empty notification so the composite does not fall through to another extractor.

In production, the policy for handling malformed payloads must be consistent. You can reject requests at the controller/security layer or translate exceptions into HTTP 400 via an appropriate exception handler. Never silently treat an authenticated webhook with a broken schema as a successful update.

## 7. Registering Beans and Controlling Priority Ordering

Config Monitor's auto-configuration collects beans of type `PropertyPathNotificationExtractor` and registers them into the composite. Therefore, you can register the class via `@Component` or declare a bean inside `@Configuration`.

Choose one registration approach per extractor. Keeping `@Component` on the class while also declaring a `@Bean` creating an instance of that class can cause the composite to receive the same logic twice and create confusion when inspecting ordering.

Bean declaration example:

```java
@Configuration
public class MonitorExtractorConfiguration {

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE)
    PropertyPathNotificationExtractor internalCiNotificationExtractor() {
        return new InternalCiNotificationExtractor();
    }
}
```

`@Order` priority matters when multiple extractors might accept the same payload. The composite calls higher-priority extractors first and stops upon receiving a non-`null` result.

Practical rules:

- Assign high order to an organization-specific extractor if it needs to be evaluated before default extractors.
- Accept only event types that the extractor genuinely supports.
- Return `null` for out-of-scope events.
- Do not declare multiple beans handling the same payload in a nondeterministic manner.
- Verify component scanning so Config Server actually discovers the bean.
- Test ordering with a composite test rather than testing only the extractor class in isolation.

You do not need to replace `PropertyPathEndpoint` just to parse a new webhook schema. This extension point is designed to add parsers while preserving the default monitor and event routing pipeline.

## 8. Distinguishing null, Empty Notification, and Path Lists

These three outcomes carry distinct meanings:

| Extractor Result | Meaning | Composite Handling |
|---|---|---|
| `null` | Extractor does not recognize or handle the request | Continues trying the next extractor. |
| `new PropertyPathNotification()` | Extractor accepted the request but has no paths to process | This is a non-`null` result; composite stops. |
| Notification with paths | Extractor accepted the request and found changed files | Composite stops and the endpoint processes those paths. |

If a request does not belong to your provider, always return `null`. If the request belongs to your provider but has no configuration files needing refresh, you can return an empty notification to mark it handled; however, do so only after confirming the exact semantics of the version in use.

Do not return `null` for a valid payload simply because files fall outside configuration scope if another extractor might misinterpret that same payload. In that situation, consider returning an empty notification after verifying the request belongs to your provider.

## 9. Normalizing and Protecting File Paths

Webhooks are external inputs. Never feed arbitrary strings from a payload directly into `PropertyPathNotification`.

A safe path should have these properties:

- Relative to the repository.
- Does not start with `/` or a Windows drive letter.
- Contains no `.` or `..` segments.
- Uses a uniform `/` separator convention.
- Contains no query strings, URL schemes, or credential info.
- Resides within permitted configuration directories.
- Has an extension that Config Server actually consumes.
- Within length and path-count bounds.

Directory allowlist example:

```java
private boolean isAllowedConfigPath(String path) {
    boolean inConfigRoot = path.startsWith("config/")
            || path.startsWith("services/");

    boolean supportedExtension = path.endsWith(".yml")
            || path.endsWith(".yaml")
            || path.endsWith(".properties");

    return inConfigRoot && supportedExtension;
}
```

This allowlist is merely an example. Replace it with your organization's actual repository structure. Avoid overly broad regexes like `.*` if the repository holds documentation, scripts, or artifacts unrelated to runtime configuration.

Filtering paths inside the extractor helps curb unnecessary refreshes. It does not replace webhook signature verification, caller authentication, or network restrictions on `/monitor`.

## 10. Handling Added, Modified, Removed, and Renamed

A single commit can contain multiple change types. The extractor should aggregate paths according to provider semantics.

| Change Type | Path to Include in Notification | Reason |
|---|---|---|
| Added | New path | Applications can start receiving configuration from the new file. |
| Modified | Existing path | Applications need to reload modified values. |
| Removed | Deleted path | Applications must reload Environment to drop the old source or fall back to lower-priority sources. |
| Renamed | Both old path and new path if provided by payload | Applications tied to the old file may need refreshing, and applications tied to the new file may also be affected. |

Payload example with `oldPath` and `newPath` fields:

```json
{
  "changes": [
    {
      "status": "renamed",
      "oldPath": "catalog-service-prod.yml",
      "newPath": "catalog-service-production.yml"
    }
  ]
}
```

The extractor should include both paths in the result set if the system's filename conventions use them to determine application/profile. Keeping only the new path can prevent applications previously reading the old file from being notified.

If a provider only sends new paths without deleted/renamed paths, fetch full diff data from the provider's API or adjust the pipeline to send complete information. You cannot reliably deduce the old path from the new path alone.

## 11. From File Path to Application Destination

This is a critical boundary when designing an extractor:

**The extractor returns paths; `PropertyPathEndpoint` infers application destinations from those paths.** The extractor does not directly return `catalog-service` or `inventory-service`.

By default convention, a file whose name matches an application usually targets that application. For example:

| File Path | Common Routing Meaning |
|---|---|
| `catalog-service.yml` | Configuration for `catalog-service`. |
| `inventory-service.properties` | Configuration for `inventory-service`. |
| `application.yml` | Shared configuration, potentially affecting every application. |
| `catalog-service-prod.yml` | Profile-specific configuration for Catalog; endpoint infers destinations by filename/profile rules. |

For profile-specific files, the endpoint may generate candidate destinations from hyphen-separated filename segments. For example, `foo-local-dev.yml` may generate multiple candidates such as `foo:local-dev`, `foo-local:dev`, and `foo-local-dev`. This inference logic depends on the version and naming conventions.

Therefore:

- Standardize application and profile naming conventions.
- Avoid ambiguous hyphenated names without explicit conventions.
- Inspect `/monitor` responses to see the actual generated destinations.
- Test shared files carefully since `application.yml` can trigger broad refreshes.
- Do not assume a path inside `services/catalog/` automatically resolves destination to `catalog-service`.

If a repository uses shared filenames like `services/catalog/application.yml`, the extractor still returns only that path. Default logic may treat the basename `application.yml` as shared configuration. If you need to map directory `services/catalog/` exclusively to application `catalog-service`, an extractor alone may not suffice; you may need an additional routing mechanism or file conventions understood by `PropertyPathEndpoint`. Do not fabricate fake paths without verifying their impact on routing.

## 12. Merging Multiple Commits and Deduplication

A push webhook may contain multiple commits. The same file can appear repeatedly across consecutive commits. The extractor should merge paths into a unique set before returning the notification.

Example:

```json
{
  "commits": [
    {
      "added": ["catalog-service.yml"],
      "modified": ["application.yml"],
      "removed": []
    },
    {
      "added": [],
      "modified": ["catalog-service.yml"],
      "removed": ["inventory-service.yml"]
    }
  ]
}
```

Merged path set:

```text
catalog-service.yml
application.yml
inventory-service.yml
```

Use `LinkedHashSet` to preserve first-seen order and eliminate duplicates. For large payloads, enforce a path limit and define a handling strategy when exceeded:

- Reject the webhook or require the pipeline to split into batches.
- Record the delivery ID and commit SHA for investigation.
- Do not silently truncate the list without warning, as some applications might miss refreshes.
- When changing shared configuration, consider coalescing into an intentional notification instead of firing duplicate events.

If a provider sends only partial commits in the payload due to size limits, fetch the complete change list via the provider API or have CI generate a dedicated path manifest.

## 13. Interaction with ignored-paths and max-paths

Config Server also provides monitor properties to govern paths:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          ignored-paths:
            - "docs/.*"
            - "scripts/.*"
          max-paths: 50
```

- `ignored-paths` is a list of regexes used to skip paths that do not require refreshing.
- `max-paths` limits how many paths are processed in a single notification; current documentation sets the default to 20.
- A custom extractor can pre-filter irrelevant files early; monitor can still apply global filters and limits afterward.

Split responsibilities cleanly:

| Layer | Responsibility |
|---|---|
| Extractor | Understands webhook schema, normalizes paths, and returns only valid file paths. |
| Monitor properties | Enforces global policies such as ignored paths and path count limits. |
| Endpoint routing | Infers application destinations from accepted paths. |

Do not use `ignored-paths` as a substitute for a parser. Exclusion regexes cannot recover dropped paths or parse a custom payload.

## 14. Testing the Extractor in Isolation

An extractor is a small strategy, so it can be tested directly without starting Config Server or a broker.

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.cloud.config.monitor.PropertyPathNotification;

class InternalCiNotificationExtractorTests {

    private final InternalCiNotificationExtractor extractor =
            new InternalCiNotificationExtractor();

    @Test
    void extractsOnlyConfigurationFiles() {
        HttpHeaders headers = new HttpHeaders();
        headers.add("X-Config-Event", "config.push");

        Map<String, Object> payload = Map.of(
            "changes", List.of(
                Map.of("path", "catalog-service-prod.yml"),
                Map.of("path", "docs/guide.md"),
                Map.of("path", "inventory-service.yml")
            )
        );

        PropertyPathNotification result =
                extractor.extract(headers, payload);

        assertArrayEquals(
            new String[] {
                "catalog-service-prod.yml",
                "inventory-service.yml"
            },
            result.getPaths()
        );
    }

    @Test
    void returnsNullForOtherEventTypes() {
        HttpHeaders headers = new HttpHeaders();
        headers.add("X-Config-Event", "build.completed");

        PropertyPathNotification result =
                extractor.extract(headers, Map.of("changes", List.of()));

        assertNull(result);
    }
}
```

Other important test cases:

- Payload missing `changes`.
- `changes` is not a collection.
- Matching event type with malformed schema must be rejected and mapped to HTTP 400 per the application's exception handler.
- Collection items that are not maps.
- Null, empty, or wrong-typed paths.
- Absolute paths, paths with `..`, or Windows separators.
- Paths outside the allowlist.
- Duplicate paths.
- Payloads containing added, modified, and removed together.
- A single request exceeding the path limit.
- Custom extractor ignoring non-matching events and returning `null`.

Do not verify only the path count; verify the exact contents and order of paths to avoid refreshing the wrong applications.

## 15. Testing Composite and Monitor Endpoint

Unit tests prove the parser works, but do not prove Config Server picks the right extractor or produces the right destinations. Integration tests are needed.

Cases to cover:

| Test Case | Expected Result |
|---|---|
| Valid custom header and payload | Custom extractor is selected. |
| Header not matching custom provider | Custom extractor returns `null`; another extractor can handle it. |
| Simple `path`-formatted payload | Default simple extractor still works. |
| Built-in provider payload | Corresponding default extractor is still used. |
| Multiple extractors could accept the request | Extractor with higher `@Order` is tried first. |
| Application-specific file | `/monitor` response contains that application's destination. |
| `application.yml` file | Destination may be a wildcard for all clients. |
| Profile-specific file | Destination reflects application/profile rules of the version in use. |
| Invalid or unrelated path | No unintended refresh events are published. |

You can send a test request to the monitor endpoint in a test environment:

```bash
curl --fail-with-body -X POST \
  -H "Content-Type: application/json" \
  -H "X-Config-Event: config.push" \
  --data-binary '{
    "changes": [
      {"path": "catalog-service-prod.yml", "status": "modified"}
    ]
  }' \
  https://config-server-test.internal/monitor
```

Inspect the response to see the list of destinations inferred by the endpoint. Then observe Bus events or client ACKs. Do not send synthetic payloads to production endpoints without controlled change management and approval.

## 16. Webhook Security and Extractor Boundaries

Both headers and payload are caller-supplied data. Having the extractor inspect `X-Config-Event` only classifies the schema; that header does not prove the request genuinely originated from the Git provider.

Protect separately:

- Verify HMAC signatures or secret tokens according to provider mechanisms.
- Authenticate requests in a security filter, gateway, or appropriate webhook validation layer.
- Restrict network access to `/monitor`.
- Use HTTPS.
- Enforce rate limits and request body size limits.
- Validate permitted repositories/branches allowed to emit notifications.
- Allowlist paths and bound file counts.
- Do not log raw payloads, webhook secrets, or configuration data.
- Track Spring Cloud Config releases and apply supported security patches.

For built-in providers, Config Monitor provides dedicated webhook secret validation. For example, GitHub:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          github:
            webhook-secret: ${CONFIG_GITHUB_WEBHOOK_SECRET}
```

Other providers have their own secret properties and verification headers. Current documentation enables the validation filter by default; if no provider secret is configured, webhook requests may be rejected. For internal CI not belonging to a supported provider, a custom extractor only decodes the payload and is not automatically recognized as a validator. Place a compatible authentication layer at the gateway/filter and disable the built-in validation filter only when an alternative protection layer is in place, tested, and explicitly network-restricted.

Do not place authentication logic solely inside the extractor and assume every endpoint path is protected. Parsing and authentication are separate responsibilities; an extractor can be invoked after the request has already entered the endpoint.

## 17. Observability and Diagnostics

When a file changes but clients do not refresh, trace in order:

1. Did the Git provider/CI send a webhook?
2. Did `/monitor` receive the request and authenticate it successfully?
3. Which extractor was selected?
4. Which paths did the extractor return?
5. Which application destinations did Monitor infer?
6. Did Config Server publish `RefreshRemoteApplicationEvent`?
7. Did the broker deliver the event to clients?
8. Did clients receive the event and reload Environment?

Metadata worth logging:

| Field | Purpose |
|---|---|
| Delivery ID | Correlate webhook retries or duplicates. |
| Repository and commit SHA | Identify the revision that introduced the change. |
| Extractor class | Know which parser handled the payload. |
| Path count | Detect empty payloads or exceeded limits. |
| Normalized paths | Identify recognized files; mask sensitive names if required. |
| Destinations | Identify which applications will receive refreshes. |
| Event ID | Correlate publish and ACK across the Bus. |

Do not log full payloads if they contain sensitive data. You can log filtered path lists or hashes/path categories according to logging policy.

## 18. Common Issues

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Custom extractor is never called | Bean not component-scanned or not registered | Check package scanning and application context. |
| Extractor returns `null` for valid webhook | Header or payload keys do not match schema | Inspect actual event headers and body structure. |
| Custom extractor is not chosen | Another extractor returned a result first | Adjust `@Order` and inspect the composite. |
| Every application refreshes | Returned path resolved as `application.yml` or wildcard destination | Check returned paths and `guessServiceName` rules. |
| Target application does not refresh | Filename does not match application naming convention | Check basename, profile suffix, and destination response. |
| File renamed but old client does not refresh | Payload includes only the new path | Include both old path and new path. |
| Some files in batch do not refresh | Payload truncated or exceeds `max-paths` | Check limits, batch changes, and alert. |
| Duplicate webhooks trigger multiple refreshes | Provider retries or pipeline sends duplicates | Deduplicate paths and track delivery ID/commit SHA. |
| Extractor receives untrusted payloads | Endpoint lacks authentication or network restrictions | Protect `/monitor` in a dedicated security layer. |

## 19. Implementation Checklist

- [ ] Verified actual provider payload and event headers.
- [ ] Extractor implements the exact interface of the release train.
- [ ] Bean is registered and has appropriate `@Order` precedence.
- [ ] Requests not belonging to the supported provider return `null`.
- [ ] Paths are normalized and checked against traversal.
- [ ] Only configuration files in the allowlist are retained.
- [ ] Duplicate paths are removed.
- [ ] Added, modified, removed, and renamed are handled accurately.
- [ ] Path counts and payload sizes are bounded.
- [ ] Tested composite extractor and default fallbacks.
- [ ] Verified actual destinations via `/monitor`.
- [ ] Protected webhooks with authentication/signatures in a separate layer.
- [ ] Monitored Bus events and client ACKs after release.

## 20. Key Takeaways

- `PropertyPathNotificationExtractor` translates webhook headers and payloads into a list of changed file paths.
- `PropertyPathNotification` wraps those paths as a string array.
- Composite extractor calls strategies in `@Order` sequence and selects the first non-`null` result.
- Returning `null` declines the request so the next extractor can try.
- The extractor returns paths; `PropertyPathEndpoint` infers application destinations and publishes `RefreshRemoteApplicationEvent`.
- `application.yml` can trigger broad refreshes; shared files must be carefully controlled.
- Profile-specific filenames and hyphens affect destination inference.
- Paths must be normalized, allowlisted, deduplicated, and bounded in count.
- File renames require considering both old and new paths.
- An extractor does not replace webhook authentication, network restrictions, or rate limiting.
- Parser unit tests must be paired with integration tests for composite, `/monitor`, and Bus routing.

When webhook payloads are normalized into a controlled list of file paths, Config Server can accept diverse notification formats while sharing the same routing and Spring Cloud Bus mechanisms. Good design preserves clear boundaries between payload parsing, webhook authentication, application destination inference, and client refresh; as a result, a configuration change affects only the truly relevant applications.

## References

- [Spring Cloud Config – Push Notifications and Spring Cloud Bus](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-bus.html)
- [PropertyPathNotificationExtractor – Spring Cloud Config source](https://github.com/spring-cloud/spring-cloud-config/blob/main/spring-cloud-config-monitor/src/main/java/org/springframework/cloud/config/monitor/PropertyPathNotificationExtractor.java)
- [PropertyPathNotification – Spring Cloud Config API](https://www.javadoc.io/doc/org.springframework.cloud/spring-cloud-config-monitor/latest/org/springframework/cloud/config/monitor/PropertyPathNotification.html)
