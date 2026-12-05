# Configuring Port, Context Path, and Server Path Prefix

Spring Cloud Config Server serves configuration over HTTP. For Config Clients to reach the server, the team must agree on the network address, listening port, and API path. These three parts are frequently confused: the port identifies the connection to the process, the context path defines the root of the web application, and the Config Server prefix shifts the location of configuration endpoints.

For example, Config Server may listen on port `8888`, serve its API under the `/config` prefix, and be accessed via `https://config.example.com/config`. If a client omits the prefix or a proxy forwards the wrong path, the application may receive `404 Not Found` even though the Config Server process is running normally.

## 1. Distinguishing Port, Context Path, and Config Server Prefix

| Component | Property | Effect | Example |
|---|---|---|---|
| HTTP port | `server.port` | Port that Spring Boot's web server listens on | `8888` |
| Servlet context path | `server.servlet.context-path` | Root prefix applied to endpoints in the servlet application | `/platform` |
| Config Server API prefix | `spring.cloud.config.server.prefix` | Prefix prepended to Config Server configuration endpoints | `/config` |
| Public proxy prefix | Configured at reverse proxy/API gateway | Path seen by external clients | `/central-config` |

These values can be combined, but each layer has a different scope. `server.port` adds no segment to the URL. `server.servlet.context-path` applies to the servlet web application, including other web endpoints running in the same application. `spring.cloud.config.server.prefix` only modifies Config Server request mappings and sits beneath Spring Boot's servlet path/context path. A proxy-managed prefix depends on whether the proxy preserves or strips the path segment before forwarding the request.

For a standalone Config Server using the standard servlet model, start by identifying three details: the internal port, the API path applications need to call, and the public path if a reverse proxy is present.

## 2. Configuring the Listening Port with `server.port`

Config Server is a Spring Boot application. If no custom port is configured, Spring Boot uses the default port `8080`. Many Config Server deployment examples choose `8888` for easy recognition, though this is a configuration choice rather than a mandatory requirement of Config Server.

You can declare the port in `application.yml`:

```yaml
server:
  port: 8888
```

In deployment environments, it is good practice to allow overriding via an environment variable:

```yaml
server:
  port: ${CONFIG_SERVER_PORT:8888}
```

If `CONFIG_SERVER_PORT` is provided, Spring Boot uses that value; otherwise, the application uses `8888`. This approach lets a single artifact run in environments with different port conventions without modifying source code.

Example starting on a different port:

```bash
java -jar config-server.jar --server.port=9090
```

Command-line arguments are a Spring Boot configuration source and can override values in configuration files. When investigating the actual port in use, inspect the configuration files, environment variables, JVM arguments, and command-line arguments passed when starting the process.

### Ports in Containers and Kubernetes

In a container, `server.port` is the port inside the container that the application actually binds to. Docker port publishing maps a host port to the container port. For example:

```bash
docker run --rm -p 8888:8888 \
  -e CONFIG_SERVER_PORT=8888 \
  config-server:1.0.0
```

In this example, the `8888` on the left is the host port, and the `8888` on the right is the container port. The two numbers can differ with an appropriate mapping, but the port on the right must match the port the application is listening on.

With Kubernetes, a Service typically receives traffic on `port` and forwards it to the Pod's `targetPort`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: config-server
spec:
  selector:
    app: config-server
  ports:
    - name: http
      port: 8888
      targetPort: 8888
```

`targetPort` must point to the port used by the process inside the container. If the application runs on `9090` while the Service still forwards to `8888`, connections will fail even though the Service has an address. Keep `server.port`, the container port, `targetPort`, health probes, and firewall/network policy rules aligned.

## 3. Setting a Context Path for the Entire Servlet Application

`server.servlet.context-path` changes the root path of the servlet web application. For example:

```yaml
server:
  port: 8888
  servlet:
    context-path: /platform
```

In that case, Config Server configuration endpoints reside under `/platform`. If a dedicated Config Server prefix is not set, a configuration request looks like:

```text
http://localhost:8888/platform/order-service/prod/main
```

The context path applies to servlet endpoints across the application. For example, if Actuator uses the default base path `/actuator` and runs on the same web server, the health path will typically also sit under the context path:

```text
http://localhost:8888/platform/actuator/health
```

This is an important distinction from Config Server's own prefix. When changing only the Config Server API prefix, do not assume Actuator endpoints automatically move under that prefix as well.

A context path is useful when the application is deployed under a shared URL branch alongside other web applications. If you only need to place the Config Server API under `/config`, using Config Server's dedicated prefix usually expresses the intent more clearly and avoids changing the paths of other web endpoints.

## 4. Setting an API Prefix with `spring.cloud.config.server.prefix`

Spring Cloud Config supports the `spring.cloud.config.server.prefix` property to serve configuration endpoints under a prefix. The prefix must start with `/` and must not end with `/`.

Example:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        prefix: /config
        git:
          uri: https://git.example.com/platform/config-repository.git
          default-label: main
```

With this configuration, the endpoint to fetch configuration for `order-service`, profile `prod`, label `main` is:

```text
http://localhost:8888/config/order-service/prod/main
```

If `spring.cloud.config.server.prefix` is not declared, Config Server uses the default endpoint path:

```text
http://localhost:8888/order-service/prod/main
```

This prefix is applied to Config Server's request mappings beneath Spring Boot's servlet path and context path. Therefore, if both are set:

```yaml
server:
  servlet:
    context-path: /platform

spring:
  cloud:
    config:
      server:
        prefix: /config
```

the API path will include both segments:

```text
http://localhost:8888/platform/config/order-service/prod/main
```

Only combine the two properties when you genuinely need two separate path layers. If you only need a prefix for the configuration API, using `spring.cloud.config.server.prefix` is usually simpler. If you need the entire servlet application to sit under a context path, use `server.servlet.context-path`.

## 5. Updating the Address in Config Client

Config Client must call the exact base URL, including scheme, host, port, and any context path or API prefix configured on the server.

Example where Config Server uses port `8888` and prefix `/config`:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888/config"
```

In this example, `config-server` is a hostname resolvable from the client's network, such as a Kubernetes Service name. Config Client uses the base URL ending at `/config`; the client builds the request itself from the application name, profile, and label. Do not append `/order-service/prod/main` redundantly to the `spring.config.import` value.

If the server uses context path `/platform` and Config Server prefix `/config`, the client's base URL must include both:

```yaml
spring:
  config:
    import: "configserver:http://config-server:8888/platform/config"
```

If there is neither a context path nor a dedicated API prefix, the base URL only needs the server origin:

```yaml
spring:
  config:
    import: "configserver:http://config-server:8888"
```

For applications using the legacy bootstrap mechanism, `spring.cloud.config.uri` must also point to the exact base URL including context path/prefix. Avoid configuring two different bootstrap mechanisms at the same time unless you have clearly verified their precedence and intended behavior. With modern Spring Boot, `spring.config.import` is the recommended way to declare Config Data.

## 6. Combining with a Reverse Proxy or API Gateway

In production, Config Server is often placed behind a reverse proxy, ingress, or API gateway. A proxy can provide TLS, authentication, access restrictions, logging, and a stable domain name. When there is a public URL prefix, you must decide whether the proxy preserves or strips the prefix before forwarding requests to the application.

There are two common approaches:

| Approach | Path called by client | Path proxy forwards to Config Server |
|---|---|---|
| Proxy strips the `/central-config` prefix | `/central-config/order-service/prod/main` | `/order-service/prod/main` |
| Proxy preserves the prefix and Config Server declares prefix `/central-config` | `/central-config/order-service/prod/main` | `/central-config/order-service/prod/main` |

In the first approach, Config Server does not need to know the public prefix. The proxy receives `/central-config/...`, strips `/central-config`, and forwards the remainder to the server running at the root path. In the second approach, the proxy preserves the path and Config Server must declare `spring.cloud.config.server.prefix: /central-config`.

If you use `server.servlet.context-path` instead of the Config Server prefix, the proxy must forward paths matching that context path. For example, context path `/platform` requires the upstream to receive requests starting with `/platform/...`. Check the proxy's rewrite rules to avoid situations where the proxy both keeps the prefix and adds the prefix a second time.

### Illustrating the Two Request Flows

```text
Option A: Proxy strips the prefix

Config Client
  GET https://config.example.com/central-config/order-service/prod/main
       |
       v
Reverse Proxy (strip /central-config)
       |
       v
Config Server :8888
  GET /order-service/prod/main


Option B: Config Server handles the prefix

Config Client
  GET https://config.example.com/central-config/order-service/prod/main
       |
       v
Reverse Proxy (preserve path)
       |
       v
Config Server :8888, prefix=/central-config
  GET /central-config/order-service/prod/main
```

It is not necessary to use the same prefix in the internal URL and the public URL. What must be ensured is that the path after proxy processing matches the request mapping actually exposed by Config Server.

## 7. Verifying Endpoints and Effective Paths

After starting Config Server, verify layer by layer instead of relying only on the process being alive:

1. Check startup logs to confirm the port bound successfully and there are no configuration errors.
2. Check the health endpoint if Actuator is enabled and appropriately secured.
3. Call the configuration API with the exact application, profile, and label.
4. Call it again through the hostname, port, and proxy that Config Clients will use.
5. Start a test Config Client to confirm `spring.config.import` retrieves configuration.

Example verifying the Config Server API using the `/config` prefix:

```bash
curl -i http://localhost:8888/config/order-service/prod/main
```

The environment endpoint typically returns a JSON representation containing the application name, profiles, label, and property sources. You can verify the YAML endpoint for clients or tools that need YAML format:

```bash
curl -i http://localhost:8888/config/order-service-prod.yml
```

The requests above are only examples for a server without an additional context path. If there is a `/platform` context path, prepend `/platform` to the path; if a proxy keeps a prefix, use the URL and upstream path matching the proxy configuration.

### Reading Error Codes to Isolate Issues

| Result | Possible Cause | Where to Check |
|---|---|---|
| Connection refused or timeout | Wrong host/port, process not listening, Service not forwarding to the right targetPort, firewall, or network policy | `server.port`, container port, Service, ingress, and networking |
| `404 Not Found` | Missing or duplicated prefix, wrong context path, wrong application/profile/label, or file does not exist | Full URL, `server.servlet.context-path`, `spring.cloud.config.server.prefix`, proxy rewrite, and file names |
| `401 Unauthorized` | Missing or invalid HTTP authentication credentials | Security filter, credentials in Config Client and proxy |
| `403 Forbidden` | Identity was authenticated but is not permitted to access | Authorization rules on Config Server/gateway |
| `5xx` | Internal server error or backend repository error | Config Server logs, Git URI, credentials, network connectivity, and repository state |
| Client starts but does not receive expected values | Client calls the wrong base URL, wrong name/profile/label, or another property source has higher precedence | `spring.config.import`, actual request, and client property environment |

`404` does not always mean the configuration file is missing. An incorrect prefix or a missing context path also produces `404`. Call the server directly from the same network as the client and compare the request before and after the proxy to locate where the path changes.

## 8. Actuator and Management Endpoints

Config Server often needs a health endpoint so load balancers or orchestration platforms know whether the server is ready to accept requests. If using Spring Boot Actuator, you can configure its base path:

```yaml
management:
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,info
```

Expose only the endpoints that are genuinely needed. Management endpoints can reveal environment details, property source names, or sensitive data; use Spring Security, network policies, or a separate management port to restrict access. If Actuator runs on the same port as the application, the servlet context path affects Actuator URLs. The dedicated `spring.cloud.config.server.prefix` property applies only to Config Server endpoints and does not automatically change Actuator's base path.

When separating the management port with `management.server.port`, update health probes and network rules for that port. Do not expose the management port to the public Internet just to serve internal health checks.

## 9. Deployment Conventions to Prevent Path Mismatches

Record one canonical address per environment and use that same value in client configurations, proxies, health checks, and operational documentation. A deployment table might look like:

| Environment | Hostname used by client | Internal port | Context path | Config Server prefix | Client base URL |
|---|---|---:|---|---|---|
| Local | `localhost` | `8888` | *(empty)* | `/config` | `http://localhost:8888/config` |
| Docker network | `config-server` | `8888` | *(empty)* | `/config` | `http://config-server:8888/config` |
| Internal Kubernetes | `config-server` | `8888` | *(empty)* | `/config` | `http://config-server:8888/config` |
| Production via proxy | `config.example.com` | `8888` upstream | *(empty)* | `/central-config` or proxy strips prefix | `https://config.example.com/central-config` |

Values in the table are examples. The upstream port and public port may differ; the hostname must resolve from the Config Client's network. If the proxy strips the prefix, the Config Server prefix column can be left empty and the proxy is responsible for rewriting. Document this choice clearly so operators do not add the prefix a second time.

Before rolling path changes into production:

- Coordinate server and client configuration changes within the same deployment plan.
- Test the path from the client's network, not only from the machine running Config Server.
- Verify all instances after rollout so replicas do not run with differing path configurations.
- Update ingress, load balancer, health probes, service discovery, and support documentation.
- Ensure TLS and authentication are applied to both client paths and management endpoints.
- Prepare a rollback plan in case clients cannot fetch configuration after changing the port or prefix.

## 10. Key Principles to Remember

- `server.port` determines the port Spring Boot's web server listens on; Config Server is not required to use `8888`.
- `server.servlet.context-path` sets the URL root for the entire servlet application.
- `spring.cloud.config.server.prefix` sets a dedicated prefix for Config Server endpoints; the prefix starts with `/` and does not end with `/`.
- Clients must use a base URL containing the exact active context path and prefix.
- Reverse proxies need clear rules on whether to preserve or strip the path prefix.
- Distinguish host port, container port, `port`, and `targetPort` when deploying on Docker/Kubernetes.
- Verify configuration and health endpoints from the client's network; analyze `404`, `401`, `403`, and `5xx` layer by layer.
- Restrict Actuator endpoints and protect Config Server with appropriate TLS, authentication, and authorization.

Port, context path, and API prefix are independent layers in the Config Server address. When each layer is configured properly and kept in sync with the Config Client URL, reverse proxy, and deployment ports, applications can reliably fetch configuration through a consistent address.

## References

- [Spring Cloud Config Server — official documentation](https://docs.spring.io/spring-cloud-config/reference/server.html)
- [Embedding the Config Server — `spring.cloud.config.server.prefix`](https://docs.spring.io/spring-cloud-config/reference/5.0/server/embedding.html)
- [Spring Cloud Config Client — declaring Config Data import and locating resources](https://docs.spring.io/spring-cloud-config/reference/client.html)
