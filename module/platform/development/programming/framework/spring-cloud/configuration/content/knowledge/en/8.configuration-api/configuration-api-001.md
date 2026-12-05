# Querying the Environment via /{application}/{profile}/{label}

Spring Cloud Config Server exposes configuration over a REST API. When you need to inspect the configuration set that a service will receive, you can send a request specifying three pieces of information: the application name, profile, and label. The main endpoint has the form `/{application}/{profile}[/{label}]` and returns an Environment object containing the list of `propertySources` aggregated by the Config Server from the configuration backend, typically Git.

For example, the `catalog-service` service running with the `prod` profile and using the `release-2026-11` revision can be queried at `/catalog-service/prod/release-2026-11`. The response indicates which sources the Config Server found, which source contains the required property, and which revision was returned by the backend. This is a useful way to verify configuration before starting the client or to investigate discrepancies between environments.

## Learning Objectives

After this lesson, you will be able to:

- Explain the structure of the `/{application}/{profile}/{label}` endpoint.
- Send Environment API requests for an application with a single profile or multiple profiles.
- Read the `name`, `profiles`, `label`, `version`, `state`, and `propertySources` fields in the response.
- Distinguish between the Environment returned by the Config Server and the final Environment inside the Config Client.
- Query configuration by label and in JSON, YAML, or properties formats.
- Diagnose missing configuration, wrong profiles, wrong labels, and API access errors.
- Secure the endpoint because the response can contain sensitive configuration information.

## 1. Environment Endpoint Structure

The main endpoint of Spring Cloud Config Server has the form:

```text
/{application}/{profile}[/{label}]
```

The three parts have the following meanings:

| Component | Role | Example |
|---|---|---|
| `application` | Name of the application whose configuration to retrieve | `catalog-service` |
| `profile` | One or more profiles to apply | `prod` or `prod,observability` |
| `label` | Branch, tag, or revision of the configuration backend | `release-2026-11` |

For example, with Config Server running at `localhost:8888`:

```text
GET http://localhost:8888/catalog-service/prod/release-2026-11
```

If the label is omitted, Config Server uses the default label configured on the server. The default value depends on the backend and deployment configuration; do not assume every server uses `main` or `master`.

`application` typically corresponds to the Config Client's `spring.application.name`. `profile` is typically taken from Spring Boot's active profiles. `label` selects the version of the configuration repository. When these three values match the repository structure, Config Server can aggregate shared configuration and application-specific configuration.

## 2. Querying an Application with a Single Profile

Suppose the configuration Git repository contains the following files:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── catalog-service.yml
└── catalog-service-prod.yml
```

We want to view the production configuration of `catalog-service` on the `release-2026-11` label:

```bash
curl -H "Accept: application/json" \
  http://localhost:8888/catalog-service/prod/release-2026-11
```

This request explicitly specifies the application, profile, and label. Config Server uses them to locate matching sources in the backend, then returns an Environment. If no label is specified:

```bash
curl -H "Accept: application/json" \
  http://localhost:8888/catalog-service/prod
```

the server selects the default label. When you need to reproduce a release accurately, pass an immutable label such as a tag or commit rather than relying on a default branch that can change over time.

## 3. Reading the Environment Response Structure

A JSON response typically has the following general structure:

```json
{
  "name": "catalog-service",
  "profiles": ["prod"],
  "label": "release-2026-11",
  "version": "a1b2c3d4e5f6",
  "state": null,
  "propertySources": [
    {
      "name": "https://git.example/config-repo/catalog-service-prod.yml",
      "source": {
        "catalog.search.base-url": "https://search.prod.internal",
        "catalog.search.connect-timeout": "2s"
      }
    },
    {
      "name": "https://git.example/config-repo/application.yml",
      "source": {
        "catalog.search.enabled": true,
        "catalog.cache.ttl": "60s"
      }
    }
  ]
}
```

This is an illustrative example; the source names, values, order, and optional fields in an actual response depend on the backend, version, and server configuration.

| Field | Meaning |
|---|---|
| `name` | Application name processed by the Config Server. |
| `profiles` | List of profiles used to build the Environment. |
| `label` | Label used to query the backend; may be empty or `null` depending on configuration. |
| `version` | Version information from the backend, typically the commit ID with a Git backend. |
| `state` | State information provided by the backend; may be `null`. |
| `propertySources` | List of aggregated configuration sources. |

Each element of `propertySources` typically has:

- `name`: the source name or location, useful for knowing which file or backend the value came from.
- `source`: a map of configuration keys and values provided by the source.

For example, the key `catalog.search.base-url` is inside `source` of `catalog-service-prod.yml`. The sources are ordered by precedence: the source at the top of the list has the highest priority. When a key appears in multiple sources, read the actual order in the response instead of merely finding the key somewhere in the JSON.

## 4. Querying Multiple Profiles

The `profile` segment can contain multiple profiles, separated by commas:

```bash
curl -H "Accept: application/json" \
  http://localhost:8888/catalog-service/prod,observability/release-2026-11
```

Config Server aggregates configuration for `prod` and `observability` along with shared configuration, if the corresponding sources exist. In the response, the `profiles` field indicates the list of profiles that were processed.

This is useful when an application needs multiple layers of configuration, such as `prod` for production endpoints and resources, and `observability` for logging, metrics, or tracing. However, if multiple profiles define the same key, the aggregation order can change the final value. Inspect `propertySources` to see which source comes first and which comes later.

Profile groups are a Spring Boot Client concept. When the client activates a group, its member profiles are resolved according to the application configuration. When you need to verify the actual request, check the profile list in the response and the Config Client logs. Do not infer from a group name that Config Server received every member accurately without checking.

## 5. Labels Select the Configuration Revision

A label typically represents a branch, tag, or commit in a Git backend. For example:

```text
/catalog-service/prod/main
/catalog-service/prod/release-2026-11
/catalog-service/prod/a1b2c3d4e5f6
```

The labels above can return different values even when the application and profile are identical. The `main` branch typically changes with new commits; release tags or commit IDs help identify a more stable configuration set.

Config Server can be configured with a default label using a server-side property, such as `spring.cloud.config.server.git.default-label`. The client can select a label using `spring.cloud.config.label`:

```yaml
spring:
  application:
    name: catalog-service
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: release-2026-11
```

With the REST API, the label is at the end of the endpoint. If a branch name contains `/`, URL encoding and appropriate path configuration for the proxy/server are required so that the slash is not misinterpreted as another segment. Whenever possible, release tags with simple names make URLs easier to read and trace.

## 6. Querying in Other Formats

The Environment endpoint can be accessed as JSON, YAML, or properties through URLs following Config Server conventions. Common forms include:

| Format | Example Endpoint |
|---|---|
| Environment JSON | `/catalog-service/prod/release-2026-11` |
| YAML using the default label | `/catalog-service-prod.yml` |
| YAML with a specific label | `/release-2026-11/catalog-service-prod.yml` |
| Properties using the default label | `/catalog-service-prod.properties` |
| Properties with a specific label | `/release-2026-11/catalog-service-prod.properties` |
| JSON by file name | `/catalog-service-prod.json` |

With YAML:

```bash
curl http://localhost:8888/catalog-service-prod.yml
```

With properties:

```bash
curl http://localhost:8888/catalog-service-prod.properties
```

File-format endpoints are a convenient way to read configuration already converted into a specific representation. When you need to inspect full metadata such as `profiles`, `label`, `version`, and individual `propertySources`, use the Environment JSON endpoint.

Another endpoint of the form `/{application}/{profile}/{label}/{path}` allows retrieving a resource in the configuration repository, such as a file stored alongside the repository. This is a path-based resource retrieval operation; it differs from reading the property map aggregated in the Environment.

## 7. Distinguishing Server-Side Environment and Client-Side Environment

The Config Server REST response is the aggregated result of the sources the server found for the application, profile, and label. After the Config Client receives the response, the remote property sources are placed into the application's `Environment`.

The final Environment on the client can also contain local sources such as:

- Process environment variables.
- JVM system properties.
- Command-line arguments.
- `application.yml` and profile-specific files loaded on the client.
- Property sources registered by the framework, tests, or infrastructure components.

Therefore, the value returned by the Config Server is not necessarily the final value that beans read. How sources are combined and overridden depends on source order, whether Config Data or bootstrap is used, the Spring Cloud version, and override options.

When you need to determine the value the application actually uses, check both sides:

1. Call the Environment endpoint to see what the Config Server returns.
2. Check the active profiles and property sources of the client.
3. Read the final value using `Environment.getProperty("catalog.search.base-url")`.
4. Identify the highest-precedence source providing that key.

Do not conclude that the Config Server is wrong simply because the client's final value differs from the JSON returned by the server; check local sources and override policies first.

## 8. Corresponding Config Client Configuration

With the modern Config Data mechanism, the client requires the `spring-cloud-starter-config` dependency compatible with the project's release train and an import declaration:

```yaml
spring:
  application:
    name: catalog-service
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: release-2026-11
```

Profiles are selected from the runtime environment, for example:

```bash
SPRING_PROFILES_ACTIVE=prod,observability java -jar catalog-service.jar
```

Key client-side properties:

| Property | Purpose |
|---|---|
| `spring.application.name` | Application name used to request configuration; can be replaced by `spring.cloud.config.name` when needed. |
| `spring.profiles.active` | Selects the application's profiles and is typically the profiles sent to the Config Server. |
| `spring.cloud.config.profile` | Allows specifying the profile used for the Config Server request when separation is needed; must be tested carefully with client-side active profiles. |
| `spring.cloud.config.label` | Selects the backend label/revision. |
| `spring.config.import` | Declares the Config Server address in Config Data integration. |

In legacy systems using the bootstrap context, properties and loading timing may differ. Determine the Spring Boot/Spring Cloud version before applying configuration. Do not mix legacy `bootstrap.yml` instructions with Config Data import without understanding which mechanism is enabled.

## 9. Diagnosing Unexpected Query Responses

When the Environment response is missing keys or returns wrong values, check in the following order:

1. **Application:** verify the correct `spring.application.name` or the name overridden by the client. This name must match the file naming convention in the repository.
2. **Profile:** verify the profiles sent, including multi-profile lists and secondary profiles.
3. **Label:** verify that the branch, tag, or commit exists in the Git backend and that Config Server has read permission.
4. **File naming:** verify that `application.yml`, `application-{profile}.yml`, `{application}.yml`, and `{application}-{profile}.yml` are named properly.
5. **Search locations:** verify that Config Server is searching the right directory or search path.
6. **Property sources:** inspect `name` and `source` of each element, especially the order of sources containing the same key.
7. **Client overrides:** if the JSON is right but the application is wrong, inspect local sources and client-side precedence order.

Example endpoint call:

```bash
curl -i \
  http://localhost:8888/catalog-service/prod/release-2026-11
```

Depending on server configuration, when no application or configuration source is found, the API may return an empty Environment or an HTTP error. The server property `spring.cloud.config.server.accept-empty` controls whether empty results are accepted or an error is returned when no configuration is found. Inspect both the status code and the response body; do not rely solely on `curl` receiving JSON.

Common errors:

| Symptom | Possible Cause | Resolution |
|---|---|---|
| HTTP 404 | Server does not accept empty Environment, wrong application/profile/label, or route does not exist | Check URL, file names, label, and `accept-empty`. |
| Empty Environment | No matching files or search path does not point to the configuration directory | Check Git backend, search locations, and file names. |
| Wrong value | Duplicate key across multiple sources or wrong label/profile | Compare `propertySources` and revision. |
| Unreachable | DNS, port, TLS, proxy, or Config Server not ready | Check network connectivity and server logs. |
| 401/403 | Missing credentials or insufficient permissions | Check client identity and security policy. |

## 10. Securing the Environment API

The Environment response can contain all configuration values a client is permitted to read, including internal endpoints and credentials if the repository is not organized securely. Therefore, the REST API must be protected like a configuration administration interface.

- Enable HTTPS/TLS between Config Clients, operational tools, and the Config Server.
- Enable authentication and authorization; grant read permissions per workload or application group.
- Do not expose the configuration endpoint to the public Internet unless needed and properly protected.
- Do not commit secrets to Git; use a secret store or an encryption mechanism with proper key management.
- Avoid putting full responses into logs, tickets, or public monitoring systems.
- Restrict access to resource endpoints and related Actuator endpoints.

Example API call with a bearer token supplied from the shell environment:

```bash
curl -H "Authorization: Bearer ${CONFIG_SERVER_TOKEN}" \
  -H "Accept: application/json" \
  https://config.example.internal/catalog-service/prod/release-2026-11
```

Do not hardcode real tokens directly into committed scripts or commands that may be saved in shared history. With Basic Authentication, also avoid putting real passwords in documentation or command logs.

## 11. Pre-Release Configuration Verification Workflow

The Environment API can be integrated into a pre-deployment verification step:

1. Select the release's exact application name, profile, and label.
2. Call the JSON endpoint from an environment that has access to the Config Server.
3. Confirm a successful HTTP status and that `name`, `profiles`, and `label` match expectations.
4. Check that required keys are present in `propertySources`.
5. Confirm that sources with duplicate keys are ordered according to the expected rules.
6. Verify that the response does not contain secrets accidentally placed in the repository.
7. Record the application, profile, label, and version/revision for deployment traceability.

The check can use a CI script or a smoke test with configuration read permissions. The script should check key names and required conditions while avoiding printing full sensitive values to pipeline logs.

## 12. Comprehensive Example

Suppose `catalog-service` needs production and observability configuration from the Git tag `release-2026-11`. Call:

```bash
curl -H "Accept: application/json" \
  https://config.example.internal/catalog-service/prod,observability/release-2026-11
```

Results to verify:

- `name` is `catalog-service`.
- `profiles` includes `prod` and `observability`.
- `label` is `release-2026-11`.
- `version` reflects the backend revision if the backend provides this information.
- `propertySources` contains shared configuration and specific configuration matching the application/profile.
- Keys such as `catalog.search.base-url` have expected values and are not unintentionally overridden by another higher-precedence source.

After confirming the server response, start the Config Client with the same application name, active profiles, and label. If the final value inside the application still differs from the response, check local configuration sources and override policies before modifying the Git repository.

## 13. Key Takeaways

- The main Environment endpoint has the form `/{application}/{profile}[/{label}]`.
- Application name selects the service; profile selects the configuration group; label selects the backend revision.
- Multiple profiles are comma-separated and can affect the source combination order.
- The Environment JSON describes `name`, `profiles`, `label`, `version`, `state`, and the list of `propertySources`.
- The order of `propertySources` matters when the same key appears in multiple sources.
- The Environment from the Config Server differs from the final client-side Environment because the client also has local configuration sources.
- Secure the API, check the HTTP status, and avoid leaking secrets when querying or logging.

Once you can read the Environment response, you can trace the origin of each value and confirm which configuration the Config Server is distributing for a specific application, profile, and revision. This is an important step in controlling centralized configuration changes and troubleshooting incidents across environments.
