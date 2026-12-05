# Distinguishing Spring Profiles from Git Branches, Tags, and Commits

When using Spring Cloud Config, a configuration request has three components: application name (`application`), Spring profile (`profile`), and Git label (`label`). Two concepts that are frequently confused are profile and label. **A Spring profile selects a configuration group by environment or runtime capability; a Git label selects the version of the configuration repository.** A profile is not a Git branch, and a Git branch cannot replace a profile.

Understanding this distinction properly allows a service to run in `dev`, `test`, or `prod` on the same configuration revision, while enabling release teams to pick a tested and rollback-capable configuration version.

## 1. The Three Components of a Config Server Query

Config Server exposes an endpoint of the form:

```text
/{application}/{profile}/{label}
```

For example:

```text
GET http://config-server:8888/billing-api/prod/release-2026
```

This request means fetching the configuration for the `billing-api` application, under the `prod` Spring profile, from the `release-2026` Git label.

| Component | Question Answered | Example |
| --- | --- | --- |
| `application` | Which service is this configuration for? | `billing-api` |
| `profile` | Which configuration group does the service run with? | `prod`, `dev`, `test` |
| `label` | Which Git revision should the configuration be read from? | `main`, `release-2026`, commit SHA |

The three components are semantically independent. `billing-api/prod/main` and `billing-api/dev/main` use the same Git branch but fetch configuration for two different profiles. `billing-api/prod/release-2026` and `billing-api/prod/main` use the same profile but can fetch configuration content from two different Git revisions.

## 2. Spring Profiles Select Configuration Groups

A Spring profile is a mechanism in Spring Framework and Spring Boot to activate beans or configuration documents suited to a runtime context. Profile names typically represent environments such as `dev`, `test`, `staging`, `prod`, or a deployment capability such as `cloud` or `local-mock`.

Profiles can be activated in `application.yml`:

```yaml
spring:
  profiles:
    active: prod
```

Or passed when running the application:

```bash
java -jar billing-api.jar --spring.profiles.active=prod
```

When Config Client fetches remote configuration, the list of active profiles is used as the profile parameter of the request. You can separately override the queried profile with `spring.cloud.config.profile` when there is a clear intent.

An application can activate multiple profiles, for example `prod,cloud`. Spring and Config Server combine the corresponding configuration sources; profile order matters when multiple sources declare the same key. Therefore, you should standardize profile ordering across environments and inspect the `Environment` response to see which property sources were loaded.

Profiles can also control beans using `@Profile`:

```java
@Configuration
public class PaymentConfiguration {
    @Bean
    @Profile("dev")
    PaymentGateway fakePaymentGateway() {
        return new FakePaymentGateway();
    }

    @Bean
    @Profile("prod")
    PaymentGateway livePaymentGateway() {
        return new LivePaymentGateway();
    }
}
```

This example shows that a profile is the runtime context of the application. It can select appropriate beans, configuration values, or YAML documents; it does not determine which branch or commit Git is reading.

## 3. Git Branches, Tags, and Commits Select Revisions

A Git label tells Config Server which revision to read the repository at. With a Git backend, a label can usually be a branch name, a tag name, or a commit hash.

A **Branch** is a line of development that can continue receiving commits, for example `main` or `release/2026`. When the branch advances, the same query may return new configuration on a subsequent call. Branches fit continuous development environments, but do not inherently guarantee that every deployment always receives the same content.

A **Tag** is a reference name commonly used to mark a release or tested milestone, for example `config-v2.4.0`. Under good practice, release tags are protected and do not move. However, Git allows administrators to modify tags; immutability must be enforced through repository policies and access permissions.

A **Commit** is a specific revision, identified by a hash. Using a commit SHA ensures the query points to the exact recorded content, even as branches continue to change. This is the right choice when you need to reproduce a deployment precisely or investigate an incident.

| Git label | Changes when new commits are pushed to the branch? | Use case |
| --- | --- | --- |
| `main` (branch) | Yes | Continuous development, integration environments |
| `release/2026` (branch) | Yes, when the branch receives commits | Testing and release preparation |
| `config-v2.4.0` (tag) | Not by convention; requires tag protection | Marking the configuration of a release |
| `a1b2c3d4...` (commit) | No, a commit is an already-created revision | Reproducing or rolling back to an exact snapshot |

Config Server can use a default label configured on the server if the client does not send a label. With a Git backend, the `spring.cloud.config.server.git.default-label` property specifies the default label in versions that support this property. Production systems should declare the label explicitly to avoid depending on defaults that may differ across environments or upgrades.

## 4. Repository Structure Combining Application and Profile

A repository can hold shared configuration, application-specific configuration, and profile-specific configuration within the same Git revision:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── application-dev.yml
├── billing-api.yml
├── billing-api-prod.yml
├── billing-api-dev.yml
├── inventory-api.yml
└── inventory-api-prod.yml
```

- `application.yml`: default values shared across applications.
- `application-prod.yml`: shared values for the `prod` profile.
- `billing-api.yml`: configuration specific to `billing-api`.
- `billing-api-prod.yml`: configuration specific to `billing-api` when running with the `prod` profile.
- `inventory-api-prod.yml`: configuration specific to `inventory-api` in the `prod` profile.

For example, `application-prod.yml` can set default log levels and shared observability endpoints; `billing-api-prod.yml` sets connection pools or timeouts specific to the billing service. This organization lets multiple applications share a single Git label while still having configuration tailored per application and profile.

When switching from the `main` label to the `config-v2.4.0` tag, Config Server reads the same files following the structure above at the selected revision. The `prod` profile keeps the exact same meaning; the label only changes the content version of those files.

## 5. Declaring Profile and Label in Config Client

Example Config Client using Spring Boot Config Data import:

```yaml
spring:
  application:
    name: billing-api
  profiles:
    active: prod
  cloud:
    config:
      label: config-v2.4.0
  config:
    import: "configserver:http://config-server:8888"
```

In this configuration:

- `spring.application.name` selects `billing-api`.
- `spring.profiles.active` selects the `prod` profile.
- `spring.cloud.config.label` selects the `config-v2.4.0` Git label.
- `spring.config.import` specifies the Config Server that the client needs to contact.

If remote configuration is optional, you can use `optional:configserver:...` in `spring.config.import`. When remote configuration is a mandatory requirement for the application to operate, leave the import mandatory so connection errors or missing configuration are detected immediately at startup.

You can set the label using an environment variable in a container:

```bash
SPRING_CLOUD_CONFIG_LABEL=config-v2.4.0
```

For reproducible deployments, the pipeline should pass the label from the release metadata. Individual machines should not select `main` or a personal branch on their own because results can vary over time.

## 6. Example: Same Profile, Different Git Labels

Suppose `billing-api` runs with the `prod` profile. The development team has tested configuration on the `release/2026` branch, and then created the `config-v2.4.0` tag at the approved commit.

| Query | Expected Result |
| --- | --- |
| `/billing-api/prod/release%2F2026` | Production configuration at the current state of the `release/2026` branch |
| `/billing-api/prod/config-v2.4.0` | Production configuration at the `config-v2.4.0` release tag |
| `/billing-api/prod/a1b2c3d4...` | Production configuration at a specific commit |

All of the requests above use the `prod` profile; only the Git revision changes. If the `release/2026` branch receives a new commit, the next query may receive new configuration. A tag or commit still points to the old revision, provided the tag is protected and the commit remains in the repository.

## 7. Example: Same Git Label, Different Profiles

Suppose Config Server reads the `config-v2.4.0` Git label. Two applications can query:

```text
/billing-api/dev/config-v2.4.0
/billing-api/prod/config-v2.4.0
```

Both pull data from the same Git revision. The first request retrieves sources matching the `dev` profile, while the second retrieves sources matching the `prod` profile. For instance, at that same revision, `billing-api-prod.yml` contains production endpoints and timeouts, whereas `billing-api-dev.yml` contains mock service endpoints and more verbose logging levels.

This also shows there is no need to create a separate Git branch for each environment. You can manage environment differences using profiles and profile-specific files, and then use a label to pin the revision of the entire repository.

## 8. Selection Rules for Development and Release

A practical way to organize this is:

1. Use profiles to represent environments or behavioral groups of an application, such as `dev`, `test`, `prod`.
2. Use branches to develop and integrate configuration changes within a workflow stream.
3. Use protected tags or commit SHAs to pin configuration for releases that need reproducibility.
4. Keep configuration files for multiple applications in the same repository when they need to be reviewed and released together; split repositories when access boundaries or change lifecycles differ.
5. Record both the profile and the actual Git revision during deployment so you know which configuration an instance received.

Do not name a profile `release-2026` just to represent a configuration version; likewise, do not create a `prod` branch and treat it as a Spring profile. Both approaches confuse runtime context with version history, making testing, tracing, and rollback harder.

## 9. Inspecting the Configuration Returned by Config Server

You can call the endpoint directly to verify the triplet was processed properly:

```bash
curl -i "http://localhost:8888/billing-api/prod/config-v2.4.0"
```

Inspect the `name`, `profiles`, `label`, `version`, and `propertySources` fields in the JSON response. `profiles` shows the requested profiles; `label` and `version` help identify the Git revision the server read; `propertySources` shows the combined configuration files. If a label contains `/`, you must encode the separator in the URL according to the rules of the endpoint and proxy in use, or choose label names without `/` to simplify operations.

When the final value in the application is not as expected, check two separate layers:

- Did Config Server return the right application, profile, label, and property sources?
- After the client loaded the response, which property source has the highest precedence in Spring `Environment`?

A correct query does not guarantee every value in the application comes from Git; environment variables, command-line arguments, and other sources can override them. Relaxed binding only maps property name formats; it does not determine the Git revision or source precedence order.

## 10. Rolling Back and Reproducing Configuration

When a configuration change causes an issue, the label determines how to roll back:

- If using a branch, you can revert the faulty commit or switch the client back to a tested tag/commit.
- If using a release tag, redeploy the application with the previous tag while keeping the intended active profile.
- If an exact investigation is needed, use the recorded commit SHA to re-query the exact same snapshot.

After changing the label, running clients do not automatically update their configuration just because Git has a new revision. You need to redeploy, refresh, or broadcast an event via Spring Cloud Bus depending on the architecture and application setup. Define the update mechanism clearly, verify which beans support refresh, and prepare a path back to a stable revision.

For each release, record at minimum: application name, profile list, Config Server label, actual Git revision, application version, and deployment timestamp. Do not write secrets into metadata or logs. This information forms a clear enough audit trail for the team to know which context an instance ran with and which revision its configuration came from.

When distinguishing clearly between profiles and Git labels, teams can manage runtime environments and configuration lifecycles independently. Profiles help select environment-appropriate behavior; branches, tags, and commits help control the configuration version distributed. Combining both creates a deployment workflow that is easier to test, trace, and roll back.
