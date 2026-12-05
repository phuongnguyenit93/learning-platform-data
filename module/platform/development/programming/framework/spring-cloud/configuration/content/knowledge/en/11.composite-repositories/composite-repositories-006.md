# `failOnCompositeError` and Trade-offs When Only One Source Fails

Spring Cloud Config Server can merge multiple configuration sources into a single Environment via a **composite environment repository**. For example, one Git repository holds shared configuration, another Git repository holds service-specific configuration, and a native repository supplies platform-managed properties. This setup lets a Config Client receive configuration from multiple places through one API.

When a composite has multiple sources, a key operational question arises: if one source becomes unreachable, should Config Server reject the entire request or still return data from the remaining sources? The `spring.cloud.config.server.failOnCompositeError` property controls this choice.

- Default `true`: an error in one repository causes the composite request to fail. This is fail-fast handling, prioritizing configuration completeness.
- Set to `false`: Config Server skips the failing repository and continues aggregating results from the remaining repositories. The request can succeed with an Environment containing only a subset of sources.

This choice is a trade-off between **completeness** and **service continuity**. Error-ignoring mode can improve availability, but it can also allow applications to start with incomplete configuration without immediate notice.

## 1. How Does a Composite Repository Work?

A composite repository allows Config Server to query multiple `EnvironmentRepository` instances and combine their property sources into a single Environment. Backends can be of the same or different types, depending on the repository types and Spring Cloud Config version in use.

For example, a system might split configuration into:

- Git repository `platform-config`: shared properties across multiple applications.
- Git repository `order-config`: properties specific to `order-service`.
- Native repository: properties managed by the platform team on the filesystem.

```mermaid
flowchart TD
    C[Config Client: order-service] --> S[Spring Cloud Config Server]
    S --> G1[Git: platform-config]
    S --> G2[Git: order-config]
    S --> N[Native: platform files]
    G1 --> E[Composite Environment]
    G2 --> E
    N --> E
    E --> C
```

The client still sends a single request by application, profile, and label. Config Server calls each repository, receives property sources, and combines them in configured order. The client does not need to call the three backends directly.

## 2. Configuring a Multi-Source Composite

An illustrative configuration using two Git repositories and one native repository:

```yaml
spring:
  profiles:
    active: composite
  cloud:
    config:
      server:
        failOnCompositeError: true
        composite:
          - type: git
            uri: https://git.example.internal/platform/platform-config.git
            defaultLabel: main
          - type: git
            uri: https://git.example.internal/commerce/order-config.git
            defaultLabel: main
          - type: native
            searchLocations:
              - file:/srv/config/platform
```

The example illustrates how sources are categorized; property names and capabilities of each backend should be verified against your Spring Cloud Config version. For Git repositories, `uri` must point to a valid Git repository. For native repositories, `searchLocations` points to directories containing configuration files.

When `failOnCompositeError` is omitted, the default behavior is fail-fast (`true`). Configuring it explicitly makes the policy visible to operators and reviewers when a source fails.

## 3. Repository Order Determines Precedence

In a composite repository, the order of list entries matters. A repository listed earlier has higher precedence when multiple sources provide the same key. Therefore, order sources by data semantics, not arbitrarily.

Example:

```yaml
spring:
  profiles:
    active: composite
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.internal/platform/platform-config.git
          - type: git
            uri: https://git.example.internal/commerce/order-config.git
```

If both repositories declare `checkout.timeout`, the value from `platform-config` takes higher precedence because it comes first. If a key only appears in `order-config`, the service-specific value can still be used.

| Repository | `checkout.timeout` | `logging.level.root` |
|---|---:|---|
| `platform-config` (first) | `2s` | `INFO` |
| `order-config` (second) | `5s` | `DEBUG` |
| Effective value from composite | `2s` | `INFO` |

Do not rely on this order as a security mechanism. A lower-priority repository can still be returned as a property source; precedence order determines which value resolves on key collision, not which clients are allowed to read that source.

When changing repository order, treat it as a configuration behavior change. A key previously sourced from the service may start coming from the shared source or vice versa. Test overlapping keys and inspect the actual Environment response.

## 4. `failOnCompositeError=true`: Requiring All Sources to Be Available

This is the default behavior. If one repository in the composite throws an error when Config Server queries it, the aggregated request is treated as failed, even if the other repositories returned data successfully.

Example composite with three sources:

| Source | Status |
|---|---|
| Shared config Git | Success |
| Application config Git | Timeout |
| Native platform files | Success |

With `failOnCompositeError: true`, Config Server does not return a successful Environment merged from the remaining two sources. The client receives an error from the configuration request and can retry or fail startup, depending on application policy.

### When Should You Use Fail-Fast?

Choose `true` when every repository holds data necessary for the application to function properly, or when configuration from the remaining sources cannot be proven sufficient. For example:

- A repository contains mandatory endpoints or routing for the service.
- A source contains policies that must apply uniformly and cannot be omitted.
- Sources together form a consistent configuration set; missing one source could alter behavior unexpectedly.
- The organization wants backend failures surfaced clearly during deployment rather than letting applications run with incomplete configuration.

Fail-fast can reduce availability when a dependent backend experiences an outage. However, if a missing configuration source could cause an application to process requests incorrectly, access the wrong resource, or violate policy, rejecting the request is the safer option.

## 5. `failOnCompositeError=false`: Continuing with Healthy Sources

When set to `false`, Config Server can skip the failing repository and aggregate the Environment from reachable repositories.

```yaml
spring:
  profiles:
    active: composite
  cloud:
    config:
      server:
        failOnCompositeError: false
        composite:
          - type: git
            uri: https://git.example.internal/platform/platform-config.git
          - type: git
            uri: https://git.example.internal/commerce/order-config.git
          - type: native
            searchLocations:
              - file:/srv/config/platform
```

Suppose `order-config` is temporarily unreachable while `platform-config` and the native repository remain healthy. Config Server can return an Environment containing property sources from the two remaining sources.

This is useful when repositories vary in criticality and the failing source only supplies optional supplemental properties. Applications can still receive enough configuration to keep operating.

However, `false` does not automatically synthesize fallback values for missing keys. If the failing repository held `checkout.timeout=5s`, Config Server does not automatically serve stale cached values unless the system has a dedicated cache designed for that purpose. Clients may receive a value from another source or miss the key entirely.

## 6. Partial Environments Can Cause Silent Failures

The biggest risk of error-ignoring mode is that a request still succeeds while part of the configuration has disappeared.

Example:

| Key | Authoritative Source | When Source Is Healthy | When Source Fails and Is Skipped |
|---|---|---|---|
| `logging.level.root` | Shared Git | `INFO` | Key may disappear or take another default value |
| `checkout.timeout` | Order-specific Git | `5s` | May be missing or read from another source |
| `platform.region` | Native platform | `ap-southeast-1` | May be missing or resolve to the wrong region |

If `order-service` receives `200` but lacks `checkout.timeout`, the application might fall back to a hardcoded default or a local value. The system still starts, yet its behavior may differ from the configuration the team tested.

An important note: `failOnCompositeError=false` only handles repository query errors. It does not catch every incomplete-configuration scenario. For example, if a repository is reachable but a file was deleted, a profile lacks required properties, or a key was misspelled, that can be technically valid and will not trigger a composite error.

Therefore, distinguish between:

- **Repository failure:** unable to reach or read the source; `failOnCompositeError` governs how this failure is handled.
- **Missing property:** repository is healthy but lacks the expected key; requires schema validation or configuration contract checks.
- **Invalid value:** key is present but has the wrong type or out-of-range value; requires dedicated validation.

## 7. Comparing the Two Policies

| Criterion | `true` (default) | `false` |
|---|---|---|
| One repository fails | Entire composite request fails | Skips failing source and continues with remaining sources |
| Completeness | Requires all sources to succeed | Can return a partial Environment |
| Service continuity | Lower when a dependent backend fails | Higher if remaining sources are sufficient |
| Detecting backend errors | Surfaced clearly via request failures | May appear only in server logs/metrics |
| Primary risk | One failing source disrupts all clients | Applications receive incomplete config or unintended fallbacks |
| Best fit | All sources are mandatory or consistency is critical | Optional sources with verified fallbacks |

No single setting fits every system. Decide based on how mandatory each repository is and the consequences when properties from that source are absent.

## 8. Designing Composite to Reduce Risk

Before setting `failOnCompositeError=false`, classify each source:

| Source Category | Examples | Usually Appropriate Policy |
|---|---|---|
| Mandatory | Payment endpoints, routing policies, safety limits | Fail-fast or separate into a dedicated Config Server with strict policy |
| Supplemental | Descriptive metadata, dashboard links, operational labels | Can be skipped if clients have valid defaults |
| Fallback-capable | Values with controlled replicas in another source | Can continue after verifying precedence and fallback |
| Sensitive | Credentials, private keys, tokens | Manage via secret manager with dedicated policy; do not rely on composite for secret error handling |

Useful principles:

1. Do not merge every source simply because you can. Only add a source when warranted by ownership or data lifecycle.
2. Place more authoritative sources in the appropriate list position and document overlapping keys.
3. Keep mandatory configuration in a highly available source or enforce fail-fast policy.
4. If a source can be skipped, clearly define valid defaults and how to detect missing keys.
5. Do not assume a successful repository means all required keys are present.
6. Avoid storing the same key with different values across multiple sources without clear justification.

If a source is functionally optional yet sits in the same composite as multiple mandatory sources, `failOnCompositeError=false` could expose those mandatory sources to partial responses. In that case, consider separating sources of differing criticality into distinct Config Servers or endpoints.

## 9. Observability and Alerting When a Source Is Skipped

When `failOnCompositeError=false`, requests can succeed even after a repository fails. Monitoring HTTP 2xx rates on Config Server alone is therefore insufficient.

Track the following:

- Per-repository error logs, including source name and error type, without logging credentials or secret contents.
- Counts of timeouts, connection errors, authentication failures, and repository read errors.
- Per-backend query latency and total Environment assembly time.
- Rate of composite requests where a repository was skipped.
- Presence of mandatory keys in responses or in client smoke tests.
- Git sync state and the commit/label served by each backend.

Set up alerts when a repository fails repeatedly, even if Config Server keeps returning 200. With multiple Config Server replicas, observe errors per replica since each may have different cache or filesystem states.

## 10. Testing Behavior When a Source Fails

Before deploying composite to production, simulate at least these scenarios:

| Scenario | Expected with `true` | Expected with `false` |
|---|---|---|
| All repositories healthy | Returns merged Environment | Returns merged Environment |
| One repository times out | Request fails | Returns data from remaining healthy sources |
| One repository denies permission | Request fails | Skips failing source; fires alert |
| All repositories fail | Request fails | Request still cannot build a useful Environment and must fail |
| One repository works but misses required key | May still succeed if no exception occurs | May still succeed if no exception occurs |
| Two sources share a key | Higher-priority source wins | Higher-priority source wins if both sources succeed |

The missing-key scenario shows why schema and contract checks are needed independently of `failOnCompositeError`. This property is not a content validator.

### Manual Test Example

1. Call the Config Server endpoint while all repositories are healthy; record metadata and the property source list.
2. Temporarily make one repository unreachable in a test environment, such as using an invalid URI or blocking connectivity in a controlled way.
3. Call the endpoint again with `failOnCompositeError=true`; confirm the request fails.
4. Set `failOnCompositeError=false`, restart or redeploy Config Server per your config setup, and call the endpoint again.
5. Confirm the failing source's property source is absent, remaining sources are returned, and logs record the error.
6. Check mandatory keys; confirm clients do not silently fall back to unintended defaults.
7. Restore the repository and confirm composite returns to a complete state.

Never inject backend failures in production purely to verify behavior. Use a test environment with dummy data and no real secrets.

## 11. Policy Decision Example

Suppose `order-service` pulls configuration from two repositories:

- `platform-config` holds `platform.region` and `platform.request-id-header`.
- `order-config` holds `checkout.timeout`, `checkout.max-retries`, and `payment.provider`.

If `order-config` is unreachable, still returning configuration from `platform-config` is insufficient for `order-service` to process checkout properly. If the application has defaults for some keys but `payment.provider` is mandatory, `failOnCompositeError=false` could let the application start with missing or wrong configuration.

In this situation, you can choose one of these paths:

- Keep `failOnCompositeError=true` so the application receives a clear error when the service's configuration source is unavailable.
- Separate optional metadata sources from mandatory business configuration sources so metadata failures do not disrupt the rest.
- If continuation is allowed, add mandatory validation for `payment.provider` and required keys before the application accepts traffic.

The decision must be driven by safe behavior when keys are missing, not purely by a desire to increase HTTP 200 rates.

## 12. Learning Outcomes After This Lesson

After this lesson, you should be able to:

- Explain how a Composite Environment Repository combines multiple configuration sources.
- Describe `failOnCompositeError=true` and `false` when a repository raises an error.
- Analyze the trade-off between fail-fast and returning a partial Environment.
- Explain how repository order affects precedence when multiple sources declare the same key.
- Distinguish repository failure from missing properties and invalid values.
- Design mandatory/optional policies, fallbacks, and validation per source.
- Build backend failure tests, monitoring, and alerts when a source is skipped.

**Self-check:** A composite includes shared Git, service-specific Git, and native platform files. The service-specific Git times out while the other two sources remain healthy. Predict the outcome under `failOnCompositeError=true` and `false`, explain the risk when clients still receive HTTP 200 without `payment.provider`, and propose monitoring to detect partial Environments.
