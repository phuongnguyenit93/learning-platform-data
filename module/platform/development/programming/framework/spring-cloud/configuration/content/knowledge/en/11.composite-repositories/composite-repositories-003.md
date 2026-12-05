# Repository Order and Resolving Overlapping Keys with Order

A system may require multiple configuration sources: a shared Git repository for services, a dedicated repository per application, or a secret store like Vault. Spring Cloud Config Server can combine multiple `EnvironmentRepository` instances to produce a single Environment response. When sources declare the same key, repository order determines which value takes precedence.

With a composite repository, the declaration order in the `spring.cloud.config.server.composite` list determines precedence: an earlier repository has higher precedence and overrides overlapping values from later repositories. When combining backends via separate profiles such as Git and Vault, the `order` property controls ordering; a smaller `order` value means higher precedence. Understanding both configuration styles helps prevent shared values from accidentally overriding application-specific configuration, or vice versa.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of `CompositeEnvironmentRepository` in Config Server.
- Configure multiple repositories of the same type under the composite profile.
- Arrange precedence using composite list order and the `order` property.
- Predict the outcome when multiple repositories declare the same key.
- Read `propertySources` to identify which source supplies the effective value.
- Control labels, backend failures, secrets, and configuration changes in a multi-repository environment.

## 1. Why Combine Multiple Repositories?

Suppose an organization runs multiple Spring Boot services. The platform team maintains shared settings such as logging, tracing, and default timeouts. Each product team has its own repository to manage endpoints and business configuration. Credentials are stored in Vault.

Using a single giant repository can make review permissions and configuration releases hard to manage. Having each service maintain all its own configuration leads to duplicated and drifting shared settings. Combining repositories allows separating data ownership while still providing a unified Environment for the Config Client.

Example sources:

| Repository | Contents | Owner |
|---|---|---|
| `platform-config` | Logging, tracing, timeouts, and baseline properties | Platform team |
| `catalog-config` | Search endpoints, caching, and catalog business configuration | Catalog team |
| Vault | Database passwords, tokens, and secret keys | Security/operations team |

Config Server queries the repositories by application, profile, and label, then merges the `propertySources` into one Environment response. Application code still reads the same keys through `Environment` or `@ConfigurationProperties`.

## 2. What Is a Composite Environment Repository?

`EnvironmentRepository` is the abstraction Config Server uses to fetch configuration for an application, profile, and label. A composite repository combines results from multiple repositories into a single Environment.

When multiple repositories are needed, you can activate the `composite` profile and declare the backend list under `spring.cloud.config.server.composite`:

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
            uri: https://git.example.internal/catalog/catalog-config.git
```

This example uses two Git repositories. You can combine any repository types supported by Spring Cloud Config, such as Git, SVN, or native. The `type` field specifies which backend should be created for each entry.

Under the composite profile, the order of entries in the list is the precedence order. The first repository has the highest precedence. If both repositories contain the key `catalog.search.timeout`, the value from the first repository is used; if the first repository does not contain that key, the value can be taken from the next repository.

## 3. Composite List Order Determines Precedence

Suppose two repositories contain the following values:

```yaml
# platform-config/application.yml
catalog:
  search:
    timeout: 3s
    retry-count: 2
```

```yaml
# catalog-config/catalog-service-prod.yml
catalog:
  search:
    timeout: 2s
    base-url: https://search.prod.internal
```

With this composite configuration:

```yaml
spring:
  profiles:
    active: composite
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.internal/catalog/catalog-config.git
          - type: git
            uri: https://git.example.internal/platform/platform-config.git
```

`catalog-config` comes first, so `catalog.search.timeout` resolves to `2s`. The key `catalog.search.retry-count` is absent from the team repository, so it can receive the value `2` from `platform-config`. The key `catalog.search.base-url` only exists in the Catalog repository, so it comes from that source.

If you reverse the list order, `platform-config` comes first and `catalog.search.timeout` becomes `3s`. Therefore, even a single repository-order change can alter the behavior of many applications without changing any file contents.

```text
High priority
    1. catalog-config   -> timeout = 2s
    2. platform-config  -> timeout = 3s
Low priority

Result: catalog.search.timeout = 2s
```

Place repositories holding application-specific configuration before repositories providing baseline values when you want applications to be able to override shared defaults. If the organization wants a shared policy source to hold higher priority, place that source first and document the rule in operations documentation.

## 4. Using Order When Enabling Backends via Separate Profiles

The composite profile fits when you need multiple repositories, including multiple repositories of the same type. If you need to combine backends of different types—such as a Git repository and a Vault server—you can activate their respective backend profiles and set `order` for each repository.

```yaml
spring:
  profiles:
    active: git,vault
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/catalog/catalog-config.git
          order: 2
        vault:
          host: vault.internal.example
          port: 8200
          scheme: https
          backend: secret
          default-key: application
          order: 1
```

In this example, Vault has `order: 1` and Git has `order: 2`. Smaller numbers have higher priority, so overlapping values in Vault take precedence over values from Git. If you want Git to win on key collisions, give Git a smaller `order` number than Vault.

Distinguish between the two ordering approaches:

| Configuration Method | Scope | Precedence Rule |
|---|---|---|
| `spring.cloud.config.server.composite` | Repository list under the composite profile | Earlier entries have higher precedence. |
| `order` | Repositories activated via their respective backend profiles | Smaller `order` numbers have higher precedence. |

Use distinct `order` values to avoid ambiguous configuration. Do not assume that `order` in the Git/Vault example is a field to set on each entry of the composite list; with the composite profile, the documented rule is declaration order in the list.

If the setup includes Vault, requests to Config Server must carry a Vault token according to the configured authentication mechanism. Tokens must be provisioned securely to clients or API callers; never record tokens in repositories or logs.

## 5. Understanding How Overlapping Keys Are Resolved

When Config Server merges repositories, each repository can return one or more `PropertySource` entries. These sources are ordered by precedence. Sources appearing earlier in the Environment response are checked first when Spring resolves a key.

Example:

| Key | High-Priority Repository | Low-Priority Repository | Result |
|---|---|---|---|
| `catalog.search.timeout` | `2s` | `3s` | `2s` |
| `catalog.search.retry-count` | Not declared | `2` | `2` |
| `catalog.search.base-url` | `https://search.prod.internal` | Not declared | `https://search.prod.internal` |
| `logging.level.root` | Not declared | `INFO` | `INFO` |

Spring does not add, concatenate, or merge values of a single scalar key across repositories. For an overlapping key, the highest-priority source decides the value. Non-overlapping keys are still pulled from the remaining repositories.

This lets you split configuration into two layers:

- A baseline repository provides default values across applications.
- A dedicated repository provides or overrides values for a specific application or profile.

Avoid declaring the same key in multiple places unintentionally. Every important key should have a clear owning source, and overrides should be reviewed like application behavior changes.

## 6. Reading propertySources to Confirm Order

Call Config Server's Environment endpoint with the application, profile, and label to inspect:

```bash
curl -H "Accept: application/json" \
  http://localhost:8888/catalog-service/prod/release-2026-11
```

The response typically includes `name`, `profiles`, `label`, `version`, and `propertySources`. Each `propertySources` entry has a source name and a `source` map containing keys.

Example illustrating order:

```json
{
  "name": "catalog-service",
  "profiles": ["prod"],
  "label": "release-2026-11",
  "propertySources": [
    {
      "name": "catalog-config/catalog-service-prod.yml",
      "source": {
        "catalog.search.timeout": "2s"
      }
    },
    {
      "name": "platform-config/application.yml",
      "source": {
        "catalog.search.timeout": "3s",
        "catalog.search.retry-count": 2
      }
    }
  ]
}
```

In this example, the Catalog source comes first and has higher priority than the Platform source. When both sources contain `catalog.search.timeout`, the result is `2s`. When inspecting configuration, examine both source names and their order; simply finding a key in the JSON is not enough to know which value wins.

The Config Server Environment response is the configuration aggregated by the server. A Config Client may still have local configuration sources and sources with other precedence levels. If the final value in the application differs from the response, inspect the client's `Environment` and local overrides.

## 7. Profiles and Labels Must Align Across Repositories

Config Server asks repositories to serve the same application, profile, and label. In a composite environment, repositories need compatible labels. If a request uses label `release-2026-11` but one repository lacks the corresponding branch or tag, the entire composite request may fail.

For example, if two Git repositories participate in a composite, maintain a release tag with the same name in both:

```text
platform-config:
  release-2026-11 -> commit a1b2c3d

catalog-config:
  release-2026-11 -> commit f4e5d6c
```

The two tags can point to different commits because each repository manages its own contents; what matters is that the requested label exists and represents a compatible release set across all sources. Create tags through a release pipeline to avoid missing a repository.

In a composite environment, every participating repository needs to support the requested label. If a request specifies label `release-2026-11` but one repository has no matching branch/tag or that backend cannot resolve the label, the whole request may fail. Verify labels across all backends before releasing.

Profiles must also be designed consistently. If an application requests `prod`, each repository should provide configuration under that profile where applicable. A repository without keys for a profile can still contribute shared keys; however, do not rely on missing configuration in a critical backend.

## 8. Handling When a Repository Fails

Under default behavior, an error accessing one repository in a composite can fail the entire Environment request. This avoids returning a partially missing configuration that an application mistakes for complete.

You can configure `spring.cloud.config.server.fail-on-composite-error: false` so the composite continues when a repository fails:

```yaml
spring:
  cloud:
    config:
      server:
        fail-on-composite-error: false
```

Only disable `fail-on-composite-error` when applications can operate safely if a source is missing. For example, an optional metrics repository might be considered non-essential; a repository holding database endpoints or security policies should usually not be skipped silently.

If continuing when a backend fails is permitted, ensure logs and metrics identify which source became unreachable and clearly track which keys are missing. Do not treat a successful HTTP response as proof that all repositories were read successfully.

## 9. Designing Repository Order Intentionally

Before setting the order, identify the owner and purpose of each configuration layer:

| Layer | Recommended Contents | Suggested Override Rule |
|---|---|---|
| Organizational policy | Mandatory rules, shared security settings | Place at high priority only if the organization requires uniform enforcement. |
| Application-specific config | URLs, timeouts, features, and business parameters | Usually higher priority than shared default values. |
| Baseline config | Logging, metrics, and default values | Low priority so applications can customize. |
| Secret store | Passwords, tokens, and secret keys | Separate from Git; clearly define which source wins on key collisions. |

A common convention is placing application-specific configuration before baseline configuration so application values win, while the secret store provides dedicated sensitive keys. If the organization wants security policies that applications cannot override, design the policy layer with higher priority and test the behavior in Config Client.

Do not use precedence as an authorization mechanism. `order` decides which value wins when multiple sources contain the same key; it does not stop a client from reading a repository it already has access to. Authentication and authorization must still be designed independently.

## 10. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Shared value overrides team config | Composite order places shared repository first | Reorder the list or redefine key ownership. |
| `order` does not work as expected | Confusing `order` with composite list order or setting a large number for the high-priority source | Check which config style is used; smaller numbers mean higher priority when using `order`. |
| Environment request fails | A repository errored or does not support the requested label | Check per-backend logs, access permissions, and labels. |
| Some keys are missing | The repository holding those keys was not accessed or the profile did not match | Check `propertySources`, application, and profile. |
| Config Server returns the right value but client uses another | Local configuration source overrides remote source | Inspect client-side Environment and PropertySource order. |
| Vault rejects the request | Missing token, expired token, or insufficient permissions | Provision a properly scoped token and inspect Vault policies. |

When investigating, start with the Config Server response, confirm each repository is present, and inspect `propertySources` order. Only then inspect local client-side sources. Avoid changing contents across multiple repositories and priority order simultaneously, as it makes root-cause isolation difficult.

## 11. Testing Precedence and Key Collision Handling

An integration test suite for a composite repository should verify at minimum:

1. Config Server starts with the right repository profile, such as `composite` or `git,vault`.
2. Every backend is reachable and supports the target application, profile, and label.
3. Each repository has at least one unique key to confirm data is combined.
4. Two repositories share a key with different values to confirm the higher-priority source wins.
5. When a repository lacks a key, the value from the lower-priority repository is still supplied.
6. When a repository is unreachable, verify fail-fast behavior or the configured continuation policy.
7. Config Client receives the expected final value after local sources are factored in.

Example precedence test:

```text
Repository A (high priority): app.timeout = 2s
Repository B (low priority): app.timeout = 5s
Repository B: app.retry-count = 3

Expected Environment:
app.timeout = 2s
app.retry-count = 3
```

Keep a dedicated test pinned to repository order. When someone moves a backend or modifies `order`, the test will catch any change to critical key results.

## 12. Data Protection and Change Governance

Combining multiple repositories does not reduce security requirements. Each source needs its own read permissions, and the Environment response can aggregate data from every source the client is authorized to read.

- Use a secret store for passwords, tokens, and secret keys; never put them in Git.
- Grant per-repository read permissions scoped by workload and application group.
- With Vault, scope tokens by path and policy; avoid shared admin tokens.
- Protect Config Server with TLS and client authentication.
- Do not log full `propertySources` if they may contain secrets.
- Review changes to repository order like source-code changes because one YAML line can alter effective values across many services.
- Tag clear release labels/revisions across repositories and maintain a synchronized rollback procedure.

A single order change can alter many keys at once. Therefore, pull requests modifying the composite list or `order` should clearly state which keys may be affected, which applications consume them, and how to verify after deployment.

## 13. Comprehensive Example

`catalog-service` needs its own configuration, organizational baseline configuration, and several secrets. The platform team and Catalog team use two Git repositories; secrets are retrieved from Vault. An illustrative configuration using composite for the two Git repositories:

```yaml
spring:
  profiles:
    active: composite
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.internal/catalog/catalog-config.git
          - type: git
            uri: https://git.example.internal/platform/platform-config.git
```

In this case, the Catalog repository comes first so application-specific values beat baseline configuration on key collisions. If you also need to combine Vault, you can switch to configuring backends via their respective profiles and setting explicit `order` values, or design a combination approach compatible with your Spring Cloud Config version. Ensure labels are compatible across sources and Vault authentication is provided per request.

When querying `/catalog-service/prod/release-2026-11`, Config Server aggregates configuration for application `catalog-service`, profile `prod`, and label `release-2026-11`. The team checks the Environment response to confirm `catalog-config` precedes `platform-config`, business keys hold the right values, and default keys still come from the baseline source. Afterward, inspect the Config Client to ensure no local source overrides values unexpectedly.

## 14. Key Takeaways

- A Composite Environment Repository combines multiple `EnvironmentRepository` instances into a single Environment response.
- Under the `composite` profile, repositories declared earlier in the list have higher precedence.
- When enabling backends via separate profiles, `order` controls precedence; smaller numbers have higher priority.
- Overlapping keys are resolved by the highest-priority source; non-overlapping keys are still pulled from remaining sources.
- Repositories must support compatible labels; a missing label in one source can fail the composite request.
- A failure in one backend can fail the entire composite request by default; only allow skipping errors when applications can run safely.
- Inspect `propertySources`, authenticate every backend, and review order changes as application-behavior changes.

Designing repository order deliberately allows organizations to split configuration ownership while still producing a consistent Environment for every application. When precedence, labels, and backend failures are controlled, teams can scale Config Server across multiple sources and still predict the final values Spring Boot Clients receive.

## References

- [Spring Cloud Config – Composite Environment Repositories](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/composite-repositories.html)
- [Spring Cloud Config – Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
