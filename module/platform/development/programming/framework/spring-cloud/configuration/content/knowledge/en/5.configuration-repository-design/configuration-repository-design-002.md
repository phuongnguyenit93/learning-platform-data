# Organizing Files by Application, Profile, and Directory

## 1. Goals of Configuration Repository Design

In `SPRING_CLOUD_CONFIGURATION`, a Git repository is a versioned storage source for configuration distributed by Spring Cloud Config Server to multiple Spring Boot applications. As the number of services and environments grows, how files are named and directories are laid out determines whether operations teams can locate, review, test, and release configuration accurately.

A well-designed configuration repository should clearly answer three questions:

- **Which application receives the configuration?** Determined by the application name, typically `spring.application.name`.
- **Which profile does the configuration apply to?** Determined by the profile requested by the Config Client, such as `dev`, `staging`, or `prod`.
- **Which configuration version is the application using?** Determined by the label—typically a branch, tag, or commit in the Git backend.

From those three dimensions, Config Server finds the matching files, builds an `Environment` containing property sources, and returns the result to the client. File organization should make mapping these three dimensions intuitive, avoid duplication, and prevent mixing up configuration across services.

For example, `order-service` running with the `prod` profile and requesting the `release-2026-11` label can receive shared configuration, shared production configuration, and order-service-specific configuration at that exact Git revision.

## 2. File Naming Rules

With a Git backend, Spring Cloud Config supports filename conventions based on application and profile. Common names include:

| Filename | Typical Scope |
|---|---|
| `application.yml` | Default configuration shared across clients. |
| `application-prod.yml` | Shared configuration when a client requests the `prod` profile. |
| `order-service.yml` | Default configuration for `order-service`. |
| `order-service-prod.yml` | Configuration for `order-service` when the `prod` profile is requested. |
| `payment-service-staging.yml` | Configuration for `payment-service` when the `staging` profile is requested. |

The general pattern is:

```text
{application}.yml
{application}-{profile}.yml
application.yml
application-{profile}.yml
```

Here `application` is the application name sent by the client to Config Server, and `profile` is an active profile. The `.yaml` and `.properties` formats can also be used depending on configuration and version. Choose one primary format for the entire repository so reviews and automated checks stay consistent.

The application name must match the client's `spring.application.name`. For example:

```yaml
spring:
  application:
    name: order-service
```

Application-specific filenames then begin with `order-service`. If the application is renamed to `orders-api` while the files keep the `order-service` prefix, Config Server will not automatically treat the two names as the same.

Standardize on a readable naming style, such as lowercase with hyphens (`order-service`, `payment-service`, `inventory-service`). Profiles should also use a standard set of names across the system (`dev`, `test`, `staging`, `prod`) to avoid variants like `production`, `prd`, and `prod` referring to the same environment.

## 3. Strategy 1: A Single Flat Directory for All Applications

For a small or medium number of services, configuration files can be placed at the root of the repository:

```text
config-repo/
├── application.yml
├── application-dev.yml
├── application-staging.yml
├── application-prod.yml
├── order-service.yml
├── order-service-dev.yml
├── order-service-prod.yml
├── payment-service.yml
├── payment-service-dev.yml
├── payment-service-prod.yml
├── inventory-service.yml
└── inventory-service-prod.yml
```

The advantage of this approach is simplicity. No `search-paths` configuration is needed; Config Server can locate files by naming convention directly in the repository. Newcomers can easily tell which file is shared and which is specific to a single application and profile.

For example, `application.yml` holds shared defaults:

```yaml
logging:
  level:
    root: INFO

platform:
  http:
    connect-timeout: 3s
    read-timeout: 10s
```

`application-prod.yml` can adjust selected shared values in production:

```yaml
logging:
  level:
    root: WARN

platform:
  http:
    connect-timeout: 2s
    read-timeout: 8s
```

`order-service.yml` holds order service's own default configuration:

```yaml
orders:
  reservation-timeout: 10s
  max-items-per-request: 100
```

`order-service-prod.yml` can tune limits specifically for production:

```yaml
orders:
  reservation-timeout: 6s
  max-items-per-request: 50
```

You do not need to create a file for every application/profile combination if an application has no custom values to change. Shared files can provide defaults; specific files should only exist when there is an actual difference. This reduces file count and avoids creating many near-duplicate copies.

Once a repository has dozens or hundreds of services, a flat directory can become hard to browse. Long filenames and large file lists also make pull requests harder to follow. At that point, you can switch to a directory-based layout.

## 4. Strategy 2: Organizing Directories by Application

Another way to organize files is to place each application's configuration in its own directory while dedicating a directory to shared configuration:

```text
config-repo/
├── common/
│   ├── application.yml
│   └── application-prod.yml
├── order-service/
│   ├── order-service.yml
│   ├── order-service-dev.yml
│   └── order-service-prod.yml
├── payment-service/
│   ├── payment-service.yml
│   ├── payment-service-staging.yml
│   └── payment-service-prod.yml
└── inventory-service/
    ├── inventory-service.yml
    └── inventory-service-prod.yml
```

Config Server can search across multiple directories using Git `search-paths`. Example Config Server runtime configuration:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          default-label: main
          search-paths:
            - '{application}'
            - common
```

The `{application}` placeholder allows searching the directory whose name matches the application requested by the client. For `order-service`, the server searches the `order-service` directory and the `common` directory. `application-prod.yml` in `common` can provide shared profile-specific values, while `order-service-prod.yml` in the application directory holds the order-service-specific part.

When using `search-paths`, you must check the endpoint response to confirm that the server found the right files and property sources. If the same key appears in both the shared directory and the application directory, do not rely on intuition about directory order to conclude which value wins. Inspect the property source order returned on your exact Spring Cloud Config version and verify with a test key.

Another option is splitting directories by environment, such as `dev/`, `staging/`, `prod/`, and using the `{profile}` placeholder in `search-paths`. This can work well when an operations team manages changes by environment, but it requires careful testing when a client activates multiple profiles or when the file structure includes both shared and application-specific configuration. For a new system, splitting by application usually makes ownership easier to control.

`search-paths` only controls where Config Server looks for files in the repository. It is not an authorization mechanism, does not automatically restrict a client to reading only its namesake directory, and does not replace securing Config Server endpoints.

## 5. Strategy 3: Splitting Multiple Git Repositories by Application Group

When multiple development teams have different release lifecycles, access permissions, or isolation requirements, a single repository may no longer fit. The Config Server Git backend supports configuring multiple repositories and selecting a repository based on an application/profile pattern.

Example repository layout:

```text
configuration-sources/
├── platform-shared-config/
├── orders-config/
├── payments-config/
└── inventory-config/
```

Config Server can declare a default repository and specialized repositories:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: ${DEFAULT_CONFIG_REPO_URI}
          default-label: main
          repos:
            orders:
              pattern: 'order-service/*'
              uri: ${ORDERS_CONFIG_REPO_URI}
            payments:
              pattern: 'payment-service/*'
              uri: ${PAYMENTS_CONFIG_REPO_URI}
            inventory:
              pattern: 'inventory-service/*'
              uri: ${INVENTORY_CONFIG_REPO_URI}
```

Patterns are evaluated against the application/profile requested by the client. For example, `order-service/prod` can be routed to the orders configuration repository. Check pattern syntax and repository selection behavior on the Spring Cloud Config version you are deploying; if patterns overlap, make them explicit and unambiguous.

Each repository can have its own `search-paths`, `default-label`, and access credentials if needed. Splitting repositories helps:

- Assign read and write permissions by owning team.
- Review, release, and roll back one team's configuration independently.
- Reduce blast radius when a team changes configuration.
- Apply separate branch protection rules and approval workflows.

In return, the number of repositories, credentials, pipelines, and synchronization rules increases. If multiple applications still share a baseline set of values, decide clearly how to manage the shared portion: use the default repository, propagate shared config into each repository through a sync pipeline, or use a backend suited to the organization's model. Do not manually copy the same file into multiple places, as the copies will gradually drift apart.

Note: routing to different repositories does not automatically equate to client authorization. Config Server must still authenticate and control which application/profile each identity is allowed to request.

## 6. Understanding the Three Dimensions: Application, Profile, and Label

These three dimensions are related but solve three separate concerns.

| Dimension | Question | Example | Impact on Configuration Lookup |
|---|---|---|---|
| Application | Which service is requesting? | `order-service` | Selects the file group or repository matching the application. |
| Profile | Which mode is the application running in? | `prod` | Selects environment- or profile-specific configuration files. |
| Label | Which configuration version should be read? | `release-2026-11` | Selects the Git backend branch, tag, or commit. |

A client can declare its name and profile:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:${CONFIG_SERVER_URI}"
  cloud:
    config:
      label: release-2026-11
```

The corresponding request takes the form:

```text
GET /order-service/prod/release-2026-11
```

A profile is not a branch name, and a label is not an environment directory name. For example, `prod` selects the production configuration set, whereas `release-2026-11` selects the repository revision containing those files. Using a fixed label such as a tag or commit makes a release reproducible. Using a moving branch means configuration content under the same label can change after every commit.

If a client activates multiple profiles, the request can include a list of profiles. Profile order can affect how property sources are merged. Standardize activation order and inspect the endpoint response rather than assuming profiles are interchangeable in order.

## 7. Designing Shared Configuration and Application-Specific Configuration

A useful rule of thumb is to place shared defaults at the broadest necessary scope, then record only differences at narrower scopes.

For example:

```text
application.yml                  # default timeout and logging
application-prod.yml             # shared logging/timeout for production
order-service.yml                # default policies for order service
order-service-prod.yml           # order service differences in production
payment-service.yml              # default policies for payment service
payment-service-prod.yml         # payment service differences in production
```

When the same key appears in multiple sources, the final value depends on Config Server's and Spring `Environment`'s property source order. Therefore:

- Put only genuinely shared values in `application.yml`.
- Do not place business configuration specific to one service in a shared file just to avoid creating another file.
- Avoid repeating the entire shared file inside each application file; declare only the keys that need adjustment.
- When an environment needs a special value, state it explicitly in the corresponding application-profile file.
- Inspect the returned property sources and bound values in the client after making changes.

Do not use profiles to represent team names or application names. Profiles should express runtime mode (e.g., `prod`), while application names express the service (e.g., `order-service`). Cramming team name, region, tenant, and environment into one long profile string causes combinations to multiply quickly and become hard to control.

## 8. What Should Not Go into a Shared Configuration Repository

Git provides version management and review, but it does not automatically turn a repository into a secure secret store. Do not commit directly:

- Database or message broker passwords.
- API tokens, OAuth client secrets, and access keys.
- Private keys, certificate keystore passwords, and encryption keys.
- Credentials used by Config Server to clone private repositories.
- Authentication credentials used by clients to call Config Server.

Prefer a secret manager or your deployment platform's secret-provisioning mechanism. If using Spring Cloud Config encryption with `{cipher}` values, the decryption key must be provisioned separately to Config Server and kept out of the repository the server distributes. Keep in mind that decrypted values may be returned to clients authorized to request them; therefore, access control on both endpoints and repositories remains critical.

Do not place a secret in a shared `application.yml` assuming only one service needs it. Shared files can be distributed to many clients. If a secret is meant only for `payment-service`, design the provisioning source and access permissions according to that scope.

## 9. Repository Governance Conventions

Good file design must go hand in hand with a clear change process:

1. **Naming conventions**: standardize application names, profiles, file extensions, and key formatting.
2. **Ownership**: identify the team responsible for each application or directory.
3. **Review**: use pull requests and require service owners to approve related changes.
4. **Automated checks**: parse YAML, validate schemas, data types, required keys, filenames, and accidentally committed secrets.
5. **Versioning**: use branches for development, and fixed tags or commits for reproducible releases.
6. **Rollback**: revert commits or switch the label back to a verified good revision.
7. **Traceability**: record the application, profile, label, and configuration commit used for each deployment.

For production, do not let a moving `main` branch be the sole record of an application version's configuration. Your pipeline should record the exact commit or tag for incident investigation and recovery.

## 10. Verifying Config Server Located the Right Files

Config Server exposes endpoints of the form:

```text
GET /{application}/{profile}/{label}
```

For example:

```text
GET https://config.example.internal/order-service/prod/release-2026-11
```

The response contains `Environment` metadata and a list of property sources. When checking, look at:

- Whether `name`, `profiles`, and `label` match the request.
- Whether property sources come from the right files or directories.
- Whether both shared configuration files and application-specific files were found.
- Whether the revision or label matches the release.
- Whether any sensitive keys accidentally appear in the response.

Then inspect the client side to confirm the final values bound by the application. The endpoint output shows which sources the server found; the client's Spring `Environment` can also include local sources, environment variables, JVM properties, or command-line arguments with different precedence.

If the server returns incomplete configuration, investigate in order:

1. Confirm the client's `spring.application.name`.
2. Confirm the profiles actually active, including additionally activated profiles.
3. Confirm the label exists in the selected Git repository.
4. Check whether filenames match the application/profile convention.
5. Check whether `search-paths` and directory placeholders point to the right locations.
6. If using multiple repositories, check whether the pattern selects the right repository.
7. Check Git read permissions and Config Server logs.

Do not edit multiple files at once before identifying which layer caused the error. A controlled single change helps distinguish repository routing bugs, file lookup bugs, and property source precedence bugs.

## 11. Choosing the Right Organization Strategy

| Criterion | Flat Directory | Directory per Application | Multiple Git Repositories |
|---|---|---|---|
| Initial simplicity | High | Medium | Lower |
| Suitable application count | Small to medium | Medium to large | Large, with independent owning teams |
| Extra server configuration | Almost none | `search-paths` | `repos` and patterns |
| Team ownership | Harder as repo grows | Easy to partition reviews | Clearer per repository |
| Independent releases | Follows shared label/branch | Follows shared label/branch | Can be independent per repo |
| Operational overhead | Low | Medium | Higher due to multiple repos and credentials |

There is no single layout that fits every organization. Start with the simplest structure that satisfies your application count, profile count, ownership model, and release requirements. Move to directories or multiple repositories when you hit concrete problems with discoverability, access control, or change lifecycles.

## 12. Hands-On Lab

### Step 1: Create a flat repository

Create `application.yml`, `application-prod.yml`, `order-service.yml`, and `order-service-prod.yml`. Use the same test key with different values to observe which property sources are returned.

**Expected outcome:** identify the naming conventions and the files corresponding to each application/profile.

### Step 2: Switch to per-application directories

Create `common/` and `order-service/` directories. Configure `search-paths` with `{application}` and `common`, then call the endpoint for `order-service/prod/main`.

**Expected outcome:** confirm Config Server locates files across multiple directories and understand the impact of search paths.

### Step 3: Try a different label

Create a second configuration branch or tag, change a value, and call the endpoint with each label.

**Expected outcome:** distinguish labels from profiles and learn how to pin a configuration version.

### Step 4: Try multi-repository routing

Create a separate repository for `order-service`, declare a pattern in `spring.cloud.config.server.git.repos`, then request configuration for order service and for an application without a dedicated pattern.

**Expected outcome:** explain which repository Config Server selects and when it falls back to the default repository.

### Step 5: Check permissions and quality

Test accessing the endpoint with authorized and unauthorized identities. Add YAML/schema checks to pull requests, and scan files to ensure no secrets are included.

**Expected outcome:** understand that file organization must go together with authentication, authorization, reviews, and automated checks.

## 13. Self-Check

1. How do `application-prod.yml` and `order-service-prod.yml` differ in scope?
2. Why must the filename match `spring.application.name`?
3. When should you use a flat repository versus per-application directories?
4. What problem does `search-paths` solve? What problem does it not solve?
5. How does the `{application}` placeholder in `search-paths` help?
6. When should you split into multiple Git repositories by pattern?
7. How do profile and label differ in a configuration request?
8. How can you verify that Config Server chose the right repository, directory, and revision?
9. Why should secrets not be committed to a shared `application.yml`?
10. What information should be recorded to reproduce the configuration of a production release?

Upon completing this lab, learners can design a repository suited to system scale, organize files by application and profile, select labels in a controlled manner, and verify that Config Server distributes the right configuration to each client.
