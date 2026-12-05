# Retrieving Configuration as YAML or Properties

Spring Cloud Config Server exposes configuration over HTTP so applications, deployment pipelines, or operators can fetch configuration by application name, profile, and label. In addition to the default Environment endpoint returning JSON, Config Server provides `.yml`, `.yaml`, and `.properties` endpoints to represent configuration in YAML or Java properties format.

This capability is useful when you need to quickly view an application's effective configuration, generate configuration files for another tool, inspect changes in a pipeline, or assist with troubleshooting without cloning the Git repository on the querying machine. Distinguish between endpoints returning configuration resolved by Config Server and endpoints serving an original raw file from the repository; the two types serve different purposes.

## 1. Preparing Config Server and the Configuration Repository

Config Server reads a repository and exposes an HTTP API. Example repository:

```text
config-repo/
├── application.yml
├── orders-service.yml
└── orders-service-prod.yml
```

`application.yml` contains shared properties:

```yaml
platform:
  region: ap-southeast-1
  connect-timeout: 2s
```

`orders-service.yml` contains service-specific default configuration:

```yaml
orders:
  http:
    read-timeout: 5s
  retry:
    max-attempts: 2
```

`orders-service-prod.yml` adjusts values for production:

```yaml
orders:
  http:
    read-timeout: 10s
  retry:
    max-attempts: 4
```

Config Server can configure a Git backend as follows:

```yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          clone-on-start: true
```

The server application needs `@EnableConfigServer` enabled:

```java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

Config Server needs read permission to the repository. For private repositories, supply credentials through secrets or the deployment environment's credential management mechanism; do not write tokens or private keys directly into committed configuration files.

## 2. Default Environment Endpoint Returning JSON

The most common endpoint has the form:

```text
/{application}/{profile}[/{label}]
```

Where:

- `application` is the application name, typically matching the Config Client's `spring.application.name`.
- `profile` is one or more profiles for which the server should look up configuration, such as `dev` or `prod`.
- `label` is a repository branch, tag, or revision. If omitted, Config Server uses the configured default label.

Example fetching production configuration of `orders-service` on the `main` branch:

```bash
curl http://localhost:8888/orders-service/prod/main
```

This endpoint returns an Environment object in JSON format. The response typically contains the application name, profiles, label, revision, and list of property sources. Condensed example:

```json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "label": "main",
  "version": "a1b2c3d4",
  "propertySources": [
    {
      "name": "orders-service-prod.yml",
      "source": {
        "orders.http.read-timeout": "10s",
        "orders.retry.max-attempts": 4
      }
    },
    {
      "name": "application.yml",
      "source": {
        "platform.region": "ap-southeast-1",
        "platform.connect-timeout": "2s"
      }
    }
  ]
}
```

This is a condensed illustrative response. Actual property source names, order, and revision fields depend on the backend and server configuration. Each element in `propertySources` indicates the source and the key-value pairs it provides. When duplicate keys exist, property source order is critical for understanding the effective value.

The JSON endpoint is suitable when you need to inspect provenance, profiles, label, and revision. It is also useful for automated tools that want to parse the response into structured data.

## 3. Fetching Configuration as YAML

To receive resolved configuration as YAML, append `.yml` or `.yaml` to the endpoint:

```text
/{application}-{profile}.yml
/{application}-{profile}.yaml
/{label}/{application}-{profile}.yml
/{label}/{application}-{profile}.yaml
```

Example fetching production configuration of `orders-service` from the default label:

```bash
curl http://localhost:8888/orders-service-prod.yml
```

Or specifying the label explicitly:

```bash
curl http://localhost:8888/main/orders-service-prod.yml
```

The result is a YAML representation of the properties aggregated by Config Server for the corresponding application and profile. An illustrative response:

```yaml
platform:
  region: ap-southeast-1
  connect-timeout: 2s
orders:
  http:
    read-timeout: 10s
  retry:
    max-attempts: 4
```

The YAML endpoint is convenient for human readers and tools that accept YAML input. The specific structure in the response is generated by the format converter from property sources; do not rely on key order in YAML to infer precedence order. If you need to know which source provides a value, use the Environment JSON endpoint.

## 4. Fetching Configuration as Java Properties

The corresponding endpoints for properties format:

```text
/{application}-{profile}.properties
/{label}/{application}-{profile}.properties
```

Example:

```bash
curl http://localhost:8888/orders-service-prod.properties
curl http://localhost:8888/main/orders-service-prod.properties
```

Illustrative result:

```properties
platform.region=ap-southeast-1
platform.connect-timeout=2s
orders.http.read-timeout=10s
orders.retry.max-attempts=4
```

The properties format suits Java tools, scripts, or deployment systems expecting line-based key-value pairs. Nested properties are typically represented with dotted key names. If values contain special characters, whitespace, `=` signs, or newlines, pay attention to Java properties escaping rules when processing the response.

There is no need to convert source files in Git from YAML to properties to request the properties endpoint. Config Server parses the configuration sources and serves the result in the requested format. Likewise, a repository can contain properties files while clients or querying tools can still request a YAML representation.

## 5. Comparing Endpoint Forms

| Purpose | Example Endpoint | Data Received |
| --- | --- | --- |
| View Environment and property sources | `/orders-service/prod/main` | JSON with metadata and source list |
| Get YAML configuration | `/orders-service-prod.yml` | Aggregated properties in YAML format |
| Get properties configuration | `/orders-service-prod.properties` | Aggregated properties in Java properties format |
| Pin a Git revision | `/main/orders-service-prod.yml` | YAML from label `main` |
| Inspect another revision | `/release-2026.11/orders-service-prod.properties` | Properties from the release label |

The first three endpoint types can share the same application and profile while serving different purposes. JSON is useful for observing metadata and property sources; YAML/properties are convenient for reading or forwarding resolved configuration.

Extension-based endpoints have a condensed format and do not carry full metadata like the Environment endpoint. When troubleshooting or comparing sources, also call the JSON endpoint to see which profiles, label, and property sources the server selected.

## 6. Querying Multiple Profiles

Config Server supports requesting multiple profiles in a single request by separating profile names with commas. Example:

```bash
curl "http://localhost:8888/orders-service/dev,prod/main"
```

The same notation can be used with extension-based endpoints when fetching configuration for a combination of profiles:

```bash
curl "http://localhost:8888/orders-service-dev,prod.yml"
```

The result depends on the order and how Spring processes active profiles. If multiple profiles define the same key, the higher-precedence property source determines the final value. Check the Environment JSON endpoint to see the returned profile list and property sources; avoid relying on a single file to deduce the final value.

In real deployments, keep profile combinations simple. If a profile group always travels together, you can configure a profile group on the client application. Distinguish Spring Boot profile groups from passing a comma-separated profile list in the Config Server URL: a group is expanded by the client when activated, whereas the URL directly represents the profiles received by the server.

## 7. Specifying Labels and Handling Branch Names

A label can be a branch, tag, or commit SHA. If no label is passed in the endpoint, the server uses `spring.cloud.config.server.git.default-label`. When you need to inspect a specific configuration version, pass the label explicitly.

Example with a tag:

```bash
curl http://localhost:8888/config-v2.4.0/orders-service-prod.yml
```

Example with a branch containing a slash such as `release/2026.11`: the label part in the URL path must follow Config Server's convention. Spring Cloud Config supports replacing `/` with `(_)` in the path:

```bash
curl "http://localhost:8888/release(_)2026.11/orders-service-prod.yml"
```

When using a commit SHA as the label, the Environment JSON response helps confirm the revision the server read. Branches can advance over time, so the same URL using the `main` branch can return different configuration after a new commit. For production, prefer immutable tags or approved commits and record the actual revision.

## 8. Distinguishing Resolved Configuration from Raw Files

Config Server also provides an endpoint to serve files by path:

```text
/{application}/{profile}/{label}/{path}
```

Example:

```bash
curl http://localhost:8888/orders-service/prod/main/banner.txt
```

This endpoint retrieves a resource by path from the repository and returns the file content. If the file is YAML or properties, the returned content is that raw resource file, not the Environment merged from the application's and profile's property sources.

The distinction is very important:

- Use `/{application}-{profile}.yml` or `.properties` when you need configuration resolved by Config Server for the application/profile.
- Use `/{application}/{profile}/{label}/{path}` when you need to read a specific file in the repository.
- Use `/{application}/{profile}/{label}` when you need metadata, property sources, and revision of the Environment.

Do not use the resource endpoint to infer the final value of a key if that key can appear in multiple files or multiple sources.

## 9. Using curl to Save Output to a File

You can save YAML or properties responses to a file for inspection, comparison, or passing to another tool. Example:

```bash
curl --fail --silent --show-error \
  http://localhost:8888/orders-service-prod.yml \
  --output orders-service-prod.yml

curl --fail --silent --show-error \
  http://localhost:8888/orders-service-prod.properties \
  --output orders-service-prod.properties
```

Meaning of the flags:

- `--fail` causes curl to return an error when the HTTP response is an error status code, instead of saving an error page as successful content.
- `--silent` reduces progress output.
- `--show-error` still displays error messages when combined with silent.
- `--output` writes the body to the specified file.

If you need to inspect the status code and headers, use:

```bash
curl --include http://localhost:8888/orders-service-prod.yml
```

Headers help inspect the HTTP status, content type, and cache information if sent by the server. Do not rely solely on the file being created to conclude the query succeeded; check both the HTTP code and the received content.

You can use `diff` to compare two revisions:

```bash
curl --fail --silent --show-error \
  http://localhost:8888/release-2026.10/orders-service-prod.properties \
  --output previous.properties

curl --fail --silent --show-error \
  http://localhost:8888/release-2026.11/orders-service-prod.properties \
  --output current.properties

diff -u previous.properties current.properties
```

The diff output helps review configuration changes between two releases. If the files contain sensitive information, do not print their contents to CI logs or store artifacts with broad access scope.

## 10. Handling Retrieval Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| HTTP 404 | Wrong application, profile, label, or endpoint path | Call the JSON endpoint and check the Git ref/files |
| HTTP 401 or 403 | Config Server requires authentication or account lacks permission | Check credentials and access permissions |
| HTTP 5xx | Server cannot read repository or backend error | Check Config Server logs, Git URI, and connectivity |
| YAML/properties missing key | Key does not exist in requested profile/label or is overridden by another source | Check Environment JSON and property sources |
| Output differs from Git file | Multiple files declare the key or a different label is in use | Verify application/profile/label and source order |
| Output still shows old revision | Branch/tag, cache, or Git fetch timing is not as expected | Check revision, fetch policy, and re-call the endpoint |
| Unable to parse response | Confused Environment endpoint with format or resource endpoint | Check URL and Content-Type/body |

When diagnosing, follow this order:

1. Confirm Config Server is reachable and returns an appropriate HTTP status.
2. Call the JSON endpoint `/{application}/{profile}/{label}` to inspect metadata and property sources.
3. Call the `.yml` or `.properties` endpoint for the same application/profile/label to compare content.
4. Check the Git revision and source files in the repository if the response does not match expectations.
5. If the client receives a different value, also inspect property sources on the client's Spring Environment; local sources, environment variables, or command-line arguments can affect the final result.

Do not handle every 404 error by changing profiles arbitrarily. Confirm that the file name and label exist in the repository first, then verify the exact URL called by the client or operator.

## 11. Securing the Configuration API

The Config Server API can return endpoints, service addresses, feature flags, and operational information. If the repository contains sensitive data or the server supports secret decryption, API access must be strictly controlled.

Core principles:

- Enable HTTPS or TLS at the ingress/reverse proxy layer and secure internal connections as required.
- Require authentication and authorization for clients, pipelines, and operators.
- Grant read permissions only for the applications or environments that the caller needs.
- Do not expose Config Server directly to the public internet without appropriate protection layers.
- Do not store plaintext secrets in Git; use a secret manager or a securely managed encryption mechanism.
- Restrict query logging and do not write bodies containing secrets into logs or CI artifacts.
- Protect administrative endpoints and encryption/decryption endpoints separately.

YAML or properties endpoints are not automatically safer than the JSON endpoint. All three can serve configuration data; choosing a format does not replace authentication and authorization. Also consider how files saved to user machines or pipeline artifacts are protected.

## 12. Choosing a Format by Purpose

- Choose **JSON Environment** when you need metadata, revision, profiles, and the list of property sources for diagnostics or automation.
- Choose **YAML** when operators need to read hierarchical configuration or tools accept YAML.
- Choose **properties** when integrating systems need Java properties key-value lines.
- Choose **resource endpoint** when you need the raw content of a specific file in the repository.

Formats are simply different ways to present or access configuration data. Application, profile, and label still determine the selected configuration set. Property sources and precedence order determine the effective value; the Git revision indicates which configuration version was used.

When tracing a value, start from the Environment JSON endpoint to see the source and revision, then use YAML or properties if you need to save or share the resolved result. This approach helps operators understand where data comes from and avoids confusing an individual file with the aggregated configuration the application actually receives.
