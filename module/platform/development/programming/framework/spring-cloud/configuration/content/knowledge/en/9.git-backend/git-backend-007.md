# Mapping Multiple Repositories by Application Name and Profile Patterns

As the number of applications and environments grows, a single Git repository can become difficult to manage: multiple teams modify configuration together, read/write permissions differ, and release schedules diverge. Spring Cloud Config Server allows declaring multiple Git repositories and selecting a repository based on the application name or a combination of application name and profile.

This mechanism helps separate ownership and configuration lifecycles. For example, the payments team's configuration can live in a separate repository, production configuration can be governed by a stricter release process, while smaller applications continue using the default repository. To design this properly, you need to understand how `pattern` matches application/profile, the repository selection order, and the independent role of Git labels.

## 1. Why map multiple Git repositories?

A single centralized repository works well when applications share the same governance and access controls. As an organization grows, needs may emerge such as:

- The payments team managing configuration in a repository where only that team has write access.
- Production applications using a separate approved repository or branch.
- Applications grouped by product requiring independent configuration release schedules.
- Certain services needing different `search-paths` or default Git labels.
- A default repository continuing to serve applications without dedicated routing rules.

Config Server's Git backend supports `repos` configuration, where each entry defines one or more patterns alongside a repository URI. When a request arrives, the server matches application/profile to pick the right repository. Each entry can configure its own URI, default label, `search-paths`, and Git connection credentials.

## 2. Distinguishing application, profile, and label

Config Server commonly receives Environment requests in the form:

```text
/{application}/{profile}/{label}
```

These three components serve different roles:

| Component | Example | What is it used for? |
|---|---|---|
| Application | `payment-service` | Identifies the application requesting configuration |
| Profile | `prod` | Identifies environment-specific or behavior-group configuration |
| Label | `release-2026.11` | Selects the branch, tag, or Git ref inside the chosen repository |

`pattern` determines which repository serves an application or an application/profile pair. `label` then selects the configuration version inside that repository. Therefore, changing the label does not automatically switch the request to another repository; changing the profile can make a request match a different pattern if the pattern includes profiles.

Example:

```text
GET /payment-service/prod/main
```

This request has application `payment-service`, profile `prod`, and label `main`. Config Server uses application/profile to locate the repository, then reads ref `main` inside the chosen repository.

## 3. Configuring multiple repositories with `repos`

You can declare a default Git URI at the `git` level and specialized repositories under `repos`:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-default.git
          default-label: main
          clone-on-start: true
          repos:
            payment-production:
              pattern:
                - 'payment-service/prod'
                - 'payment-service/perf'
              uri: https://git.example.com/payments/config-production.git
              default-label: release
              search-paths:
                - config

            catalog-staging:
              pattern: 'catalog-service/staging'
              uri: https://git.example.com/catalog/config-staging.git
              default-label: main

            payment-applications:
              pattern: 'payment-*'
              uri: https://git.example.com/payments/config.git
              default-label: main
```

In this example:

- `payment-production` serves `payment-service` with profile `prod` or `perf`.
- `catalog-staging` serves `catalog-service` with profile `staging`.
- `payment-applications` serves applications whose names match `payment-*` when no more specific pattern is chosen.
- `uri` at the `git` level is the default repository for requests that do not match any specialized entry.

The names `payment-production`, `catalog-staging`, and `payment-applications` are entry identifiers within Config Server's configuration. They are not the application names sent by clients.

In YAML, a `pattern` can be declared as a single string or a list of patterns. Quote patterns containing special characters so YAML preserves them verbatim.

## 4. How patterns match application and profile

A pattern can match an application name or an application/profile pair:

| Pattern | Meaning | Example matched request |
|---|---|---|
| `payment-service` | Matches a specific application | `payment-service/dev` |
| `payment-*` | Matches applications with prefix `payment-` | `payment-service/prod` |
| `*/staging` | Matches any application using profile `staging` | `catalog-service/staging` |
| `payment-service/prod` | Matches exact application and profile | `payment-service/prod` |
| `order-*/prod` | Matches an application group and the production profile | `order-service/prod` |

If a pattern includes a profile segment, Config Server matches against `application/profile`. If a pattern has only an application name, it matches against the application. The `*` character is commonly used as a wildcard for the respective segment.

An entry can declare multiple patterns when one repository serves several application/profile pairs:

```yaml
repos:
  payment-release:
    pattern:
      - 'payment-service/prod'
      - 'payment-service/perf'
      - 'refund-service/prod'
    uri: https://git.example.com/payments/release-config.git
```

Only group applications into the same repository when they genuinely share ownership, review workflows, and release lifecycles. The broader the pattern, the wider the scope of applications routed to that repository.

## 5. Placing specific patterns before general patterns

When multiple patterns could match the same request, declaration order affects which entry is selected. Place specific patterns first, broader patterns afterward, and leave the default repository as the fallback.

Example with three rules:

```yaml
repos:
  payment-prod:
    pattern: 'payment-service/prod'
    uri: https://git.example.com/payments/prod-config.git

  all-prod:
    pattern: '*/prod'
    uri: https://git.example.com/platform/all-prod-config.git

  payment-family:
    pattern: 'payment-*'
    uri: https://git.example.com/payments/shared-config.git
```

For request `payment-service/prod`, the `payment-prod` rule is the specialized rule that should be chosen first. If `*/prod` is placed ahead of it, the general rule may catch the request first and prevent the specialized repository from being used. Therefore:

1. Put exact application/profile matches at the top.
2. Follow with application-group or profile-specific patterns.
3. Put broad patterns last.
4. Keep the default URI for requests not matching any specialized repository.

Avoid creating two entries with duplicate or overlapping patterns without a clear reason. Whenever changing order, retest representative requests for each application group to catch unexpected route changes.

## 6. Organizing contents inside each repository

Each selected repository still uses familiar Config Server filename conventions. Example `config-production` repository:

```text
config-production/
├── application.yml
├── application-prod.yml
├── payment-service.yml
├── payment-service-prod.yml
└── refund-service-prod.yml
```

Meaning of the files:

- `application.yml`: shared configuration within this repository.
- `application-prod.yml`: shared production-profile configuration within this repository.
- `payment-service.yml`: configuration specific to `payment-service`.
- `payment-service-prod.yml`: configuration specific to the application and production profile.

You can place configuration in subdirectories using `search-paths`:

```yaml
repos:
  payment-production:
    pattern: 'payment-service/prod'
    uri: https://git.example.com/payments/config-production.git
    search-paths:
      - services/payment
      - shared
```

In that case, Config Server searches for configuration files in the declared search paths following Git environment repository rules. Ensure those directories exist in the repository and avoid placing the same key in multiple directories without intentional precedence. Source names in the Environment response help verify which file or path supplied each key.

Note that pattern routing selects the matching repository for a request. It does not automatically pull `application.yml` from the default repository and merge `payment-service-prod.yml` from the specialized repository. If you genuinely need a shared baseline combined from multiple backends, design a composite environment repository or suitable sharing mechanism; do not assume the fallback repository merges with the matched repository.

## 7. Dedicated repositories can have their own labels and Git settings

Each repository may need a different default branch:

```yaml
repos:
  payment-production:
    pattern: 'payment-service/prod'
    uri: https://git.example.com/payments/config-production.git
    default-label: release

  catalog-staging:
    pattern: 'catalog-service/staging'
    uri: https://git.example.com/catalog/config-staging.git
    default-label: develop
```

If the client does not pass a label, Config Server uses the selected repository's `default-label` or the Git-level default depending on configuration. If the request explicitly supplies a label, that label is looked up inside the selected repository.

Example:

```text
GET /payment-service/prod/release
GET /catalog-service/staging/develop
```

A label must exist inside the exact selected repository. If `release` exists only in the payments repository while the request routes to a different repository, the server does not search for that label in the remaining repositories.

Entries can also specify their own `search-paths` or authentication details if required by the Git server. Never put plaintext usernames/passwords into committed files. Supply credentials through a secret manager, environment variables, or the deployment platform's security mechanism; restrict read permissions per repository whenever possible.

## 8. Verifying repository selection via HTTP

To verify routing, place a non-sensitive marker key in each repository:

```yaml
# In config-production/application.yml
repository:
  source: payments-production
```

```yaml
# In config-staging/application.yml
repository:
  source: catalog-staging
```

Send requests to Config Server:

```bash
curl "http://localhost:8888/payment-service/prod/release"
curl "http://localhost:8888/catalog-service/staging/develop"
curl "http://localhost:8888/order-service/dev/main"
```

Inspect fields in the Environment response:

- `name`: the requested application.
- `profiles`: profiles used for resolution.
- `label`: selected Git ref.
- `version`: commit ID if returned by the backend.
- `propertySources`: sources read from the chosen repository.
- `repository.source`: marker identifying the repository during testing.

The marker is team-defined test data, not a standard field automatically generated by Config Server. In real environments, you can use `version` and `propertySources[].name` alongside server logs to trace the repository and commit. Avoid putting secret values into markers or responses.

If the response lacks the marker, check the pattern, URI, label, branch, and file location. If the marker indicates a different repository, check overlapping patterns and entry order.

## 9. Workflow for designing and changing patterns

Before adding a repository or editing patterns, follow these steps:

1. **Group applications:** identify owning teams, environments, and config read/write permissions.
2. **Choose repository boundaries:** split when independence is needed for permissions, reviews, release schedules, or operational policies.
3. **Write patterns:** specify accurately whether patterns match application or application/profile; avoid overly broad wildcards.
4. **Order rules:** place specific patterns before general patterns and explicitly define the default URI.
5. **Choose labels:** define default branches/tags and how clients request release labels.
6. **Configure access:** grant least-privilege read access, TLS, and dedicated credentials where needed.
7. **Verify routing:** send requests for representative application/profile combinations and confirm marker, version, and property sources.
8. **Monitor and roll back:** record mapping changes; if routing breaks, restore the previous server configuration and verify affected requests.

A single pattern change can switch many clients to a different repository without any application code changes. Therefore, Git routing configuration must be reviewed and released as an infrastructure change impacting multiple services.

## 10. Common errors when mapping multiple repositories

| Symptom | Possible cause | How to check |
|---|---|---|
| Client receives config from default repository | No pattern matched or pattern written incorrectly | Compare application/profile in URL with each pattern |
| Production request routes to shared repository | Pattern `*/prod` placed ahead of specialized pattern | Reorder patterns and test concrete requests |
| Repository selected but file missing | File in wrong directory or missing `search-paths` | Check repo structure and `propertySources[].name` |
| Label not found | Label does not exist in the selected repository | Check branch/tag in the right repository and `default-label` |
| Config Server fails to clone a repository | Wrong URI, missing credentials, or server lacks permissions | Check server logs and test auth from deployment environment |
| Two applications unexpectedly receive same config | Wildcard pattern too broad or two overlapping rules | Check pattern order and markers in each repo |
| Shared baseline config lost after splitting repos | Assumed default repo merges with specialized repo | Include baseline in the selected repo or design a composite repository |

## 11. Safe operating principles

- Use narrow, readable patterns; avoid wildcards covering unintended applications.
- Place exact matches before group patterns and broad profile patterns.
- Treat `label` as a Git ref inside the selected repository, not a criterion to switch repositories.
- Keep the default repository as an intentional fallback; audit which applications rely on that fallback.
- Use non-sensitive markers, `version`, and `propertySources` to verify routing.
- Manage credentials outside Git, restrict read permissions, and protect Config Server with HTTPS/TLS and authentication.
- Test all critical application/profile combinations after changing mappings.

Mapping multiple Git repositories helps organizations separate ownership and configuration lifecycles by application group or environment. When patterns are clearly designed, intentionally ordered, and verified via HTTP requests, Config Server can route to the right configuration source while preserving version traceability and change control.
