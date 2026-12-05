# Integrating Custom Repositories into Composite and Ordered Precedence

Spring Cloud Config Server can combine multiple configuration sources into a single `Environment`. Beyond Git, Vault, JDBC, Redis, and other built-in backends, an application can add its own source by implementing `EnvironmentRepository`. A custom source can read data from an internal database, an administration API, a tenant system, or an organizational configuration store.

When combining multiple repositories, order determines which source wins if both declare the same key. A repository placed earlier contributes a `PropertySource` with higher precedence. Therefore, a custom repository must return a valid `Environment` structure, participate properly in the composite, and explicitly declare `Ordered`. If ordering is omitted, a custom repository is treated as the lowest-priority source by default.

## 1. What Problem Does Composite Environment Repository Solve?

A simple Config Server typically reads configuration from a single backend, such as Git. As the system grows, data may reside in multiple places:

- Git stores reviewed, version-controlled application configuration.
- Vault stores secrets or data requiring dedicated access policies.
- Databases store per-tenant parameters or configuration managed by an internal system.
- A custom repository reads a specialized API or data store.

Composite allows Config Server to invoke the repositories and merge their `PropertySource` entries into a single response.

```text
                         Config Client
                              |
                              | GET /{application}/{profile}/{label}
                              v
                    Config Server endpoint
                              |
                              v
                CompositeEnvironmentRepository
                   /          |           \
                  /           |            \
                 v            v             v
             Git repo     Vault repo    Custom repo
                 \            |             /
                  \           |            /
                   +----------+-------------+
                              |
                              v
                    Combined Environment
                     PropertySource list
                              |
                              v
                       Config Client
```

Composite does not turn the backends into a single database. Each repository remains responsible for reading its own data, enforcing authentication, interpreting application/profile/label, and returning results according to the `EnvironmentRepository` contract.

## 2. The `EnvironmentRepository` Contract

The `org.springframework.cloud.config.server.environment.EnvironmentRepository` interface defines a configuration source that Config Server can query. Its primary method is:

```java
Environment findOne(String application, String profile, String label);
```

The three parameters mean:

| Parameter | Meaning | Example |
|---|---|---|
| `application` | Name of the application requested by Config Client | `order-service` |
| `profile` | One or more profiles, usually a comma-separated string | `prod,cloud` |
| `label` | Configuration version supported by the backend | `main`, `release-2026.11`, or commit ID |

The repository must return `org.springframework.cloud.config.environment.Environment`. This object describes the application, profiles, label, and the list of `PropertySource` entries that the client will receive.

At a minimum, a repository must:

1. Read the exact requested application.
2. Parse and apply all profiles in the `profile` parameter.
3. Handle label according to the backend contract; do not ignore label if it represents a data version.
4. Create one or more `PropertySource` entries with stable names and contents bindable into Spring.
5. Return property sources ordered from highest to lowest precedence.
6. Exhibit clear behavior when configuration is not found, the backend times out, or the caller lacks permission.

`EnvironmentRepository` is not merely an adapter returning a `Map`. It is an integration point into Spring Cloud Config's configuration resolution model.

## 3. Structure of `Environment` and `PropertySource`

Simple example: a custom repository reads configuration from an internal store and returns three properties.

```java
import java.util.Map;

import org.springframework.cloud.config.environment.Environment;
import org.springframework.cloud.config.environment.PropertySource;
import org.springframework.util.StringUtils;

public class EnvironmentExample {

    public Environment create(String application, String profile, String label) {
        String[] profiles = StringUtils.hasText(profile)
                ? StringUtils.commaDelimitedListToStringArray(profile)
                : new String[0];
        Environment environment = new Environment(application, profiles);
        environment.setLabel(label);

        Map<String, Object> properties = Map.of(
                "orders.timeout", "4s",
                "orders.retry-limit", 3,
                "feature.new-checkout", false
        );

        environment.add(new PropertySource("internal-config", properties));
        return environment;
    }
}
```

In the Environment API response, `PropertySource` will look similar to:

```json
{
  "name": "internal-config",
  "source": {
    "orders.timeout": "4s",
    "orders.retry-limit": 3,
    "feature.new-checkout": false
  }
}
```

The property source name should convey the backend and data scope, such as `tenant-config:order-service` or `policy-store:prod`. Do not include tokens, passwords, connection strings with credentials, or sensitive data in the source name because it can appear in responses and logs.

If the backend has multiple configuration layers, return multiple `PropertySource` entries instead of arbitrarily merging them. For instance, `application` context provides shared defaults, `order-service` provides application configuration, and `order-service-prod` provides production-specific overrides. Higher-priority sources must be added earlier in the Environment.

## 4. Implementing a Custom Repository

Suppose an organization has a dedicated configuration table keyed by application, profile, and label. A `TenantConfigStore` service handles querying the data store; the repository simply translates the Config Server request into an Environment result.

### Data Store Interface

```java
import java.util.List;
import java.util.Map;

public interface TenantConfigStore {

    Map<String, Object> load(
            String application,
            List<String> profiles,
            String label);
}
```

The store implementation can use JDBC, JPA, an HTTP client, or an internal system SDK. Use parameterized queries and enforce access control by application/tenant.

### Repository with `Ordered`

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;

import org.springframework.cloud.config.environment.Environment;
import org.springframework.cloud.config.environment.PropertySource;
import org.springframework.cloud.config.server.environment.EnvironmentRepository;
import org.springframework.core.Ordered;
import org.springframework.util.StringUtils;

public class TenantEnvironmentRepository
        implements EnvironmentRepository, Ordered {

    private final TenantConfigStore store;

    public TenantEnvironmentRepository(TenantConfigStore store) {
        this.store = store;
    }

    @Override
    public Environment findOne(String application, String profile, String label) {
        String[] profileArray = StringUtils.hasText(profile)
                ? StringUtils.commaDelimitedListToStringArray(profile)
                : new String[0];

        List<String> profiles = Arrays.asList(profileArray);
        Map<String, Object> properties = store.load(application, profiles, label);

        Environment environment = new Environment(application, profileArray);
        environment.setLabel(label);

        if (properties != null && !properties.isEmpty()) {
            environment.add(new PropertySource(
                    "tenant-config:" + application,
                    properties));
        }

        return environment;
    }

    @Override
    public int getOrder() {
        return 10;
    }
}
```

`getOrder()` is a method from `org.springframework.core.Ordered`. Smaller numeric values mean higher precedence. The value `10` is used here for illustration; production values must be chosen after determining the order of the remaining repositories.

If a custom repository does not need override priority, it can return `Ordered.LOWEST_PRECEDENCE` to place it at the end. If it does not implement `Ordered`, Spring Cloud Config also treats the custom repository as the lowest-priority source.

### Registering the Bean in Config Server

```java
import org.springframework.cloud.config.server.environment.EnvironmentRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("composite")
public class TenantRepositoryConfiguration {

    @Bean
    EnvironmentRepository tenantEnvironmentRepository(TenantConfigStore store) {
        return new TenantEnvironmentRepository(store);
    }
}
```

When Config Server runs with the `composite` profile, the custom bean is included in the list of `EnvironmentRepository` beans for the composite to aggregate alongside other backends. Create the bean only when the appropriate profile is active to avoid accidentally replacing the default Git repository in a single-backend configuration.

## 5. Enabling Composite and Declaring Built-In Backends

Suppose Config Server uses Git as the primary configuration source and adds a custom repository to supplement parameters from an internal system.

```yaml
spring:
  application:
    name: config-server
  profiles:
    active: composite
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.com/platform/config-repo.git
            default-label: main
```

Under the `composite` profile, Spring Cloud Config builds `CompositeEnvironmentRepository` from `EnvironmentRepository` beans. Repositories declared under `spring.cloud.config.server.composite` are created by the composite configuration mechanism; the custom bean is also included in that list.

You do not need to manually instantiate `CompositeEnvironmentRepository` in typical applications. Let Config Server's auto-configuration manage the composite, unless you have a special reason to replace the entire mechanism.

## 6. `Ordered` Determines Which Repository Wins

Spring Cloud Config merges repositories in priority order. A repository with a lower order value is placed earlier and has higher priority when two sources declare the same key.

| `getOrder()` | Priority | Meaning |
|---:|---|---|
| `Ordered.HIGHEST_PRECEDENCE` | Highest | Source evaluated first |
| `-10` | Very high | Often used for intentional policies/overrides |
| `0` | High | Takes precedence over repositories with larger order values |
| `10` | Lower than `0` | Example custom repository in the previous section |
| `100` | Low | Supplementary or fallback source |
| `Ordered.LOWEST_PRECEDENCE` | Lowest | Fallback source; does not override others if the key already exists |

Suppose there are three repositories:

```text
Policy repository       order = 0
Tenant repository       order = 10
Git repository          order = 20
```

If all three return `orders.timeout`, the value from Policy repository has the highest priority; if policy lacks that key, Tenant repository is used; if neither has it, Git provides the value.

```text
Composite Environment
  1. policy-source       <- order 0   (highest)
  2. tenant-source       <- order 10
  3. git-source          <- order 20  (lowest)
```

This is the ordering across repositories. Within each repository, the order of `PropertySource` entries returned by that repository still determines priority among the files/contexts it reads.

### Distinguishing `Ordered` from Backend `order` Properties

Spring Cloud Config has an `order` property for several built-in backends. For example, when activating the `git,vault` profiles, you can configure:

```yaml
spring:
  profiles:
    active: git,vault
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          order: 2
        vault:
          host: vault.internal
          port: 8200
          order: 1
```

Vault's `order: 1` has higher precedence than Git's `order: 2`. For custom beans, the direct and explicit approach is implementing `Ordered` and returning `getOrder()`.

In the composite profile, the order of repositories declared in the `composite` list also determines precedence among the backends listed there. When combining a backend list with custom beans, choose orders intentionally and verify the actual order in the response. Avoid assigning the same order to multiple repositories, as tie-breaking behavior is not a precedence contract your application should rely on.

### Note on the Method Name

Some composite documentation snippets may mistakenly write `getOrdered`. The actual `org.springframework.core.Ordered` interface declares `getOrder()`. Use `getOrder()` as shown in the Custom Environment Repositories documentation and Spring Framework API.

## 7. Repository Order vs. Property Source Order

There are two layers of ordering to control:

1. **Repository order:** determines which backend contributes property sources first within the composite.
2. **Property source order:** determines which source inside a single repository's Environment takes precedence.

For example, a Git repository returns:

```text
1. order-service-prod.yml
2. order-service.yml
3. application-prod.yml
4. application.yml
```

If the custom repository has higher priority than Git (meaning a smaller `getOrder()` value), all property sources from the custom repository are placed before the property sources from Git. If the custom repository returns multiple sources, the repository itself must sort them according to its intended rules.

Spring Cloud Config documentation requires custom repositories to follow Spring Boot-style precedence rules. Native, Git, and SVN repositories inherit that ordering from Spring Boot's configuration loading mechanism; custom backends must implement and test it themselves.

Do not merge keys from multiple contexts into a single `Map` if doing so loses source, profile, or label information. Keeping separate `PropertySource` entries allows the response to show which configuration layer each key came from.

## 8. Value Conflict Example and Predicting Results

Suppose three sources all declare `payment.timeout`:

| Repository | Order | Value |
|---|---:|---:|
| Custom policy | `0` | `1s` |
| Tenant store | `10` | `3s` |
| Git | `20` | `5s` |

Config Client receives property sources in the order policy, tenant, Git. The effective value is `1s`.

If policy does not return `payment.timeout`, tenant wins with `3s`. If tenant also lacks the key, Git provides `5s`.

Importantly, precedence only resolves conflicts for the same key. Distinct keys are still merged together. A repository does not need to hold the entire configuration; it can contribute only the keys owned by that backend.

## 9. Supporting Application, Profile, and Label Properly

Config Server queries repositories using three selectors:

- `application`: the client application name.
- `profile`: one or more comma-separated profiles.
- `label`: the data version.

A custom repository needs to define how these three values map into its own data model. For example:

| Config Server Selector | Mapping in Internal Store |
|---|---|
| `application=order-service` | `service_code = 'order-service'` |
| `profile=prod,cloud` | Find configurations applicable to both shared and specialized profiles in defined order |
| `label=release-2026.11` | Fetch snapshot/revision `release-2026.11` |

Profile can contain multiple elements. Do not treat the entire string `prod,cloud` as a single profile if the backend stores profiles separately. Normalize the list, trim excess whitespace, handle profile ordering, and define rules for overlapping keys.

Label is part of the versioning contract. If the backend does not support labels, decide explicitly: accept only the default label, map labels to snapshots, or reject unsupported labels. Do not silently ignore label because a client might request an old revision yet receive the latest data.

When a composite has multiple repositories, all backends must be compatible with the label requested by the client. If Git has branch `main` while another repository lacks that label and has no mapping rule, the entire composite request may fail.

## 10. Missing Data and Backend Errors Are Different Cases

A custom repository should distinguish:

| Case | Recommended Behavior |
|---|---|
| Application has no keys in custom store, though other sources may provide them | Return an empty Environment or only property sources with data |
| Application/profile/label is invalid per contract | Reject explicitly with an appropriate exception |
| Database/API is temporarily unreachable | Report a backend error; do not pretend to return empty data if the source is required |
| Expired credentials or insufficient permissions | Report an authentication/authorization error and log safely |
| Data has invalid schema or cannot be parsed | Report a data error; do not return an invalid partial response without a policy |

Composite fails by default when any repository encounters an error while fetching data. This prevents returning a response missing a source that the client assumes is complete.

You can configure:

```yaml
spring:
  cloud:
    config:
      server:
        fail-on-composite-error: false
```

When `fail-on-composite-error` is disabled, the composite can proceed with the remaining working repositories. Use this only if the failing source is genuinely optional and the application can run safely without its data. If the custom repository contains required feature flags, payment endpoints, or security policies, returning an incomplete Environment can be more dangerous than rejecting the request.

## 11. When Does a Custom Repository Need `SearchPathLocator`?

A basic custom repository only needs `EnvironmentRepository`. Some built-in backends also implement `SearchPathLocator` to expose the search paths or resource locations they use. In a composite setup, Config Server may select `SearchPathCompositeEnvironmentRepository` if any repository supports `SearchPathLocator`; otherwise, it uses standard `CompositeEnvironmentRepository`.

Implement `SearchPathLocator` only when the custom backend genuinely has a search path concept that needs to be exposed. Do not fabricate fake search paths just to force the composite to pick a specific implementation. Regardless of composite type, the primary contract remains returning Environment and properly ordered property sources.

## 12. Ensuring Consistency and Performance of a Custom Repository

A custom repository typically calls a database or API whenever Config Client requests configuration. Design it as a production backend:

- Use connection pools and finite timeouts.
- Use parameterized queries; never concatenate application/profile/label directly into SQL.
- Enforce server-side read authorization by application or tenant.
- Return only keys permitted for release to the respective Config Client.
- Do not log secrets or raw payloads containing sensitive data.
- Cache when appropriate, ensuring cache keys include application, profile list, and label.
- Set explicit TTL/invalidation to avoid serving stale revisions after updates.
- Avoid sharing cache entries across different tenants or applications.
- If the backend returns multiple keys, read them within a consistent transaction/snapshot.
- Emit metrics for latency, errors, cache hits, revisions, and property source counts.

A dangerous mistake is caching by application while omitting profile or label. Then a request for `order-service/prod/main` could receive data from `order-service/dev/feature-x`. Cache keys must reflect all selectors and any security attributes affecting the response.

## 13. Testing a Custom Repository

Do not only test that `findOne()` returns a Map. Verify the contract observed by Config Client:

- Application, profile, and label are forwarded accurately.
- Multiple profiles are parsed in the exact order.
- Property sources have stable names and exact ordering.
- Key collisions between the custom repo and Git/Vault resolve according to `Ordered`.
- Missing data returns an empty Environment per policy.
- Backend timeouts, permission errors, and malformed data are handled properly.
- Non-existent labels do not silently return another revision.
- Concurrent requests for two applications/tenants do not leak data across each other.

### Using `EnvironmentRepositoryComplianceTests`

Spring Cloud Config provides a compliance test suite in the test JAR of `spring-cloud-config-server`. `EnvironmentRepositoryComplianceTests` writes sample configuration files to the backend, queries the custom repository, and checks property source ordering as well as the values the client will resolve.

Add the test dependency:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-config-server</artifactId>
    <type>test-jar</type>
    <scope>test</scope>
</dependency>
```

Create a test fixture:

```java
class TenantEnvironmentRepositoryComplianceTests
        extends EnvironmentRepositoryComplianceTests {

    private final InMemoryTenantConfigStore store =
            new InMemoryTenantConfigStore();

    @Override
    protected EnvironmentRepositoryFixture fixture() {
        return new EnvironmentRepositoryFixture() {

            @Override
            public void reset() {
                store.clear();
            }

            @Override
            public void store(ConfigFile file) {
                store.put(
                        file.application(),
                        file.profile(),
                        file.label(),
                        file.properties());
            }

            @Override
            public EnvironmentRepository repository() {
                return new TenantEnvironmentRepository(store);
            }

            @Override
            public Set<Capability> capabilities() {
                return EnumSet.of(
                        Capability.LABELS,
                        Capability.MULTIPLE_APPLICATIONS);
            }
        };
    }
}
```

The illustrative fixture above requires adding project-appropriate imports and a test store. Declare only the `Capability` values actually supported by the backend; scenarios requiring undeclared capabilities are skipped. If the repository intentionally differs from a scenario's behavior, override that test and document why instead of silently skipping common checks.

## 14. Verifying the Composite via the HTTP API

After enabling the composite profile and registering the custom bean, start Config Server and invoke a request with a specific application/profile/label:

```bash
curl -sS \
  http://localhost:8888/order-service/prod/main
```

The Environment response should show:

1. `name`, `profiles`, and `label` reflect the request.
2. `propertySources` contains sources from both Git and the custom backend.
3. Higher-priority sources appear earlier.
4. When two sources declare the same key, the value in the earlier source is resolved by the client.

Abbreviated example:

```json
{
  "name": "order-service",
  "profiles": ["prod"],
  "label": "main",
  "propertySources": [
    {
      "name": "tenant-config:order-service",
      "source": {
        "orders.timeout": "3s"
      }
    },
    {
      "name": "https://git.example.com/platform/config-repo.git/order-service-prod.yml",
      "source": {
        "orders.timeout": "5s",
        "orders.retry-limit": 4
      }
    }
  ]
}
```

In this example, `orders.timeout` resolves to `3s` because the custom source appears before Git. `orders.retry-limit` is still taken from Git since the custom source does not declare that key.

Do not check only HTTP 200. Verify `propertySources` ordering, final resolved values, and label/version metadata if provided by the backend.

## 15. Troubleshooting When a Custom Repository Is Not Merged

| Symptom | Common Cause | How to Fix |
|---|---|---|
| Custom repository does not appear | Bean is not registered or profile containing the bean is inactive | Check component scan, `@Bean`, and `spring.profiles.active` |
| Only custom source returned, no Git | Default Git repository replaced by custom bean or composite profile not enabled | Enable `composite` and declare Git backend in the composite list |
| Custom source always appears last | Repository does not implement `Ordered` or returns `LOWEST_PRECEDENCE` | Implement `Ordered.getOrder()` with an appropriate priority value |
| Git always beats custom despite setting order | Bean order and composite list order differ from expectations; configuration overridden | Check profiles, actual beans, and `propertySources` response |
| Wrong values despite correct repository order | Repository's internal property sources sorted incorrectly | Check `Environment.add(...)` order and backend precedence |
| Multi-value profile request returns missing keys | Only first profile processed or comma-separated string treated as one profile | Parse profile list and apply explicit merge rules |
| Label `main` works but `release` fails | Custom backend lacks or fails to map that label | Synchronize labels, map snapshots, or return an explicit error |
| Composite returns error even though Git works | Custom backend throws exception or another label/backend fails | Check logs per repository and decide on `fail-on-composite-error` |
| Response contains another tenant's config | Cache key or authorization excludes tenant/application | Fix cache key, enforce authorization, and test isolation |
| Response lacks origin/source name | Custom source lacks stable naming or fails to store provenance | Name PropertySource meaningfully and persist relevant metadata |

## 16. Pre-Production Checklist

| Item | Pass Criteria |
|---|---|
| Contract | `findOne(application, profile, label)` returns a valid `Environment` |
| Registration | Custom bean is registered under the right profile and appears in composite |
| Ordering | Implements `Ordered.getOrder()`; values do not unintentionally collide |
| Property source | Clear names, accurate contents, and tested internal ordering |
| Profile | Properly handles single or multiple profiles and merge rules |
| Label | Supports or rejects labels per contract; never silently ignored |
| Missing data | Clear distinction between empty Environment and backend errors |
| Composite failure | `fail-on-composite-error` chosen based on how critical the source is |
| Security | Parameterized queries, application/tenant authorization, and protected secrets |
| Performance | Timeouts, pooling, cache keys, and invalidation configured |
| Consistency | Consistent reads with revision/provenance when needed |
| Tests | Unit, integration, precedence conflict, and compliance tests all pass |
| Observability | Logs/metrics cover latency, backend errors, caching, and revisions |
| API verification | Environment API returns correct source order and effective values |

## 17. Key Principles to Remember

- A custom backend integrates with Config Server via `EnvironmentRepository` and returns an `Environment` containing `PropertySource` entries.
- `findOne` accepts application, profile, and label; all three selectors must be handled.
- Custom beans are included in the composite when the composite profile and proper bean configuration are active.
- Implement `org.springframework.core.Ordered` and use `getOrder()` to control precedence; lower numbers mean higher priority.
- A custom repository that does not implement `Ordered` is placed at lowest precedence.
- Repository order governs backend ordering; property source order governs ordering within each backend.
- The composite list declares built-in backends in priority order; a backend with an incompatible label can cause the composite request to fail.
- By default, one failing repository can fail the entire composite request; allow partial responses only when that source is truly optional.
- Custom repositories must handle multiple profiles, labels, missing data, timeouts, and permission errors explicitly.
- Verify precedence using the `propertySources` response and `EnvironmentRepositoryComplianceTests`, not just checking that the endpoint returns HTTP 200.

Integrating a custom repository does not stop at returning a Map from a database or API. The repository must obey the Environment contract, register properly into the composite, and declare explicit ordering so sources resolve overlapping keys predictably. When testing both repository order and property source order, Config Server can extend to custom backends while maintaining consistent configuration results for every Config Client.

## References

- [Spring Cloud Config 5.1 — Custom Environment Repositories](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/custom-enviroment-repository.html)
- [Spring Cloud Config 5.1 — Composite Environment Repositories](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/composite-repositories.html)
- [Spring Cloud Config 5.1 — Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
- [Spring Cloud Config API — EnvironmentRepository](https://javadoc.io/doc/org.springframework.cloud/spring-cloud-config-server/latest/org/springframework/cloud/config/server/environment/EnvironmentRepository.html)
- [Spring Framework API — Ordered](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/Ordered.html)
