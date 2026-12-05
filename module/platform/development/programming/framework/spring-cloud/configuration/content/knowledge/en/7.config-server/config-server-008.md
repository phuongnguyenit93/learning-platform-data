# Reading Health Status and Verifying Configuration Repository Connectivity

Spring Cloud Config Server sits between Spring Boot applications and the centralized configuration repository. For the system to operate reliably, you must be able to verify the Config Server process itself, access to backends such as Git or the filesystem, and the ability to serve a specific configuration request. An endpoint returning `UP` is a useful signal, but you need to understand the scope of that check before concluding the entire configuration flow is working.

This lesson explains how to use Spring Boot Actuator to read health status, configure repository health checks, verify connectivity with the Config Server API, and analyze errors hop by hop.

## 1. Two Connection Hops to Verify

A configuration fetch flow involves at least two independent connections:

1. **Client to Config Server:** the Spring Boot application must resolve the hostname, connect to the HTTP endpoint, pass authentication, and receive the configuration response.
2. **Config Server to Repository:** the Config Server process must reach Git, the filesystem, or other configuration backends using the right permissions and credentials.

```mermaid
flowchart LR
    C[Spring Boot Client] -->|HTTP / authentication| S[Config Server]
    S --> H[Actuator Health]
    S -->|EnvironmentRepository| R[(Git / Native / Composite)]
    R -->|Environment + PropertySources| S
    S -->|Configuration response| C
```

The two hops can fail independently. For instance, Config Server may reach Git successfully while clients fail to connect due to DNS, firewall, TLS, or client-to-server authentication issues. Conversely, clients may reach Config Server while the server fails to read the Git repository.

Therefore, use both the health endpoint and a real configuration request. The health endpoint helps monitor server-side component status; a `/{application}/{profile}/{label}` request verifies that a specific configuration set can be located and returned.

## 2. Enabling Spring Boot Actuator and the Health Endpoint

Config Server is a Spring Boot application, so you can use Spring Boot Actuator to expose health information. Add the Actuator dependency to the Config Server project using the project's dependency management setup:

```gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

By default, Actuator endpoints over HTTP have limited exposure. You can configure it to expose only the necessary endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: when-authorized
```

Once the application starts, the health endpoint is typically at:

```text
http://localhost:8888/actuator/health
```

If Config Server runs on a custom port or management base path, the actual URL changes according to configuration. `management.endpoints.web.exposure.include` only controls which endpoints are exposed over HTTP; it does not replace authentication, authorization, or network access restrictions.

Do not expose all Actuator endpoints just to read health status. Management endpoints can leak internal details or allow changing application state. In production environments, expose only required endpoints and protect them with Spring Security, an internal gateway, or appropriate network policies.

## 3. Reading Health Status

Send a GET request to the health endpoint:

```bash
curl -i http://localhost:8888/actuator/health
```

A successful response may look like:

```json
{
  "status": "UP",
  "components": {
    "diskSpace": {
      "status": "UP"
    },
    "configServer": {
      "status": "UP"
    }
  }
}
```

This JSON is illustrative. Displayed components depend on dependencies, health indicator configuration, Spring Boot/Spring Cloud versions, and detail visibility permissions. If the caller's permissions do not allow viewing details, the endpoint may return only the aggregate status.

Common statuses:

| Status | Operational Meaning |
|---|---|
| `UP` | The checked component reports operating normally. |
| `DOWN` | The component could not complete its check or reported an error. |
| `OUT_OF_SERVICE` | The component is not ready to serve requests per its declared state. |
| `UNKNOWN` | The component's status could not be determined. |

Spring Boot aggregates status from enabled health contributors. A `DOWN` component can cause the aggregate status to become `DOWN`, depending on the status aggregator and health group configuration. Read both the HTTP status and the JSON `status` field.

Do not rely solely on HTTP status `200` to conclude the repository is working. Inspect the JSON body, relevant components, and Config Server logs. Status-to-HTTP mapping policies can be customized in Spring Boot.

## 4. Config Server Health Indicator

Spring Cloud Config Server provides a health indicator to check repositories managed by the server. The health indicator fetches configuration for a configured application, profile, and label used for health checking. If the backend cannot serve the check request, the component's status can reflect the repository failure.

You can declare repositories and specific check parameters in Config Server's `application.yml`:

```yaml
spring:
  cloud:
    config:
      server:
        health:
          enabled: true
          repositories:
            orders-prod:
              name: orders-service
              profiles: prod
              label: main
            inventory-prod:
              name: inventory-service
              profiles: prod
              label: main
```

Each health repository entry describes a check request:

- `name`: application to check.
- `profiles`: profile to check.
- `label`: backend label or revision to check.

`spring.cloud.config.server.health.enabled` at the `health` level enables or disables Config Server's health indicator according to the version in use. It is not a per-repository entry property.

Names such as `orders-prod` and `inventory-prod` are identifiers for the check entries, helping distinguish results in health details. Choose applications, profiles, and labels representing critical configuration paths in the system.

Health checks do not automatically prove every file, application, profile, and label is readable. They only verify the specific requests the indicator is configured to execute. When multiple repositories or deployment environments exist, configure appropriate check entries and add active checks for critical configuration paths.

In some scenarios, health checks can trigger backend access. Account for the number of check entries, Git access latency, and health endpoint polling frequency to avoid generating unnecessary load on the repository.

## 5. Verifying a Git Repository

For a Git backend, a basic Config Server configuration might look like:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          default-label: main
          clone-on-start: true
          timeout: 5
```

Key properties:

- `uri` points to the Git repository containing configuration.
- `default-label` is the default label when clients do not specify one.
- `clone-on-start` instructs Config Server to clone the repository on startup, helping detect repository access or configuration errors early.
- `timeout` limits the wait time for Git operations in seconds.

For private repositories, credentials must be provided via environment variables or a secret manager. Example using username and token:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          username: ${CONFIG_REPO_USERNAME}
          password: ${CONFIG_REPO_TOKEN}
```

Never commit tokens, passwords, or private keys directly into Config Server's own configuration repository. Restrict the Git account to read-only permissions if Config Server only needs to fetch configuration.

When testing Git connectivity, verify from the exact environment running Config Server:

1. The Git hostname resolves via DNS.
2. The container or host can reach the HTTPS/SSH port used by the Git server.
3. The TLS certificate or SSH host key is trusted.
4. The URI, branch, or label exists.
5. The account and token are still valid and have repository read permissions.
6. Proxies, firewalls, and network policies allow the connection.

Testing Git from a developer workstation does not prove Config Server inside a container shares the same DNS, network routes, or credentials. When errors appear only in the deployment environment, test directly from the container, pod, or host running Config Server.

## 6. Verifying Native and Composite Repositories

### Native Repository

A Native repository reads files from the filesystem or classpath. Example:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:/etc/config-repo
```

When health checks or configuration requests fail, verify:

- Whether the directory exists in the Config Server process's filesystem.
- Whether the user running the process has read permissions on the directory and files.
- Whether the container mount path is accurate.
- Whether configuration files use the right application and profile names.
- Whether YAML or properties files have valid syntax.

A path that exists on the host machine does not necessarily exist inside the container. Verify paths from Config Server's runtime environment.

### Composite Repository

A Composite repository combines multiple backends, such as two Git repositories:

```yaml
spring:
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.com/platform/shared-config.git
            default-label: main
          - type: git
            uri: https://git.example.com/platform/team-config.git
            default-label: main
```

When a composite has multiple sources, one source succeeding does not mean every source is healthy. Check health details and logs to identify which backend failed. If a repository is mandatory for application configuration, its failure must be treated as a configuration-serving error; do not silently treat a result missing a source as complete.

Repository order in a composite also determines precedence when sources share keys. Thus, when a value is wrong, check both connectivity status and the returned property source ordering.

## 7. Verifying an Actual Configuration Request

The health endpoint reports the status of configured health checks. To verify a specific configuration set, call the Environment API:

```bash
curl -i http://localhost:8888/orders-service/prod/main
```

A successful response typically includes fields like:

```json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "label": "main",
  "version": "4f31a8c2d7e9",
  "propertySources": [
    {
      "name": ".../orders-service-prod.yml",
      "source": {
        "app.payment.mode": "live"
      }
    }
  ]
}
```

The JSON above only illustrates the response structure. The `version` value, property source names, and number of sources depend on the backend and actual configuration.

Verify these fields:

| Field | What to Verify |
|---|---|
| `name` | Matches the application requested by the client. |
| `profiles` | Contains the active profile being run. |
| `label` | Matches the branch, tag, or commit intended for deployment. |
| `version` | Can correlate the response with a Git revision if supplied by the backend. |
| `propertySources` | Contains the expected files in a sensible source precedence order. |

If the request succeeds but a key is missing, check file names, profile, label, and `search-paths`. If the key is present with the wrong value, search for the key across each property source and determine which source has the highest precedence.

## 8. Distinguishing Errors via HTTP Status and Logs

HTTP status codes provide initial problem classification, but must be combined with the response body and logs:

| Result | Investigation Direction |
|---|---|
| `200 OK` with health `UP` | Configured health checks passed. Proceed to verify specific requests if needed. |
| `200 OK` but health `DOWN` in JSON | Read the JSON status and health details; the response body reveals which component is failing. |
| `401 Unauthorized` | Check authentication between caller and Config Server; if the API reached the server and then failed at the backend, inspect logs to distinguish Git credential errors. |
| `403 Forbidden` | Check endpoint access permissions, security policies, or repository read permissions. |
| `404 Not Found` | Check URL, management base path, application/profile/label, and whether the file exists in the repository. |
| `5xx` | Inspect Config Server logs for Git/Native errors, timeouts, TLS, DNS, and unavailable backends. |

For example, Config Server may return `5xx` when Git is unreachable, while the real cause becomes clear only in the logs: DNS resolution failure, expired token, untrusted certificate, timeout, or nonexistent branch. Do not assume every `5xx` is caused by Git; controllers, server configuration, or data-processing errors can also produce server errors.

When reading logs, look for the request timestamp, application, profile, label, and root exception. Do not enable overly verbose logging in production if it risks printing tokens, passwords, or sensitive configuration values.

## 9. Readiness, Liveness, and Repository Dependencies

In container or Kubernetes environments, the health endpoint can serve readiness and liveness probes. You can enable Spring Boot's probes:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
```

Typically, the two probe types have different goals:

- **Liveness** answers whether the process is still alive and whether it needs to be restarted.
- **Readiness** answers whether the instance is ready to accept traffic.

Do not mechanically include every external network dependency in liveness. If Git becomes temporarily unreachable and liveness goes `DOWN`, the platform may repeatedly restart Config Server even though the process is healthy; that can disrupt clients further. Determine clearly whether the repository is a hard dependency for serving or only affects certain requests.

If Config Server cannot serve any configuration when the repository loses connectivity, readiness can reflect that state to stop receiving new requests. Liveness should focus on the process's ability to keep running. How health indicators map to health groups depends on Spring Boot configuration and the deployment platform; test probe behavior before applying it in production.

## 10. Securing the Health Endpoint and Repository Information

Health details can reveal repository names, applications, profiles, labels, connection statuses, or internal error messages. Therefore:

- Expose only `health` and other strictly needed endpoints.
- Use `show-details: when-authorized` or an appropriate policy to restrict details.
- Protect Actuator with authentication and authorization.
- Restrict access to the health endpoint to the management network or monitoring systems.
- Never place credentials, tokens, or secrets into health details or logs.
- Grant least-privilege read access to the Git account and store secrets in a secret manager or the platform's secret management system.

The health endpoint is for monitoring, not a client authentication mechanism. `/actuator/health` returning `UP` does not authorize clients to call the configuration API; configuration endpoints still require their own security policy.

## 11. Troubleshooting Workflow When Config Server Has Issues

When receiving an alert for Config Server or when clients cannot fetch configuration, proceed in order:

1. **Check the process:** confirm Config Server is running and HTTP and management ports are correct.
2. **Check health:** call `/actuator/health`, inspecting both HTTP status, the `status` field, and authorized component details.
3. **Check repository health:** confirm the application/profile/label entries configured for the health indicator show an appropriate status.
4. **Check the backend from runtime:** verify DNS, network routes, TLS, credentials, Git read permissions, or filesystem access permissions.
5. **Check the Environment API:** call the exact application/profile/label used by the client and inspect `propertySources` and `version`.
6. **Check the client:** confirm the client can reach Config Server, passes authentication, and uses the right `spring.application.name`, profile, and label.
7. **Check updates:** if the repository recently changed, confirm the server sees the new revision and the client performed a refresh according to workflow.

Record the timestamp, application, profile, label, source version, HTTP status, and root exception. This information helps distinguish network errors, permission errors, file-routing mistakes, and property precedence issues.

## 12. Summary

- Verify the configuration flow across both hops: client to Config Server, and Config Server to backend.
- Spring Boot Actuator provides `/actuator/health`; inspect JSON status and component details, not just the HTTP status code.
- The Config Server health indicator tests configured application/profile/label sets; it does not prove every configuration is accessible.
- For Git, verify URI, label, DNS, TLS, credentials, and read permissions from the exact server runtime environment.
- For Native, check paths and read permissions inside the container or host; for Composite, check each component repository.
- Call the Environment API to verify a specific configuration, inspecting metadata and `propertySources` ordering.
- Distinguish readiness from liveness; avoid letting a transient backend outage trigger unnecessary restart loops.
- Protect Actuator, health details, repository credentials, and sensitive configuration data.
