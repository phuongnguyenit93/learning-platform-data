# Verifying Resolved Configuration via the First HTTP Request

After starting Spring Cloud Config Server and connecting it to the Git configuration repository, the first verification step is to send an HTTP request directly to the server. This request confirms whether Config Server can read the repository, whether it selected the right application, profile, and label, and which property sources are returned to form the final configuration.

Checking at the HTTP layer separates configuration repository and Config Server issues from Config Client issues. If the response already lacks a key or contains an unexpected value, review the repository, profile, label, and property source ordering before investigating beans inside the application.

## 1. Prerequisites Before Sending the Request

Suppose the environment has the following components:

- Config Server running at `http://localhost:8888`.
- A Git repository containing configuration already read by Config Server.
- The application under test named `order-service`.
- The profile under test is `dev`.
- The Git label to read is `main`.

An illustrative repository might contain these files:

```text
config-repo/
├── application.yml
├── application-dev.yml
├── order-service.yml
└── order-service-dev.yml
```

Example contents:

```yaml
# application.yml
app:
  support-email: support@example.com
  request-timeout: 3s
```

```yaml
# application-dev.yml
app:
  environment-name: development
```

```yaml
# order-service.yml
service:
  display-name: Order Service
  max-items-per-order: 20
```

```yaml
# order-service-dev.yml
app:
  request-timeout: 5s
```

In this example, the shared configuration supplies the support email and default timeout; the `dev` profile defines the environment name; `order-service` adds the service display name and order limit; and the profile-specific file overrides the timeout for this application.

Config Server must be enabled with `@EnableConfigServer` and have a valid Git backend. Example minimal configuration:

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
          uri: "file:///D:/workspace/config-repo"
          default-label: main
          clone-on-start: true
```

Replace the URI with the actual repository location. For remote repositories, use an HTTPS/SSH URL and supply credentials securely to Config Server. All changes must be committed to the exact Git ref the server reads. `clone-on-start` helps catch some repository access errors early when the server starts.

## 2. Structure of the First HTTP Request

Config Server exposes the Environment endpoint in the form:

```text
/{application}/{profile}/{label}
```

The three path segments determine which configuration set gets resolved:

| Segment | Example Value | Role |
|---|---|---|
| `application` | `order-service` | Selects shared configuration and application-specific configuration |
| `profile` | `dev` | Selects values tied to the environment or active Spring profile |
| `label` | `main` | Selects the branch, tag, or Git ref to read |

Send the request:

```text
GET http://localhost:8888/order-service/dev/main
```

In PowerShell, use `Invoke-RestMethod` to receive the JSON parsed into an object:

```powershell
$url = "http://localhost:8888/order-service/dev/main"
$result = Invoke-RestMethod -Method Get -Uri $url
$result | ConvertTo-Json -Depth 20
```

On Linux, macOS, or a terminal with curl:

```bash
curl -i "http://localhost:8888/order-service/dev/main"
```

`-i` displays both the HTTP status and response headers. In PowerShell, `curl` may be an alias for `Invoke-WebRequest`; invoke `curl.exe` if you want the actual curl executable.

The label can be omitted from the URL if you want Config Server to use the configured `default-label`. During verification, pass the label explicitly so you know the exact repository revision being requested.

## 3. Reading the Environment Response

When the request succeeds, Config Server returns an Environment object as JSON. An abbreviated structure typically looks like:

```json
{
  "name": "order-service",
  "profiles": ["dev"],
  "label": "main",
  "version": "<git-commit-id>",
  "state": null,
  "propertySources": [
    {
      "name": "file:D:/workspace/config-repo/order-service-dev.yml",
      "source": {
        "app.request-timeout": "5s"
      }
    },
    {
      "name": "file:D:/workspace/config-repo/order-service.yml",
      "source": {
        "service.display-name": "Order Service",
        "service.max-items-per-order": 20
      }
    },
    {
      "name": "file:D:/workspace/config-repo/application-dev.yml",
      "source": {
        "app.environment-name": "development"
      }
    },
    {
      "name": "file:D:/workspace/config-repo/application.yml",
      "source": {
        "app.support-email": "support@example.com",
        "app.request-timeout": "3s"
      }
    }
  ]
}
```

This is an illustrative structural example; exact source names and value representations depend on the backend and version. Important fields:

- `name`: the application processed by the server.
- `profiles`: the list of profiles used to resolve configuration.
- `label`: the requested or selected Git ref.
- `version`: the commit revision if provided by the backend.
- `propertySources`: the list of configuration sources included in the result.
- `propertySources[].name`: the name or location of the source, useful for identifying which file a key came from.
- `propertySources[].source`: the keys and values in the corresponding source.

The `propertySources` list is ordered by precedence; an earlier source has higher precedence than a later source when both declare the same key. Thus, in the example above, `app.request-timeout` has an effective value of `5s` from `order-service-dev.yml`, while the `3s` value in `application.yml` is an overridden baseline. Keys that are not overridden are still inherited from lower-precedence sources.

Not every response contains all fields or the same number of property sources. If a key is missing, the file may not have been found, the key may not be declared, the profile/label may be wrong, or the backend may not return the source as expected.

## 4. Verifying the Three Routing Fields

Do not check only whether the response returns HTTP 200. Confirm that the routing fields match your deployment intent:

1. `name` must be `order-service`.
2. `profiles` must include `dev`.
3. `label` must be `main` or the specific label requested.
4. `version` should be recorded when you need to trace the exact commit being served.

Example quick check in PowerShell:

```powershell
if ($result.name -ne "order-service") {
    throw "Config Server returned an unexpected application name"
}

if ($result.profiles -notcontains "dev") {
    throw "The expected dev profile is missing"
}

if ($result.label -ne "main") {
    throw "Config Server did not resolve the requested label"
}
```

If any of these fields is incorrect, stop evaluating property values until the correct configuration target is identified. A valid HTTP response can still be a response for the wrong application or wrong profile.

## 5. Inspecting Values and Override Sources

With the example above, you can inspect the key properties using PowerShell:

```powershell
$allSources = $result.propertySources

foreach ($propertySource in $allSources) {
    $propertySource.source.PSObject.Properties |
        Where-Object { $_.Name -in @(
            "app.request-timeout",
            "app.support-email",
            "app.environment-name",
            "service.display-name",
            "service.max-items-per-order"
        ) } |
        ForEach-Object {
            [PSCustomObject]@{
                Key = $_.Name
                Value = $_.Value
                Source = $propertySource.name
            }
        }
}
```

This snippet displays the key, value, and source where the key appears in each property source. A key may appear multiple times; read the list in precedence order to determine the winning value. Do not print keys containing passwords, tokens, or secrets into shared terminals, CI logs, or screenshots.

To verify the expected result for the example:

| Key | Expected Effective Value | Expected Source |
|---|---|---|
| `app.request-timeout` | `5s` | `order-service-dev.yml` |
| `app.support-email` | `support@example.com` | `application.yml` |
| `app.environment-name` | `development` | `application-dev.yml` |
| `service.display-name` | `Order Service` | `order-service.yml` |
| `service.max-items-per-order` | `20` | `order-service.yml` |

The Config Server response shows the property sources resolved by the server. The final value inside the application is also affected by client-side configuration sources such as environment variables, JVM system properties, command-line arguments, local configuration, and Spring Cloud Config's override policy. Therefore, when the HTTP response is correct but the application uses a different value, inspect the client's `Environment` and its precedence order.

## 6. Checking with YAML or Properties Formats

Besides the JSON Environment, Config Server supports retrieving configuration in file formats. YAML example:

```text
GET http://localhost:8888/order-service-dev.yml
```

With curl:

```bash
curl -i "http://localhost:8888/order-service-dev.yml"
```

You can request properties format via the corresponding endpoint:

```text
GET http://localhost:8888/order-service-dev.properties
```

File formats are convenient for quickly reading merged values. The Environment JSON endpoint is better suited when you need to inspect `name`, `profiles`, `label`, `version` metadata, and individual `propertySources`. When investigating override sources, prefer inspecting the Environment rather than only reading the merged file.

## 7. Experimenting with Changing Application, Profile, and Label

To understand how each path segment affects resolution, change one value at a time and resend the request.

**Change application:** call `/catalog-service/dev/main`. The server looks up shared configuration and configuration dedicated to `catalog-service`. If there is no dedicated file yet, you may only see shared sources.

**Change profile:** call `/order-service/prod/main`. The server looks up `application-prod.yml` and `order-service-prod.yml` along with other matching sources. Compare `profiles` and property sources against the `dev` request.

**Change label:** call `/order-service/dev/release-2026.11`. The label must exist in the repository and the server must be able to read that Git ref. You can use a branch or tag per your release process. Production should pin to a controlled label rather than depending on a continuously changing development branch.

Example calling a specific label in PowerShell:

```powershell
$label = "release-2026.11"
$url = "http://localhost:8888/order-service/dev/$label"
$releaseConfig = Invoke-RestMethod -Method Get -Uri $url
$releaseConfig | Select-Object name, profiles, label, version
```

If the server returns an error stating the label was not found, check the branch/tag name, Git read permissions, and `default-label` configuration. Do not conclude a label is deployed just because it exists in the Git UI; Config Server must be able to access that ref.

## 8. Distinguishing HTTP Errors from Configuration Resolution Errors

When calling the first endpoint, observe both the HTTP status and response body:

| Result | Possible Meaning | What to Check |
|---|---|---|
| `200 OK` with expected properties | Server returned the Environment | Verify application, profile, label, version, and property source ordering |
| `200 OK` but missing key | Server processed the request but did not find the key in matching sources | Check file names, key, profile, and label |
| `404 Not Found` | Requested endpoint or resource was not found | Check URL, application/profile/label, and server logs |
| `5xx` | Server encountered an error reading or processing the backend | Check Git URI, credentials, access permissions, network connectivity, and Config Server logs |
| Timeout or connection failure | Server not running, wrong host/port, or network connection blocked | Check process, port, DNS, firewall, and network path from the client |

Exact status codes may vary by version and backend. Use the response body and Config Server logs to determine the actual cause; do not infer a Git error with certainty from a status code alone.

Common mistakes:

- **Wrong application:** `spring.application.name` on the client does not match configuration file names.
- **Wrong profile:** the client requests `dev` while the data exists only in `prod`, or vice versa.
- **Wrong label:** the client requests a branch/tag that does not exist yet or the server lacks permission to read it.
- **Uncommitted changes:** the working tree has a new file, but the Git ref read by the server does not yet contain that commit.
- **Server holds a stale clone:** the backend has not fetched the new version according to its configuration; check cache, refresh interval, or restart in local environments.
- **Wrong source order:** a value is overridden by a higher-precedence property source.
- **YAML syntax error:** invalid indentation or data types prevent the server from parsing the file.

## 9. Repeatable Verification Workflow

Each time configuration changes, you can follow this short workflow:

1. Verify the commit and Git ref contain the change.
2. Confirm Config Server can access the repository and serves the right label.
3. Send `GET /{application}/{profile}/{label}` with all three parameters explicit.
4. Check HTTP status, `name`, `profiles`, `label`, and `version`.
5. Inspect `propertySources`, locate key properties, and determine the winning source by precedence order.
6. Check the effective configuration on the client if the in-app result differs from the server response.
7. Record the label/commit and verification result for traceability or rollback.

For production, authenticate callers and protect transport with HTTPS/TLS. Config Server endpoints can return internal details or secrets if the repository is misorganized; restrict read access, do not commit plaintext secrets, and do not log full responses to public logs. When verifying, display only necessary non-sensitive keys.

The first HTTP request is a key check to confirm Config Server resolves configuration for the right application, profile, and label. By reading the metadata alongside the property source list, operators can pinpoint which file a configuration comes from, which value is overriding it, and whether to investigate further in Git, Config Server, or Config Client.
