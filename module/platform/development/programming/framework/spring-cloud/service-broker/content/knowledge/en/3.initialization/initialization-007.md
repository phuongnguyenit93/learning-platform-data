# Customizing Paths with spring.cloud.openservicebroker.base-path

Spring Cloud Open Service Broker exposes HTTP endpoints for a platform to communicate with a service broker according to the Open Service Broker API (OSB API). Under the standard configuration, API endpoints live under the `/v2` version path, such as `GET /v2/catalog` to retrieve the service catalog or `PUT /v2/service_instances/{instance_id}` to request provisioning a service instance.

In real-world environments, a broker may be deployed behind a reverse proxy, an API gateway, or share a domain with other applications. In that case, operators may need to mount the broker API under a custom prefix, for example `/platform-broker/v2`. Spring Cloud Open Service Broker supports configuring this base path via the `spring.cloud.openservicebroker.base-path` property.

This lesson explains the meaning of the property, how to configure it in Spring Boot, how to determine the actual URL the platform must call, its relationship to the context path and reverse proxies, and how to troubleshoot when endpoints do not respond. The material applies to broker projects built with Spring Cloud, where catalog, plan, provision, update, binding, and deprovision are served through the same API.

## 1. The OSB API Base Path

The OSB API defines the HTTP endpoints a platform uses to interact with a broker. Representative endpoints include:

| Function | Default Path |
|---|---|
| Fetch catalog | `GET /v2/catalog` |
| Create service instance | `PUT /v2/service_instances/{instance_id}` |
| Read operation status | `GET /v2/service_instances/{instance_id}/last_operation` |
| Update service instance | `PATCH /v2/service_instances/{instance_id}` |
| Create service binding | `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` |
| Delete service binding | `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` |
| Delete service instance | `DELETE /v2/service_instances/{instance_id}` |

These paths are the broker API routes. They are not names of services, plans, or instances. `instance_id` and `binding_id` are identifiers sent by the platform in each request.

The **base path** is the path prefix preceding the functional routes. In the default configuration, this is typically `/v2`. When changing the base path to `/platform-broker/v2`, the corresponding endpoints become:

| Function | Customized Path |
|---|---|
| Fetch catalog | `GET /platform-broker/v2/catalog` |
| Create service instance | `PUT /platform-broker/v2/service_instances/{instance_id}` |
| Read operation status | `GET /platform-broker/v2/service_instances/{instance_id}/last_operation` |
| Update service instance | `PATCH /platform-broker/v2/service_instances/{instance_id}` |
| Create service binding | `PUT /platform-broker/v2/service_instances/{instance_id}/service_bindings/{binding_id}` |
| Delete service binding | `DELETE /platform-broker/v2/service_instances/{instance_id}/service_bindings/{binding_id}` |
| Delete service instance | `DELETE /platform-broker/v2/service_instances/{instance_id}` |

You can visualize how the path is assembled as follows:

~~~text
Endpoint URL
    = scheme + host + base path + route

Example:
    https://broker.example.com
    + /platform-broker/v2
    + /catalog

Result:
    https://broker.example.com/platform-broker/v2/catalog
~~~

The base path lets deployment teams control where the entire OSB API is exposed. Changing it affects every broker endpoint, so the platform, gateway, and test configuration must all use the same path.

## 2. The spring.cloud.openservicebroker.base-path Property

Spring Cloud Open Service Broker provides the configuration property:

~~~properties
spring.cloud.openservicebroker.base-path=/platform-broker/v2
~~~

This property specifies the path prefix used by the framework to map OSB endpoints. If the application does not declare a custom value, the framework uses its library version's default path, typically `/v2`.

When configured as:

~~~yaml
spring:
  cloud:
    openservicebroker:
      base-path: /platform-broker/v2
~~~

the catalog route is exposed at:

~~~http
GET /platform-broker/v2/catalog
~~~

Instance and binding management routes are placed under the same base path. As a result, the broker can be deployed under a custom-prefixed URL without changing individual controllers or rewriting every endpoint.

Understand the three parts clearly:

- `spring.cloud.openservicebroker`: configuration group for Spring Cloud Open Service Broker.
- `base-path`: property defining the base path for OSB routes.
- `/platform-broker/v2`: application-chosen value forming the API prefix.

The example value `/platform-broker/v2` merely illustrates a deployment prefix. Choose a path that fits your actual environment's network architecture and platform configuration.

### 2.1. Keeping the API Version Segment in the Path

The OSB API uses the `/v2` path namespace for version 2 endpoints. When adding a deployment prefix, it is generally best to keep `/v2` at the end of the base path, for example:

~~~text
/v2
/broker/v2
/platform/services/broker/v2
/internal/osb/v2
~~~

This naming convention helps operators clearly recognize OSB API v2 when viewing URLs in gateways, logs, or platform configurations.

The base path is an HTTP routing setting. It does not replace the API version header sent by the platform under the OSB contract. For example, the `X-Broker-API-Version` header is still handled according to the specification versions supported by the broker. Changing the URL does not automatically upgrade or downgrade broker capabilities.

### 2.2. Choosing a Base Path Deliberately

A base path should be short, stable, and unambiguous relative to other administrative routes. Avoid changing it arbitrarily between releases, because platforms already registered with the old URL may fail to reach endpoints after the path changes.

Several selection guidelines:

- Use a consistent convention across all environments, changing only the hostname or prefix when deployment architecture requires it.
- Do not use temporary environment names like `/test-new-2` as a long-term official path.
- Avoid collisions with admin pages, actuator paths, or application business APIs.
- Document the base path in deployment docs and platform broker registration configs.
- Check trailing/leading slash normalization rules for your framework version; use a clean, consistent value, typically starting with `/`.

## 3. Configuration in Spring Boot

Spring Boot supports declaring properties in `application.yml` or `application.properties`. For hierarchical configuration, YAML makes the Spring Cloud Open Service Broker property group easy to read.

### 3.1. Configuring via application.yml

Example mounting the broker at `/platform-broker/v2`:

~~~yaml
spring:
  application:
    name: postgres-service-broker

  cloud:
    openservicebroker:
      base-path: /platform-broker/v2
~~~

In the configuration above, `spring.application.name` sets the Spring Boot application name. `spring.cloud.openservicebroker.base-path` sets the broker API base path. The two properties serve different purposes.

When the application runs on the domain `broker.example.com`, the expected catalog URL is:

~~~text
https://broker.example.com/platform-broker/v2/catalog
~~~

Other endpoints are derived from the same base path. There is no need to declare separate `catalog-path`, `provision-path`, or `binding-path` properties when the framework already provides those routes.

### 3.2. Configuring via application.properties

If the project uses a properties file, you can declare the same property on one line:

~~~properties
spring.application.name=postgres-service-broker
spring.cloud.openservicebroker.base-path=/platform-broker/v2
~~~

Both YAML and properties configurations are semantically equivalent. Choose one style consistent with your project's existing setup to avoid duplicate definitions that make the effective configuration hard to trace.

### 3.3. Profile-Specific Configuration

An application may run in multiple environments. If each environment has different routing requirements, you can set the base path in the corresponding profile file.

Example:

~~~yaml
# application.yml
spring:
  cloud:
    openservicebroker:
      base-path: /v2
~~~

~~~yaml
# application-prod.yml
spring:
  cloud:
    openservicebroker:
      base-path: /platform-broker/v2
~~~

When running with the `prod` profile, the profile configuration takes effect according to Spring Boot's property precedence rules. Ensure the production platform is registered with the new URL.

Avoid having multiple configuration sources set conflicting values without knowing which source takes precedence. Common sources include config files, environment variables, command-line arguments, and container deployment settings.

### 3.4. Overriding with Environment Variables

Spring Boot's environment variable mapping rules allow hierarchical properties to be expressed in uppercase with underscores. The corresponding variable name is:

~~~text
SPRING_CLOUD_OPENSERVICEBROKER_BASE_PATH
~~~

Example in a container environment:

~~~yaml
services:
  service-broker:
    image: example/postgres-service-broker:1.0
    environment:
      SPRING_CLOUD_OPENSERVICEBROKER_BASE_PATH: /platform-broker/v2
~~~

This is an illustrative container environment configuration; adjust the image, network, and security settings for your actual deployment system.

Using environment variables is useful when a single image serves multiple environments. Deployment teams can change the path without repackaging the application. Verify that the environment variable is passed to the right container and is not overridden by a higher-precedence configuration source.

### 3.5. Overriding with Command-Line Arguments

You can pass the value directly when launching the application:

~~~bash
java -jar service-broker.jar \
  --spring.cloud.openservicebroker.base-path=/platform-broker/v2
~~~

Command-line arguments are convenient for testing or certain deployment scripts. In production environments, manage values via the configuration system or platform environment variables for easier control and auditing.

## 4. How Does Base Path Differ from Spring Boot's Context Path?

This is a common source of confusion when deploying a broker. `spring.cloud.openservicebroker.base-path` belongs to the routing configuration of OSB endpoints. Meanwhile, `server.servlet.context-path` is the context path of a web application running on a Servlet container.

Example:

~~~yaml
spring:
  cloud:
    openservicebroker:
      base-path: /platform-broker/v2

server:
  servlet:
    context-path: /broker-app
~~~

In a Spring MVC application running with this Servlet configuration, the exposed path can include both the context path and the base path:

~~~text
/broker-app/platform-broker/v2/catalog
~~~

Verify this combination against your project's web stack and Spring Cloud Open Service Broker version. If the application uses WebFlux, do not mechanically apply Servlet-specific properties; check the corresponding server configuration.

The two properties address two different layers:

| Property | Scope | Example |
|---|---|---|
| `spring.cloud.openservicebroker.base-path` | OSB route prefix mapped by the framework | `/platform-broker/v2` |
| `server.servlet.context-path` | Context path of the Servlet application | `/broker-app` |
| `server.port` | HTTP port the application listens on | `8080` |

If you only need to relocate the OSB API within the application, start with `base-path`. If you need to mount the entire application under a URL prefix, `context-path` may be appropriate. Do not change both properties simultaneously without verifying the resulting URL, as it is easy to create duplicated paths or configurations that do not match the platform.

## 5. Integrating with a Reverse Proxy or API Gateway

In production environments, a broker usually does not expose the Spring Boot application port directly. A reverse proxy or API gateway often handles TLS termination, hostname/path routing, access control, and forwarding requests to the broker.

Example architecture:

~~~mermaid
flowchart LR
    P[Cloud Foundry or OSB client] -->|HTTPS| G[Reverse proxy / API gateway]
    G -->|Internal HTTP| B[Spring Boot service broker]
    B --> C[Spring Cloud Open Service Broker]
    C --> D[Catalog and lifecycle handlers]
~~~

Suppose the platform accesses:

~~~text
https://services.example.com/platform-broker/v2/catalog
~~~

There are two common routing patterns.

### 5.1. Gateway Preserves the Prefix

The gateway forwards the full path `/platform-broker/v2/catalog` unchanged to the broker. In that case, the backend application must map the route matching `/platform-broker/v2/catalog`.

`spring.cloud.openservicebroker.base-path` can be set to `/platform-broker/v2`, depending on how the gateway forwards requests and how the framework maps routes.

### 5.2. Gateway Strips the Prefix Before Forwarding

The gateway may accept the public request at `/platform-broker/v2/catalog` and strip `/platform-broker` before forwarding to the backend. The backend then receives:

~~~text
/v2/catalog
~~~

In this model, the application's base path can remain `/v2`. The platform still uses the public URL prefixed with `/platform-broker/v2`.

It is crucial to distinguish the **public path** called by the platform from the **upstream path** received by the backend. The two paths may be identical or different depending on the proxy's rewrite rules.

Illustrative Nginx example where the proxy strips the public prefix:

~~~nginx
location /platform-broker/ {
    proxy_pass http://service-broker:8080/;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
~~~

Trailing `/` handling in `location` and `proxy_pass` affects how Nginx rewrites the URI. Therefore, verify the actual upstream URL in a test environment before promoting to production. The snippet above only illustrates path rewriting; adjust it to match your topology and proxy rules.

### 5.3. Registering the Correct URL on the Platform

The platform must be configured with a reachable public URL for the catalog, for example:

~~~text
https://services.example.com/platform-broker/v2
~~~

Depending on the platform and broker registration tool, the endpoint field may expect the root URL or a specific API URL. Follow your platform's registration contract and inspect the actual requests sent to the broker.

If the broker serves the catalog at an internal URL while the platform calls a different public URL, re-check rewrite and routing rules. Never register an internal backend URL as the platform endpoint if the platform cannot reach that network.

## 6. Base Path and OSB API Version

The base path is part of the route URL. The OSB API version also involves the version header sent by the client. Manage these two concepts independently.

Example request:

~~~http
GET /platform-broker/v2/catalog HTTP/1.1
Host: services.example.com
X-Broker-API-Version: 2.14
Authorization: Basic <credentials>
~~~

In this example:

- `/platform-broker/v2` is the customized base path.
- `/catalog` is the route for fetching the catalog.
- `X-Broker-API-Version` indicates the OSB API version the client wants to use.
- `Authorization` carries authentication credentials as configured between platform and broker.

Do not treat changing `/v2` in the URL as a way to upgrade the API. If the broker supports a newer OSB API version, verify that the framework and handler implementations are compatible with that version, and check header requirements and protocol behaviors.

When designing paths, keep `/v2` in the base path if the framework and platform follow OSB API v2 endpoint conventions. If there is a reason to use a different URL structure, verify your library version's configurability, platform-supported specifications, and endpoint registration behavior before deploying.

## 7. Verifying Endpoints After Configuration

After changing the base path, verify that the application starts with the expected configuration and that endpoints are mapped properly.

### 7.1. Checking the Catalog

The catalog is a convenient endpoint for confirming the broker is reachable at the base path. Example:

~~~bash
curl -i \
  -H "X-Broker-API-Version: 2.14" \
  -u broker-user:broker-password \
  https://localhost:8443/platform-broker/v2/catalog
~~~

This is an illustrative request. Replace hostname, port, credentials, and API version for your environment. Never put real passwords into shell history or shared documentation; in production, use an appropriate secret management mechanism.

If the path is right, authentication succeeds, and the broker has a catalog, the response will contain the list of services. If you receive `404 Not Found`, determine whether the request reached the right application and whether the backend base path matches the path forwarded by the proxy.

### 7.2. Checking Other Routes

Do not test only the catalog and assume the entire API works. Verify provision, last operation, binding, and deprovision routes in an integration environment with test data.

Example paths to verify:

~~~text
GET    /platform-broker/v2/catalog
PUT    /platform-broker/v2/service_instances/{instance_id}
GET    /platform-broker/v2/service_instances/{instance_id}/last_operation
PATCH  /platform-broker/v2/service_instances/{instance_id}
PUT    /platform-broker/v2/service_instances/{instance_id}/service_bindings/{binding_id}
DELETE /platform-broker/v2/service_instances/{instance_id}/service_bindings/{binding_id}
DELETE /platform-broker/v2/service_instances/{instance_id}
~~~

State-mutating requests must be executed against test instances and bindings with valid parameters and permissions. Never run test provision or deprovision commands against production resources.

### 7.3. Checking After Restarts

If configuration comes from environment variables, profiles, or command-line arguments, verify that the expected configuration is loaded after restarting the application. Changing a local config file on a developer machine does not guarantee production containers received the same value.

In multi-replica deployments, all replicas of the same broker must have consistent route configuration. If replicas map different base paths, requests may succeed or fail intermittently depending on which instance the load balancer selects.

## 8. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check and Resolve |
|---|---|---|
| `404 Not Found` at the new URL | Base path not applied or client calling the wrong URL | Check effective configuration and backend routes |
| Catalog works, but provision returns 404 | Gateway rewrites only some routes or instance routes are not forwarded | Check proxy rules across the full prefix |
| URL has a duplicated prefix, e.g. `/broker/broker/v2` | Both context path and base path contain the prefix, or proxy prepends prefix twice | Trace public path vs. upstream path and remove the duplicate prefix |
| Request reaches backend but hits wrong route | Proxy strips or preserves a prefix differently from app config | Inspect the exact path received by the backend |
| Some replicas return 404 while others succeed | Inconsistent base path configuration across replicas | Synchronize deployment config and re-rollout |
| Platform cannot fetch catalog after path change | Broker registration URL on the platform still points to the old path | Update the broker endpoint on the platform per admin procedures |
| Request rejected before reaching handler | Incompatible TLS, authentication, gateway policy, or network rules | Inspect gateway logs, TLS status, and auth configuration |
| URL is right, but client reports API version error | `X-Broker-API-Version` header is outside the range supported by the broker | Check client version, framework version, and compatibility spec |

### 8.1. Distinguishing Routing Errors from Authentication Errors

`404 Not Found` usually suggests an unmapped route or a request hitting the wrong application. `401 Unauthorized` or `403 Forbidden` generally indicates the request reached an authentication/authorization check, but credentials were invalid or permissions were insufficient.

However, gateways can deliberately return error codes to obscure resources. Cross-reference responses with gateway and broker logs while avoiding writing credentials or sensitive payloads into logs.

### 8.2. Changing the Base Path Changes the Integration Endpoint

If the platform already registered the broker at `/v2`, changing the base path to `/platform-broker/v2` can cause the platform to continue calling the old path and fail. Coordinate updating the broker registration configuration, verify cutover behavior, and choose an appropriate deployment window.

For production systems, a transition period may be needed during which the gateway serves both the old and new routes within allowed bounds. If maintained in parallel, both routes must target the same broker and enforce identical security policies. Once the platform has switched to the new URL and verified operation, remove the old route according to operational plans.

## 9. Security When Exposing the API Under a Custom Base Path

A base path is strictly a URL routing setting, not a security mechanism. Putting an API behind an obscure path does not replace authentication, authorization, or transport encryption.

When deploying a broker, ensure you:

- Use HTTPS for connections from the platform to the public endpoint.
- Protect broker credentials and never log passwords, tokens, or secrets.
- Allow only authorized sources to access service management endpoints.
- Do not expose admin or actuator endpoints under the same access policy as the OSB API unless intentional.
- Configure the proxy to forward required headers accurately and never trust spoofed headers from external clients.
- Inspect both public and internal URLs to avoid accidentally exposing the broker on an uncontrolled network.

In particular, never assume a custom base path like `/hidden-broker/v2` makes an endpoint secure. Anyone with network access can still probe or discover URLs. Security must rely on TLS, authentication, authorization, network policies, and secret management.

## 10. Recommended Configuration Workflow

When changing the base path in a Spring Cloud Service Broker project, follow this sequence:

1. Identify the current URL called by the platform and the path received by the backend.
2. Choose the new base path, keeping the `/v2` convention if maintaining OSB API v2 endpoints.
3. Declare `spring.cloud.openservicebroker.base-path` in the environment-appropriate configuration.
4. Determine whether the gateway preserves or strips the prefix before forwarding requests.
5. Update the broker registration URL on the platform to match the exact public endpoint.
6. Restart or roll out the application to load the new configuration.
7. Verify the catalog and lifecycle routes in a test environment.
8. Verify logs, authentication, TLS, and behavior across replicas.
9. Update operational documentation so developers and platform administrators use the same URL.

This sequence avoids situations where the Spring application has updated its routes while the platform or gateway still uses the old configuration.

## 11. Complete Example: Broker Under the /platform-broker/v2 Prefix

Suppose an organization deploys a Spring Boot service broker on internal port 8080. An API gateway exposes the broker via the hostname `services.example.com` with the prefix `/platform-broker/v2`.

Application configuration:

~~~yaml
spring:
  application:
    name: postgres-service-broker
  cloud:
    openservicebroker:
      base-path: /platform-broker/v2

server:
  port: 8080
~~~

If the gateway preserves the URI when forwarding, the backend application must receive requests at `/platform-broker/v2/...`. If the gateway strips `/platform-broker` before forwarding, the backend application must be configured and mapped for the remaining path, such as `/v2/...`.

The platform uses the public endpoint:

~~~text
https://services.example.com/platform-broker/v2
~~~

When the platform requests the catalog, the flow is:

1. The platform sends `GET /platform-broker/v2/catalog` over HTTPS.
2. The gateway checks access policies and forwards the request according to rewrite rules.
3. The Spring application receives the request on the route matching the effective base path.
4. Spring Cloud Open Service Broker processes the catalog endpoint.
5. The broker returns the list of services and plans per catalog configuration.
6. The gateway forwards the response back to the platform.

Provision, update, binding, and deprovision requests flow through the same prefix. Resource lifecycle logic remains handled by the broker's business components.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant G as API Gateway
    participant A as Spring Boot Broker
    participant F as Open Service Broker Framework
    P->>G: GET /platform-broker/v2/catalog
    G->>A: Forward request per path mapping
    A->>F: Route to OSB catalog endpoint
    F-->>A: Catalog response
    A-->>G: HTTP response
    G-->>P: List of services and plans
~~~

This example shows that the base path is part of the connectivity contract between the platform, gateway, and broker. Every component must agree on the path it sends, receives, or forwards.

## 12. Pre-Production Configuration Checklist

- [ ] Current base path and target base path are clearly identified.
- [ ] `spring.cloud.openservicebroker.base-path` is properly declared in the active configuration source.
- [ ] Base path value is consistent across all broker replicas.
- [ ] OSB API base path is distinguished from `server.servlet.context-path`.
- [ ] It is confirmed whether the gateway preserves or rewrites the URL prefix.
- [ ] The path received by the backend matches the route mapped by the application.
- [ ] The platform is configured with the exact public endpoint.
- [ ] Catalog and lifecycle endpoints have been verified.
- [ ] The OSB API version header continues to be sent and handled properly.
- [ ] TLS, authentication, authorization, and network policies have been verified.
- [ ] Logs contain no credentials or secrets.
- [ ] A transition plan exists if the platform is already using the old endpoint.

`spring.cloud.openservicebroker.base-path` is the central configuration point for customizing the prefix of OSB endpoints in a Spring application. When using this property, clearly establish the public URL, backend path, and gateway rewrite rules. A proper configuration ensures the platform can reach the catalog and all lifecycle routes through a single stable endpoint while authentication and security remain fully enforced.
