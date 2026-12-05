# The Application, Profile, and Label Triad in Configuration Queries

Spring Cloud Config Client fetches configuration from Config Server with a request specifying three pieces of information: **application**, **profile**, and **label**. These three components tell Config Server which application to configure, for which environment, and at which version of the configuration repository. When this triad is organized properly, multiple Spring Boot applications can share a single Git repository while still receiving configuration tailored to each service, environment, and release.

## 1. Structure of a Config Server Query

Config Server exposes a REST endpoint with the pattern:

```text
/{application}/{profile}/{label}
```

For example:

```text
GET http://config-server:8888/billing-api/prod/release-2026
```

This query requests configuration for the `billing-api` application, `prod` profile, at label `release-2026`. The endpoint returns an `Environment` object containing metadata and a list of `propertySources` that the client can load into the Spring `Environment`.

| Component | Meaning | Config Client Property |
| --- | --- | --- |
| `application` | Name of the application or configuration group to fetch | `spring.application.name`; can be overridden with `spring.cloud.config.name` |
| `profile` | Active environment or set of profiles | `spring.profiles.active`; can be overridden with `spring.cloud.config.profile` |
| `label` | Branch, tag, or commit in the configuration repository | `spring.cloud.config.label` |

If no separate name is specified for Config Client, `spring.application.name` is used as the application name in the query. If no active profile is set, the client typically queries the `default` profile. When no label is specified, Config Server uses the default label configured on the server. Do not rely on implicit defaults across environments; explicitly declare the triad when exact reproducibility of a release's configuration is required.

## 2. Application: Selecting Configuration by Service

`application` identifies the application receiving configuration. The common value is `spring.application.name` in each service:

```yaml
spring:
  application:
    name: billing-api
```

With this name, Config Client requests the shared files and the files belonging to `billing-api`. Another service, such as `inventory-api`, sends a different application name and receives its corresponding configuration.

You can set a separate query name using `spring.cloud.config.name`. This property is useful when a process needs to fetch configuration under a different name than the application name displayed in the system. Only use this intentionally, as a mismatch between the query name and filenames in Git is a common reason an application receives incomplete configuration.

For example, consider a repository structure:

```text
config-repo/
├── application.yml
├── billing-api.yml
├── inventory-api.yml
└── reporting-api.yml
```

`application.yml` provides values shared across applications. `billing-api.yml`, `inventory-api.yml`, and `reporting-api.yml` hold configuration specific to each service. Thus, properties such as shared service URLs or default log levels can be managed centrally, while service-specific connection settings remain in each application's file.

## 3. Profile: Selecting Configuration by Environment

`profile` represents the configuration group the application activates, usually corresponding to an environment such as `dev`, `test`, `staging`, or `prod`. The client gets the list of active profiles from `spring.profiles.active`, unless overridden by `spring.cloud.config.profile`.

For example, configuration for `billing-api` can be organized as follows:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── billing-api.yml
└── billing-api-prod.yml
```

- `application.yml`: values shared across all applications and profiles.
- `application-prod.yml`: values shared when applications run with the `prod` profile.
- `billing-api.yml`: values specific to `billing-api`.
- `billing-api-prod.yml`: values specific to `billing-api` in the `prod` profile.

For instance, `billing-api-prod.yml` can configure a larger connection pool size than the default, while `application-prod.yml` sets a common log level for production services. Separating by profile lets the same application use environment-appropriate configuration without maintaining multiple copies of source code.

A client can send multiple comma-separated profiles, such as `prod,cloud`. Config Server merges the corresponding configuration sources. Profile order matters when multiple profiles declare the same key; a profile evaluated later can override a value from an earlier profile. Check the order of `propertySources` in the response to confirm the behavior on the running Spring Cloud Config version.

Do not use profiles to represent every difference between customers or individual instances. Profiles should describe configuration groups with stable semantics, such as a runtime environment or a deployment capability. Per-service differences belong in application files, whereas per-instance values are usually better suited for environment variables or a secret store.

## 4. Label: Selecting the Configuration Repository Version

`label` specifies the version that Config Server reads from the Git backend. A label can be:

- A branch name, such as `main` or `release/2026`.
- A tag name, such as `billing-v2.4.0`.
- A commit hash, used to point to a specific revision.

For example, `release-2026` can be a branch or tag containing tested configuration for a release. The client sets:

```yaml
spring:
  cloud:
    config:
      label: release-2026
```

If no label is sent, Config Server uses the server-configured default label, for example via `spring.cloud.config.server.git.default-label`. Default values can vary by version and deployment setup. Therefore, production systems should specify an explicit label and ensure that label exists in the repository.

Git branches can change as new commits arrive. If multiple services read an active development branch, they may receive different configuration revisions at different times. Immutable tags or commit IDs tie an application release to a traceable and reproducible configuration revision. When using tags, enforce tag protection rules to prevent accidental movement or overwriting.

## 5. Declaring the Triad on Config Client

In Spring Boot using Config Data import, the client can declare the application name, profile, and label in its startup configuration:

```yaml
spring:
  application:
    name: billing-api
  profiles:
    active: prod,cloud
  cloud:
    config:
      label: release-2026
  config:
    import: "optional:configserver:http://config-server:8888"
```

In this example, Config Client sends `billing-api` as the application, `prod,cloud` as the profiles, and `release-2026` as the label. You can separately specify `spring.cloud.config.name` or `spring.cloud.config.profile` if you need to override the application name or profile list used for the Config Server query.

The `optional:` prefix allows the application to continue starting when Config Server is unreachable or does not provide configuration. This is appropriate when remote configuration is optional. If the application requires centralized configuration to operate safely, omit `optional:` so configuration loading failures are caught immediately at startup.

Do not confuse these three query parameters with property override sources. Application, profile, and label determine **which configuration set is fetched**. Once the response is loaded, Spring Boot still merges property sources according to `Environment` precedence rules. Thus, a value being in Git does not automatically mean it always wins over environment variables or local configuration.

## 6. Inspecting Responses and Verifying Queries

You can call the endpoint directly to inspect which configuration Config Server returns:

```bash
curl -i "http://localhost:8888/billing-api/prod,cloud/release-2026"
```

The JSON response has the following general structure:

```json
{
  "name": "billing-api",
  "profiles": ["prod", "cloud"],
  "label": "release-2026",
  "version": "a1b2c3d4",
  "propertySources": [
    {
      "name": ".../billing-api-prod.yml",
      "source": {
        "acme.billing.connect-timeout": "4s"
      }
    },
    {
      "name": ".../application.yml",
      "source": {
        "acme.billing.connect-timeout": "2s"
      }
    }
  ]
}
```

This is an illustrative structure example; actual property source names and ordering depend on the backend, version, and Config Server configuration. Read `name`, `profiles`, `label`, and `version` to verify the server processed the right triad. Then inspect each entry in `propertySources` to see where keys are declared and which source has higher precedence. When two sources declare the same key, the order in the response explains which value is selected.

Common symptoms:

| Symptom | What to Check |
| --- | --- |
| Application configuration not found | `spring.application.name`, `spring.cloud.config.name`, and filenames in the repository |
| Values from another environment received | `spring.profiles.active` and `spring.cloud.config.profile` |
| Stale configuration or missing new keys received | `spring.cloud.config.label`, Git revision, and repository update time |
| Unexpected value even though response contains key | Order of `propertySources` and other configuration sources in the client `Environment` |
| Client cannot load configuration | Config Server URL, authentication, repository read permissions, and whether the label exists |

## 7. Managing the Triad in a Multi-Service System

In a multi-application system, standardize naming conventions to reduce operational errors:

1. Use a stable `spring.application.name` for each service and match Git filenames to that name.
2. Standardize the profile list across deployment environments; avoid creating many similar profiles without clear responsibility boundaries.
3. Choose labels according to release policy. Branches can be used for continuous development, and tags or specific commits for releases requiring reproducibility.
4. Record application, profile, label, and Git revision in startup logs or deployment metadata to support traceability.
5. Test each service's query with the exact profile and label before rollout.

The Git repository should be protected with least-privilege access and a change review workflow. Do not store plaintext passwords, tokens, or private keys in configuration files. If secrets must be distributed, use Config Server's encryption mechanism or integrate an appropriate secret manager; protect connections to Config Server with TLS and authentication.

Changing a file in Git does not automatically update the `Environment` of running client processes. Applications must reload configuration via the deployed mechanism, such as restart, refresh endpoint, or broadcasting events through Spring Cloud Bus. When rolling out a new configuration, clearly specify the label clients should read, the refresh timing, and how to revert to the previous revision if errors occur.

## 8. Pre-Release Verification Checklist

Before deploying a service, verify in sequence:

1. Confirm `spring.application.name` matches the application name in the repository.
2. Confirm the active profile matches the target environment and is not unexpectedly overridden by `spring.cloud.config.profile`.
3. Confirm the label is an existing branch, tag, or commit containing the reviewed changes.
4. Call `/{application}/{profile}/{label}` to inspect metadata and property sources.
5. Verify critical keys, default values, override sources, and that secrets are protected.
6. Confirm the refresh or restart plan so clients pick up the new revision.

When application, profile, and label are managed consistently, Config Server can serve shared configuration across multiple services while preserving differences by environment and release version. This triad also provides a clear audit trail explaining why an application received a specific configuration set at a given point in time.
