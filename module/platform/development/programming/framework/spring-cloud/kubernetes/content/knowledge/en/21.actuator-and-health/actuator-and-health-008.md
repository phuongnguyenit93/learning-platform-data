# Securing Refresh and State-Changing Endpoints

## Objectives and Scope

In the **Actuator and Health** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you through controlling administrative operations that can mutate a running application: refreshing configuration, changing log levels, updating the Environment, restarting, or shutting down the application.

The practice context is `order-service` running multiple Pods on Kubernetes. Configuration Watcher needs to send refresh notifications when a ConfigMap or Secret changes. Kubelet needs to read probes, Prometheus needs to scrape metrics, while business callers must not be able to trigger administrative actions.

Expected outcomes:

- Enable and expose only the endpoints actually needed.
- Enforce authorization by identity, operation, and HTTP method.
- Design a secure call path for Configuration Watcher.
- Understand that Kubernetes RBAC, NetworkPolicy, and Spring Security protect different layers.
- Keep probes working without opening all of Actuator.
- Verify both permitted and denied scenarios.

The examples use a Servlet/Spring MVC application on the JVM with Spring Boot 3.5, Spring Security 6.5, Spring Cloud Commons 4.3, and Spring Cloud Kubernetes 3.3; Spring Cloud dependencies are managed via a compatible BOM. WebFlux uses a different security API; do not copy Servlet's `SecurityFilterChain` directly to WebFlux.

## 1. State-Changing Endpoints Are an Operational Privilege

### 1.1 Refresh Is Not a Health Check

`POST /actuator/refresh` can reload configuration and refresh beans in refresh scope. Even without a request body, it causes state changes inside the process. Do not use it as a readiness probe or a periodic poll just to see if the application is alive.

Effects to consider include bean recreation, business policy shifts, credential rotation, or triggering new outbound connection attempts. A method-level successful refresh also does not prove every lazy target has re-initialized or every replica has applied the configuration.

Spring Cloud Context also offers other administrative capabilities such as Environment updates, restarts, and lifecycle operations depending on enabled endpoints. See [Spring Cloud Context: Endpoints](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#_endpoints).

| Capability | Permission Category to Consider | Baseline Policy |
| --- | --- | --- |
| GET liveness/readiness | Minimal status read | Allow kubelet on exact probe paths |
| GET metrics | Operational telemetry read | Dedicated monitoring identity |
| POST refresh | In-process configuration mutation | Dedicated refresh-authorized caller |
| POST Environment | Direct mutation of runtime configuration | Keep disabled unless explicitly needed |
| Log level changes | State and log volume mutation | Separate operational role, audited |
| Restart, shutdown, pause/resume | Application lifecycle control | Do not grant to refresh callers by default |
| Reading heap dump, env, configprops | Reading potentially sensitive data | Do not treat as ordinary monitoring read |

This is a recommended privilege classification. Any specific endpoint exists only if the corresponding dependency, auto-configuration, and version configuration create it.

### 1.2 Refresh Permission and Source-Edit Permission Are Distinct

A caller authorized to refresh typically does not send new key-value pairs in the body to dictate which keys get loaded. It tells the application to re-read its configured sources. Consequently, securing the endpoint is insufficient if another identity can tamper with a ConfigMap, Secret, or config source the application trusts.

Conversely, someone permitted to edit a source can indirectly trigger a refresh via Watcher. Both paths must be governed:

~~~text
Permission to edit source -> source changes -> Watcher -> refresh
Permission to call endpoint -> refreshes the sources the application currently trusts
~~~

If only a subset of business keys should ever change, enforce restrictions in the source model, validation, and update workflow. The key list returned by the refresh endpoint is not a write-permission allowlist.

## 2. Distinguish the Protection Layers

| Layer | Question Answered | What It Does Not Replace |
| --- | --- | --- |
| Endpoint access | Does the application allow the endpoint operation to exist? | Authenticating HTTP callers |
| HTTP/JMX exposure | Which transport exposes the endpoint? | Per-caller authorization |
| Spring Security | Who is the caller, what authorities do they hold, what may they invoke? | Network isolation or ConfigMap edit rights |
| TLS/mTLS | How are transport confidentiality and TLS-layer identity protected? | Business authorization unless explicitly mapped |
| NetworkPolicy | Which Pods/namespaces/IPs can connect to the port? | Rules by URL, HTTP method, or JWT scope |
| Kubernetes RBAC | Which identity can act on resources in the API server? | HTTP rules inside the Spring application |
| Audit and rate controls | Who requested the operation, and is repetition abnormal? | Layers that prevent unauthorized access |

Spring Boot 3.5 separates endpoint access from endpoint exposure. Setting `access: unrestricted` permits the endpoint operation to run; it does not disable authentication or allow anonymous HTTP calls. See [Spring Boot: Controlling Access and Exposing Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

For instance, a Role allowing a service account to `list configmaps` does not grant permission to invoke `POST /actuator/refresh`. The two requests go to two different servers and are governed by two different policies.

## 3. Design an Authorization Matrix Before Configuring

Suppose the system uses OAuth 2.0 JWTs with audience `order-service` and the following scopes:

| Caller | Authority After Authentication | Expected Permission |
| --- | --- | --- |
| Kubelet | Sends no application credentials in this sample | GET exact two probe URLs |
| Prometheus | `SCOPE_observe.read` | GET exposed health/metrics |
| Refresh controller | `SCOPE_config.refresh` | POST refresh |
| Order-reading API caller | `SCOPE_orders.read` | GET designated business APIs |
| Token with wrong audience, expired, or bad signature | No valid Authentication | Rejected |
| Valid token lacking required scope | Insufficient authority for operation | Rejected |

Scope names in this table are application design choices. Your Authorization Server must actually issue them to the right clients. Spring Security maps JWT scopes to authorities prefixed with `SCOPE_` by default; issuer and audience settings must match the issued tokens. See [OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/jwt.html).

Separating scopes keeps a metrics-only token from triggering refresh. Avoid any rule shaped like "any valid token can run every Actuator operation".

If one credential is shared across all Watchers, monitoring tools, and operators, revoking access and tracing actions become much harder. Use separate role-scoped identities and appropriate credential lifetimes.

## 4. Open Only the Necessary Endpoints

### 4.1 Minimal Dependencies for the Example

Assume the project already has the web starter and Kubernetes config loading. The security example requires:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

The refresh endpoint requires Spring Cloud Context, usually pulled in by related starters; if declared directly, use `org.springframework.cloud:spring-cloud-context` managed by the BOM. The Prometheus endpoint requires `io.micrometer:micrometer-registry-prometheus`; drop it from exposure if unused.

### 4.2 Configuration Opening Only What Was Chosen

Example `application.yml`:

~~~yaml
server:
  port: 8080

spring:
  application:
    name: order-service
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: ${OPS_ISSUER_URI}
          audiences:
            - order-service

management:
  server:
    port: 9090
  endpoints:
    access:
      default: none
    web:
      exposure:
        include: health,refresh,prometheus
    jmx:
      exposure:
        exclude: "*"
  endpoint:
    health:
      access: read-only
      show-details: never
      show-components: never
      probes:
        enabled: true
    prometheus:
      access: read-only
    refresh:
      access: unrestricted
    env:
      access: none
      post:
        enabled: false
    shutdown:
      access: none
~~~

Key highlights:

- Default access is `none`; needed endpoints are enabled explicitly.
- Do not use `web.exposure.include: "*"` when only refresh is needed.
- Health and Prometheus only require read operations.
- Refresh performs a write/mutating operation, so it cannot be `access: read-only`.
- HTTP security and JMX are separate access paths; the sample exposes no endpoints over JMX.
- `show-details: never` and `show-components: never` keep probes returning minimal info.

If an environment sets `management.endpoints.access.max-permitted=read-only`, that global ceiling can block refresh even when refresh itself is `unrestricted`. Inspect effective configuration if an endpoint fails to appear.

The configuration above assumes a dedicated management port `9090`, base path `/actuator`, and no extra management context path. It does not configure TLS yet; the HTTPS section below must be added before sending credentials over an administrative path not already protected by an equivalent transport layer.

## 5. Authorize by Endpoint and HTTP Method

### 5.1 Two Scoped Filter Chains

The example below uses only Bearer JWTs for authenticated requests, without form login, HTTP Basic, or session cookies for operational privileges:

~~~java
package com.example.orders.security;

import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.AndRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Configuration(proxyBeanMethods = false)
public class SecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorChain(HttpSecurity http) throws Exception {
        RequestMatcher refreshPost = new AndRequestMatcher(
                EndpointRequest.to("refresh"),
                request -> HttpMethod.POST.matches(request.getMethod()));

        RequestMatcher monitoringGet = new AndRequestMatcher(
                EndpointRequest.to("health", "prometheus"),
                request -> HttpMethod.GET.matches(request.getMethod()));

        http
            .securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET,
                    "/actuator/health/liveness",
                    "/actuator/health/readiness")
                    .permitAll()
                .requestMatchers(refreshPost)
                    .hasAuthority("SCOPE_config.refresh")
                .requestMatchers(monitoringGet)
                    .hasAuthority("SCOPE_observe.read")
                .anyRequest().denyAll())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .requestCache(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .logout(AbstractHttpConfigurer::disable)
            .csrf(AbstractHttpConfigurer::disable)
            .oauth2ResourceServer(resourceServer -> resourceServer
                .jwt(Customizer.withDefaults()));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .requestCache(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .logout(AbstractHttpConfigurer::disable)
            .oauth2ResourceServer(resourceServer -> resourceServer
                .jwt(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

The sample illustrates only an order-reading business API; other URLs are denied. When integrating into a project with other APIs, add intentional business rules to the second chain.

Rationale for these decisions:

1. `EndpointRequest` matches Actuator by registered endpoint rather than relying solely on URL prefixes.
2. Only `POST` to refresh is granted to `SCOPE_config.refresh`; this permission does not open arbitrary methods or endpoints.
3. The two probe URLs are permitted individually; `permitAll` is not applied to `/actuator/**`.
4. The monitoring rule allows GET only on the chosen read endpoints.
5. `anyRequest().denyAll()` in the Actuator chain keeps new endpoints denied by default.
6. The second chain has no `securityMatcher`, so it handles remaining requests; never leave a group of URLs outside all filter chains.
7. A token holding only `orders.read` cannot trigger refresh even though it is valid for the application.

When you declare your own `SecurityFilterChain`, Spring Boot hands HTTP security control over to your configuration; do not assume all prior default Actuator rules continue applying automatically. Filter chain selection rules and the consequences of unmatched chains are described in [Spring Security: Java Configuration](https://docs.spring.io/spring-security/reference/6.5/servlet/configuration/java.html).

### 5.2 Why Is CSRF Disabled in This Management Chain?

The sample disables CSRF **inside an Actuator chain dedicated to machine callers using Bearer tokens**, under specific assumptions:

- Credentials are explicitly sent in the `Authorization: Bearer …` header.
- No session cookies, form logins, or HTTP Basic are used to authenticate administrative operations.
- Browsers do not automatically attach an application-accepted credential to this endpoint via session cookies.
- Network and transport layers remain protected so tokens are not leaked.

This is not a reason to disable CSRF across every chain in the application. Setting `STATELESS` alone is insufficient to conclude CSRF is unneeded: any authentication mechanism automatically attached by browsers still needs separate assessment. If managing via a browser with sessions/cookies, keep CSRF protection enabled and send CSRF tokens properly. See [Spring Security: CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html).

CORS does not replace authentication, authorization, or CSRF. A strict CORS policy does not stop machines inside the cluster from sending HTTP requests directly to the endpoint.

### 5.3 Probe Paths and Context Path Must Align

`EndpointRequest` helps match endpoints, yet the two permitted probe paths in the sample remain literal URL strings. When changing the base path or adding `/livez`, `/readyz`, update security matchers accordingly and verify on every port.

Allowing anonymous reads on exact probes does not mean anonymous callers should see the whole health tree. Never let a group override `show-details` to `always` and accidentally leak metadata, internal addresses, or dependency details via probes.

If kubelet accidentally sends a malformed or expired Bearer token, the authentication filter can still reject it before reaching the permit rule. Probes in this sample do not need an application token.

## 6. Protect the Transport Channel and Separate the Management Port

A Bearer token grants authority to whoever possesses it. Separating the management port helps organize network paths, yet by itself it neither encrypts traffic nor authenticates callers.

You can configure HTTPS directly on the management server by adding these properties under the existing `management.server` section:

~~~yaml
ssl:
  enabled: true
  key-store: file:/etc/ops-tls/server.p12
  key-store-type: PKCS12
  key-store-password: ${OPS_TLS_KEYSTORE_PASSWORD}
~~~

Keystores and passwords are supplied via a Secret/secret store mechanism; never commit real values to repositories or logs. Certificates must have SANs matching the hostname callers use, and clients must trust the corresponding CA.

Another option is TLS/mTLS via a proxy or service mesh. When using one, ensure no direct path bypasses the trusted authentication layer. If a proxy authenticates the workload while the application still requires a Bearer JWT as in this sample, the caller/proxy still needs to supply a valid JWT; an mTLS certificate does not synthesize `SCOPE_config.refresh` inside Spring.

For probes targeting HTTPS port `9090`, a configuration fragment can look like:

~~~yaml
readinessProbe:
  httpGet:
    scheme: HTTPS
    path: /actuator/health/readiness
    port: 9090
  periodSeconds: 5
  timeoutSeconds: 2
livenessProbe:
  httpGet:
    scheme: HTTPS
    path: /actuator/health/liveness
    port: 9090
  periodSeconds: 10
  timeoutSeconds: 2
~~~

Kubelet HTTP probes using HTTPS skip server certificate verification per Kubernetes probe behavior. Therefore, HTTPS probes do not replace CA/hostname verification by real administrative clients. See [Kubernetes: HTTP probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Checking probes only on a separate management port also does not prove the business HTTP server is accepting connections; probe port selection must be verified alongside your availability design.

## 7. Letting Configuration Watcher Call with the Right Identity

### 7.1 The Real Call Path

With the HTTP implementation, Watcher locates instances via DiscoveryClient and sends a request to the refresh endpoint. If the application uses a non-default management port/path, the default target is no longer valid. Configure the `boot.spring.io/actuator` annotation on the Service or set Watcher's actuator port/path to match the deployment. See [Configuration Watcher: HTTP Implementation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html#_http_implementation).

Example annotation when the application enables HTTPS on port `9090`:

~~~yaml
metadata:
  annotations:
    boot.spring.io/actuator: https://:9090/actuator
~~~

This is only a Service metadata fragment. The annotation describes the call target; it carries no credentials and does not configure CA trust, client certificates, or Bearer tokens.

A complete call path involves these steps:

~~~mermaid
flowchart LR
    C[ConfigMap or Secret changes] --> W[Configuration Watcher]
    W --> D[DiscoveryClient locates instances]
    D --> N[Controlled management target and port]
    N --> T[TLS and trust verification]
    T --> A[Authenticate caller]
    A --> Z[Authorize config.refresh permission]
    Z --> R[Execute refresh]
    R --> V[Verify configuration per Pod]
~~~

### 7.2 A Service Account Does Not Automatically Become an Application Scope

A service account identifies a workload in Kubernetes; issued tokens also carry an audience and lifetime. See [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

Do not simply take the token used for the Kubernetes API and forward it to the application:

- The application must trust the corresponding issuer, signing keys, and audience.
- The identity must be explicitly mapped to an authority accepted by the application.
- A service account token does not automatically carry the OAuth scope `config.refresh`.
- `get/list/watch` permissions in a Role do not turn into `SCOPE_config.refresh`.

If an organization wants to use service account tokens as application credentials, it must deliberately design audience-scoped token issuance, verification, and identity mapping. That is an authentication architecture to build, not a built-in feature of RBAC.

### 7.3 Choose a Mechanism the Transport Actually Supports

| Integration Approach | What Must Be Implemented |
| --- | --- |
| OAuth 2.0 machine client | Client obtains tokens with proper audience/scope, renews them, and sends the Bearer header |
| mTLS/workload identity | Trust chain, exact workload identification, and policy authorizing admin actions |
| Operations-controlled proxy | Caller authentication, target restriction, and preventing proxy bypass |
| Spring Cloud Bus | Broker authentication, publish/consume rights, and event distribution scope |

The Spring Security example in this lesson requires a JWT. For Watcher to work, Watcher's HTTP client or an intermediary must actually attach a valid JWT on every authenticated request. Do not just define an environment variable named "token" and assume the library uses it automatically.

Check the HTTP client configuration/customization capabilities of the **exact Watcher version** in use. If the transport does not yet support obtaining and rotating required tokens, extend the transport or use a controlled delivery architecture. Never close that gap by setting `permitAll` on refresh.

For a custom-extended watcher/client, ensure these properties:

- Credentials come from a controlled secret source, not a public ConfigMap.
- Short-lived tokens are refreshed before expiration; updating a Secret file only helps if the client re-reads it.
- Requests verify server certificates and target hostnames.
- Credentials are never forwarded to arbitrary hosts via redirects or untrusted metadata.
- Target scope stays within permitted namespaces/applications.
- `401`, `403`, TLS errors, and refresh execution failures are classified separately.

This checklist describes transport requirements, not built-in Spring Cloud Kubernetes properties.

### 7.4 Protect Permissions to Modify Both Metadata and Sources

Anyone able to edit Service annotations, endpoints, or target-selection metadata can influence where the controller sends requests. Restrict write access to those resources, especially when the controller holds credentials privileged across multiple applications.

Watcher's Secret read permissions must also match features actually used. Do not grant Secret read access merely because ConfigMaps or discovery are enabled. Separate operational identities and avoid using a cluster-wide admin credential to call application endpoints.

## 8. NetworkPolicy Reduces the Attack Surface

### 8.1 Separate Metric, Refresh, and Business Paths

The example below applies to `order-service` Pods in namespace `apps`. It allows Watcher in `platform-ops` and Prometheus in `monitoring` to reach management port `9090`, and lets a sample business caller reach `8080`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-service-ingress
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: order-service
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: platform-ops
          podSelector:
            matchLabels:
              app: configuration-watcher
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
          podSelector:
            matchLabels:
              app: prometheus
      ports:
        - protocol: TCP
          port: 9090
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: apps
          podSelector:
            matchLabels:
              app: checkout-client
      ports:
        - protocol: TCP
          port: 8080
~~~

Namespace names and labels are illustrative; replace them with your cluster inventory. This policy does not automatically open paths for an ingress controller or other business callers. When applying it, enumerate all legitimate sources so valid traffic is not dropped.

Within each `from` entry, `namespaceSelector` and `podSelector` combine to select Pods with matching labels **inside** the matching namespace. Separate `from` entries define distinct allowed sources.

NetworkPolicy requires CNI enforcement. Policies targeting the same Pod are additive: another policy allowing broader ingress can widen the effective reach beyond this example. See [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

### 8.2 What This Policy Does Not Do

- Prometheus can reach port `9090` yet still cannot POST refresh because it lacks the scope.
- NetworkPolicy does not distinguish `/actuator/prometheus` from `/actuator/refresh`.
- An Ingress policy does not configure egress for Watcher, the token issuer, DNS, or the Kubernetes API.
- Labels are not cryptographic identities. Permissions to create Pods or edit labels in namespaces must be controlled.
- Traffic involving node/kubelet, host network, service mesh, and port-forward has network-model-specific behavior. Do not infer from one Pod-to-Pod test that every inbound path is blocked.

Do not expose the management port through public Ingress, NodePort, or LoadBalancer without an explicit operational requirement. Merely omitting the port from a Service is not enough to stop another Pod from calling the Pod IP directly when the network permits it.

Port-forward is an administrative path through the Kubernetes API; control permissions on the `pods/portforward` subresource and retain application-level authentication. It does not turn a `kubectl` user into a caller holding the refresh scope.

Kubelet probes using HTTPS skip server certificate validation per HTTP probe semantics. Thus, HTTPS probes do not replace CA/hostname validation by real administrative clients. See [Kubernetes: HTTP probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

## 9. Controlling Other State-Changing Operations

### 9.1 Do Not Cascade Permissions from Refresh

Even when serving operations, these operations carry different impacts:

| Operation | Appropriate Control |
| --- | --- |
| Changing log levels | Separate scope; limit modifiable loggers; audit and time-bound when needed |
| Updating Environment | Keep disabled if unused; if needed, restrict keys and callers |
| Restart/shutdown | Dedicated lifecycle permission; weigh replica, rollout, and recovery impact |
| Pause/resume | Dedicated policy matching real lifecycle; do not treat as equivalent to readiness |
| Custom endpoint putting Pod out of traffic | Dedicated drain permission, clear state, and recovery path |
| Operations via Bus | Publish rights and target scope independent from local endpoint permissions |

Default access `none` and security `denyAll` ensure these operations do not open up simply because a caller has refresh rights. When adding a new endpoint, update access, exposure, method, and authority rules together.

A valid JWT does not prevent a caller from repeatedly invoking an authorized operation. Enforce rate limits, concurrency limits, or serialization where requests actually pass. A gateway limiting only public traffic does not protect internal paths bypassing the gateway.

### 9.2 Readiness Is Not Service Registry Status

The health endpoint is a read path; no POST health API exists by default to flip readiness.

If you build a custom "drain" endpoint, explicitly define:

- Which callers may transition state and how reasons are recorded.
- Which Pods the state affects and for how long.
- The difference between rejecting new requests and finishing in-flight requests.
- Who may restore traffic, and what happens when the JVM restarts.

Spring Cloud Commons includes a `serviceregistry` endpoint in setups with an appropriate `Registration`, though its state depends on the implementation. Do not copy Eureka's status model assuming it directly replaces Kubernetes Pod readiness or EndpointSlices. See [Service Registry Actuator Endpoint](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/common-abstractions.html#_service_registry_actuator_endpoint).

On Kubernetes, Pod readiness and how the platform updates endpoints must be verified against the actual deployment mechanism.

### 9.3 Bus Opens Another Control Plane

If using Spring Cloud Bus, locking down local HTTP refresh does not block refresh events arriving from the message broker. Control publish rights, consume rights, service/instance targeting, and event scope.

Endpoints such as `busrefresh` and `busenv` must also be evaluated individually; `busenv` can broadcast Environment updates across multiple instances. See [Spring Cloud Bus: Bus Endpoints](https://docs.spring.io/spring-cloud-bus/docs/4.0.x/reference/html/#bus-endpoints).

Do not expose Bus endpoints just because a broker is already used for business messaging. Without a dynamic refresh requirement, keep these administrative endpoints closed and roll out configuration changes via controlled rollouts.

## 10. Auditing Operations Without Leaking Credentials

An audit record for an administrative operation can contain:

~~~json
{
  "event": "management_operation",
  "operation": "refresh",
  "stage": "authorization",
  "outcome": "denied",
  "caller": "metrics-reader",
  "namespace": "apps",
  "pod": "order-service-example-a",
  "requestId": "example-request-id",
  "reasonCode": "missing_required_authority"
}
~~~

This is a suggested schema, not a built-in log emitted automatically by the Java configuration in this lesson.

Separate key milestones:

- Authentication failed: no verified identity.
- Authorization denied: verified identity lacking required privilege.
- Operation accepted: request entered execution.
- Refresh completed or failed: execution outcome inside the application.
- Configuration verified: beans/replicas are using the intended data.

Never log tokens, `Authorization` headers, client secrets, keystore passwords, or Secret values. Derive `caller` from the verified `Authentication`; never trust a self-asserted header like `X-User` without a trusted proxy contract.

Client IP can also be affected by proxies. Use forwarded headers only under trusted proxy configuration; never rely on a caller-supplied IP header to grant refresh rights.

Refresh responses can list changed key names. Treat that as operational data; avoid broadcasting it widely or stuffing all keys into metric labels.

Useful alerts include spikes in `401/403`, monitoring callers attempting write operations, abnormal refresh frequency, and config verification failures after an authorized refresh. In metrics, keep labels bounded by operation/outcome; request IDs, subjects, and revisions belong in audit logs with appropriate retention policies.

## 11. Practice: Verifying the Boundaries

### 11.1 Prepare the Test Environment

In your lab, prepare:

- An application Pod with a real refresh endpoint and working config source loading.
- An issuer minting tokens for audience `order-service`.
- Separate short-lived tokens for `config.refresh`, `observe.read`, and `orders.read`.
- Management server certificate and matching CA, if testing the HTTPS config.
- A mechanism to verify a non-sensitive configuration revision on the exact Pod.

Never use production credentials to test denied cases. Environment variables holding tokens in the sample commands are supplied by your lab's credential mechanism; never print token values to the screen or store them in documentation.

Port-forward to the management port in one terminal:

~~~powershell
kubectl -n apps port-forward pod/<order-pod-name> 19090:9090
~~~

Replace the placeholder with the real Pod name. In another terminal, prepare curl options for a hostname matching the certificate SAN:

~~~powershell
$opsBase = "https://orders-ops.example.internal:19090"
$opsCurl = @(
    "--silent",
    "--show-error",
    "--include",
    "--cacert", "C:/lab/ops-ca.crt",
    "--resolve", "orders-ops.example.internal:19090:127.0.0.1"
)
~~~

Hostname and CA path are examples; adjust for your lab. `--resolve` preserves the hostname for certificate verification while connecting to the local port-forward socket. Never use `--insecure` to mask TLS errors during verification.

### 11.2 Probes Readable, Anonymous Refresh Blocked

~~~powershell
curl.exe @opsCurl "$opsBase/actuator/health/liveness"
curl.exe @opsCurl -X POST "$opsBase/actuator/refresh"
~~~

Probes return their corresponding health status, typically HTTP 200 or 503 depending on state. An unauthenticated refresh request must be blocked before execution; with a Resource Server like this sample, typically 401.

Verify both that logs/metrics show no refresh occurred and that consumer configuration stayed unchanged after the rejected request. Checking a single status code is insufficient if a proxy or custom handler sits in the path.

### 11.3 Valid Token with Wrong Privileges

~~~powershell
curl.exe @opsCurl -X POST -H "Authorization: Bearer $env:LAB_OBSERVER_TOKEN" "$opsBase/actuator/refresh"
curl.exe @opsCurl -X POST -H "Authorization: Bearer $env:LAB_ORDERS_TOKEN" "$opsBase/actuator/refresh"
~~~

With a valid JWT carrying only read scopes, expect 403 and zero refresh side effects.

Then verify the observer can still read metrics:

~~~powershell
curl.exe @opsCurl -H "Authorization: Bearer $env:LAB_OBSERVER_TOKEN" "$opsBase/actuator/prometheus"
~~~

Do not use one token holding all scopes simultaneously to "prove" privilege separation; that invalidates the test.

### 11.4 Refresh Token Can Invoke Only the Permitted Operation

~~~powershell
curl.exe @opsCurl -X POST -H "Authorization: Bearer $env:LAB_REFRESH_TOKEN" "$opsBase/actuator/refresh"
~~~

If authentication, authorization, and refresh are wired correctly, the endpoint may return 200 with changed keys, including `[]` when no diff is detected. If source loading or bean rebinding fails, a processing error does not mean security rejected the caller.

Next, test the same token against unpermitted operations:

~~~powershell
curl.exe @opsCurl -H "Authorization: Bearer $env:LAB_REFRESH_TOKEN" "$opsBase/actuator/refresh"
curl.exe @opsCurl -X POST -H "Authorization: Bearer $env:LAB_REFRESH_TOKEN" "$opsBase/actuator/shutdown"
curl.exe @opsCurl -X POST -H "Authorization: Bearer $env:LAB_REFRESH_TOKEN" "$opsBase/actuator/env"
~~~

GET refresh is not permitted by the sample's POST rule. `shutdown` and `env` are closed; requests must not execute those operations. Observed status may be 401, 403, or 404 depending on endpoint existence and actual chain/error handling. The mandatory criterion is zero unauthorized side effects, not just one fixed HTTP code.

### 11.5 Invalid Tokens and Blocked Network Paths

| Test | Outcome to Verify |
| --- | --- |
| Expired token | Authentication rejected |
| Token with wrong issuer/audience | Authentication rejected |
| Token with invalid signature | Authentication rejected |
| Observer sends POST refresh | Authorization denied |
| Caller outside permitted NetworkPolicy sources | Connection to management port fails per CNI/actual policy |
| Caller on permitted network without token | Fails authentication |
| JMX unexposed | No unintended JMX management path |
| Public Ingress | Exposes no route to administrative endpoints |
| Kubelet probes after enabling security | Continue succeeding on right path/port/scheme |

Security tests using mocked tokens in MockMvc can help validate authority rules, yet typically skip JWT signature, issuer, audience, and expiration checks performed on real requests. Run an integration check using the real decoder and lab issuer tokens for those boundaries.

Do not run real `shutdown`/`restart` against shared environments just to test rules. Side-effect endpoints must be tested in an isolated lab with a recovery plan.

## 12. Rolling Out Policy While Keeping Updates Working

A practical rollout sequence:

1. Finalize identities and permissions for Watcher, metrics scrapers, business callers, and operators.
2. Provision transport tokens/trust; test calls against a lab or canary replica.
3. Configure access/exposure and HTTP authorization, verifying probes as well.
4. Set exact port/path/scheme in discovery metadata and Watcher.
5. Apply network policies matching the valid source allowlist.
6. Trigger a non-sensitive config change; verify refresh and revision on every replica.
7. Test revoking or rotating caller credentials to confirm enforcement works.
8. Monitor notification delivery failures, authn/authz denials, and config application outcomes.

If Watcher starts receiving 401 after enabling security, fix Watcher's identity or transport credentials. If it receives 403 with a valid token, inspect scopes/mappings and method rules. If TLS fails, fix trust/hostnames first; if connections fail to establish, check discovery, ports, and networking.

Never loosen permissions across all of Actuator to work around an unisolated integration bug. Nor should you treat a closed endpoint as the sole root cause when sources fail to load or refresh finishes while consumers retain stale values.

For the Spring Cloud Kubernetes module, the minimal choice is usually clear: use HTTP refresh only when dynamic updates and a secured transport are needed; use Bus only with proper distribution design and broker permissions; keep lifecycle operations closed when they do not serve the application's operational workflow.
