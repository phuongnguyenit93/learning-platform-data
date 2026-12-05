# Broker Starts Up but the /v2/catalog Endpoint Returns 404

A Spring Cloud Service Broker may start up successfully, with its health check returning `UP`, yet Cloud Foundry or an OSB client still receives `404 Not Found` when calling `GET /v2/catalog`. This situation often leads operators to suspect the catalog service or service/plan data. However, an HTTP 404 first and foremost indicates that the request is not reaching the handler expected by the client. The root cause may lie in the ingress/reverse proxy, route or context path, web stack, Spring Cloud Open Service Broker auto-configuration, or a custom security/router rule.

With `SPRING_CLOUD_SERVICE_BROKER`, it is necessary to determine exactly which component the request is reaching and what actual path the application receives. A working health endpoint only proves that part of the application is running; it does not prove that the OSB controller has been registered. Similarly, an empty catalog is usually a response content or catalog configuration issue and should not automatically be explained as a 404. This article presents an outside-in troubleshooting workflow, specific checks, and safe recovery steps.

## 1. Understanding the Endpoint and the Meaning of 404

The OSB API defines the catalog endpoint as:

```http
GET /v2/catalog HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.14
Accept: application/json
Authorization: Basic <broker-credentials>
```

The broker typically returns `200 OK` along with the JSON catalog if the request is routed and processed successfully. The catalog may have an empty list of services depending on what the broker publishes; this is different from the endpoint not existing.

Distinguishing between outcomes:

| Result | What to Check |
|---|---|
| `200 OK` with `services: []` | The endpoint works; inspect the catalog implementation and service/plan data. |
| `401 Unauthorized` | The request reached the authentication layer; check broker credentials/auth scheme. |
| `403 Forbidden` | The caller was identified but is not permitted by policy. |
| `404 Not Found` | The host/path/route does not map to the expected handler, or a proxy/security layer is actively concealing the endpoint. |
| `405 Method Not Allowed` | The path may exist, but the method is not supported or the proxy is rewriting it incorrectly. |
| `500 Internal Server Error` | The handler was invoked, but internal processing failed; check logs and exceptions. |
| `502/503/504` | The gateway cannot connect to the backend, the backend is unhealthy, or it timed out. |

The actual status code also depends on the ingress, gateway, and security configuration. Do not conclude that the catalog bean is missing solely from a 404 status; first identify which component generated that response.

## 2. Isolating the Issue: 404 from Ingress or from Spring Boot?

This is the most important step. Call the same endpoint via two paths:

1. The public URL that Cloud Foundry or the OSB client is using.
2. The broker's internal port, bypassing the ingress/load balancer if possible.

Example check on the public endpoint:

```bash
curl -i -v \
  -H 'X-Broker-API-Version: 2.14' \
  -H 'Accept: application/json' \
  -u "$BROKER_USERNAME:$BROKER_PASSWORD" \
  https://broker.example.internal/v2/catalog
```

Example direct check inside the container or on the host:

```bash
curl -i -v \
  -H 'X-Broker-API-Version: 2.14' \
  -H 'Accept: application/json' \
  http://127.0.0.1:8080/v2/catalog
```

Do not place real passwords directly on the command line if the environment can store shell history or process arguments; use secret injection, prompts, or your operations platform's secure mechanism. The examples above only illustrate the headers and URLs to check.

Interpreting the results:

- **Public 404, internal 200:** focus on ingress, router, reverse proxy, host/path rewrites, and the service target port.
- **Public 404, internal 404:** focus on context path, controller mapping, dependencies/auto-configuration, and the web stack.
- **Public 502/503, internal 200:** check the backend Service/target port, readiness, and gateway routing.
- **Internal 401/403 but public 404:** the proxy or security layer may be altering the response; check auth forwarding and custom error handling.
- **Both 200 but the platform reports an error:** compare the URL, credentials, API version header, and actual response received by the platform.

If you cannot call localhost directly, use port-forwarding or an exec command in the deployment environment. For example, with Kubernetes:

```bash
kubectl port-forward deployment/service-broker 18080:8080 -n broker-system
curl -i http://127.0.0.1:18080/v2/catalog
```

Replace the deployment name, namespace, and port with the values from your actual environment. Do not expose port-forwards or actuator endpoints to a public network just for diagnostics.

## 3. Identifying Which Component Returned the Response

A 404 response from NGINX, an ingress controller, an API gateway, and Spring Boot can differ in headers, body, and logs. Collect:

- Status code and response body.
- `Server`, `Via`, request ID, or gateway-specific headers if present.
- Ingress access logs and application logs at the same timestamp.
- Host header, original path, post-rewrite path, and backend target.
- Trace/correlation ID if propagated by the gateway and broker.

For example, a default HTML page from the ingress may indicate the request never reached Spring Boot. A JSON error body or application-generated error page may indicate the request reached the application, though it is not sufficient on its own to confirm the OSB handler was invoked. The `Server` header may be stripped or overwritten by a proxy, so treat it only as a clue rather than sole proof.

Correlate logs for the same request:

```text
Ingress access log:
  method=GET path=/v2/catalog status=404 upstream=broker-service

Broker access log:
  requestId=... method=GET path=/v2/catalog status=404
```

If the ingress logs a 404 but there is no corresponding request at the broker, check the route and upstream. If the broker records the request and returns 404, check the path mapping inside the application or the security handler. If the broker does not write access logs, verify whether logging covers that request before concluding the request never reached the app.

## 4. Checking Host, Route, and Backend Port

A broker may be running normally while the platform calls the wrong hostname, an old route, or the wrong port. Check the platform registration and deployment configuration:

- Does the registered hostname match the broker currently running?
- Does DNS point to the current ingress/load balancer?
- Does the route point to the right service/deployment?
- Does the backend service have a target port matching `server.port`?
- Is another route rule capturing `/v2/**` before the broker route?
- Does TLS termination forward the Host and path properly?
- Is the broker running under a subpath such as `/broker` while the platform calls `/v2/catalog` at the root?

With Kubernetes, check the Service selector and target port. A `Running` Pod does not guarantee the Service selects the right Pod or port:

```bash
kubectl get pods -n broker-system -o wide
kubectl get service -n broker-system
kubectl get endpointslice -n broker-system
kubectl describe ingress -n broker-system
```

With Cloud Foundry, check the application's route and the URL used in the broker registration using the CLI/API for your foundation version. Make sure the platform is calling the current route after the app is restaged or its domain changes. Do not fix the registration by guessing the URL; cross-check against the route that the app is actually receiving traffic on.

## 5. Checking Context Path and Servlet Path

This is a common cause when the app has a health endpoint but OSB endpoints are located under a different prefix.

Example configuration:

```yaml
server:
  servlet:
    context-path: /broker
```

In Spring MVC, this context path makes the actual URL become:

```text
/broker/v2/catalog
```

If the platform calls `/v2/catalog`, the app may return 404 even though the controller exists.

Another configuration can change the servlet mapping:

```yaml
spring:
  mvc:
    servlet:
      path: /api
```

Depending on the configuration and stack, endpoints may be served under the `/api` prefix. For WebFlux, check `spring.webflux.base-path` if the application sets a custom base path. Do not apply MVC properties to WebFlux or vice versa.

Verification steps:

1. Read the actual runtime configuration, including active profiles and environment variable overrides.
2. Check `server.servlet.context-path`, `spring.mvc.servlet.path`, or `spring.webflux.base-path` depending on the web stack.
3. Check the ingress/reverse proxy prefix rewrite rules.
4. Test calling the URL with and without the prefix on the internal port.
5. Choose a single place responsible for adding or stripping the prefix; avoid double-rewriting.

Do not change the context path in production before verifying whether other endpoints and the broker registration depend on that prefix.

## 6. Checking the Spring Cloud Open Service Broker Dependency

Spring Cloud Open Service Broker provides the server-side adapter to map the OSB API to the application's service implementations. If the server dependency is missing from the runtime classpath, excluded, or incompatible with Spring Boot/the web stack, the OSB endpoints may not be registered.

Check:

- Is the Spring Cloud Open Service Broker server dependency included in the deployed runtime artifact?
- Is the dependency marked `test`/`provided` or stripped out by packaging/shading?
- Are the Spring Boot and Spring Cloud Open Service Broker versions compatible according to the release train in use?
- Is the library's auto-configuration excluded via annotations/properties or custom configuration?
- Does the application initialize the right web application type (Servlet vs. Reactive)?
- Is there a dependency conflict preventing classes or auto-configuration from loading?

Do not only look at the build file in source control; verify the actual artifact and startup logs of the exact running version. Some dependency incompatibility errors will cause startup to fail; some configurations can cause the endpoint adapter not to register. Read the logs to distinguish between them.

If the application uses a custom `@SpringBootApplication(exclude = ...)`, inspect the list of excluded auto-configurations. If there is custom `@EnableWebMvc` or `@EnableWebFlux`, check whether that configuration alters the auto-configuration the OSB library relies on. Only remove custom configuration after confirming it is the root cause and assessing its impact on other endpoints.

## 7. Checking Whether MVC and WebFlux Match

Spring MVC and WebFlux use different web stacks and security/filter infrastructures. An application can start up while endpoints are not mapped as expected if dependencies and application types are mixed.

| Symptom | What to Check |
|---|---|
| App runs on a Servlet container | Spring MVC dependencies, `DispatcherServlet`, and MVC security configuration. |
| App runs on Reactor Netty | WebFlux dependencies, reactive OSB adapter, and `SecurityWebFilterChain`. |
| Both `spring-boot-starter-web` and `spring-boot-starter-webflux` are present | Determine the actual application type; Boot may choose MVC when both are present per auto-configuration rules. |
| Security chain does not match the stack | Check the registered chain and whether its matcher covers `/v2/catalog`. |
| Custom servlet/filter/router | Check ordering and path matchers to ensure they do not block or rewrite OSB endpoints. |

Do not manually add a `@RestController` for `/v2/catalog` just to make the 404 go away. When using Spring Cloud Open Service Broker, the server adapter library is responsible for publishing the endpoints; the application provides catalog/service implementations using the library's abstractions. Creating a duplicate controller on the same path can mask configuration errors and produce responses that violate the OSB contract.

## 8. Verifying the OSB Controller Mapping

Once you have confirmed the request reaches the right Spring Boot process, inspect the endpoint mappings. With Spring Boot Actuator, the `mappings` endpoint can show the current handler mappings:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,mappings
```

After enabling this exposure temporarily in a protected diagnostic environment, inspect:

```bash
curl -i http://127.0.0.1:8080/actuator/mappings
```

Look for the mapping corresponding to `/v2/catalog` and confirm it is registered. The `mappings` endpoint can expose application structure; do not expose it publicly. Only enable it temporarily, restrict network/authorization access, collect the needed evidence, and then disable it again.

If the mapping is missing:

- Check the server dependency and auto-configuration.
- Check the application type and conditional configuration.
- Check the context path/servlet path/base path.
- Check custom MVC/WebFlux configuration or component scanning.
- Check startup logs to see whether the OSB adapter was initialized.

If the mapping exists yet the request still returns 404, compare the path observed by the framework with the mapping path, servlet path, context path, and forwarded prefix. Check whether a custom filter/security handler is returning 404 instead of forwarding to the handler.

## 9. Checking the Catalog Service and Service/Plan Definitions

The catalog implementation is responsible for providing the services and plans advertised by the broker. However, distinguish between two situations:

- **Route `/v2/catalog` returns 404:** the request has not reached the catalog handler or the handler is not properly registered/routed.
- **Route returns 200 but the catalog is empty or missing services:** the endpoint is working; inspect the catalog implementation, profile, feature flags, service/plan data, and publishing conditions.

Spring Cloud Open Service Broker provides a catalog service abstraction; interface/model names and blocking/reactive styles vary by library version. Verify that your application's implementation is instantiated by Spring as a bean of the exact type required by the server adapter. If the implementation is outside component scan or the profile is inactive, startup logs or the condition report may show the bean is missing. Normally, catalog implementation errors surface as startup/bean errors or server errors when calling the handler; do not assume they always produce a 404.

Check the following:

- Service IDs and plan IDs are stable and non-null.
- Services have appropriate plans and valid metadata.
- The catalog bean is registered in the application context.
- The active profile/environment matches the deployment under inspection.
- No exceptions occur when building the catalog or querying configuration.
- The catalog response serializes to valid JSON containing `services` per the OSB API.

Example of a successful JSON structure:

```json
{
  "services": [
    {
      "id": "postgres-service-id",
      "name": "managed-postgresql",
      "description": "PostgreSQL database service",
      "bindable": true,
      "plans": [
        {
          "id": "postgres-small-plan",
          "name": "small",
          "description": "Small PostgreSQL plan"
        }
      ]
    }
  ]
}
```

This is a minimal example to illustrate a successful response, not a full catalog for all capabilities. When the endpoint returns 200 but the data is wrong, treat it as a catalog/configuration issue rather than a 404 routing issue.

## 10. Checking Security Filters and Authorization Matchers

Security typically returns `401` or `403` when authentication/authorization fails. However, an application can configure a custom entry point, access denied handler, or gateway policy to intentionally return 404 in order to conceal endpoints. Therefore, check security after verifying the route.

Check:

- Does the security chain have a matcher for `/v2/**`?
- Which chain has the highest-priority `@Order` for this path?
- Is there a fallback `denyAll()` chain or a custom handler returning 404?
- Is the reverse proxy stripping or failing to forward the `Authorization` header?
- Is there a rule allowing only a specific host/path/method?
- Is a CSRF filter mistakenly applied to a machine-to-machine API? Usually misconfigured CSRF causes 403 rather than 404, but read the actual response.

Do not disable Spring Security completely to test in production. Use a test profile or staging environment, then verify the security chain and credentials. If the endpoint is intentionally hidden from unauthenticated callers, test with valid credentials from an authorized access path.

## 11. The API Version Header Is Not a Path Prefix

OSB clients typically send `X-Broker-API-Version` to declare the API version. This header does not replace the `/v2/catalog` path and does not turn the endpoint into `/v2.14/catalog`.

Example:

```http
GET /v2/catalog HTTP/1.1
X-Broker-API-Version: 2.14
```

If the version header is unsupported, the broker may return a version/validation error according to the contract and implementation. That is usually distinct from a 404 route error. Check the header in the actual request and do not add the version to the URL unless your organization's custom reverse proxy/adapter explicitly defines it that way.

## 12. Checking Startup Logs and the Condition Report

A successful startup does not mean every auto-configuration was applied. Look for relevant logs:

- Spring Cloud Open Service Broker server auto-configuration.
- Web application type and server port/context path.
- Controller/handler mappings.
- Bean creation for the catalog service and service implementations.
- Security filter chains and matchers (do not enable overly verbose logging in production if it risks leaking sensitive data).
- Conditional configurations that matched or did not match.
- Dependency/version conflicts or class-loading warnings.

In local or staging environments, you can enable the debug condition report to see why auto-configurations were activated or skipped. Do not leave trace/debug security or HTTP wire logging enabled long-term in production if it can record credentials or requests containing secrets.

If the application does not have the `/v2/catalog` mapping, determine which condition prevented the adapter from being registered. Do not add a manual controller or return a fake JSON response to mask the issue; restore the server adapter with the right version and configuration.

## 13. Checking Ingress Path Rewrites

An ingress may receive `/v2/catalog` but forward a different path, such as `/catalog`, `/broker/v2/catalog`, or `/v2/v2/catalog`. Misconfigured rewrites can produce a 404 even when the application works properly.

Check three values:

1. **Client path:** the URL sent by the platform.
2. **Upstream path:** the path the ingress sends to the backend after rewriting.
3. **Application mapping:** the path registered by the Spring handler.

All three values must align according to consistent prefix rules. For example, if the app has no context path and the mapping is `/v2/catalog`, the upstream path must be `/v2/catalog`. If the app has context path `/broker`, the upstream path must include that prefix or the proxy must be configured accordingly.

Do not configure broad regex rewrites that strip every `/v2` prefix if doing so removes the version path needed by the OSB adapter. Check trailing slashes and path normalization as well; proxies may treat or normalize `/v2/catalog/` and `/v2/catalog` differently.

## 14. Cause and Resolution Matrix

| Symptom | Possible Cause | Verification Action |
|---|---|---|
| Public 404, internal 200 | Wrong ingress route/rewrite/host | Read ingress access logs and upstream path. |
| Both public and internal return 404 | Missing mapping or wrong context path | Check `/actuator/mappings`, runtime properties, and startup logs. |
| `/actuator/health` 200, `/v2/catalog` 404 | Health controller works, but OSB adapter is not registered or path differs | Verify dependency, auto-configuration, web stack, and catalog handler mapping. |
| `/broker/v2/catalog` 200, `/v2/catalog` 404 | App has `/broker` context/base path | Align registration or proxy prefix according to architecture. |
| App logs have no request, ingress logs 404 | Request is not reaching backend | Check host, route, service selector, target port, and rewrite. |
| Mapping exists but request returns 404 | Actual path differs from mapping or custom filter/handler intercepts it | Log the post-proxy path and in-app path; inspect security/router. |
| `/v2/catalog` 200 but services empty | Catalog configuration/bean returns an empty list | Check service/plan definitions, profile, and feature flags. |
| 401/403 turns into 404 behind proxy | Auth forwarding or concealment policy | Check security entry point and gateway error mapping. |
| 404 appears right after a new deployment | Artifact/version/config/route changed | Compare dependencies, image, active profile, context path, and ingress revision. |

## 15. Step-by-Step Troubleshooting Workflow

Follow these steps in order to avoid changing multiple layers at once:

1. **Record the request:** full URL, method, Host, API version header, timestamp, status, and sanitized response body.
2. **Confirm the target broker:** cross-check DNS/route/registration against the running deployment.
3. **Call the public URL:** use `curl -i -v` and valid credentials; save the request ID.
4. **Call the internal port:** bypass the ingress to separate gateway errors from application errors.
5. **Correlate logs:** ingress access logs, broker access logs, and startup logs at the same timestamp.
6. **Check path prefixes:** context path, servlet path/base path, ingress rewrite, and trailing slash.
7. **Check handler mappings:** use Actuator mappings in a protected environment or startup mapping logs.
8. **Check auto-configuration:** runtime dependencies, version compatibility, web stack, and custom configuration.
9. **Check the catalog bean:** only after the route exists, verify service/plan entries and the response body.
10. **Check security:** validate matchers, entry points, authorization, and the forwarded Authorization header.
11. **Fix one identified cause:** make minimal route/config/dependency changes; do not disable security and change paths at the same time.
12. **Regression test:** verify the internal endpoint, public route, catalog JSON, and required OSB lifecycle endpoints.

Decision diagram:

```mermaid
flowchart TD
    A[GET /v2/catalog returns 404] --> B[Call broker internal port]
    B --> C{Internal response?}
    C -->|200| D[Inspect ingress, host, rewrite and upstream port]
    C -->|404| E[Inspect context/base path and handler mappings]
    C -->|401/403| F[Inspect security chain and proxy auth forwarding]
    E --> G{OSB mapping registered?}
    G -->|No| H[Check server dependency, auto-config and web stack]
    G -->|Yes| I[Compare actual path and custom filters/router]
    H --> J[Verify catalog service after route is restored]
    I --> J
    D --> K[Retest public URL]
    F --> K
    J --> K
```

## 16. Regression Testing for `/v2/catalog`

After fixing the issue, do not only check that the endpoint returns 200 on localhost. Test across layers:

### Web/contract test

- Call `GET /v2/catalog` directly.
- Send the appropriate `X-Broker-API-Version` header.
- Verify authentication according to the configured contract.
- Verify status `200` and that the JSON contains the `services` field.
- Verify the service/plan IDs and capabilities to be published.
- Verify requests with invalid auth receive an appropriate response rather than being converted by a custom handler into a misleading one.

### Deployment smoke test

- Call the endpoint via the app's internal URL.
- Call the endpoint via the public ingress/router used by the platform.
- Confirm host/path rewrites match between staging and production.
- Confirm readiness reports ready only when the application can serve the OSB API per policy.
- Confirm Actuator mappings/health are not exposed beyond authorized scope.

Example smoke test:

```bash
curl --fail-with-body -sS \
  -H 'X-Broker-API-Version: 2.14' \
  -H 'Accept: application/json' \
  -u "$BROKER_USERNAME:$BROKER_PASSWORD" \
  https://broker.example.internal/v2/catalog
```

If CI does not have real credentials, use test secrets and a test broker environment. Do not put production credentials in pipeline logs or command arguments.

## 17. Anti-Patterns to Avoid

- **Do not create a fake controller for `/v2/catalog`:** this may make the endpoint return 200, but the response will not comply with the OSB API and it masks auto-configuration errors.
- **Do not return a static catalog from the ingress:** the catalog needs to reflect real broker services/plans and capabilities.
- **Do not change the registration URL before determining the app path:** you may just shift the failure to another endpoint or break provision/bind operations.
- **Do not disable all security:** a 404 may be caused by routing; disabling auth does not fix mappings and leaves the broker exposed.
- **Do not expose `/actuator/mappings` publicly:** this endpoint can reveal the internal structure of the application.
- **Do not add the `/v2` prefix twice:** the OSB version path is already part of the standard endpoint.
- **Do not treat health `UP` as proof the OSB API is ready:** health and handler mappings are two separate checks.
- **Do not restart repeatedly before collecting logs:** restarts can wipe transient evidence and do not fix route configuration.

## 18. Troubleshooting Completion Checklist

- Determined whether the 404 response comes from ingress/proxy or Spring Boot.
- Confirmed the platform calls the right hostname, route, port, and path.
- Context path, servlet path/base path, and rewrites align with `/v2/catalog`.
- Spring Cloud Open Service Broker server dependency is present in the runtime artifact.
- OSB auto-configuration and handler mappings are registered.
- MVC/WebFlux stack and security chain match the runtime.
- Catalog service is instantiated and returns valid services/plans.
- API version header is sent properly and not concatenated into the URL.
- Security/authorization is not unintentionally concealing the route.
- Both public and internal endpoints are verified after changes.
- No Actuator diagnostic endpoints or secrets are exposed in logs.
- Regression/smoke tests are in place to catch similar issues after deployments.

When a broker starts up but `/v2/catalog` returns 404, begin by calling the endpoint via the internal port to separate ingress errors from application errors. Then inspect path prefixes, handler mappings, dependencies/auto-configuration, and the web stack; inspect catalog data only after the route exists. This workflow fixes the exact failing layer, preserves security, and ensures the restored endpoint remains compliant with the OSB API.
