# Designing Repository Structure for Multiple Teams and Multiple Environments

When a handful of applications share Spring Cloud Config, a simple repository might only need `application.yml` and a few files named after the applications. As a platform grows to dozens of services, multiple teams, and multiple environments, ad-hoc file placement quickly causes friction: it becomes hard to know who owns a property, shared configuration gets modified unexpectedly, environments drift apart, and rolling back to a safe version becomes complex.

Configuration repository design must answer four questions: **where does the configuration live, who is allowed to change it, which environment receives which version, and how are changes verified before distribution**. Spring Cloud Config provides the mechanism to read configuration by application, profile, and label; Git provides history and a review workflow. A good repository structure combines those two mechanisms into a process that remains maintainable as the number of teams and services scales.

## 1. Repository Organization Principles

A configuration repository should follow several principles:

1. **Easy to locate:** filenames and directories clearly reflect the application, profile, or shared scope.
2. **Clear ownership:** every section of configuration has a team responsible for reviews and incident response.
3. **Separate shared and specific parts:** changing one service does not cause other services to receive unintended configuration.
4. **Reproducible:** the same label must identify the exact configuration version that was distributed.
5. **Easy to verify:** pull requests can run syntax checks, schema checks, security rules, and tests across required profiles.
6. **Minimal duplication:** default values are defined once; overrides happen only when there is a real difference.
7. **Secure:** the repository contains no plaintext secrets; read and write permissions are granted on a need-to-have basis.

There is no single directory structure suitable for every organization. Choose a layout matching the number of applications, team structure, permission isolation requirements, and Config Server's `search-locations` or `search-paths` capabilities.

## 2. Understanding How Spring Cloud Config Locates Files

With a Git backend, Spring Cloud Config Server normally locates configuration by application name and profile. A common file convention is:

| Filename | Scope |
|---|---|
| `application.yml` | Default values shared across applications |
| `application-production.yml` | Shared values when the `production` profile is active |
| `order-service.yml` | Configuration specific to `order-service` |
| `order-service-staging.yml` | Configuration for `order-service` when running the `staging` profile |
| `order-service-production.yml` | Configuration for `order-service` when running the `production` profile |

A Config Client requests configuration using application name, profile, and label. For example, a request for `order-service`, profile `production`, label `release-2026-11` requests the corresponding configuration set from the selected repository version. Config Server combines shared and application-specific property sources according to the rules of its backend and active version.

Example of a flat repository:

```text
config-repo/
├── application.yml
├── application-staging.yml
├── application-production.yml
├── order-service.yml
├── order-service-staging.yml
├── order-service-production.yml
├── inventory-service.yml
├── inventory-service-staging.yml
└── inventory-service-production.yml
```

This structure is easy to start with and works well when the file count is still small. It relies directly on Config Server's standard filename conventions without requiring additional search path design.

When a repository has multiple directories, `search-paths` can instruct Config Server to look for configuration in declared locations. Example server configuration:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          search-paths:
            - '{application}'
            - '{application}/{profile}'
```

Search path placeholders and syntax must be verified against the Spring Cloud Config version in use. Do not move files into subdirectories and assume Config Server will automatically find them; configure and test the search paths first.

## 3. Choosing How to Split Repositories: Monorepo vs. Multi-Repo

Two organizational models are common. A single shared repository (monorepo) stores configuration for many applications; multiple separate repositories (multi-repo) split configuration by team, business domain, or sensitivity level.

| Criterion | Single Shared Repository | Multiple Repositories |
|---|---|---|
| Change governance | One place to review and release shared conventions | Each team has its own release lifecycle |
| Configuration sharing | Easy to use `application.yml` and shared profiles | Must explicitly define the shared portion or shared config source |
| Access permissions | Easy to grant broader access than needed when many teams share a repo | Read/write access can be isolated per repository |
| Change scope | Pull requests can grow large with multiple teams touching files | Changes are distributed; requires managing multiple repos and credentials |
| Config Server operations | Single backend and shared rules | May require multiple repository URIs or multiple server configs |

**A single shared repository** fits when the organization has a unified review workflow, teams are allowed to read most configuration, and many values are shared. You can use `CODEOWNERS`, branch protection, and pull request rules to assign reviewers by file or directory.

**Multiple repositories** fit when teams have independent ownership, separate release schedules, or require read isolation. If one team is not allowed to read another team's configuration, merely placing files in separate directories inside the same repo does not create a Git security boundary. You need separate repositories or a controlled distribution mechanism suited to the isolation requirement.

The decision must also factor in Config Server. One Config Server can be configured with multiple backends or multiple URIs via lookup rules; if the organization runs multiple servers, endpoints, authentication, availability, and client versions must be managed consistently.

## 4. Designing a Directory Structure for Multiple Teams

If you choose a monorepo and want to group configuration by owner, you can organize directories by team or domain. For example:

```text
config-repo/
├── shared/
│   ├── application.yml
│   └── application-production.yml
├── commerce/
│   ├── order-service/
│   │   ├── order-service.yml
│   │   ├── order-service-staging.yml
│   │   └── order-service-production.yml
│   └── payment-service/
│       ├── payment-service.yml
│       └── payment-service-production.yml
└── supply/
    └── inventory-service/
        ├── inventory-service.yml
        ├── inventory-service-staging.yml
        └── inventory-service-production.yml
```

This is an illustrative layout, not a convention that Config Server recognizes automatically in every configuration. With the directory tree above, you can declare corresponding search paths in the Git backend, for example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          search-paths:
            - shared
            - 'commerce/{application}'
            - 'supply/{application}'
```

Search path placeholders and syntax must be verified for the Spring Cloud Config version in use. The actual structure must match the searched paths; do not move files into subdirectories assuming Config Server will find them automatically. Also avoid placing files with the same name in multiple directories if search order could make results unpredictable.

Another option is keeping files by naming convention at the root and using `CODEOWNERS` to assign review authority. This keeps Config Server configuration simpler, though the root directory can grow long as the number of services increases.

### Shared Configuration vs. Application-Specific Configuration

`application.yml` should hold values that genuinely apply across multiple applications, such as log formats or agreed default timeouts. Properties meaningful to only one service belong in that service's own file.

For example:

```yaml
# application.yml
logging:
  pattern:
    level: "%5p [${spring.application.name:application}]"

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

```yaml
# order-service.yml
checkout:
  timeout: 2s
  max-retries: 2

inventory:
  service-id: inventory-service
```

Do not put every property into `application.yml` just to avoid repetition. A bad shared value can affect all applications. Share only when semantics, measurement units, bounds, and operational behavior are genuinely identical.

## 5. Organizing Profiles and Environments

Profiles represent configuration variants by environment or runtime purpose—such as `development`, `staging`, and `production`. For each application, create a profile file only when there are properties that need to change. Do not copy the entire application file for every environment.

For example:

```yaml
# order-service.yml
checkout:
  timeout: 2s
  max-retries: 2
```

```yaml
# order-service-staging.yml
checkout:
  timeout: 5s
```

```yaml
# order-service-production.yml
checkout:
  timeout: 2s
  max-retries: 1
```

In this example, `staging` overrides only the timeout; other properties still come from the application's baseline configuration. `production` changes both timeout and retry count. Writing only differences reduces duplication and clarifies intent.

Do not use profiles as an authorization mechanism. A client can request the `production` profile if it can reach Config Server and the backend permits it. Who is allowed to read production configuration must be protected through authentication, authorization, repository permissions, and corresponding distribution policies.

If you need regions, tenants, or deployment groups beyond environments, decide explicitly whether they are represented by profile, application name, label, or repository structure. Avoid creating uncontrolled profile combinations like `prod-eu-blue-canary-team-a`; combinatorial growth quickly makes configuration hard to test. Create a variant only when it changes real behavior or resources.

## 6. Using Labels and Git to Release Configuration

A label in Spring Cloud Config identifies which backend version is used when retrieving configuration. With a Git backend, a label is typically a branch, tag, or commit. Profile answers “configuration for which runtime scenario?”; label answers “which configuration version?”. These two concepts must be managed separately.

A safe release workflow typically includes these steps:

1. The owning team opens a pull request for the configuration change.
2. CI checks syntax, schema, security rules, and affected profiles.
3. Owners and the platform team review and approve according to scope.
4. The change is merged into the integration branch following organizational convention.
5. Create a tag or select an immutable commit as the release version.
6. Deploy or configure clients to use that label in staging; verify application behavior.
7. Promote the exact same verified configuration version to production following the approval workflow.

For example, the same commit `a1b2c3d` is tested in staging and then released to production. This ensures the verified configuration content is the exact content deployed. If production uses a separate branch and teams manually copy changes from staging, the two environments can gradually drift apart.

### Per-Environment Branches or Promoting One Version?

You can use separate branches such as `staging` and `production`, but you must accept and control the risk of drift between branches. Every change must be merged or cherry-picked in the right order; missing a single commit can cause the two environments' configurations to diverge unexpectedly.

Another option is maintaining one main development branch and using tags or commit labels to promote the same configuration snapshot across environments. Differences between environments are expressed via profiles. This is generally easier to trace when you want to promote a verified version.

There is no mandatory rule forcing every organization into a single strategy. What matters is documenting which label is running in each environment, who is permitted to change it, and how to roll back to a prior version.

## 7. Naming and Ownership Conventions

Application names must be stable, unique, and consistent with the Config Client's `spring.application.name`. For example:

| Element | Recommended Convention | Example |
|---|---|---|
| Application name | kebab-case, reflecting the service | `order-service` |
| Profile | short names, consistent across services | `development`, `staging`, `production` |
| Configuration file | `{application}.yml` | `order-service.yml` |
| Profile file | `{application}-{profile}.yml` | `order-service-production.yml` |
| Shared file | `application.yml` | `application.yml` |
| Release label | traceable tag or commit | `config-release-2026-11` |

Each service should have an owning team responsible for the meaning of its properties, valid bounds, and the impact of changes. The platform team is responsible for shared conventions, access control, pipelines, and operating Config Server. The security team can review changes involving secret references, policies, and credentials.

In a monorepo, you can use a `CODEOWNERS` file to require reviews by path. For example:

```text
/commerce/       @team-commerce
/supply/         @team-supply
/shared/         @platform-team
```

The paths in the example must match the actual repository structure. `CODEOWNERS` supports the Git review workflow; it does not by itself restrict file read access for Config Clients. If runtime access isolation is needed, authorization must be designed at Config Server/backend or repositories/servers must be split along security boundaries.

## 8. Secret Management and Access Control

Configuration repositories should not contain plaintext passwords, API tokens, private keys, or credentials. Git retains commit history, so deleting a value in a newer commit does not remove it from older history, clones, or backups.

Instead, the repository can store secret names or references to a secret management system. Applications use their runtime identity to fetch values from Vault or the corresponding secret manager. If an organization has a reason to store encrypted values, the decryption key must be managed outside the repository and access to decryption endpoints must be restricted.

Essential protective practices:

- Grant repository or configuration endpoint read access only to workloads that need it.
- Use TLS when clients connect to Config Server and when the server connects to its backend.
- Protect Git access credentials using a secret store or secure credential mechanism.
- Separate permission to read configuration from permission to modify configuration.
- Protect primary branches with mandatory reviews, status checks, and force-push restrictions.
- Scan for secrets in pull requests and remediate exposed credentials by revoking or rotating them.
- Restrict the contents of Actuator `env` and `configprops` endpoints to avoid exposing sensitive values.

If multiple teams are not allowed to read each other's data, split repositories or backends along permission boundaries. Directory layout and `CODEOWNERS` help govern changes, but they do not replace runtime data access control.

## 9. Quality Checks Before Release

A configuration change can crash an application immediately at startup or only fail when a rare business flow is invoked. Therefore, pull requests should run appropriate automated checks:

| Check | Objective |
|---|---|
| YAML parsing and duplicate keys | Catch syntax errors and duplicate keys that cause unintended overrides |
| Schema or validation rules | Check data types, units, bounds, and required properties |
| Secret scanning | Detect committed credentials or sensitive keys |
| App/profile/label naming checks | Ensure files and profiles follow conventions |
| Reference checks | Detect nonexistent placeholders or service names |
| Config Server smoke tests | Confirm endpoints return the expected property sources per app/profile/label |
| Application tests | Confirm applications start up and critical behaviors match the new configuration |

When modifying the shared `application.yml` file, identify affected applications and run broader checks. When modifying a single service's file, test scope can be narrower, though all profiles supported by that service still need verification.

For operationally sensitive properties such as timeouts, connection pools, retries, and request limits, check both valid min/max bounds and interactions between properties. For example, increasing retries without adjusting the overall timeout can prolong request processing and trigger cascading overload.

## 10. Updating, Refreshing, and Rolling Back

After configuration is merged or released, clients can pick up new values on the next restart or through a designed refresh mechanism. Spring Cloud Config supports reloading configuration; Spring Cloud Bus can broadcast refresh events to multiple instances. However, changing a file in Git does not mean every instance automatically receives the new value immediately.

A change record should capture:

- The commit or label containing the change.
- Affected applications and profiles.
- Reviewers, approvers, and release timestamp.
- How to verify after refresh or restart.
- How to revert to the previous label or commit if errors occur.

For high-risk changes, roll out first to a small group of instances or a smaller environment, observe metrics and logs, and then expand. Do not trigger mass refreshes before verifying whether the properties can be safely hot-reloaded. Some beans require a restart or a dedicated reload mechanism.

Rollback is usually simplest when configuration is released via immutable tags or commits: point the client or deployment configuration back to a known-good label, then verify that instances have reloaded that version. When using a mutable branch such as `main`, record the exact distributed commit so results can be reproduced.

## 11. Example Workflow for Multiple Teams

Suppose the Commerce team owns `order-service` and `payment-service`, the Supply team owns `inventory-service`, and Platform owns shared defaults. A shared repository might look like:

```text
config-repo/
├── application.yml
├── application-production.yml
├── order-service.yml
├── order-service-staging.yml
├── order-service-production.yml
├── payment-service.yml
├── payment-service-production.yml
├── inventory-service.yml
└── inventory-service-production.yml
```

A workflow to change `order-service`'s timeout might proceed as follows:

1. The Commerce team opens a pull request modifying `order-service-staging.yml` and explains the reason for the change.
2. CI runs YAML, schema, secret scanning, and Config Server endpoint checks for `order-service` with the `staging` profile.
3. CODEOWNERS requires review from the Commerce team; if the change affects shared defaults, the Platform team reviews as well.
4. After merging, create or select an immutable commit label to deploy to staging.
5. Check metrics, logs, and the checkout flow; if everything passes, promote the same commit to production under the release policy.
6. If errors occur, revert to the previous commit label and verify clients reload the configuration.

In this workflow, the service-owning team understands property semantics; the Platform team preserves infrastructure consistency; Git records history and review evidence. Production read access remains governed by repository and Config Server access policies.

## 12. Learning Objectives After This Lesson

After this lesson, learners should be able to:

- Design a repository structure for shared configuration and application/profile-specific configuration.
- Choose between a single shared repository and multiple repositories based on ownership and isolation needs.
- Explain how Config Server locates files by application, profile, and label, and why subdirectories require matching search paths.
- Propose naming conventions, `CODEOWNERS`, and review permissions for multiple teams.
- Design a configuration release workflow with reviews, automated checks, promotion, and rollback.
- Distinguish profiles from labels and select a reproducible configuration release strategy.
- Protect secrets and access permissions across Git, Config Server, and backend runtime.

**Self-Check:** An organization has three teams owning fifteen services. Teams need independent reviews, yet Platform wants to share some defaults. Propose a repository structure, application/profile file layout, `CODEOWNERS` rules, and a label strategy. If one team is not allowed to read another team's configuration, explain why simply creating separate directories in a monorepo is insufficient and where permission boundaries must be added.
