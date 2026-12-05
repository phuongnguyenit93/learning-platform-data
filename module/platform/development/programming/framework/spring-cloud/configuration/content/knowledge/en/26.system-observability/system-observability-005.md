# Recording Source Revision and Latest Refresh Time Without Leaking Secrets

When a Spring Boot application receives configuration from Spring Cloud Config, operators need to answer three questions: which configuration set is the instance running, which source revision did that configuration come from, and when was the latest refresh processed? This information helps compare behavior across replicas, investigate incidents after configuration changes, and pinpoint instances that have not yet updated.

Observability must have boundaries. Config Server may return database passwords, tokens, internal endpoints, or other sensitive data. Never expose the entire `Environment`, dump every property source, or log configuration values just to find a revision. Define an explicitly allowlisted set of non-sensitive metadata, record refresh timestamps on each client, and publish only vetted fields.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish configuration source revision, label/branch, and the timestamp when a client applied configuration.
- Understand the `version` field in Config Server's Environment response and its limitations when clients need that metadata.
- Design non-sensitive metadata for Git, Vault, JDBC, Native, and other backends.
- Record initial configuration load time and latest refresh time on each instance.
- Use `RefreshScopeRefreshedEvent` to update state after refresh scope processing finishes.
- Publish metadata via an allowlisted Actuator `InfoContributor`.
- Track refreshes with logs and Micrometer without creating high-cardinality metrics.
- Secure observability endpoints and avoid leaking secrets through logs, metrics, traces, or health details.
- Compare state across replicas and detect instances lagging on configuration revisions.

## 2. Three Timestamps and Versions to Distinguish

In a centralized configuration system, the following concepts are not synonymous:

| Information | Meaning | Possible Source |
|---|---|---|
| Source version | Specific version of the configuration set at the backend | Git commit SHA, immutable release ID, artifact version, or version manifest |
| Label | Reference name pointing to the configuration source | Git branch, tag, or label requested by the client |
| Published time | Time when the configuration set was released or merged | CI/CD pipeline or release metadata |
| Initial load time | Time when the instance loaded configuration at startup | Client clock after application startup succeeds |
| Last refresh time | Time when the instance finished processing a refresh | Client-side refresh event and instance clock |

For example, the `main` label can point to different commits over time. Recording only `label=main` is insufficient to identify the exact content loaded. A Git commit SHA is a better immutable identifier for a specific revision.

Similarly, the time a webhook arrives at Config Server is not the time every client applies the configuration. Each client may receive events, fetch configuration, and complete refreshes at different times. Therefore, `lastRefreshAt` should be recorded on each instance.

## 3. Revision Sources by Backend

Not every backend shares a single versioning model.

| Backend | Usable Source Metadata | Notes |
|---|---|---|
| Git | Commit SHA, immutable tag, release ID, and label | Branches are movable references; commit SHAs identify specific content |
| Vault KV v2 | Secret version or configuration set release ID | Each secret's version can differ; it does not necessarily represent an application-wide snapshot |
| JDBC | Release ID, batch ID, or version manifest | Schema/transactions must ensure configuration rows belong to the same release |
| Native/filesystem | Artifact version, package digest, or manifest revision | Do not use individual file timestamps as proof of a consistent snapshot |
| ZooKeeper | Release ID or version manifest of a znode group | Stat version/zxid can change per znode independently, not necessarily representing a whole-config version |

With a Git backend, Config Server returns `version` metadata in the `Environment` response; the Git backend typically populates revision info from the repository. Clients can consume this response at the integration layer or observe it server-side. Do not assume the `version` field automatically becomes a regular property in every Config Client's Spring `Environment`.

If client applications need to display revisions consistently, provide a non-sensitive metadata contract such as `config.metadata.release-id`. The release pipeline can generate an immutable ID for a configuration release and embed it into the corresponding configuration source. If displaying the exact Git commit SHA is required, implement an explicit metadata channel sourced from the `Environment` response or a release manifest linked to the commit SHA; never label an arbitrary release ID as a commit SHA.

## 4. Designing Safe Metadata

Publish only fields required for operations. Example:

```yaml
config:
  metadata:
    source: git
    release-id: cfg-2026.11.27.3
    label: production-2026.11
    published-at: "2026-11-27T10:30:00Z"
```

Meaning:

- `source`: high-level backend type, such as `git`, `vault`, or `jdbc`.
- `release-id`: non-sensitive, system-wide immutable configuration release identifier.
- `label`: release label permitted for display—not an internal URL or path.
- `published-at`: timestamp when the pipeline published the snapshot, in ISO-8601 UTC format.

Never put the following into public metadata:

- Passwords, tokens, API keys, private keys, or secret values.
- Vault tokens, sensitive secret paths, or namespaces that could expose tenant structure.
- Git credentials, repository URLs containing usernames/passwords, or authentication details.
- JDBC URLs containing usernames, passwords, or internal hostnames when disclosure is disallowed.
- Entire `Environment`, property sources, or rendered YAML contents.
- Authorization headers, cookies, session IDs, or user data.

Metadata is also configuration data and can be overridden by higher-priority property sources. Pick a dedicated prefix, verify the effective source, and allow only the release pipeline to update these fields.

## 5. Embedding Revision into Configuration

A straightforward approach is for the release pipeline to generate a unique `release-id` and write it into the shared context or application-specific context.

Example Config repository:

```yaml
config:
  metadata:
    source: git
    release-id: cfg-2026.11.27.3
    label: production-2026.11
    published-at: "2026-11-27T10:30:00Z"
```

The pipeline should:

1. Identify the commit or artifact bundle to release.
2. Generate a unique release ID, never reused for different contents.
3. Write metadata alongside configuration changes or into a release manifest clearly linked to the commit.
4. Check that metadata contains no credentials or prohibited internal details.
5. Release using an immutable tag/label if the workflow supports it.
6. Record the real commit SHA in the CI/CD release record.

Do not try to embed the commit SHA of the commit being created inside that commit's own file contents: file contents affect the commit hash, creating a circular dependency. Generate a release ID before committing, then have CI/CD store the mapping between the release ID and commit SHA after the commit is created.

If Config Server already returns `Environment.version`, retain it as authoritative source metadata on the server side. `release-id` inside property sources serves as a convenient marker for clients and operators to cross-reference; both values should be linked in the release record.

## 6. Recording Initial Load and Refresh Timestamps

Clients should keep at least two timestamps:

- `initialLoadedAt`: time when the application completed startup with initial configuration.
- `lastRefreshAt`: time when the client finished processing the latest refresh.

Do not set `lastRefreshAt` to the time a webhook was sent or when Config Server received a request. Those timestamps belong to other systems and do not reflect when the client actually processed the refresh.

Spring Cloud Context publishes `RefreshScopeRefreshedEvent` to signal that the refresh scope has been refreshed. Applications can listen for this event, read the current revision from `Environment`, and update the observable snapshot. The recorded timestamp should be understood as the moment refresh scope finished evicting cached targets; new `@RefreshScope` targets are typically created lazily on next access.

Example state:

```java
import java.time.Instant;

public record ConfigSnapshot(
        String source,
        String releaseId,
        String label,
        Instant initialLoadedAt,
        Instant lastRefreshAt) {
}
```

Storing the snapshot as an atomic unit prevents dashboards from reading a new revision paired with a timestamp from the previous refresh.

## 7. Tracking Refreshes with Spring Cloud Events

The example below illustrates a client-side tracker. It stores no business configuration values; it reads only allowlisted metadata and records timestamps.

```java
import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.cloud.context.scope.refresh.RefreshScopeRefreshedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class ConfigRefreshState {

    private final Environment environment;
    private final AtomicReference<ConfigSnapshot> current = new AtomicReference<>();

    public ConfigRefreshState(Environment environment) {
        this.environment = environment;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void onApplicationReady() {
        current.set(readSnapshot(Instant.now(), null));
    }

    @EventListener(RefreshScopeRefreshedEvent.class)
    public void onRefreshScopeRefreshed() {
        ConfigSnapshot previous = current.get();
        Instant initialLoadedAt = previous == null
                ? null : previous.initialLoadedAt();
        current.set(readSnapshot(initialLoadedAt, Instant.now()));
    }

    private ConfigSnapshot readSnapshot(
            Instant initialLoadedAt, Instant lastRefreshAt) {
        return new ConfigSnapshot(
                environment.getProperty("config.metadata.source", "unknown"),
                environment.getProperty("config.metadata.release-id", "unknown"),
                environment.getProperty("config.metadata.label", "unknown"),
                initialLoadedAt,
                lastRefreshAt);
    }

    public ConfigSnapshot current() {
        return current.get();
    }
}
```

This implementation pattern should be tested against the Spring Cloud version in use. `RefreshScopeRefreshedEvent` is tied to the refresh scope; if the application uses a custom `Environment` update mechanism bypassing refresh scope, integrate the tracker into that lifecycle. At startup, `initialLoadedAt` is recorded separately; `lastRefreshAt` stays empty until the first refresh.

Do not update `lastRefreshAt` upon merely receiving a Bus message or when a refresh request starts. Update it only after the client-side refresh flow reaches the completion milestone chosen by the application.

## 8. Publishing Metadata via Actuator `InfoContributor`

Spring Boot Actuator exposes `/actuator/info`. You can add an `InfoContributor` that publishes only permitted fields.

```java
import java.time.format.DateTimeFormatter;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.boot.actuate.info.Info;
import org.springframework.boot.actuate.info.InfoContributor;
import org.springframework.stereotype.Component;

@Component
public class ConfigInfoContributor implements InfoContributor {

    private final ConfigRefreshState state;

    public ConfigInfoContributor(ConfigRefreshState state) {
        this.state = state;
    }

    @Override
    public void contribute(Info.Builder builder) {
        ConfigSnapshot snapshot = state.current();
        if (snapshot == null) {
            return;
        }

        Map<String, Object> details = new LinkedHashMap<>();
        details.put("source", snapshot.source());
        details.put("releaseId", snapshot.releaseId());
        details.put("label", snapshot.label());
        if (snapshot.initialLoadedAt() != null) {
            details.put("initialLoadedAt",
                    DateTimeFormatter.ISO_INSTANT.format(snapshot.initialLoadedAt()));
        }
        if (snapshot.lastRefreshAt() != null) {
            details.put("lastRefreshAt",
                    DateTimeFormatter.ISO_INSTANT.format(snapshot.lastRefreshAt()));
        }
        builder.withDetail("configuration", details);
    }
}
```

Endpoint exposure configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
```

The response may look like:

```json
{
  "configuration": {
    "source": "git",
    "releaseId": "cfg-2026.11.27.3",
    "label": "production-2026.11",
    "initialLoadedAt": "2026-11-27T10:35:00Z",
    "lastRefreshAt": "2026-11-27T10:42:18Z"
  }
}
```

This is an illustrative response. The Info endpoint must be protected according to internal policy. If revision/label metadata is considered internal, restrict reading it to authenticated operators or monitoring systems. Never expose `/actuator/env` as a substitute for `InfoContributor`, as it can leak sensitive configuration values.

## 9. Distinguishing Refresh Event, `Environment`, and Applied Beans

A refresh passes through multiple stages:

1. Config Server receives a change or the client receives a refresh event.
2. Client re-requests configuration and updates `Environment`.
3. Spring Cloud Context fires environment change and refresh scope events.
4. Refresh scope evicts cached target beans.
5. The next invocation through the scoped proxy creates a new target with current configuration.
6. Actual business behavior is verified.

Therefore, a timestamp from `RefreshScopeRefreshedEvent` does not prove every bean in the JVM was recreated. Plain singleton beans may hold values read at startup; resources such as connection pools may require separate replacement procedures. If you need to verify the application is truly using new configuration, add functional checks or a service-layer version marker.

Similarly, a Bus ACK confirms the instance received the event per Bus mechanics; it does not prove Config Server returned the right revision or that the application applied every value.

## 10. Logging Refreshes Without Logging Secrets

Logs should help correlate events across Config Server, Bus, and clients without containing configuration data.

Safe log example:

```text
INFO config-refresh completed application=orders instance=orders-7f9c
     source=git releaseId=cfg-2026.11.27.3 label=production-2026.11
     lastRefreshAt=2026-11-27T10:42:18Z
```

What to log:

- Normalized application name and instance ID.
- Approved source type and release ID.
- Non-sensitive label.
- UTC timestamp.
- Event ID or correlation ID if present.
- Processing outcome at the level of `success`, `failed`, or `unchanged`.

What not to log:

- Full `Environment` or property source maps.
- Values of passwords, tokens, API keys, or certificate private keys.
- Request/response bodies containing configuration.
- Authorization headers, cookies, or Vault/Git credentials.
- Verbatim exception messages if they may contain URLs with credentials or secrets.

On errors, log an error category and correlation ID; sensitive details must be stripped or confined to systems with restricted access.

## 11. Metrics for Refreshes and Revisions

Metrics should focus on operational status and keep cardinality low.

Custom metrics can include:

| Metric | Type | Meaning |
|---|---|---|
| `config.refresh.success` | Counter | Number of completed refresh scopes |
| `config.refresh.failure` | Counter | Number of refresh failures recorded by instrumentation |
| `config.refresh.last.success.epoch` | Gauge | Timestamp of latest successful refresh in epoch seconds/milliseconds |
| `config.refresh.duration` | Timer | Refresh processing duration if suitable measurement points exist |
| `config.revision.mismatch` | Counter/Gauge | Detections of revision divergence across instances |

These are illustrative metric names, not defaults automatically supplied by Spring Cloud Config. Applications must register Micrometer instrumentation.

Do not place Git commit SHAs, release IDs, or labels with thousands of values into metric tags if they inflate cardinality. Keep revisions in the Info endpoint, logs, or deployment inventory. Restrict metric tags to `application`, `environment`, `result`, and bounded value sets.

Example counter:

```java
Counter.builder("config.refresh.events")
        .tag("result", "success")
        .tag("application", "orders")
        .register(meterRegistry)
        .increment();
```

The success counter can increment in the refresh-completion listener. The failure counter must increment where failures are actually caught in the refresh flow or integration layer; do not infer failure merely from the absence of a success event.

## 12. Monitoring Multiple Instances and Detecting Revision Drift

Each replica should publish its own snapshot. A dashboard or monitoring system can collect:

| Instance | Release ID | Label | Last refresh (UTC) | Status |
|---|---|---|---|---|
| `orders-a` | `cfg-2026.11.27.3` | `production-2026.11` | `10:42:18Z` | Consistent |
| `orders-b` | `cfg-2026.11.27.3` | `production-2026.11` | `10:42:21Z` | Consistent |
| `orders-c` | `cfg-2026.11.20.1` | `production-2026.11` | `09:15:02Z` | Needs inspection |

In this example, instance `orders-c` is running an old release. Possible causes:

- The instance missed the refresh event.
- The Bus consumer or HTTP notifier failed.
- The client could not reach Config Server.
- A Config Server replica returned stale config due to Git clone/cache or backend lag.
- Refresh failed before metadata updated.
- The instance has not yet restarted after a non-refreshable change.

Set alert thresholds for refresh time skew and revision drift. Do not compare timestamps alone to conclude which revision is newer; compare release IDs or source revisions per release rules.

## 13. Timestamps and Clock Synchronization

`lastRefreshAt` is recorded using the client instance's clock. If host clocks drift, dashboards may display refresh ordering incorrectly.

Guidelines:

- Use UTC and ISO-8601 format, e.g., `2026-11-27T10:42:18Z`.
- Synchronize clocks using NTP or platform time synchronization.
- Do not use local timezones for cross-region comparisons.
- Distinguish pipeline-recorded `publishedAt` from client-recorded `lastRefreshAt`.
- Never treat `publishedAt` as proof that clients loaded configuration.
- When measuring durations, use a monotonic clock for elapsed intervals; use wall-clock UTC for timestamps.

When containers are recreated, the tracker's in-memory state resets. If long-term refresh history is needed, ship events/metrics/logs to a centralized observability system instead of relying solely on JVM memory.

## 14. Protecting Metadata Endpoints

`/actuator/info` is generally less sensitive than `/actuator/env`, yet it can still expose service names, releases, labels, or topology. Classify metadata before exposing it.

Safeguards:

- Include the `info` endpoint only when needed.
- Use Spring Security or a gateway to enforce authentication and authorization.
- Isolate the management port/network if policy requires.
- Use an allowlisted `InfoContributor`; never dump all properties automatically.
- Do not let external clients supply arbitrary applications or revisions to query internal metadata.
- Ensure error details and health details never contain secret configuration.
- Inspect reverse proxy and monitoring agent logs/traces to confirm responses are not stored more broadly than intended.

Securing endpoints is separate application configuration; exposing `info` in Actuator does not automatically add authentication or authorization.

## 15. Handling Failed Refreshes While Keeping Accurate State

The tracker should separate the latest successful refresh from the latest attempt.

An extended snapshot can include:

```java
public record ConfigRefreshStatus(
        String releaseId,
        Instant lastSuccessfulRefreshAt,
        Instant lastAttemptAt,
        String lastResult,
        String lastErrorCategory) {
}
```

Rules:

- Update `lastSuccessfulRefreshAt` only when the refresh flow completes at the chosen milestone.
- Record `lastAttemptAt` at refresh start if the application has a reliable hook.
- On error, preserve the active revision and previous success timestamp.
- Record `lastResult=failed` alongside a non-sensitive error category.
- Never replace the active revision merely because Config Server or Git has a newer version.
- When a client fetches new configuration yet bean/resource application fails, maintain a separate state distinguishing `environment-refreshed` from `application-verified`.

Using `RefreshScopeRefreshedEvent` alone lets the tracker record that refresh scope finished processing. To measure failures accurately, also instrument the refresh invocation point or integration layer where exceptions can be observed; do not infer failure whenever no event arrives, as no refresh may have been requested.

## 16. Diagnosing Wrong Revisions or Timestamps

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Client revision unchanged after refresh | Metadata property not updated or client did not fetch new config | Inspect Config Server response, events, and effective property sources |
| Config Server has new revision while client has old revision | Client missed event or refresh failed | Inspect Bus ACK, HTTP notifier, client logs, and network |
| Same revision yet different runtime values | Override from environment variables/local property source or out-of-sync metadata | Check property source precedence and synthetic tests |
| Last refresh timestamp is recent yet beans use old values | Singleton bean holds state or refresh-scoped target not re-invoked | Check bean lifecycle and proxy behavior |
| Timestamps across replicas are out of order | System clock skew | Check NTP and timezone settings |
| `/actuator/info` leaks sensitive data | Contributor or another `InfoContributor` exposes too much data | Restrict allowlist and audit endpoint security |
| Metrics rise abnormally | Refresh loop, duplicate webhooks, or repeated Bus events | Cross-check event IDs, rates, broker, and pipeline |
| Dashboard suffers excessive revision cardinality | Commit SHA or release ID placed in metric tags | Move revision to logs/info and keep metric tags bounded |
| Missing `lastRefreshAt` | Newly started instance has not refreshed yet, or event listener not triggered | Display `null`/`never` instead of fabricating a fake timestamp |

## 17. Workflow for Implementing Revision and Refresh Observability

1. **Select source identifier:** choose the Git SHA, tag, Vault version, artifact ID, or release ID suited to the backend.
2. **Design metadata contract:** select `source`, `release-id`, `label`, and `published-at`; classify which fields are publishable.
3. **Integrate pipeline:** generate release IDs and link them to the actual source revision in the release record.
4. **Inject metadata:** place non-sensitive markers into property sources or a dedicated metadata channel.
5. **Create refresh tracker:** record initial load and listen for version-appropriate refresh events.
6. **Store snapshot atomically:** update revision and timestamps inside a single object.
7. **Publish allowlist:** use `InfoContributor` or a secured internal endpoint.
8. **Add telemetry:** log events with correlation IDs, success/failure metrics, and last-success timestamps.
9. **Test security:** attempt access with unauthorized identities and verify disallowed internal metadata cannot be read.
10. **Test multiple replicas:** push a configuration change and compare revisions and timestamps across every instance.
11. **Test failures:** cleanly disrupt Config Server/broker and verify the latest successful refresh is not overwritten erroneously.
12. **Set alerts:** alert on revision drift, overdue refreshes, or rising refresh failures.

## 18. Production Checklist

- [ ] Clearly defined source version, label, published time, and client refresh time.
- [ ] Git commit SHA is not confused with branch/label or release ID.
- [ ] Backends without commit SHAs have an immutable release ID/version manifest.
- [ ] Metadata is allowlisted and free of secrets, credentials, or sensitive paths.
- [ ] Pipeline links release IDs to actual source revisions.
- [ ] Client records initial load and latest successful refresh separately.
- [ ] Refresh timestamp is recorded after the chosen refresh completion milestone, not upon receiving a webhook/Bus message.
- [ ] Revision and timestamp snapshots update atomically.
- [ ] Info endpoint publishes only approved fields and is protected.
- [ ] `/actuator/env` is not exposed and full property sources are not dumped just to observe revisions.
- [ ] Logs exclude configuration values, tokens, passwords, and response bodies.
- [ ] Metric tags have low cardinality; revisions are not used as unbounded tags.
- [ ] Instance clocks are synchronized and timestamps use UTC.
- [ ] A mechanism exists to compare revisions across all replicas.
- [ ] Alerts fire when instances lag behind in revisions or go too long without refreshing.
- [ ] Tested failed refreshes to ensure the latest successful state is preserved.
- [ ] Verified bean behavior after refresh rather than checking metadata alone.

## 19. References

- [Spring Cloud Config — Environment Repository and Environment Response](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
- [Spring Cloud Commons — Refresh Scope and Application Context Services](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [Spring Boot Actuator — Application Information](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Cloud Bus — Event Tracing](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/configuration.html)
