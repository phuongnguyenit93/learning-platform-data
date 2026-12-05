# Inspecting HTTP Status Codes for Missing Resources, Authentication Errors, or Repository Errors

Spring Cloud Config Server serves configuration over HTTP, so HTTP status codes are the first signal indicating whether a request reached the right endpoint, whether the caller has permission, or whether the Git backend is readable. However, you cannot conclude that every missing file returns `404`, or that every Git error returns the same code. You need to understand how Config Server handles empty configuration, how Spring Security protects endpoints, and how reverse proxies forward errors.

When a Config Client fails to retrieve configuration, classify the error into three layers: the request and requested resource; authentication and authorization; and connectivity between Config Server and the configuration repository. Distinguishing these layers helps fix the root cause and avoids turning an access error into a hard-to-detect default configuration bug.

## 1. Endpoints and Successful Responses

Config Server typically provides a JSON Environment endpoint by application, profile, and label:

```text
GET /{application}/{profile}/{label}
```

Example:

```bash
curl -i http://localhost:8888/order-service/prod/main
```

The JSON response describes the application name, profiles, label, and list of `propertySources`. Each property source contains properties retrieved from the repository or declared configuration sources. The client can use this response to build the application's property environment.

Config Server also supports format-specific endpoints, such as:

```text
GET /{application}-{profile}.yml
GET /{application}-{profile}.properties
```

Example:

```bash
curl -i http://localhost:8888/order-service-prod.yml
curl -i http://localhost:8888/order-service-prod.properties
```

These endpoints are useful for quickly inspecting a profile's configuration file. When checking a specific label or all property sources, the JSON Environment endpoint is usually easier to inspect. The actual path also depends on the context path, Config Server prefix, and reverse proxy configuration.

A `200 OK` response indicates the request was processed successfully at the HTTP layer. It does not guarantee every property the application expects is present. Read `propertySources` and confirm required keys, profiles, and label in the response.

## 2. Missing Configuration Does Not Always Mean HTTP 404

A common point of confusion occurs when Config Server finds no file for the requested application/profile. By default, Config Server can accept empty results and return an Environment with no property sources instead of an HTTP error. The `spring.cloud.config.server.accept-empty` property controls this behavior; the default is `true`.

Example of a successful response with no configuration:

```json
{
  "name": "order-service",
  "profiles": ["prod"],
  "label": "main",
  "propertySources": []
}
```

This is a `200 OK` with an empty list of property sources. The client may proceed with other configuration sources or in-app defaults, depending on how it is set up. In production, this behavior can be dangerous if remote values are required yet the application starts anyway with defaults.

If you want Config Server to return `404 Not Found` when no configuration exists for the request, set:

```yaml
spring:
  cloud:
    config:
      server:
        accept-empty: false
```

In that case, having no property sources can be reported as a missing environment error. Before enabling this option, verify that applications genuinely must have remote configuration and that shared conventions like `application.yml` have been accounted for.

Distinguish the following scenarios:

| Scenario | Typical Result | Interpretation |
|---|---|---|
| Matching configuration files exist | `200 OK` with `propertySources` | Server found configuration |
| No matching file/property exists, `accept-empty=true` | `200 OK`, empty `propertySources` | Valid request, but no remote configuration |
| No configuration exists and `accept-empty=false` | `404 Not Found` | Server is configured to reject empty Environments |
| Git label does not exist | Typically `404 Not Found` | Requested configuration version does not exist in the repository |
| Wrong URL, context path, or prefix | `404 Not Found` | Request may not have reached the right Config Server endpoint |

If `order-service-prod.yml` does not exist while `application.yml` or `order-service.yml` still provides properties, the Environment may not be empty. Therefore, check all property sources for the request rather than looking for a single file by profile name.

## 3. Distinguishing 401 and 403

Config Server can be protected by Spring Security, a reverse proxy, or an API gateway. When a request is rejected, distinguish authentication from authorization:

- `401 Unauthorized`: the request lacks valid authentication credentials, such as no token sent, an expired token, or incorrect username/password. The API may return a `WWW-Authenticate` header indicating the authentication scheme.
- `403 Forbidden`: the identity has been recognized, but is not permitted to access the requested resource or application.

For example, if Config Server uses HTTP Basic Authentication, you can test using a securely supplied environment variable:

```bash
curl -i --user "${CONFIG_USER}" \
  http://localhost:8888/order-service/prod/main
```

With interactive curl in a terminal, supplying only the username prompts for the password. Do not write credentials directly into committed scripts, shared documentation, or commands saved in shell history. In production systems, prefer tokens or platform identity mechanisms, TLS, and secret managers per organizational policy.

Some Spring Security configurations using form login may return `302 Found` and redirect to a login page instead of returning `401`. This is usually unsuitable behavior for non-interactive Config Clients. For machine-to-machine APIs, configure explicit authentication and non-redirecting responses, and check the `Location` header if the client receives an unexpected `302`.

If a gateway sits in front of Config Server, `401` or `403` can be generated by the gateway before the request reaches the application. Check logs at both layers to see which component rejected the request.

## 4. Errors from the Git Repository and Configuration Backend

Config Server can authenticate the caller successfully yet still fail to read the repository. This is an error between Config Server and the backend, distinct from a Config Client lacking permission to access the API.

Common causes include:

- Incorrect Git URI, or the repository was moved or deleted.
- Credentials used by Config Server to clone/fetch have expired or lost read access.
- The branch, tag, or commit label does not exist.
- DNS, proxy, firewall, or TLS issues prevent Config Server from reaching the Git host.
- Repository is too large, clone/fetch times out, or the local cache directory encounters an error.
- Invalid YAML/properties files cause configuration reading or parsing to fail.

Missing-label errors are commonly represented as `404`, while backend access or processing errors can become `5xx`, typically `500 Internal Server Error`. If Config Server sits behind a gateway or load balancer, upstream connection errors can appear as `502 Bad Gateway`, `503 Service Unavailable`, or `504 Gateway Timeout`. The exact code depends on the version, repository type, exception handlers, and proxy layer; do not write operational logic assuming all Git errors produce the exact same status.

| HTTP Code | Possible Backend Relationship | Investigation Direction |
|---|---|---|
| `404` | Label does not exist or empty Environment rejected | Check label, branch/tag, application/profile, and `accept-empty` |
| `500` | Config Server errored when cloning, fetching, reading, or parsing configuration | Inspect server logs, Git URI, credentials, TLS, config files, and internal stack trace |
| `502` | Proxy did not receive a valid response from upstream | Check upstream host/port, connectivity, and proxy logs |
| `503` | Server or backend temporarily unavailable | Check health, overload, maintenance, and recovery capability |
| `504` | Proxy or gateway timed out waiting for backend | Check timeouts, clone/fetch duration, and network latency |

Do not return stack traces, internal file paths, Git credentials, or authentication details in public responses. Full diagnostic information should reside in access-controlled logs with a request ID for correlation.

## 5. Analyzing 404: Wrong Endpoint or Missing Resource?

`404 Not Found` can originate from several layers. Before concluding that the repository is missing a file, check in order:

1. **HTTP path:** is the request targeting the right host, port, context path, and `spring.cloud.config.server.prefix`?
2. **Proxy routing:** is a reverse proxy stripping or adding a prefix incorrectly?
3. **Application name:** does `spring.application.name` on the client match the configuration file names?
4. **Profile:** is the client sending the right profile, such as `prod` versus `production`?
5. **Label:** does the branch, tag, or commit requested by the client exist in the selected repository?
6. **File and search path:** is the file inside the repository/branch/search path that Config Server is using?
7. **Empty Environment policy:** is `accept-empty` set to `false`, causing the server to return 404?

Example client declaration:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888/config"
```

If Config Server has the `/config` prefix, the client must call the base URL with `/config`. If the server does not declare that prefix, this segment can send the request to a nonexistent path. Similarly, `spring.application.name: order-service` normally causes the server to look for files like `order-service.yml`; naming it `orders-service` generates a different request.

To separate URL errors from repository errors, call the endpoint from the same network as the client using the exact application/profile/label. Then check Config Server logs to see whether the request reached the controller and backend repository.

## 6. Inspecting with curl and Reading the Response

`curl -i` displays the status line, headers, and body. This is a quick way to determine whether the response came from Config Server or a proxy:

```bash
curl -i \
  http://localhost:8888/order-service/prod/main
```

To save the body and headers separately during investigation:

```bash
curl -sS \
  -D response-headers.txt \
  -o response-body.json \
  http://localhost:8888/order-service/prod/main
```

Then check the status in `response-headers.txt` and `propertySources` in the body. If the server returns `200` but the `propertySources` array is empty, check `accept-empty`, file names, and the repository. If it returns `401` or `403`, check Security before investigating Git. If it returns `5xx`, correlate Config Server logs with the request timestamp.

For authenticated APIs, add headers/tokens according to your system's mechanism. Do not enable tracing or write Authorization headers into shared logs. When using `curl -v`, note that verbose output can contain credentials or cookies.

### Distinguishing Config Server Responses from Proxy Responses

`Server`, `Via`, request ID headers, and body formatting can hint at which component generated the response, though they are not absolute proof because proxies can modify headers. A more reliable approach is comparing:

- A direct request to Config Server from the internal network.
- A request routed through the ingress or gateway.
- Proxy access logs and application logs at the same timestamp.

If the direct request succeeds while the proxied request fails, focus on routing, path rewrites, TLS, timeouts, and authentication at the gateway. If both fail, continue inspecting Config Server and the repository.

## 7. Health Endpoints Do Not Replace Configuration API Checks

Spring Boot Actuator can provide a health endpoint, typically `/actuator/health` if the default base path is kept. This endpoint reports the status of the application and configured health indicators. It does not necessarily confirm that a specific request for `order-service/prod/main` can retrieve the right configuration.

A Config Server can report overall health as `UP` while a label does not exist, an application lacks files, or a specific repository fails when accessed. Conversely, a health check might report `DOWN` due to an optional dependency while some configuration requests still succeed from cache. Clearly identify what each health indicator checks.

With multiple Git repositories, testing a representative endpoint for one application does not guarantee every repository is available. Have composite checks or monitoring per critical repository, while ensuring public health checks do not expose repository names, credentials, or internal structure.

## 8. Error Handling on the Config Client

Config Client typically fetches configuration during startup when using `spring.config.import`. If Config Server is unreachable or returns an error, the application may fail to start depending on the import configuration and how the error is classified.

Example required import:

```yaml
spring:
  config:
    import: "configserver:http://config-server:8888"
```

If the service is allowed to start with remaining configuration when Config Server is unavailable, an optional import can be used:

```yaml
spring:
  config:
    import: "optional:configserver:http://config-server:8888"
```

Use `optional:` only when the application has safe defaults and the team accepts missing remote configuration behavior. If properties such as database endpoints or security modes must come from Config Server, letting the application start with defaults can mask deployment errors. `optional:` does not fix authentication errors, grant access permissions, or bring a broken Git backend back online.

For temporary network errors or `5xx`, you can configure bounded retries with exponential backoff if supported by your Config Client version. Avoid infinite retries or aggressive retry storms when Config Server/Git is overloaded. `401`, `403`, wrong profiles, or missing labels usually require fixing configuration or access permissions rather than retrying continuously.

In production environments, clearly define:

- Which properties are mandatory from Config Server.
- Whether the service is allowed to start when the server is temporarily unreachable.
- How many retry attempts, backoff intervals, and total wait time are permitted.
- When to halt rollout and raise an alert.
- How to roll back to a known-good configuration label/commit.

## 9. Diagnostic Checklist by HTTP Status Code

| Code/Outcome | First Question | Next Action |
|---|---|---|
| `200` with data | Are the application, profile, label, and required keys correct? | Check `propertySources` and precedence order |
| `200` empty | Is `accept-empty` still at the default `true`? | Check shared files, application files, profiles, search paths, and label |
| `301`/`302` | Is a proxy or form login redirecting? | Check `Location`, HTTPS scheme, and Security configuration |
| `400` | Are the request path, parameters, or format valid? | Check URL encoding, profile/label names, and request logs |
| `401` | Did the client send valid credentials/tokens? | Check issuer, audience, expiry, headers, and TLS |
| `403` | Does the identity have permission to read this application? | Check roles/authorities and per-application policies |
| `404` | Wrong endpoint, empty configuration, missing file, or wrong label? | Check path, `accept-empty`, repository, branch, and profile |
| `429` | Is there a rate limit at the gateway? | Check quota, `Retry-After`, and client call cadence |
| `500` | Did Config Server fail while reading or parsing the backend? | Check server logs, Git, YAML, and cache |
| `502`/`503`/`504` | Are the proxy and backend ready and responding on time? | Check upstream, health, timeouts, and network |

`400` and `429` are often generated by validation or a gateway depending on the system; not every Config Server version emits these codes for the same cause. The table serves as a narrowing guide; always cross-check the actual response and logs from the layer that generated it.

## 10. Safe Error-Handling Principles

- Do not treat `200 OK` as proof of complete configuration; always verify property sources and required keys.
- Consider `spring.cloud.config.server.accept-empty=false` if the environment should reject empty Environments.
- Distinguish `401` (not validly authenticated) from `403` (authenticated but lacking permission).
- Do not confuse the credentials Config Client uses to call the API with the credentials Config Server uses to read Git.
- Distinguish a missing label from an unreachable Git backend; HTTP status codes may differ.
- Verify URL, context path, prefix, and proxy rewrites before concluding a resource does not exist.
- Use bounded retries for transient failures; fix configuration and permission errors directly.
- Never allow responses or shared logs to leak tokens, passwords, private keys, stack traces, or secret contents.
- Correlate logs across client, gateway, Config Server, and Git host using request IDs and timestamps.

Config Server HTTP status codes are only meaningful when read alongside the body, headers, `accept-empty` setting, security policy, and Git backend status. When request errors, permission errors, and repository errors are properly classified, teams can resolve issues accurately, prevent applications from silently running with incomplete configuration, and maintain reliable configuration delivery.

## References

- [Spring Cloud Config Server — Official Documentation](https://docs.spring.io/spring-cloud-config/reference/server.html)
- [Spring Cloud Config Client — Official Documentation](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
