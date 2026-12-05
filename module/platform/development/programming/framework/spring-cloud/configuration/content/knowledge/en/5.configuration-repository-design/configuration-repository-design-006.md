# Choosing One Git Repository or Multiple Repositories by Ownership Boundary

When multiple Spring Boot applications retrieve configuration from Spring Cloud Config Server, the team must decide whether configuration will live in a single shared Git repository or be split into multiple repositories by service, team, or business domain. This decision affects ownership, access permissions, change reviews, rollback capability, and Config Server operational complexity.

There is no single organization model that fits every system. A single centralized repository is usually easy to start with and convenient when a platform team governs configuration for the whole system. Multiple repositories fit better when teams have independent ownership, release schedules, or access requirements. What matters is that repository boundaries reflect real organizational structure and accountability, and that how Config Server routes requests remains easy to understand and verify.

## 1. What Must a Configuration Repository Solve?

A configuration repository stores the files Config Server reads to return configuration to Config Clients. Content typically includes shared configuration, application-named configuration, and profile-specific configuration. For example:

```text
config-repository/
├── application.yml
├── order-service.yml
├── order-service-dev.yml
├── order-service-prod.yml
├── inventory-service.yml
└── inventory-service-prod.yml
```

In this example, `application.yml` can hold shared default values; `order-service.yml` and `inventory-service.yml` hold each application's specific configuration; files with profile suffixes describe environment differences.

The repository must support at least the following needs:

- **Clear ownership:** knowing which team or person is responsible for each configuration change.
- **Appropriate review:** changes are reviewed by people who understand application and environment impact.
- **Access control:** only necessary identities can read or modify configuration.
- **History and rollback:** identifying which configuration version was deployed and how to revert to a previous version.
- **Predictable distribution:** Config Server locates the right files by application, profile, and label.
- **Operability:** repository structure, branches, tags, and credentials remain maintainable as the number of applications grows.

Git provides commit history, branches, tags, and review mechanisms through the hosting platform. However, simply creating a repository does not automatically establish ownership or approval workflows. Those must be enforced through repository permissions, branch protection rules, and deployment processes.

## 2. A Single Centralized Repository

In the single-repository model, applications share one configuration repository. Config Server reads from one Git URI and selects files by application name, profile, and label.

Example Config Server configuration:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repository.git
          default-label: main
```

Files can be organized following Spring Cloud Config naming conventions such as `application.yml`, `{application}.yml`, and `{application}-{profile}.yml`. This structure helps operators locate a service's configuration files without maintaining a separate Git URI per application.

### Advantages

- A single place to search, review, and validate configuration changes across the whole system.
- Easy to share default values via `application.yml` and reduce duplication of common configuration.
- Config Server has a simple Git configuration with fewer credentials and fewer routing rules.
- Related changes can be reviewed in a single pull request or commit, which is convenient when one release needs to update multiple services together.
- Easy to enforce common conventions for filenames, profiles, labels, syntax checks, and release workflows.

### Limitations

- Repository-level read and write permissions can be overly broad if multiple teams share the repo but are not permitted to view or edit each other's configuration.
- Changes in one area can impact other services if shared configuration is modified without thorough testing.
- The review workflow can easily become a bottleneck if every change has to pass through a single platform team.
- Commit history contains changes from multiple applications, so determining the blast radius of a commit requires clear conventions.
- A large repository with many profiles and similarly named files can become hard to navigate without consistent structure and naming rules.

The centralized model fits well when an organization has a platform team with shared responsibility, teams are allowed to read the same configuration scope, and release workflows can be coordinated. It is also typically the simplest choice for a new system with few services.

## 3. Multiple Repositories by Team or Business Domain

In the multi-repository model, each team or business domain manages its own repository. For example:

```text
platform-config/
├── application.yml
└── platform-defaults.yml

orders-config/
├── order-service.yml
├── order-service-dev.yml
└── order-service-prod.yml

inventory-config/
├── inventory-service.yml
└── inventory-service-prod.yml
```

Config Server can declare multiple Git repositories and select a repository based on application name or profile patterns:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          repos:
            orders:
              pattern: order-service
              uri: https://git.example.com/orders/orders-config.git
              default-label: main
            inventory:
              pattern: inventory-service
              uri: https://git.example.com/supply/inventory-config.git
              default-label: main
```

This is an illustrative example showing how to declare multiple repositories; actual patterns must be designed according to the syntax supported by the Spring Cloud Config version in use and tested with concrete application/profile requests. When multiple repositories exist, document the routing rules and ensure every application matches its intended repository.

### Advantages

- Service-owning teams can review and release configuration on their own schedules.
- Read and write permissions can be granted per repository, which fits better when teams have distinct access boundaries.
- One service's history and rollbacks are less mixed with changes from other services.
- Teams can apply validation workflows or branch protection suited to their business domain's risk level.
- One team's repository can be maintained independently without forcing every team to alter a central repository structure.

### Limitations

- Config Server must manage more URIs, patterns, default branches, and credentials.
- Consistent conventions are needed to prevent an application from being misrouted or matching no repository.
- Shared configuration may get copied across repositories and gradually diverge.
- A change involving multiple services may require multiple pull requests and multiple deployments, increasing coordination work.
- You must monitor access status, cloning, caching, and availability across multiple Git repositories.

Multiple repositories fit when ownership boundaries and access permissions are genuinely independent. Splitting repositories just so each application has its own repository can significantly increase administrative overhead without commensurate benefit.

## 4. Do Not Confuse Repository Routing with Multi-Layer Configuration Merging

An important design point is that Config Server selects a repository to serve a request based on routing configuration. Do not assume that declaring two separate repositories means Config Server will automatically merge `application.yml` in the first repository with `order-service-prod.yml` in the second repository for the same request.

If both shared configuration and application-specific configuration must appear together in the result, choose a design with well-defined merging behavior:

- Keep shared files and application-specific files in the same repository, using Config Server's file/profile naming conventions.
- Organize files into directories and use `searchPaths` when the repository structure needs partitioning by application or team.
- If you need to aggregate from multiple independent backends or repositories, study and explicitly configure a composite environment repository mechanism supported by your Spring Cloud Config version; verify property source order and behavior when a backend fails.

For example, with a single repository, `application.yml` can hold shared default values while `order-service-prod.yml` holds production values. Config Server returns property sources according to the standard model, and Spring Boot applies the corresponding precedence order. With multiple independent repositories, inspect the actual response instead of assuming the same inheritance mechanism applies.

Do not create a separate `common-config` repository and expect every application to automatically read it alongside its own repository. If you want to reuse shared configuration, pick a supported mechanism, define clearly which source takes precedence, and test duplicate-key cases. For critical values such as timeouts, endpoints, or feature flags, ambiguity over the winning source can cause hard-to-trace operational incidents.

## 5. Choosing Boundaries by Ownership and Accountability

Good boundaries usually align with where one team can take end-to-end responsibility for configuration changes. Consider the following questions before splitting repositories:

| Question | Design Guidance |
|---|---|
| Who is responsible for approving changes? | If one team has shared responsibility, a centralized repository may fit. If multiple teams hold independent decision authority, consider splitting repositories. |
| Are teams allowed to read each other's configuration? | If read restrictions are required, you need genuine access boundaries and matching Config Server protection policies. |
| Do services share the same configuration release schedule? | Independent release schedules are a valid reason to split repositories. |
| Do changes frequently need to synchronize across multiple services? | If so, a shared repository or a well-defined multi-repo coordination workflow reduces version drift risk. |
| Who operates Git credentials and connectivity? | The more repositories you have, the more credential management, rotation, and connection monitoring you need. |
| Can a group of services be rolled back independently? | If independent rollback is required, labels or commits for each boundary must be tracked separately. |

Do not use application count as the sole criterion. Ten services owned by the same team can be managed smoothly in one repository. Conversely, two data domains with different security requirements and owners may need two separate repositories even if each domain has only one service.

### Choice Examples

**A platform team manages configuration for all internal services.** If application teams are allowed to read each other's configuration and changes go through a shared review process, one repository with files named by application and profile is usually simple enough.

**Payments and supply-chain teams have independent access permissions.** If the payments team must not view supply-chain-specific configuration, two separate repositories can support Git-level authorization. Config Server still needs to be secured so one team's client cannot arbitrarily request another team's configuration. Splitting repositories alone does not create an API authorization policy.

**A shared change must roll out simultaneously across multiple services.** If services must switch to the same endpoint in a single release, a shared repository lets teams review the changes in one commit. If you have already split into multiple repositories, you need a coordinated release process that explicitly records the commit/label of each repository.

## 6. File Structure, Search Paths, and Naming Conventions

Whether using one or multiple repositories, file naming must allow Config Server to look up configuration by application and profile. A simple layout can look like:

```text
orders-config/
├── application.yml
├── order-service.yml
├── order-service-dev.yml
├── order-service-staging.yml
└── order-service-prod.yml
```

If a repository holds multiple services, application names must match the Config Client's `spring.application.name`. Profiles should reflect agreed environments or runtime modes—such as `dev`, `staging`, `prod`; avoid creating multiple near-identical profiles without rules for using them.

`searchPaths` lets Config Server search for files inside subdirectories of the repository. This feature is useful when a team wants to organize files by team or by application. However, avoid deeply nested structures or multiple files with the same name in directories searched simultaneously. When multiple locations contain the same key, property source ordering can make results hard to predict unless tested.

Naming conventions should include:

- Application names matching `spring.application.name`.
- A managed list of profiles, avoiding arbitrary aliases.
- Shared files containing only genuinely shared properties with safe defaults.
- Application-specific files containing only values owned by that application.
- No passwords, tokens, private keys, or plaintext secrets stored in Git.
- Documentation of the files, directories, and search paths Config Server uses to resolve a request.

## 7. Managing Labels, Branches, and Configuration Versions

Config Server uses labels to select the repository version—typically a Git branch, tag, or commit name. A default label like `main` is convenient during development, but branch contents can change over time.

For reproducible production environments, record the specific label deployed. You can use a release tag or an approved commit depending on team policy. If using a branch, record the exact commit SHA that Config Server actually read at release time to support investigation and rollback.

In a single-repository model, one label can represent the configuration set of multiple services at the same point in time. This is convenient for system-wide configuration synchronization, though a small change can entail cutting a new version for the entire repository.

In a multi-repository model, each repository has its own history and labels. A release spanning multiple services must record the corresponding label or commit for each repository. Never simply log “deployed config version 12” if you cannot tell which repository version 12 belongs to.

Keep these rules in mind:

- Protect the branch used as the production configuration source.
- Require reviews for changes affecting production.
- Never rewrite an already-released tag to point to different content.
- Record the label/commit alongside the application version in deployment records.
- Test rollback by pointing the application back to a known-good configuration label/commit.

## 8. Access Control and Secret Protection

Configuration Git repositories often contain internal endpoints, resource names, operational limits, and information about system architecture. These details can be sensitive even when they are not passwords. Grant permissions following least privilege and separate read access from write access.

Config Server usually uses dedicated credentials to read Git. These credentials should be provisioned via a secret manager or the deployment platform's security mechanism, scoped to only the required repositories, and rotated on a schedule. Never place plaintext username/password or private keys in committed configuration files.

In addition to Git permissions, protect Config Server's API. If a client can request `/{application}/{profile}/{label}` for an arbitrary application name without access checks, a client could retrieve configuration outside its intended scope if the server allows access. Use Spring Security or an appropriate gateway/authentication and authorization policy to restrict who can access which configuration. For strict security boundaries, separate Config Servers or a per-application access control layer may be necessary.

Do not put secrets into a repository merely because the repository is private. Git history can retain sensitive values even after the current file is edited. Provision passwords, tokens, and encryption keys from a secret manager, Vault, KMS, or platform secret management; keep only references or non-secret values in Git configuration.

## 9. Operating Config Server with Multiple Repositories

As the number of repositories grows, Config Server must manage more connections, credentials, clones, and caches. Several aspects should be designed upfront:

**Cloning and startup.** Config Server can clone repositories on demand or be configured to clone at startup. For critical repositories, cloning on startup helps catch URI, credential, or access errors early, though it can also slow Config Server startup or make startup depend on Git network reachability. Choose behavior suited to your availability requirements.

**Caching and updates.** Config Server can maintain local repository clones to serve requests. Understand when the local copy is fetched/pulled and how Git changes surface in responses. Do not assume a newly merged commit is immediately visible across every Config Server instance; define the repository refresh mechanism, cache duration, and verification workflow.

**Credentials and connection failures.** Monitor authentication failures, DNS errors, timeouts, and missing repositories. Credentials for each repository should be centrally managed, least-privilege scoped, and rotated according to policy. When a repository fails, know which services are impacted and whether fallback behavior is permitted.

**Availability.** Config Server sits on the application startup path if clients require remote configuration. Deploy multiple Config Server instances, protect connectivity to Git, and verify network reachability from applications. Consider client behavior when the server or repository is unavailable.

**Routing monitoring.** Test requests for each application/profile/label to verify they reach the expected repository. Maintain a managed mapping listing application names, owning teams, repositories, and production labels.

## 10. Change and Rollback Workflow

A configuration change can alter production behavior without a new source code build. Therefore, the repository should enforce a review and release workflow proportional to the risk:

1. The owner creates a branch and updates configuration files within their assigned scope.
2. Validate YAML/properties syntax, key names, data types, and required values.
3. Review impact on applications, profiles, shared values, and dependent services.
4. Check Config Server's response for the exact application/profile/label before deployment.
5. Merge the change under branch protection rules; record the approved commit or tag.
6. Deploy or refresh clients following procedure; observe logs, errors, latency, and related metrics.
7. If issues arise, revert to a known-good label/commit and verify the effective configuration after rollback.

With a centralized repository, a single pull request may include changes for multiple services. List all affected services and confirm each service owner has reviewed. With multiple repositories, cross-domain changes need a shared release plan recording each repository's commit and the deployment order.

Do not use an active development branch as a production source if content can change outside the release process. Also do not delete old commits or tags currently referenced by active deployments. Configuration history is critical evidence for incident investigation and system state reconstruction.

## 11. Decision Framework

You can start with the following guidance table:

| Practical Condition | Typically Suitable Choice |
|---|---|
| One team owns and reviews most configuration | One centralized repository |
| Teams have independent read/write permissions and release schedules | Multiple repositories by team or domain |
| Multiple services need synchronized configuration changes | One shared repository or a coordinated multi-repo release process |
| Strong access separation is required | Split repositories combined with Config Server authentication/authorization; consider separate servers |
| Heavy shared configuration with clear inheritance needed | One repository with shared/specific files or an explicitly configured and tested composite mechanism |
| Few services and a small operations team | Start with one repository and split when clear ownership boundaries emerge |

This is a starting point for discussion, not a rigid rule. As an organization evolves, you can migrate from one repository to multiple repositories if ownership or security requirements change. Migration should preserve needed history, update Config Server routing, and verify responses before switching clients or production labels.

## 12. Principles to Remember

- Choose the number of repositories based on ownership boundaries, access permissions, and change lifecycles.
- A centralized repository simplifies sharing defaults and synchronized reviews; multiple repositories support team autonomy and per-repo permissions.
- Do not assume multiple Git repositories automatically merge multi-layer configuration for a single request.
- Use consistent application names, profiles, labels, and search paths so Config Server routes predictably.
- Protect both Git repositories and the Config Server API; Git read permissions do not replace authorization for Config Clients.
- Do not commit plaintext secrets; provision Config Server credentials via a secret management mechanism.
- Record deployed commits or tags, verify actual responses, and prepare rollbacks.
- When splitting across repositories, manage the application–repository–owner mapping and credentials as part of platform operations.

Either a single Git repository or multiple repositories can serve Spring Cloud Config well. A good choice is one that makes clear who owns configuration, who is permitted to read and modify it, how services receive the right version, and how teams investigate or roll back when configuration causes an incident. Start from real accountability boundaries, then design file structure, Config Server routing, access control, and release workflows to match.
