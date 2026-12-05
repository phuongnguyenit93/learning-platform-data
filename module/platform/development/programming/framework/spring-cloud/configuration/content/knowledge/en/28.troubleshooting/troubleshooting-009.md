# Webhook Received but Not Mapped to the Right Application

A webhook may reach Config Server successfully without causing the right Config Client to refresh. The bug usually lies in the step that converts changed file paths into target application names. For example, the Git provider reports a file inside a monorepo subdirectory, a file name differs from the application name convention, or a shared file is interpreted as a single application's dedicated configuration.

To diagnose, split the flow into steps: authenticate the webhook, extract the path list, filter paths, infer application/profile, publish the Bus event, and let the client receive the event. HTTP 2xx only indicates the request was processed by the endpoint at the HTTP level; it does not prove the target application list is accurate or that clients actually refreshed.

## 1. Mapping Flow From Webhook to Config Client

When Config Server includes the **spring-cloud-config-monitor** dependency and Spring Cloud Bus is enabled, the **/monitor** endpoint accepts webhooks. An extractor understands the Git provider's specific payload and returns a list of changed file paths. Config Server uses these paths to determine which applications need a refresh and publishes a **RefreshRemoteApplicationEvent**.

~~~mermaid
flowchart TD
    A[Git provider webhook] --> B[POST /monitor]
    B --> C{Verify signature or token}
    C -->|Invalid| X[HTTP 403]
    C -->|Valid| D[PropertyPathNotificationExtractor]
    D --> E[List of changed paths]
    E --> F[Filter ignored paths and max-paths]
    F --> G[Map paths to application targets]
    G --> H[RefreshRemoteApplicationEvent]
    H --> I[Spring Cloud Bus]
    I --> J[Config Client with matching destination]
    J --> K[Client calls Config Server and refreshes]
~~~

Each step has its own failure mode:

| Step | Error Sign | Where to Check |
|---|---|---|
| Webhook authentication | HTTP 403 | Secret, signature/token header, provider validation |
| Payload extraction | No paths or extractor returns null | Event header, payload schema, provider extractor |
| Path filtering | Config file skipped or limit exceeded | `ignored-paths`, `max-paths`, warning logs |
| Application mapping | Returns wrong name or no targets | File name, profile suffix, repository directories, application name |
| Bus event publishing | Targets present yet client receives nothing | Bus dependency, broker, Bus ID, destination |
| Client refresh | Client receives event yet value stays unchanged | Application/profile/label, Config Server response, bean refresh |

Do not conclude there is a mapping bug merely because a bean lacks the new value. First confirm which paths the endpoint extracted and which target applications it computed.

## 2. Distinguish Configuration File Names From Application Names

Config Server serves an Environment based on three parameters:

- **application**: defaults to the client's **spring.application.name**.
- **profile**: active profiles, usually taken from **spring.profiles.active**.
- **label**: branch, tag, or commit on backends that support version labels.

A client can override request values using **spring.cloud.config.name**, **spring.cloud.config.profile**, and **spring.cloud.config.label**. Therefore, when a webhook targets an application, compare the target name against the actual identifier the client uses to join the Bus; do not look only at file names or repository URLs.

Client example:

~~~yaml
spring:
  application:
    name: order-service
  profiles:
    active: production
  cloud:
    config:
      name: order-service
      profile: production
      label: main
~~~

This client has the service application name **order-service** and asks Config Server for configuration for application **order-service**, profile **production**, label **main**.

If **spring.cloud.config.name** is set to a comma-separated list of names, such as the application name plus a shared config group, that is the list of config source names the client requests. It does not automatically turn the shared file name into a Bus destination for every client consuming that file. Verify separately:

1. The client process's **spring.application.name**.
2. **spring.cloud.config.name** used when calling Config Server.
3. The target names returned by **/monitor**.
4. The client's destination and Bus ID.

Do not name an application starting with the reserved prefix **application-**; Config Client documentation warns that this naming pattern can cause issues when resolving property sources.

## 3. Default Rule: File Names Suggest Target Applications

With Git, SVN, or native repositories, Config Server defaults to using file names to infer affected applications. For example:

- **order-service.yml** targets application **order-service**.
- **application.yml** is shared configuration, targeting all applications.
- **application-production.yml** is shared configuration for the `production` profile.
- **order-service-production.yml** is dedicated to application **order-service** and profile `production`.

This rule relies on file names and application/profile conventions. The webhook does not read YAML contents to look for **spring.application.name**; it relies on the file paths returned by the extractor.

### Basic Mapping Examples

| Changed File | Expected Target | Meaning |
|---|---|---|
| `order-service.yml` | `order-service` | Default configuration of `order-service` |
| `order-service-production.yml` | `order-service:production` and possibly candidates per version naming rules | Profile-specific configuration |
| `inventory-service.yml` | `inventory-service` | Default configuration of `inventory-service` |
| `application.yml` | `*` | Shared configuration for all applications |
| `application-production.yml` | `*:production` | Shared configuration for the `production` profile |

The `*` symbol is a wildcard destination, not a specific service name. It can cause many clients to receive the event. Therefore, if a file applies only to a subset of applications, do not give it a global `application` file name unless a broad refresh is intended.

## 4. Hyphens Can Generate Multiple Application/Profile Candidates

Profile-specific file names use a hyphen to separate application and profile, such as **order-service-production.yml**. However, application names often contain hyphens too. The monitor endpoint must guess the boundary between the two parts.

In versions with **guessServiceName** logic, a path like **foo-local-dev.yml** can produce multiple candidates:

| Path | Possible Inferred Candidates |
|---|---|
| `foo.yml` | `foo` |
| `application.yml` | `*` |
| `application-local.yml` | `*:local` |
| `foo-local.yml` | `foo:local`, `foo-local` |
| `foo-local-dev.yml` | `foo:local-dev`, `foo-local:dev`, `foo-local-dev` |

This supports both hyphenated application names and hyphenated profiles, but it can emit more events than expected. A file like **order-service-production.yml** can be interpreted in multiple ways if the system has similarly named applications.

When encountering unintended refreshes:

1. Inspect the target list returned by **/monitor**.
2. Compare each candidate against the **spring.application.name** of running clients.
3. Check whether the profile suffix is actually in the system's real profile list.
4. If application names contain hyphens and heuristic guessing is not accurate enough, adopt clearer file naming conventions or implement custom mapping.

Do not assume a hyphenated file produces only one target. Exact behavior can vary across Spring Cloud Config versions; test against the exact release train deployed.

## 5. Repositories Using Subdirectories or Monorepos

A common mistake is organizing configuration by directory:

~~~text
config-repo/
├── services/
│   ├── order-service/
│   │   └── application.yml
│   └── inventory-service/
│       └── application.yml
└── shared/
    └── application.yml
~~~

The path sent by the Git provider may be:

~~~text
services/order-service/application.yml
~~~

Meanwhile, the monitor's default logic infers targets from the file name. If the final file name is **application.yml**, it may be treated as shared configuration and produce wildcard `*`, even though its parent directory is `order-service`.

This is an important distinction between:

- **How Config Server locates files:** it can use search paths, directories, or the `{application}` placeholder.
- **How Config Monitor infers clients to refresh:** based on changed paths and monitor target rules.

These two mechanisms do not automatically share a directory-to-application mapping table. Config Server may read the right file inside `services/order-service/`, while monitor still infers the wrong application from the `application.yml` basename.

### How to Fix It

- Use explicit application-bearing file names, such as **order-service.yml** and **order-service-production.yml**.
- If keeping the directory layout, build an explicit mapping from repository paths to application targets.
- Use a custom endpoint or publisher for **RefreshRemoteApplicationEvent** if precise targeting from directory metadata is required.
- Write integration tests covering both subdirectory files and shared files.

Do not rename every `application.yml` into a service-specific file solely to avoid wildcards if applications genuinely need to inherit shared configuration. Preserve the semantics of shared configuration and fix the mapping layer instead.

## 6. A Shared File Does Not Equal a Consumer Group

Suppose multiple clients declare an extra shared config name:

~~~yaml
spring:
  application:
    name: order-service
  cloud:
    config:
      name: order-service,common
~~~

Clients can read property sources from `common.yml`, yet a webhook modifying `common.yml` may infer the target application `common`. If no client carries the Bus application name `common`, the actual clients consuming that file may not receive a refresh.

There are three design options:

1. Put genuinely global keys in `application.yml` so changes generate a wildcard refresh.
2. Use custom mapping to map `common.yml` to the registered list of consumers.
3. Use an event-publishing endpoint with an explicit target pattern for the group of applications needing refresh.

If only a subset of services uses `common.yml`, a fleet-wide wildcard may trigger unnecessary refreshes. In that case, explicit consumer mapping is usually more appropriate.

## 7. Check the Payload and `PropertyPathNotificationExtractor`

Git providers do not send identical payloads. GitHub typically sends the **X-GitHub-Event: push** header and a JSON body containing a list of commits. GitLab, Gitea, Gitee, Gogs, and Bitbucket each have their own headers or payload structures.

Spring Cloud Config Monitor includes built-in extractors for common providers. An extractor receives headers and payload, then returns a **PropertyPathNotification** containing the list of changed paths. The **PropertyPathNotificationExtractor** interface lets you replace or supplement how payloads are interpreted.

When an event arrives yet yields no targets, check:

- Did the provider send the right event type, such as `push`, rather than an issue/comment event?
- Does the event header have the exact name and value expected for that provider?
- Does the payload contain commits or change records?
- Does the extractor read added, modified, and removed files?
- If a single delivery includes multiple commits, does the extractor read only the first commit?
- Are renames handled for both old and new paths?
- Does the extractor deduplicate paths while keeping deterministic order?

If the extractor returns an empty list, the endpoint has no paths from which to infer applications. If the extractor returns inaccurate paths, the endpoint may target the wrong service or a wildcard.

## 8. Sample Custom Extractor for GitHub Payloads

The example below illustrates an extractor that handles only GitHub pushes and collects added, modified, or removed paths. Spring Cloud Config already has a built-in GitHub extractor; only write a custom extractor when payloads are customized or need normalization to internal conventions.

~~~java
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.cloud.config.monitor.PropertyPathNotification;
import org.springframework.cloud.config.monitor.PropertyPathNotificationExtractor;
import org.springframework.http.HttpHeaders;
import org.springframework.stereotype.Component;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class LabGitHubPathExtractor implements PropertyPathNotificationExtractor {

    @Override
    public PropertyPathNotification extract(
            HttpHeaders headers,
            Map<String, Object> payload) {

        if (!"push".equalsIgnoreCase(headers.getFirst("X-GitHub-Event"))) {
            return null;
        }

        Object rawCommits = payload.get("commits");
        if (!(rawCommits instanceof Collection<?> commits)) {
            return null;
        }

        Set<String> paths = new LinkedHashSet<>();
        for (Object rawCommit : commits) {
            if (!(rawCommit instanceof Map<?, ?> commit)) {
                continue;
            }

            for (String field : List.of("added", "modified", "removed")) {
                Object rawPaths = commit.get(field);
                if (!(rawPaths instanceof Collection<?> values)) {
                    continue;
                }

                for (Object value : values) {
                    if (value instanceof String path && !path.isBlank()) {
                        paths.add(path);
                    }
                }
            }
        }

        if (paths.isEmpty()) {
            return null;
        }
        return new PropertyPathNotification(paths.toArray(String[]::new));
    }
}
~~~

Points to preserve:

- The extractor handles only the exact provider/event it understands.
- Return `null` when the payload does not belong to this extractor so other extractors get a chance.
- Do not assume every commit payload contains all three `added`/`modified`/`removed` collections.
- Collect deleted files as well; deleting a file can also change the Environment.
- Use an ordered set so test outputs and logs remain deterministic.
- Never trust paths from a payload for arbitrary filesystem access.

The extractor above only normalizes the payload into a path list. It does not alter **PropertyPathEndpoint**'s application inference rules.

## 9. Custom Mapping for Monorepos

If a repository organizes files by directory and the basename does not indicate the application, an explicit mapping table is needed. Example:

~~~text
services/order-service/config/application.yml
services/inventory-service/config/application.yml
shared/payment/application.yml
~~~

A mapping table might be:

| Repository Path | Application Target |
|---|---|
| `services/order-service/config/application.yml` | `order-service` |
| `services/inventory-service/config/application.yml` | `inventory-service` |
| `shared/payment/application.yml` | `order-service`, `checkout-service` |

There are two implementation approaches:

**Normalize paths before passing to the default endpoint:** a custom extractor can transform validated paths into canonical file names like `order-service.yml`, if current endpoint conventions and behavior accurately support this approach. Test thoroughly to ensure no unintended candidates are generated.

**Implement your own mapping layer and event publisher:** create a dedicated endpoint/handler that receives **PropertyPathNotification**, looks up the path-to-application table, and publishes **RefreshRemoteApplicationEvent** for the exact targets. This fits well when one path maps to multiple consumers, directories are nested, or rules depend on repository/ref.

Do not customize **PropertyPathEndpoint** by copying source code from an older version and maintaining it long-term without tracking upgrades. If you need to modify default endpoint behavior, pin versions, write compatibility tests, and check diffs when upgrading Spring Cloud Config.

## 10. Use Form `path` to Test Target Resolution Independently of the Git Provider

Spring Cloud Config allows form-encoded POST requests to **/monitor** with the **path={application}** parameter. This value is an application pattern that may contain wildcards; it is not a Git file path.

Example targeting one client:

~~~bash
curl --include \
  --request POST \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data "path=order-service" \
  http://localhost:8888/monitor
~~~

Example targeting all applications:

~~~bash
curl --include \
  --request POST \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data "path=*" \
  http://localhost:8888/monitor
~~~

This is a useful test to isolate failures:

- If `POST path=order-service` produces the right target and the client refreshes, Bus likely works; focus on provider payload/extractor/file-path mapping.
- If form `path` also fails to trigger a refresh, check Bus, destination, endpoint security, and client subscriptions.
- If the response returns the right target yet only some replicas refresh, check Bus consumers and individual instance states.

This endpoint must still be secured. Never expose **/monitor** publicly or allow untrusted callers to send wildcard refreshes.

## 11. Check Ignored Paths and Path Limits

Config Server supports ignoring paths via **spring.cloud.config.server.monitor.ignored-paths**. Each regular expression is matched against the entire webhook path. Ignored paths are excluded before determining which applications need refresh.

Example:

~~~yaml
spring:
  cloud:
    config:
      server:
        monitor:
          ignored-paths:
            - "docs/.*"
            - ".*\\.md"
            - "scripts/.*"
          max-paths: 50
~~~

By default, Config Server processes at most 20 paths in a single notification. If a push contains more than the limit, remaining paths are skipped and a warning is logged. A configuration file later in the list may be skipped even though the webhook payload includes it.

When only one application fails to refresh in a large commit:

1. Count the changed paths in the payload.
2. Check **max-paths**.
3. Look for warnings about exceeding the path limit.
4. Check whether **ignored-paths** regexes accidentally match subdirectory paths or file names.
5. Temporarily increase the limit in staging to confirm the cause.

Do not raise **max-paths** unboundedly without evaluating Bus load and affected client counts. It is better to exclude docs/build files and split change sets where appropriate.

## 12. Inspect Targets From the `/monitor` Response

When a webhook is POSTed, Config Server can return the list of inferred application targets. This is the most useful evidence for verifying mapping before investigating clients.

An expected response for `order-service-production.yml` might be:

~~~json
[
  "order-service:production"
]
~~~

If the response is:

~~~json
[
  "*"
]
~~~

then the endpoint is treating the path as a shared file or the extractor returned a path without an application name.

If the response contains:

~~~json
[
  "order-service:production",
  "order-service-production",
  "order"
]
~~~

verify whether these candidates come from the hyphen-parsing rules of the version in use. Target lists should not be guessed by intuition from file names; run tests against the exact endpoint and version.

An empty response usually indicates the extractor produced no notification, the path yielded no targets, or the endpoint failed to publish an event under current settings. Read logs to see which step stopped.

HTTP 200 with the right target list still does not prove clients refreshed. Check Bus event publishing logs, the broker, and client event listeners.

## 13. Verify Bus and Client Identity

**RefreshRemoteApplicationEvent** is delivered over Spring Cloud Bus only when Bus is enabled on both Config Server and client applications. If webhook mapping is right yet clients do not receive events, check:

- Does Config Server have the Bus starter and proper broker configuration?
- Does Config Client have the matching Bus starter and connect to the same broker?
- Is each instance's Bus ID unique and stable by convention?
- Does the event destination match the client's **spring.application.name**?
- Is the event restricted by destination or namespace?
- Does the broker have publish/consume errors, queue binding issues, or ACL blocks?
- Do client logs show receiving **RefreshRemoteApplicationEvent**?

Do not confuse the configuration names a client reads with the client's name receiving events. A service may read **application.yml** and **common.yml**, while its Bus destination still targets that service's instance/application name.

## 14. Confirm Config Server Actually Has the New Configuration

Even when a client receives the right refresh event, it can still receive old values if Config Server is serving an old branch, label, or cache.

Call the Environment endpoint directly:

~~~bash
curl --fail --silent --show-error \
  http://localhost:8888/order-service/production/main
~~~

Check:

- Does the application in the URL match what the client requests?
- Does the profile match the active profile?
- Does the label match the recently updated branch/tag/commit?
- Does **propertySources** include the new file and expected values?
- Has the Git backend fetched the new commit?
- Does the client set **spring.cloud.config.name** or a custom label that alters the request?

If the Environment response is already accurate yet the client still uses old values, investigate received events, refresh lifecycle, and beans. If the response is stale, resolve Git fetch/cache/label issues before sending repeated refreshes.

## 15. Distinguish Authentication Errors From Mapping Errors

Current Spring Cloud Config releases include per-provider webhook secret validation. If a signature/token is invalid, **/monitor** may return HTTP 403 before extractors process paths. A rejected request is not an application mapping bug.

| Result | Diagnostic Direction |
|---|---|
| HTTP 403 | Verify provider secret, signature/token header, and validation settings |
| HTTP 2xx, empty target response | Check event header, payload extractor, changed paths, ignored paths, and file names |
| HTTP 2xx, wrong target response | Check filename/profile rules, subdirectories, hyphens, and custom mapping |
| HTTP 2xx, right target, no clients refresh | Check Bus on server/clients, broker, and destination |
| Only some clients refresh | Check target pattern, Bus consumers, client app names, and replica health |
| Clients refresh yet values stay unchanged | Check Config Server Environment, label, Git fetch, and property source precedence |

Do not disable webhook authentication to debug mapping errors. Use a test payload with a valid signature or POST form `path` inside a protected management network.

## 16. Automated Mapping Tests

Every repository convention should have `path -> target` tests. A minimal test suite should cover:

| Input Path | Expected Target |
|---|---|
| `order-service.yml` | `order-service` |
| `order-service-production.yml` | Agreed `production` profile target |
| `application.yml` | Application-wide wildcard |
| `application-production.yml` | `production` profile wildcard |
| `services/order-service/application.yml` | Target `order-service` if using custom monorepo mapping |
| `docs/README.md` | No refresh targets |
| `scripts/build.yml` | No refresh targets if ignored |
| Deleted `order-service-production.yml` | Must still produce a refresh target for the affected application |

Extractor tests should cover:

- Valid and invalid event headers.
- Payload missing `commits`.
- Single delivery containing multiple commits.
- Added, modified, and removed files.
- Duplicate paths.
- Paths with subdirectories.
- Paths unrelated to configuration repositories.
- Path count exceeding `max-paths`.

Mapping tests should cover:

- Hyphenated application names.
- Hyphenated profiles.
- Shared application file names.
- Profile-specific file names.
- Case sensitivity and separators.
- All returned targets belonging to a known application allowlist.

Do not assert only that the extractor returns the right paths. Include integration tests calling **PropertyPathEndpoint** or the real monitor endpoint to verify the final application target list.

## 17. Ordered Incident Response Procedure

When receiving reports that a webhook arrived yet the wrong applications refreshed, proceed in order:

1. Record delivery ID, repository, ref, event type, and timestamp.
2. Check HTTP status and webhook authentication.
3. Obtain the payload with secrets/tokens stripped; confirm changed paths.
4. Check whether the extractor returns all added/modified/removed paths.
5. Check `ignored-paths` and `max-paths`.
6. Inspect the target list returned by `/monitor`.
7. Compare targets against client `spring.application.name` and Bus IDs.
8. If targets are wrong, fix naming conventions or monorepo mapping.
9. If targets are right, check Bus publish/consume and the broker.
10. If clients receive events, call the Config Server Environment endpoint to verify the new configuration.
11. Confirm beans/runtime applied new values; handle refresh scope or restarts if needed.
12. Save a regression test for the payload and mapping that caused the incident.

Do not resend the webhook repeatedly before identifying which step produced the wrong target. When mapping is wrong, retrying merely repeats the same misrouted event.

## 18. Symptom and Cause Matrix

| Symptom | Common Cause | How to Fix |
|---|---|---|
| Webhook HTTP 403 | Wrong secret or signature | Configure the provider's exact authentication mechanism |
| HTTP 2xx yet empty targets | Event header unrecognized by extractor or payload lacks commit paths | Check provider event, extractor, and payload fixture |
| File inside service folder produces wildcard | Basename is `application.yml` | Use monorepo mapping or canonical application filename |
| File `common.yml` targets only service `common` | Shared source name treated as client application | Map to specific consumers or use application-wide config |
| One hyphenated file refreshes many apps | Endpoint generates multiple application/profile candidates | Use clearer naming conventions or custom mapping |
| File gets ignored | Regex matches the entire webhook path | Fix regex after inspecting the full path |
| Only some files in a push are processed | Exceeded `max-paths` | Raise limit sensibly or split change sets |
| Right target yet client receives nothing | Bus disabled on client/server or wrong destination | Check Bus starters, broker, and client application name |
| Client receives event yet config is old | Config Server has not fetched the right commit/label | Verify Environment response and Git refresh |
| Only `production` profile fails to refresh | Wrong profile suffix or application/profile mapping | Check file name, active profiles, and profile-scoped target |
| Deleted file triggers no refresh | Custom extractor skips `removed` | Include `removed` paths in notifications |
| Monorepo change to one file refreshes all services | Extractor returns `application.yml` basename | Map directory paths to explicit app targets |

## 19. Configuration and Operations Checklist

- [ ] Webhook provider and expected event types are identified.
- [ ] `spring-cloud-config-monitor` is added to Config Server.
- [ ] Spring Cloud Bus is configured on both Config Server and clients.
- [ ] Webhook secret validation is active and not disabled to bypass errors.
- [ ] Extractor handles the provider's exact headers/payloads.
- [ ] Extractor collects added, modified, and removed paths.
- [ ] Repository paths are standardized under a documented convention.
- [ ] Shared `application*.yml` files are understood as intentional wildcards.
- [ ] Application and profile names in files match clients.
- [ ] Hyphenated application/profile names have been tested.
- [ ] Subdirectories/monorepos have been checked so basenames do not turn into unintended wildcards.
- [ ] `ignored-paths` does not exclude valid config files.
- [ ] `max-paths` accommodates typical commit sizes and alerts when exceeded.
- [ ] `/monitor` target lists are covered by tests.
- [ ] Targets match client `spring.application.name`/Bus destinations.
- [ ] Config Server Environment endpoint returns the right application/profile/label.
- [ ] Correlation logging exists from delivery ID to target, Bus event, and client refresh.
- [ ] Webhook secrets, signatures, access tokens, and secret values are never logged.

## 20. Learning Outcomes

After this lesson, learners should be able to:

- Describe the flow from webhook payload through extractor to application targets and Bus events.
- Distinguish a received webhook from a webhook mapped to the right application.
- Explain the default rule that infers application and profile from file names.
- Recognize the effects of `application.yml`, profile suffixes, hyphens, and subdirectories.
- Distinguish `spring.application.name` from `spring.cloud.config.name`.
- Use the `/monitor` response to inspect target lists.
- Write a custom `PropertyPathNotificationExtractor` for custom payloads.
- Design custom mappings for monorepos and shared files.
- Check ignored paths, max paths, Bus destinations, and client refreshes.
- Build regression tests for path mappings prone to mis-targeted refreshes.

**Self-check:** A repository contains `services/order-service/config/application-production.yml`. The webhook authenticates and `/monitor` returns HTTP 200, yet the target list is `*`. The client has `spring.application.name=order-service` and is running the `production` profile. Explain why the basename can lead to a wildcard, the steps to verify extractor/path mapping, two suitable fixes for a monorepo, and how to prove only `order-service` receives the refresh.

## References

- [Spring Cloud Config — Push Notifications and Spring Cloud Bus](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-bus.html)
- [Spring Cloud Config — Environment Repository and Application/Profile Mapping](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
- [Spring Cloud Config Client — Application, Profile and Label](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Config — PropertyPathNotificationExtractor interface](https://github.com/spring-cloud/spring-cloud-config/blob/main/spring-cloud-config-monitor/src/main/java/org/springframework/cloud/config/monitor/PropertyPathNotificationExtractor.java)
- [Spring Cloud Config — PropertyPathEndpoint implementation](https://github.com/spring-cloud/spring-cloud-config/blob/main/spring-cloud-config-monitor/src/main/java/org/springframework/cloud/config/monitor/PropertyPathEndpoint.java)
- [Spring Cloud Config — PropertyPathEndpoint tests](https://github.com/spring-cloud/spring-cloud-config/blob/main/spring-cloud-config-monitor/src/test/java/org/springframework/cloud/config/monitor/PropertyPathEndpointTests.java)
