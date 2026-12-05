# Protecting the Refresh Endpoint from Unauthorized Requests

The refresh endpoint is a control plane path of the application. Anyone allowed to invoke it can cause the application to reload configuration, invalidate objects in refresh scope, and trigger resource recreation work. Therefore, permission to call refresh must be managed as an operational privilege with system impact.

In the **Integration Security** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you on protecting the refresh path when an application uses ConfigMaps, Secrets, and Configuration Watcher on Kubernetes. DiscoveryClient helps find instances, and Spring Cloud LoadBalancer helps select call targets; both still need to work alongside authentication, authorization, and network restrictions.

After this lesson, you will be able to:

- Identify who may invoke refresh, which applications they may call, and over which network path.
- Distinguish Actuator exposure, HTTP authentication, operational authorization, and Kubernetes RBAC.
- Write a Spring Security configuration restricting POST refresh to a dedicated scope.
- Choose CSRF handling appropriate for machine clients versus browser clients.
- Keep Watcher's valid call path working after tightening security.
- Verify both denied requests and successful configuration application on target Pods.

The Java examples below use **Spring MVC, Spring Boot 3.5, and Spring Security 6.5** as an illustrative baseline. Spring Cloud and Spring Cloud Kubernetes dependencies must belong to a compatible release train. For other versions or WebFlux, check the corresponding APIs and configuration mechanisms; do not copy a servlet filter chain verbatim into a reactive application.

## 1. What Power Does Refresh Grant?

Spring Cloud provides `/actuator/refresh` to refresh the configuration context and refresh-scoped beans. This functionality differs from writing arbitrary values through the environment endpoint. See [Spring Cloud Context: Application Context Services](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html).

A refresh call does not necessarily replace every bean immediately. Some resources are rebuilt on next use. Actual impact depends on the refreshed components and the application's initialization code.

Impacts to account for:

| Impact | Example Risk |
|---|---|
| Changing live behavior | Business rules or processing thresholds change unexpectedly |
| Triggering re-initialization load | Multiple clients, caches, or connections are rebuilt |
| Repeated consecutive invocations | CPU, pools, and dependencies become overloaded |
| Reading a misconfigured source just edited | Features enter an invalid state |
| Returning administrative info | Changed key names or internal details appear in inappropriate places |

An unauthorized caller may not even need to know Secret values to cause disruption. Merely forcing the application to refresh repeatedly can generate substantial load.

Conversely, protecting refresh does not replace protecting configuration sources. If a subject is permitted to edit a sensitive ConfigMap and the system applies changes automatically, locking down the HTTP endpoint still does not stop that subject from impacting the system via the source.

## 2. Separate Permission Layers Before Writing Configuration

A typical design has the following relationships:

```mermaid
flowchart LR
    O[Person or pipeline permitted to edit config] -->|Kubernetes API and RBAC| C[ConfigMap or Secret]
    C --> W[Configuration Watcher]
    W -->|HTTPS or mTLS and machine identity| M[Application management port]
    M --> A[Refresh authentication and authorization]
    A --> R[Reload source and apply configuration]
    U[Business client] --> G[Business ingress or gateway]
    G --> B[Business port]
```

Each layer answers a different question:

| Layer | Question Answered | What It Does Not Guarantee by Itself |
|---|---|---|
| Actuator exposure | Is the endpoint exposed via HTTP/JMX? | Caller identity and permissions |
| NetworkPolicy/firewall | Which network sources may connect to the target port? | HTTP scope of the request |
| TLS/mTLS | Is the channel protected and peer verified as configured? | Permission to perform refresh without a matching policy |
| Spring Security | Does the request carry a valid identity permitted to refresh? | Permission to edit ConfigMaps on the Kubernetes API |
| Kubernetes RBAC | Which Kubernetes resources may the ServiceAccount/subject act on? | Permission to call normal application HTTP URLs |
| Configuration source protection | Who can change the contents being applied? | Who can trigger a manual refresh |

Do not deduce that a Pod allowed to read ConfigMaps is automatically allowed to call refresh. Requests to the application do not automatically pass through the Kubernetes API server's RBAC checks.

`ClusterIP`, a separate namespace, and hard-to-guess endpoint names are not identities either. Another Pod may learn the address or discover it via service discovery; reachability must still be controlled by appropriate layers.

## 3. Define a Narrow Enough Refresh Permission

Before configuring, write down the operational contract. Example:

```text
Target application: order-service in test environment
Operation: POST to refresh endpoint
Valid machine identity: registered Configuration Watcher workload
Token issuer: organization-trusted issuer
Audience: order-service-management
Scope: config.refresh
Standard business clients: do not have this permission
Frequency: bounded, audited, and deduplicated
```

This is an example policy, not default role or scope names in Spring Cloud Kubernetes.

Issue a dedicated identity for the configuration control path. Do not reuse an end-user token or an admin account with access across every environment just to call refresh.

If a single Watcher serves multiple applications, carefully consider the audiences and target scope granted to it. A token authorized to refresh every service in every namespace expands the blast radius if that credential is leaked.

Scopes are meaningful only when the authorization server controls scope issuance. The Java examples in this lesson assume only approved operational clients receive `config.refresh` for this application's management audience. If the issuer grants that scope to broader subject types, add corresponding client/workload policies.

## 4. Restrict Exposed Endpoints

The application needs Actuator and the Spring Cloud component providing the refresh endpoint. For the JWT model below, add Spring Security and OAuth2 Resource Server, typically via their respective starters.

**Illustrative configuration for the target application:**

```yaml
server:
  port: 8080

management:
  server:
    port: 9090
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include:
          - health
          - refresh
    jmx:
      exposure:
        exclude: "*"
  endpoint:
    health:
      show-details: never
      show-components: never

spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.com/realms/platform
          audiences:
            - order-service-management
```

The issuer address is a placeholder. Replace it with a real issuer and configure token-obtaining clients according to your environment's identity infrastructure.

Exposure only selects which endpoints are published on the management interface; it does not grant or check HTTP permissions. When declaring a `SecurityFilterChain` yourself, configure all required chains completely. See [Spring Boot 3.5 Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

The `audiences` property validates the JWT `aud` claim, as described in [Spring Boot 3.5 Resource Server Configuration](https://docs.spring.io/spring-boot/3.5/reference/web/spring-security.html#web.security.oauth2.server). A valid signature from the right issuer is still insufficient if the token was issued for a different API.

Port 9090 separates the management path from the business port, yet does not create an encrypted connection by itself. Before using bearer tokens, configure HTTPS with proper trust/hostname verification or an equivalent verified mesh/proxy channel protection mechanism. Do not treat the YAML snippet above as a complete TLS configuration.

The JMX exposure restriction in the example applies only to Actuator endpoints over JMX. If the runtime enables other MBeans or management ports capable of triggering similar operations, manage them separately.

Do not use `include: "*"` just to be sure refresh appears. Endpoints like `env`, `configprops`, `heapdump`, `loggers`, or `shutdown` carry distinct purposes and risks. Expose additional endpoints only when there is an identified need and proper access control.

## 5. Authorizing POST Refresh with Spring Security

### 5.1. Servlet Filter Chain Example

The example below is tailored specifically for a control API using bearer tokens—without form login, without cookie/session refresh auth, and without HTTP Basic on this path.

```java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.AndRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
public class ManagementSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
        RequestMatcher refreshPost = new AndRequestMatcher(
                EndpointRequest.to("refresh"),
                request -> "POST".equals(request.getMethod()));

        RequestMatcher healthGet = new AndRequestMatcher(
                EndpointRequest.to("health"),
                request -> "GET".equals(request.getMethod()));

        http
            .securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(healthGet).permitAll()
                .requestMatchers(refreshPost)
                    .hasAuthority("SCOPE_config.refresh")
                .anyRequest().denyAll())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.ignoringRequestMatchers(refreshPost))
            .oauth2ResourceServer(resourceServer -> resourceServer
                .jwt(Customizer.withDefaults()));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain denyUnmatchedRequests(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
                .anyRequest().denyAll());
        return http.build();
    }
}
```

The second chain is a deny-all fallback for a minimal example that declares no business APIs yet. When integrating into an application with APIs, replace or merge it with your designed business chain; all non-Actuator paths must still have explicit policies. Never add only the first chain and leave the rest unprotected.

Spring Security selects the first chain matching a request in order. An overly broad matcher placed earlier can prevent the management chain from ever being used. See [Spring Security 6.5 Java Configuration](https://docs.spring.io/spring-security/reference/6.5/servlet/configuration/java.html).

### 5.2. Reading the Decisions in the Example

- `EndpointRequest` matches Actuator endpoints by ID, reducing reliance on hardcoding the `/actuator` path in matchers.
- Only GET health is permitted without an identity; health returns no details per the YAML config.
- Only POST refresh passes through the `SCOPE_config.refresh` rule.
- Other Actuator requests are not automatically permitted simply because a valid token was presented.
- The management chain uses stateless mode; the example configures neither form login nor HTTP Basic.
- The CSRF exemption applies strictly to the POST refresh matcher under the stated bearer-token model.

Resource Server validates the JWT and by default maps scopes to authorities prefixed with `SCOPE_`. Thus, scope `config.refresh` corresponds to `SCOPE_config.refresh` in the example. See [Spring Security 6.5 JWT Resource Server](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/jwt.html).

A token might carry the following illustrative claims; this is only a descriptive payload, not a usable token:

```json
{
  "iss": "https://idp.example.com/realms/platform",
  "sub": "configuration-watcher",
  "aud": ["order-service-management"],
  "scope": "config.refresh"
}
```

A real token also requires a valid signature and appropriate time constraints. Never accept a JSON payload merely because it contains those fields. `sub` in the example represents an illustrative identity; subject/client mapping must align with your environment's issuer.

If supplying a custom `JwtDecoder` or converter, preserve essential validation checks such as signature, issuer, timestamps, and audience. Do not assume all auto-configuration properties remain active once you replace the default bean.

### 5.3. Authentication and Authorization Are Not the Same Outcome

With the bearer-token configuration in the example, the main expectations are:

| Request | Expected Outcome |
|---|---|
| POST refresh without token | 401 |
| Token with invalid signature, expired, or wrong issuer/audience | 401 |
| Valid token for audience but missing refresh scope | 403 |
| Valid token with refresh permission | Reaches endpoint; success or failure of application depends on internal processing |
| GET refresh | Does not trigger refresh; denied by chain or no matching operation |

A `401` usually indicates an authentication issue; a `403` may indicate authorization or CSRF depending on the model. Reverse proxies, gateways, or other chains can alter status codes, so inspect which component produced the response instead of relying solely on the status code.

An authorized request does not guarantee refresh succeeded. Errors reading configuration or recreating resources can happen after passing authorization. Distinguish an audit log showing "accepted" from the outcome "applied."

## 6. Handling CSRF Based on Client Authentication

### 6.1. When Browsers Send Credentials Automatically

If an endpoint accepts cookies/sessions, or credentials a browser attaches automatically in the deployment context, an external page can exploit a logged-in user's identity to trigger requests.

In that model, keep CSRF protection enabled for state-changing operations and design clients to send CSRF tokens properly. Do not disable CSRF merely because a POST returned 403.

CORS also does not substitute for CSRF or authorization: whether the browser permits reading a response differs from whether the server executed the request.

### 6.2. When Machine Clients Explicitly Send Bearer Tokens

The Java sample above exempts only POST refresh from CSRF because this path is designed for machine clients passing bearer tokens in the `Authorization` header, not deriving identity from cookies/sessions or HTTP Basic.

That exemption must be revisited if the application later adds another authentication mechanism to the same path. The word "stateless" alone does not prove every form of CSRF is irrelevant.

Spring Security protects unsafe methods by default and supports ignoring specific matchers. See [Spring Security 6.5 CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html).

Do not call `csrf.disable()` across the entire application just to fix a single Watcher call. Locate the exact rejecting layer, identify the credential model, and adjust only the necessary scope.

## 7. Keeping Configuration Watcher Calling Through an Authenticated Path

### 7.1. Protecting the Receiving Side Alone Leaves Integration Incomplete

Configuration Watcher has an HTTP path that sends POST requests to the refresh endpoint of instances found via discovery; it also supports notifications via Spring Cloud Bus. See [Configuration Watcher Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Once the application starts requiring bearer tokens, a Watcher sending unauthenticated POSTs will be rejected. You must complete the caller side before considering security integration finished.

For the version in use, check specifically:

1. Does the notification-sending client support the required authentication mechanism?
2. Where are credentials fetched, renewed, and attached to each request?
3. How does the client verify TLS/hostnames when discovery returns instance addresses?
4. How are 401/403 errors logged, and under what policy do retries stop?
5. Do the actual management port and path match what Watcher uses?

Do not invent a fake property like "watcher refresh token" and assume it is a built-in feature. Customization capabilities depend on the version and HTTP implementation.

### 7.2. Implementation Options

| Option | Part to Implement or Verify |
|---|---|
| Customize Watcher's HTTP client/image | Fetch short-lived tokens, cache boundedly, renew, and attach headers per target |
| Mesh with mTLS and workload authorization | Authenticate workloads and authorize exact method/path, preventing proxy bypass |
| Dedicated refresh adapter/proxy | Authenticate inbound calls, restrict targets, and use an authorized identity outbound |
| Spring Cloud Bus instead of HTTP | Secure broker, publish/consume permissions, and event scope; review need to expose HTTP refresh |

Choose a consistent architecture. For example, if the application retains the JWT requirement from Section 5, enabling mTLS in a mesh alone does not automatically give the application a JWT. You must map/issue appropriate credentials or switch to another fully designed application policy.

A proxy that attaches tokens to any anonymous request does not create meaningful protection. It must authenticate/restrict caller sources, lock down allowed targets, and prevent callers from specifying arbitrary management URLs. Otherwise, the proxy becomes a confused deputy performing privileged actions for unauthorized callers.

For OAuth2 client credentials, use a dedicated machine identity with sufficiently narrow permissions. A Kubernetes ServiceAccount token is not automatically an access token from the example's issuer; do not send a Kubernetes API token to the application expecting it to carry the `config.refresh` scope.

If discovery returns Pod IPs while certificates only contain the Service DNS name, resolve TLS identity architecturally. Do not disable hostname verification just to make calls "work."

### 7.3. Multiple Pods Require Per-Target Verification

A single request through a Kubernetes Service or a typical client LoadBalancer usually reaches only one instance. It does not prove every Pod has applied the configuration.

A valid notification path must ensure all target instances requiring refresh are processed via the selected mechanism. Record target instances and applied revisions using safe signals rather than merely checking that a single call through a Service returned 200.

When using Bus, do not assume locking down HTTP refresh locks down all refresh paths. Permission to publish refresh messages onto the broker is also a control privilege and must be restricted accordingly.

## 8. Restricting Network Paths with Kubernetes NetworkPolicy

Separating the management port makes port rules clearer. The example below selects application Pods in namespace `apps`, allowing management access from Watcher in `platform-ops` and business port access from a dedicated gateway.

**Illustrative manifest that must be adapted to actual namespaces, labels, and ports:**

```yaml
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
      ports:
        - protocol: TCP
          port: 9090
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: gateway
          podSelector:
            matchLabels:
              app: edge-gateway
      ports:
        - protocol: TCP
          port: 8080
```

Two selectors inside one `from` item create an AND condition: the Pod must match both the labels and the namespace. Splitting them into two separate list items produces a different allowed scope.

NetworkPolicy requires a network plugin to enforce it; policies are additive, so another policy can open additional traffic. It does not filter HTTP URLs. See [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Therefore, review all active policies and application ingress paths. If management and business traffic share one port, NetworkPolicy cannot distinguish `/orders` from `/actuator/refresh`.

If the caller also has an egress policy, allow the required outbound path and needed identity/DNS dependencies. Verify health probes, monitoring, and operational paths according to the actual CNI; do not fix issues by opening the management port to every namespace.

Labels in policies are workload selectors. Permissions to create Pods, modify templates/labels, or deploy workloads into trusted namespaces must also be controlled. Cryptographic identity and application authorization still provide defense-in-depth when network sources lie within allowed zones.

Do not expose the management port through a public Ingress or an unintended public Service. Even if the public gateway blocks Actuator paths, inspect direct Service paths, Pod IPs, secondary gateways, and the separate management port to prevent bypasses.

## 9. Protecting Configuration Sources and Related Identities

A protected refresh path must pair with a trustworthy source chain:

```text
Permission to modify ConfigMap/Secret
    → permission to label or select notified applications
    → identity of notification sender
    → permission to call refresh on the application
    → permission for application to read the source
```

Watcher's ServiceAccount needs only permissions matching the resources and namespaces it actually watches, plus discovery needs of the implementation. Do not bundle config-modification permissions into an identity tasked solely with observing and notifying without a specific reason.

Similarly, do not grant Secret read access to every workload just because a Watcher watches Secrets. Each workload needs permissions aligned with its own consumption path.

In particular, anyone allowed to edit labels/annotations that determine refresh target selection can alter the blast radius. Manage update rights on those metadata fields alongside content update rights.

Root security settings such as trusted issuer, audience, scope-granting policy, and trust stores must remain under appropriate change control. Avoid allowing a lower-trust configuration source to let the application relax control-path security rules.

The standard refresh endpoint triggers source reloading; do not turn it into an arbitrary API accepting configuration values directly from request bodies while bypassing source validation, authorization, and auditing.

## 10. Limiting Abuse Even from Valid Identities

A properly authorized token can still be overused due to automation bugs or credential leakage. Add limits at every enforceable layer:

- Rate-limit refresh requests per caller identity and target application.
- Coalesce duplicate events or skip already-applied configuration states.
- Allow only one configuration-application task per Pod to run at a time when needed.
- Bound heavy resource recreation and timeouts.
- Configure finite backoff/retries on the notification sender.

These capabilities require additional design or configuration; do not assume adding Spring Security alone includes rate limiters and refresh queues.

On 401/403 errors, rapid continuous retries usually do not help. Expired tokens should trigger fetching a new token per policy; wrong scope or wrong audience requires fixing configuration/grants rather than increasing call volume.

Bearer tokens can be replayed while still valid if stolen. Short-lived tokens shrink the exposure window but do not inherently stop replay; if stronger guarantees are needed, consider client-bound credentials or appropriate workload identities supported by your infrastructure.

When revoking credentials, account for locally verified JWTs remaining valid until expiration. Incident response procedures must specify how to halt callers, revoke permissions, rotate credentials, and verify the system stops accepting affected calls.

## 11. Auditing Enough to Trace Without Leaking Data

An audit record should help answer:

| Field | Meaning |
|---|---|
| Timestamp and request/correlation ID | Correlates call steps |
| Authenticated identity | Who was identified as the caller |
| Target application and instance | Affected scope |
| Authentication/authorization outcome | Unauthenticated, unauthorized, or accepted |
| Refresh processing outcome | Applied successfully, unchanged, or failed |
| Safe configuration revision | Applied state if determinable |
| Duration and error category | Analyzes load and integration errors |

Do not log full JWTs, `Authorization` headers, cookies, client credentials, or Secret payloads. Refresh response bodies can also reveal configuration key info; avoid copying raw responses into shared logs unnecessarily.

Caller details are trustworthy only after authentication. Do not trust caller-supplied headers like `X-User` or `X-Config-Revision` without proper verification and binding mechanisms.

Do not assume the framework automatically audits all denials and application outcomes sufficiently. You may need custom event listeners, filters, or instrumentation. A filter seeing only HTTP status codes does not always know which revision all resources converged onto.

Metrics should use bounded-cardinality labels such as application, outcome category, and error type. Keep detailed request IDs or revisions in controlled logs/traces to avoid unbounded time-series growth.

## 12. Practice Verifying Both Blocks and Permits

Conduct this in a test namespace using non-sensitive configuration. Prepare:

- An application with at least two Pods and a simple, safely observable configuration value.
- A test issuer along with valid, missing-scope, wrong-audience, and expired tokens.
- One caller source within the permitted network zone and one outside it.
- A Watcher or notification mechanism with its authentication path completed.
- Audit/metrics or safe logs to confirm whether configuration application occurred.

The commands below are Bash examples for practitioners. `ADMIN_URL` is the internal management URL using HTTPS with a valid certificate; `CA_CERT` is the trusted CA path. Header files are prepared by a credential helper, contain only the corresponding bearer header with proper read permissions; do not embed real tokens in documentation.

### 12.1. Requests Without Credentials Must Be Rejected

From an allowed network source:

```bash
curl --silent --show-error --include   --cacert "$CA_CERT"   --request POST   "$ADMIN_URL/actuator/refresh"
```

With the sample model, expect 401. Also confirm no configuration-application task was triggered. If the request never reaches the application due to network policy, that proves the network layer, not the HTTP rules yet.

### 12.2. Valid Tokens Missing Permissions Must Be Rejected

Use a token with the right issuer, audience, and validity period, but lacking the refresh scope:

```bash
curl --silent --show-error --include   --cacert "$CA_CERT"   --header "@$NO_SCOPE_HEADER_FILE"   --request POST   "$ADMIN_URL/actuator/refresh"
```

Expect 403 in the sample configuration and no actual refresh. This test proves the authorization step, distinct from testing a malformed or expired token.

Test wrong-audience, wrong-issuer, and expired tokens separately. They must not authenticate into an authorized identity. Record which layer generated the error if a proxy returns a different status code.

### 12.3. Valid Credentials from Wrong Network Source

From a Pod outside the permitted zone, attempt connecting to the management port per test procedure. If NetworkPolicy is blocking traffic, expect a timeout or connection refusal depending on environment; do not expect an HTTP 403 from a layer that never received the request.

Do not use `kubectl port-forward` as sole proof of NetworkPolicy between two Pods. That access path has different characteristics than the traffic flow the policy is meant to control.

### 12.4. Valid Path Must Apply Configuration

Change a non-sensitive value in an allowed source, then invoke with the refresh identity:

```bash
curl --silent --show-error --include   --cacert "$CA_CERT"   --header "@$REFRESH_HEADER_FILE"   --request POST   "$ADMIN_URL/actuator/refresh"
```

Expect the request to be accepted and the application to apply the new value via the deployed refresh mechanism. Do not check only status 200: observe the target instance's actual revision or behavior.

Next, trigger the real Watcher path, verify it uses the right credential, calls the right port/path, and all Pods requiring convergence apply the configuration. If manual calls work while Watcher gets 401, the caller side is still incomplete.

When there is no effective change, a success response or empty key list does not prove an error; verify target state and audit records.

### 12.5. Checking Bypass Paths and Impact on Pod Health

| Check | What to Prove |
|---|---|
| Public Ingress/gateway | Does not inadvertently expose a refresh path |
| Service address and Pod IP | Policy is not bypassed when calling an instance directly |
| Custom management base path or port | Protection rules still apply properly |
| GET refresh and unpermitted methods | Do not trigger refresh operations |
| Other management endpoints | Not accidentally opened by an overly broad matcher |
| Token replacement/rotation | Valid path keeps working and old credentials are handled per policy |
| Health/readiness/liveness | Required probes remain reachable without causing Pod restarts due to auth errors |
| Bus or JMX if present | No unmanaged control paths remain |

These steps are for hands-on practice; they do not imply the environment, tokens, or policies are pre-created.

## 13. Diagnosing Integration Errors Without Arbitrarily Relaxing Permissions

| Symptom | Cause to Check | Direction to Fix |
|---|---|---|
| Watcher gets 401 | Token missing, expired, wrong issuer/audience, or key verification error | Fix caller credential retrieval/attachment and trust |
| Valid token gets 403 | Missing authority, wrong chain match, or CSRF per model | Identify the rejecting component before changing policy |
| Management connection times out | NetworkPolicy, wrong port, routing, or TLS/proxy | Inspect each hop from a valid source |
| Invalid TLS hostname | Discovery returns an address not matching certificate identity | Fix identity/certificate path; keep TLS verification enabled |
| POST succeeds but config unchanged | Source not updated, bean not refreshing as expected, or only one Pod hit | Check loading path and per-instance state |
| Pod loses Ready after securing refresh | Probe uses blocked port/path or broken health chain | Fix probe path specifically; do not open all of Actuator |
| Endpoint does not exist | Missing endpoint provider component, exposure/access, or wrong path | Verify endpoint availability and version configuration |

If in-place configuration updates are unnecessary, you can choose versioned configuration deployments with rolling updates and avoid exposing HTTP refresh altogether. When refresh is needed, the design must uphold both guarantees simultaneously: unauthorized requests produce no effect, and authorized identities reliably update the right configuration on the exact target Pods.
