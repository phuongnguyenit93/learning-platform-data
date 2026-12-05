# Separating Deployment Environments from Source Code Branching Strategies

When multiple Spring Boot applications use Spring Cloud Config, two questions often arise at the same time: which configuration set is an application running with, and which version in Git did that configuration set come from? Spring Cloud Config answers these two questions using two separate pieces of information: **profile** selects the configuration variant by environment or runtime purpose; **label** selects the revision of the configuration repository, typically a branch, tag, or commit.

Separating these two concepts allows the exact same application build to run in dev, staging, and production with appropriate configuration, while enabling teams to release and roll back configuration along Git history. A profile is not a branch name; a label is not an environment name either. They work together to determine the exact set of property sources returned by Config Server.

## 1. Distinguishing Profile and Label

| Aspect | Profile | Label |
| --- | --- | --- |
| Answers the question | Which environment or mode should the application be configured for? | Which version of the repository should configuration be read from? |
| Examples | `dev`, `staging`, `prod`, `test` | `main`, `release-2026.11`, a tag, or a commit SHA |
| Where declared | `spring.profiles.active` or equivalent profile activation mechanism | `spring.cloud.config.label` on Config Client; `default-label` on Config Server |
| Effect | Selects shared and application-specific files with profile suffixes | Selects the branch, tag, or Git revision the server reads |
| When it changes | When deploying the same application into another environment/mode | When upgrading, pinning, or rolling back a configuration version |

For example, an instance of `orders-service` can request:

- Application: `orders-service`
- Profile: `prod`
- Label: `release-2026.11`

This means Config Server searches for configuration for the `orders-service` application, applies files matching the `prod` profile, at the `release-2026.11` revision of the Git repository.

The result can be represented by the tuple:

```text
(application, profile, label)
(orders-service, prod, release-2026.11)
```

If the profile changes to `staging`, the server selects the staging configuration variant within the same revision. If the label changes to another commit, the server reads a different repository version while still being able to use the `prod` profile.

## 2. Organizing the Repository by Profile

A common approach is to keep configuration for all environments on the same branch, using filenames to express scope. For example:

```text
config-repo/
├── application.yml
├── application-dev.yml
├── application-staging.yml
├── application-prod.yml
├── orders-service.yml
├── orders-service-dev.yml
├── orders-service-prod.yml
├── payment-service.yml
└── payment-service-prod.yml
```

The files play the following roles:

- `application.yml`: shared properties across applications, independent of profile.
- `application-prod.yml`: shared properties when applications run with the `prod` profile.
- `orders-service.yml`: default configuration specific to the orders application.
- `orders-service-prod.yml`: configuration specific to `orders-service` when running with the `prod` profile.
- `payment-service-prod.yml`: configuration specific to `payment-service` under the `prod` profile.

For example, `application.yml` holds safe default values:

```yaml
platform:
  connect-timeout: 2s
  observability:
    metrics-enabled: true
```

`application-dev.yml` adjusts some values for the development environment:

```yaml
platform:
  observability:
    metrics-enabled: true

feature:
  mock-payment-provider: true
```

`application-prod.yml` enables production policy:

```yaml
platform:
  observability:
    metrics-enabled: true

feature:
  mock-payment-provider: false
```

Application-specific configuration can live in `orders-service.yml`:

```yaml
orders:
  retry:
    max-attempts: 2
  http:
    read-timeout: 5s
```

And `orders-service-prod.yml`:

```yaml
orders:
  retry:
    max-attempts: 4
  http:
    read-timeout: 10s
```

This naming convention expresses two independent axes: application scope (`application` or service name) and profile. Operations teams can glance at a file to tell whether a property applies to all services or only one service in a specific environment.

Do not create separate files for every combination if the contents do not differ. Start from shared configuration, then override only the values that truly need to differ. This reduces duplication and makes changes easier to review.

## 3. Activating Profiles on Config Client

Profile is client application information. With Config Data imports in modern Spring Boot, a profile can be declared in `application.yml`:

```yaml
spring:
  application:
    name: orders-service
  profiles:
    active: dev
  config:
    import: "configserver:http://config-server:8888"
```

When running in staging, the same image can receive an environment variable:

```bash
SPRING_PROFILES_ACTIVE=staging
```

For production:

```bash
SPRING_PROFILES_ACTIVE=prod
```

Configuring via environment variables typically fits containers or deployment platforms because you do not need to package a different artifact for each environment. Ensure the profile is determined early enough for Config Client to send the right request when loading remote configuration.

You can declare multiple active profiles, such as `prod,observability`. The application then receives configuration files corresponding to both profiles. Profile order can affect the final value if multiple profiles define the same key; a profile processed later can override an earlier profile under Spring Boot rules. Limit the number of combined profiles and inspect Config Server's response when multiple profiles are used together.

Spring Boot also supports profile groups to bundle smaller profiles into an operationally convenient group. For example:

```yaml
spring:
  profiles:
    group:
      production:
        - prod
        - observability
        - messaging
```

When `production` is activated, its member profiles are activated as well. This lets an environment toggle related configuration groups consistently. Name groups to reflect clear intent and avoid letting a group pull in unintended experimental settings.

Note: `spring.profiles.active` and `spring.profiles.default` are properties used to determine profiles and should not be placed inside configuration documents activated only after profiles have been selected. Declare them in a profile-independent configuration source, or pass them from the deployment environment.

## 4. Labels Select the Git Version

A label is the revision name Config Server uses to read the repository. With a Git backend, a label is typically:

- A branch name, such as `main` or `release/2026.11`.
- A tag name, such as `config-v2.4.0`.
- A commit SHA to pin to a specific revision.

Config Server can declare a default label:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
```

Config Client can select a label with:

```yaml
spring:
  cloud:
    config:
      label: config-v2.4.0
```

Or pass it via an environment variable:

```bash
SPRING_CLOUD_CONFIG_LABEL=config-v2.4.0
```

Clients can directly query the Config Server endpoint in the form:

```text
/{application}/{profile}/{label}
```

For example:

```bash
curl http://localhost:8888/orders-service/prod/config-v2.4.0
```

The Environment response displays the application, profiles, label, and returned property sources. Depending on the backend and configuration, the response may include the Git revision. This serves as evidence confirming the server read the intended repository version.

A branch can continue receiving new commits, so the same `main` label at two points in time can return different contents. A released tag or commit SHA pins contents far more precisely. For production environments, record the actual label or commit used by each deployment to support tracing and rollback.

If the label is a branch containing a slash, such as `release/2026.11`, pay attention to how the label is represented in URL paths. Spring Cloud Config supports encoding slashes as `(_)` in paths, for example:

```text
/orders-service/prod/release(_)2026.11
```

When configuring via the client property, still use the real branch label name. The URL representation is only meant to prevent `/` from being parsed as a path separator. Test the endpoint against the running Spring Cloud Config version when using labels with special characters.

## 5. Profiles and Labels Working Together in a Deployment

Profile and label are sent together to determine the configuration set. The following table illustrates a deployment policy:

| Application | Environment | Profile | Label |
| --- | --- | --- | --- |
| `orders-service` | Development | `dev` | `main` |
| `orders-service` | Integration testing | `staging` | `config-v2.4.0-rc1` |
| `orders-service` | Production | `prod` | `config-v2.4.0` |
| `payment-service` | Production | `prod` | `config-v2.4.0` |

Two applications can use the same label yet still receive distinct configurations because their application names differ. An application can also use the same `prod` profile across many releases, while its label changes as the configuration version is upgraded.

For the staging environment, the team can test a candidate label first. Once the configuration is verified, create a release tag and deploy production with that tag. This lets you control the exact revision without creating a branch named `prod` just to represent the environment.

For example, a deployment manifest can pass each piece of information independently:

```yaml
env:
  - name: SPRING_APPLICATION_NAME
    value: orders-service
  - name: SPRING_PROFILES_ACTIVE
    value: prod
  - name: SPRING_CLOUD_CONFIG_LABEL
    value: config-v2.4.0
  - name: SPRING_CONFIG_IMPORT
    value: configserver:http://config-server:8888
```

A single built and tested application image can be promoted through dev, staging, and production. The deployment environment determines the profile; the configuration release pipeline determines the label. This reduces drift caused by per-environment builds and creates a clear configuration history.

## 6. Precedence Order When Multiple Files Declare the Same Key

A key can appear in multiple files. Config Server constructs property sources based on application and profile; source ordering decides which value takes precedence. Under the standard organization, specificity increases from shared configuration to application- and profile-specific configuration:

1. `application.yml`: shared default configuration.
2. `application-{profile}.yml`: shared configuration for a profile.
3. `{application}.yml`: default configuration specific to an application.
4. `{application}-{profile}.yml`: configuration specific to an application and profile.

For example, the same key `orders.http.read-timeout` may be declared in shared configuration and in application-specific configuration. More specific files usually take precedence. With multiple active profiles, multiple profile-specific property sources can participate simultaneously.

This is the order on the Config Server side when constructing the Environment from the repository. Next, Config Client merges remote property sources with other sources such as local config, environment variables, system properties, and command-line arguments. Therefore, the final value injected into a bean may differ from the value you see in a specific Git file.

To diagnose, query the endpoint with the exact application/profile/label and inspect the ordered `propertySources` list. On the client, use Actuator `env` or `configprops` in a secured environment to determine the effective value and its origin. Do not expose these diagnostic endpoints to the internet or allow them to display secrets.

## 7. Why You Should Not Equate Profiles with Branches

An approach sometimes adopted is creating `dev`, `staging`, and `prod` branches and treating each branch as an environment. That can work, but it mixes two categories of decisions:

- A profile describes the configuration variant an application needs at runtime.
- A branch manages change history and collaboration workflows on source code or configuration repositories.

If each environment has its own branch, a shared change may have to be merged across multiple branches. Branches easily drift apart, accumulate merge conflicts, and make it hard to tell why a production value differs from staging. New configuration can also land on one branch and be forgotten when merging to another.

A strategy that is usually easier to manage is:

- Maintain one primary integration branch for the configuration repository.
- Use profile-specific files to represent environment differences.
- Review changes via pull requests.
- Create a tag or record a commit when releasing a configuration set.
- Pass the approved label into deployment manifests.
- Use separate long-lived branches only when genuinely required to maintain an older release stream or legacy application version.

A branch-per-environment setup can still be an intentional choice if organizational processes require separate approval flows or write permissions. However, it requires rules for synchronizing changes, designated merge owners, and a way to identify running revisions. Do not use a branch merely to name an environment; profiles already serve that role.

## 8. A Traceable Configuration Release Workflow

A straightforward workflow can be divided into steps:

1. **Create change**: edit shared files or profile-specific files on a working branch.
2. **Review**: check blast radius, default values, secrets, and application compatibility.
3. **Test**: deploy to dev or staging with the matching profile and candidate label.
4. **Approve**: verify behavior, logs, metrics, and dependencies when the application loads the configuration.
5. **Version**: create a tag or record an immutable commit for the approved configuration set.
6. **Promote**: update the label in the production deployment manifest, keeping the same application artifact if no rebuild is needed.
7. **Monitor**: record the revision returned by Config Server and verify each instance loaded the right configuration.
8. **Rollback**: switch the deployment back to the previous tag or commit and trigger the corresponding refresh/rollout procedure.

For example, a pipeline can use:

```text
dev       -> profile=dev       label=main
staging   -> profile=staging   label=config-v2.4.0-rc1
production-> profile=prod      label=config-v2.4.0
```

The candidate label and release label can point to identical content at promotion time, but the release tag must be protected so it cannot be moved to another commit. If using commit SHAs, the pipeline can write the SHA directly into deployment metadata.

## 9. Common Errors When Combining Profiles and Labels

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Client receives dev configuration in production | Wrong `SPRING_PROFILES_ACTIVE` or default profile activated | Check container environment and Environment response |
| Server returns configuration from unexpected branch | Client omitted label and server used `default-label` | Check `spring.cloud.config.label` and `default-label` |
| New tag does not appear | Tag does not exist in the repository the server reads or client still requests old label | Check Git refs and Config Server endpoint |
| A property is unexpectedly overridden | Multiple files or property sources declare the key | Check `propertySources` order and client-side sources |
| Two applications receive the same specific value | Filename does not match `spring.application.name` or file was placed at application scope | Check application name and corresponding endpoint |
| Combined profiles yield unpredictable results | Multiple profiles define the key or active profile order differs from expectations | Trim unnecessary profiles and inspect the response |
| Cannot reproduce an older deployment's configuration | Used a continuously moving branch without recording commit/revision | Record the tag or commit used at release time |
| Label with a slash cannot be accessed | `/` is parsed as a path separator | Use Config Server's URL label encoding convention |

When an incident occurs, record all three values for the instance: application, profile, and label. Then query Config Server with that exact combination, compare the revision and property sources, and inspect `Environment` on the client. This trace isolates whether the fault lies in profile selection, Git revision selection, or post-load precedence.

## 10. Security and Change Governance per Environment

Profiles and labels select configuration, but they do not replace security controls. Do not store passwords, tokens, private keys, or sensitive certificates in plaintext inside profile files. Use a secret manager or appropriate encryption mechanism; control repository read permissions, tag creation permissions, and deployment manifest edit permissions.

Production should use immutable or protected labels, reviewed before release. Do not allow deployment workflows to automatically point production at a continuously changing branch without revision controls. Record approver, commit, tag, profile, and applied timestamp to support audits and rollbacks.

When a profile change affects retries, timeouts, connection pools, or feature flags, assess load impact and application behavior. Updating a label or commit in Git does not automatically push new values to running instances. Combine it with refresh, Spring Cloud Bus, or a controlled rollout per operational procedures. After refreshing, verify each instance is using the expected revision.

## 11. Practical Selection Principles

- Use profiles to represent environments or runtime modes, such as `dev`, `staging`, `prod`.
- Use labels to specify Git revisions, such as an integration branch, release tag, or commit SHA.
- Keep shared configuration in `application.yml`, overriding in profile or application files only when genuinely needed.
- Reuse the same application artifact across environments whenever possible; pass profile and label from the deployment pipeline.
- Pin production to an approved revision and record the actual revision loaded by each instance.
- Maintain separate branches per environment only for clear release governance reasons and with explicit synchronization procedures.
- Inspect both property sources from Config Server and client-side sources to understand the final effective value.
- Integrate reviews, testing, secret protection, refreshes, and rollbacks into the configuration change workflow.

When decoupling profiles from labels, development teams can switch runtime environments without changing branching strategies, and upgrade or roll back configuration versions without renaming environments. Profile determines which configuration variant is used; label determines which Git version supplies that variant. The two choices are independent yet combine with the application name so Config Server returns the exact right configuration set for each application.
