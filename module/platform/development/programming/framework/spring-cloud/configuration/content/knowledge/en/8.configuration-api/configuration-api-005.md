# Serving Plain-Text Configuration Files and Usage Limits

Spring Cloud Config Server exposes an API for clients to retrieve aggregated property sets by application, profile, and label. Beyond the `Environment` API, the server can also directly serve a plain-text file stored in the backend repository. This is useful for configuration resources whose content must be preserved as-is, such as `logback-spring.xml`, `banner.txt`, templates, or custom-format configuration files.

The plain-text file API allows clients to download a specific file for a chosen configuration version. It does not replace the `Environment` API, does not turn Config Server into a binary file store, and does not automatically apply the downloaded content to the application. The team needs to clearly define which clients are allowed to read the file, whether the file size is appropriate, and how to protect the endpoint from excessive access.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the `Environment` API from the plain-text file serving API.
- Call the `/{application}/{profile}/{label}/{path}` endpoint to retrieve a file from the backend.
- Organize files in Git and use application, profile, and label to select versions.
- Download content with curl or PowerShell and inspect HTTP responses.
- Understand the scope and limitations of the plain-text file endpoint.
- Design appropriate authentication, authorization, size limits, rate limits, and caching.

## Two Ways to Retrieve Data from Config Server

Config Server offers two access patterns with different purposes:

| API | Example Path | Result |
|---|---|---|
| Environment API | `/{application}/{profile}/{label}` | JSON `Environment` object containing property sources aggregated from the repository |
| Format-specific Environment | `/{application}-{profile}.yml` or corresponding format endpoint | Properties rendered as YAML, properties, or another supported format |
| Plain-text resource API | `/{application}/{profile}/{label}/{path}` | Content of a selected file in the backend repository |

The Environment API is suitable when an application wants to bind many properties into `Environment` or `@ConfigurationProperties`. The plain-text resource API is suitable when a component needs to download a specific file in its own format, such as logging configuration or a template.

For example, the `order-service` application can use the Environment API to retrieve database URLs and timeouts while also using the plain-text resource API to download `logback-spring.xml`. Both requests specify the same application, profile, and label so they can pull data from the same repository version.

## Structure of the Plain-Text File Endpoint

The path has the form:

```text
GET /{application}/{profile}/{label}/{path}
```

Where:

- `application`: the application name, typically corresponding to the Config Client's `spring.application.name`.
- `profile`: the profile to select, such as `dev`, `test`, or `prod`.
- `label`: a branch, tag, or commit in the Git backend.
- `path`: the relative path to the file to serve within the repository, resolved according to backend structure and configured `search-paths`.

For example, the following request retrieves `logback-spring.xml` for `order-service`, profile `prod`, label `main`:

```text
GET http://localhost:8888/order-service/prod/main/logback-spring.xml
```

The application, profile, and label segments help the server determine the configuration source; the path segment selects the specific file. Therefore, the same file name can have different contents across different profiles or labels.

## Preparing Files in the Git Repository

Suppose Config Server uses a Git backend and the repository has the structure:

```text
platform-config/
├── application.yml
├── order-service.yml
├── order-service-prod.yml
└── logback-spring.xml
```

The `logback-spring.xml` file contains the logging configuration to distribute:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{yyyy-MM-dd HH:mm:ss} %-5level [%thread] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE" />
    </root>
</configuration>
```

This is an ordinary text file that can be reviewed and version-controlled alongside the repository. If each application needs its own content, files can be placed in separate directories or `search-paths` can be used so the server finds the right location. Avoid storing passwords, tokens, private keys, or sensitive content in files served openly through this endpoint.

If the repository is organized by application directory:

```text
platform-config/
├── shared/
│   └── banner.txt
└── order-service/
    └── logback-spring.xml
```

Config Server can declare:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          search-paths:
            - shared
            - '{application}'
```

In that case, the file path is searched across matching search paths. Confirm the location by calling the actual API after changing the repository structure; do not assume a relative path always resolves the same way when `search-paths` changes.

## Calling the API with curl

To inspect the content and status code, use `curl -i`:

```bash
curl -i \
  http://localhost:8888/order-service/prod/main/logback-spring.xml
```

To save the content to a local file:

```bash
curl --fail --show-error \
  --output logback-spring.xml \
  http://localhost:8888/order-service/prod/main/logback-spring.xml
```

`--fail` makes curl return an error when the server responds with HTTP 4xx or 5xx, and `--output` writes the body to a file. After downloading, verify the content and status before using it in the application. Do not overwrite a file currently in use by the application without a safe update procedure.

If Config Server requires authentication, pass credentials using a mechanism appropriate for your environment. Do not embed long-lived tokens in URLs because URLs frequently appear in access logs, shell history, and monitoring tools.

## Calling the API with PowerShell

On Windows PowerShell, you can download the file using `Invoke-WebRequest`:

```powershell
$uri = 'http://localhost:8888/order-service/prod/main/logback-spring.xml'
Invoke-WebRequest -Uri $uri -OutFile '.\logback-spring.xml'
```

If you need to inspect status and headers before saving, execute the request and inspect `StatusCode`, `Headers`, and `Content` in a manner appropriate for your PowerShell version. When receiving 404, check application, profile, label, path, and `search-paths`; when receiving 401/403, check authentication and access permissions.

## Using Profiles and Labels to Select Files

Suppose the repository has the following branches or tags:

```text
main
release/2026.11
```

Clients can retrieve files by version:

```text
GET /order-service/dev/main/logback-spring.xml
GET /order-service/prod/release-2026.11/logback-spring.xml
```

In the second example, `release-2026.11` is an illustrative label. The actual label must exist in the repository. If a label contains `/`, follow the label-encoding rules of your Spring Cloud Config version and reverse proxy; test the URL along the client's actual network path.

Use specific tags or commits when you need to reproduce released content. Branches like `main` change over time, so the same URL can return new content after the repository is updated. To ensure instances receive identical content, standardize labels/commits in the deployment process.

## Served Content and Client Responsibilities

The plain-text resource API returns the content of the selected file. The client must decide how to store, parse, or load that file. For example:

- A logging setup downloads `logback-spring.xml` and configures logging according to the application's startup mechanism.
- A UI component downloads `banner.txt` to display a notice.
- A service downloads a text template by release label and uses a template engine to process it.

This endpoint does not automatically merge file contents into Spring's `Environment`, does not replace the `@ConfigurationProperties` mechanism, and does not guarantee that internal libraries automatically reload when a new file is downloaded. The client must implement appropriate reload logic, format validation, and error handling.

If the content is YAML or properties that Spring should bind as application configuration, consider using the Environment API. Use the plain-text endpoint when you need raw file content for a specific consumer.

## Functional Limitations of the Endpoint

The plain-text resource API has a clear scope:

- **Read-only:** the endpoint serves content from the backend repository; do not use it to upload, edit, or commit files to Git.
- **One resource per request:** the client specifies one path per download; the endpoint is not a bulk data query API.
- **Backend-dependent:** the file must exist in the repository/label and fall within the search scope of the backend configuration.
- **Request-context-dependent:** application, profile, and label affect which source and version are selected.
- **Intended for text:** do not use the endpoint as a distribution channel for large binaries, archives, models, or datasets.
- **Not a replacement for a secret manager:** just because a file can be downloaded over HTTP does not mean it is appropriate for holding credentials or private keys.

Spring Cloud Config does not enforce a single size quota or rate limit across all deployments. Practical limits depend on the version, backend, server resources, HTTP server, reverse proxy/API gateway, and network configuration of the system. Operations teams should define explicit limits at the deployment layer.

## Size and Performance Limits

Text files should be small, necessary for the application, and change with the release process. When a file is large, every request consumes bandwidth, buffer memory, and processing resources on Config Server and proxy layers.

Recommended measures:

- Set response size limits at the reverse proxy or API gateway according to reasonable file sizes for the system.
- Configure timeouts and concurrent connection limits so a few slow requests do not exhaust resources.
- Avoid downloading the same file repeatedly on every business request; cache by application/profile/label/path or load once during an appropriate lifecycle phase.
- Use immutable labels for released content so caches do not accidentally retain wrong versions.
- Move large files, binaries, or frequently changing data to object storage/artifact repositories.
- Monitor response size, latency, request count, 4xx/5xx rates, and repository clone size.

Caches need an expiration policy or keying by label/commit. If a cache keys only on path while ignoring profile or label, a client can receive content from another environment or version. Do not cache sensitive responses in a shared cache without proper partitioning and access controls.

## Rate Limiting and Access Control

Config Server is typically a shared service. If many clients or users can call endpoints freely, a download loop can spike load or expose configuration data. Apply controls at the protection layer:

- Require TLS for connections across untrusted networks.
- Enable authentication and authorization at Config Server or the gateway; restrict who can read specific applications/profiles/labels.
- Configure rate limits and quotas per client, workload identity, or application group at the API gateway/reverse proxy.
- Restrict request size and response size appropriately; monitor timeouts and concurrent requests.
- Expose only necessary routes; do not widen access simply because the endpoint returns plain text.
- Write access logs with client identity, path, status, and response size; do not log bodies containing secrets.

In particular, do not allow end users to freely substitute `application`, `profile`, `label`, or `path` if they lack permission to read those resources. If the endpoint sits behind an API gateway, verify that the gateway preserves or re-validates client identity rather than trusting a self-asserted header from the caller.

## Handling HTTP Errors

When calling the endpoint, distinguish access errors, authentication errors, and resource errors:

| HTTP status | Common Meaning | What to Check |
|---|---|---|
| `200 OK` | File was found and returned | Check body, content type, and label/commit |
| `400 Bad Request` | Invalid request or unprocessable parameters | Check URL encoding, application/profile/label/path |
| `401 Unauthorized` | Missing or invalid credentials | Check credentials and authentication mechanism |
| `403 Forbidden` | Identity is authenticated but lacks permission | Check policies per application, environment, and resource |
| `404 Not Found` | Matching file or route not found | Check path, search paths, file name, label, and repository |
| `5xx` | Server/backend error | Check Git backend, server logs, timeouts, and infrastructure health |

Exact statuses also depend on security filters, reverse proxies, and deployment versions. Do not assume every 404 error means a missing file if the gateway has a policy to hide forbidden resources.

## Testing and Safe Operations

Before releasing a file via the API, test the following cases:

1. The file exists at the exact path in the repository and expected label.
2. A request with the right application/profile/label returns the exact content.
3. A request with an old label intentionally returns the old version; a new label returns the new content.
4. Unauthorized requests are rejected per policy without leaking content in errors or logs.
5. Files exceeding the size limit are rejected or handled according to the configured gateway policy.
6. High request rates are throttled and recorded in metrics.
7. The client handles timeouts, 404, 401/403, and invalid responses.
8. The rollback procedure can switch back to the previous label/commit and verify content after rollback.

Example quick check with curl:

```bash
curl --fail --show-error \
  --output /tmp/logback-spring.xml \
  http://localhost:8888/order-service/prod/main/logback-spring.xml

wc -c /tmp/logback-spring.xml
```

The `wc -c` command lets you observe the file size after downloading. This is a simple manual check; in a pipeline, include a step verifying the checksum or expected content and enforce size limits configured by policy.

## Conclusion

Spring Cloud Config's plain-text resource API serves a text file from the backend by application, profile, label, and path. The `/{application}/{profile}/{label}/{path}` endpoint is well suited for resources such as logging configuration, banners, or templates that should be versioned alongside the repository.

Use the Environment API for properties that Spring should aggregate and bind; use the plain-text endpoint for files that the client needs to download and handle separately. Because Config Server does not impose a universal size quota or rate limit across every environment, deployment teams must proactively secure the endpoint, limit responses, control request rates, cache by the right version, and move binaries or large data to dedicated storage systems.
