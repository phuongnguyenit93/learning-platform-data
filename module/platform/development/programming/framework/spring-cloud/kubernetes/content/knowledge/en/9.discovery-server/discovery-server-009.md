# Restricting Access and Protecting Discovery Endpoints

> Chapter: Discovery Server  
> Module: SPRING_CLOUD_KUBERNETES

Discovery endpoints can expose service names, instance addresses, ports, and system metadata. Therefore, catalog read permissions should be designed alongside business API permissions. An application allowed to call a product API does not automatically need to view the entire service catalog.

Spring Cloud Kubernetes Discovery Server reads Kubernetes data and exposes an HTTP interface for callers. This lesson shows how to restrict what the server reads, restrict connection sources, and authenticate and authorize HTTP requests. The examples use the `platform-discovery` namespace for the server and `shop` for discovered applications.

The manifests, Java snippets, and expected outcomes below are practice materials. They have not been applied or executed on a specific cluster. The Java examples are for a custom build using Spring Boot 3.x, WebFlux, and Spring Security 6.x, alongside a compatible Spring Cloud Kubernetes set managed by the project.

## 1. Protection Goals

After this lesson, you can:

- Identify what information can be exposed through discovery APIs.
- Distinguish the server's Kubernetes permissions from callers' HTTP permissions.
- Write NetworkPolicies restricting connection sources by namespace and Pod labels.
- Design machine-to-machine authentication and discovery read permissions.
- Protect TLS, credentials, metadata, and management endpoints.
- Construct verification tests for both allowed requests and requests that must be denied.

In the illustrative scenario, `orders` needs to discover `catalog` instances. Another Pod, even in the same cluster, is not implicitly authorized to receive that catalog.

## 2. Identifying Endpoints and Data to Protect

The HTTP discovery paths described in Spring's documentation include:

| Endpoint | Data returned |
| --- | --- |
| `GET /apps` | Service catalog along with instances |
| `GET /apps/{name}` | Instances of a single service |
| `GET /app/{name}/{instanceid}` | Information for a single instance |

The last path uses singular `app`. See [Discovery Server interface](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html#_endpoints).

A response may contain information such as:

```json
{
  "serviceId": "catalog",
  "host": "10.42.3.20",
  "port": 8080,
  "namespace": "shop",
  "metadata": {
    "app": "catalog",
    "release-track": "internal"
  }
}
```

This is abbreviated illustrative data. It is enough to show three types of information to consider:

- **Service identity:** application names and namespaces can reveal system structure.
- **Network location:** hosts and ports help identify internal connection targets.
- **Metadata:** labels or annotations can carry deployment details beyond discovery needs.

For this example, determine upfront which catalog callers need to see, which data fields serve instance selection, and which fields can be omitted. Even read-only responses require authorization when the data has internal value.

## 3. Three Boundaries to Control Independently

```mermaid
flowchart LR
    C["orders in shop"] -->|"1. Permitted network source + TLS"| S["Discovery Server with HTTP protection"]
    S -->|"2. Verify identity and discovery.read permission"| H["Discovery handler"]
    H -->|"3. ServiceAccount and RBAC"| K["Kubernetes API"]
    H -->|"Catalog within allowed scope"| C
```

| Boundary | Question to answer | Illustrative mechanism |
| --- | --- | --- |
| Network | Which Pods can open a connection to the server? | ClusterIP and NetworkPolicy |
| HTTP | Which identities may read discovery endpoints? | JWT, audience validation, and scopes |
| Kubernetes API | Which resources and scope may the server read? | ServiceAccount, Role, and RoleBinding |

From the flow above, practical limits follow:

- Granting only a narrow Role to the server still leaves open who may call its HTTP API.
- Checking only a JWT still leaves open what data scope the server read and published.
- Restricting network traffic only by Pod labels still leaves open who may create or modify workloads carrying those labels.

These mechanisms complement each other. When reviewing a design, explicitly identify which boundary each mechanism enforces.

### 3.1. Kubernetes Identity and HTTP Identity

Discovery Server's ServiceAccount is the identity used to read the Kubernetes API in the example. `orders`'s access token is the credential the server checks upon receiving an HTTP request.

Do not assume an arbitrary ServiceAccount token is automatically accepted by Discovery Server. If you intend to use workload identity or Kubernetes-token-based authentication, design the verifier, audience, and permission mapping explicitly.

Similarly, `orders`'s RoleBinding is not automatically enforced on `GET /apps/catalog`. In the HTTP model, the server application or a protection layer in front of it must make the request authorization decision.

## 4. Restricting the Scope the Server Reads from Kubernetes

In the HTTP discovery model, the search namespace scope is configured on the server side. Spring's documentation describes this distinction in [DiscoveryClient configuration](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Illustrative server configuration:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - shop
```

Pair that scope with a dedicated ServiceAccount:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: discovery-reader
  namespace: platform-discovery
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services", "pods", "endpoints"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: discovery-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: discovery-reader
    namespace: platform-discovery
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: discovery-reader
```

The Role above illustrates a deployment reading `Endpoints` resources. If the actual server version and mode use `EndpointSlice`, add the required rule and remove unused permissions:

```yaml
- apiGroups: ["discovery.k8s.io"]
  resources: ["endpointslices"]
  verbs: ["get", "list", "watch"]
```

Do not treat granting every resource simultaneously as the definition of least privilege. Cross-check which resources the server actually uses. The [Discovery Server permissions](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html#_permissions) documentation lists the read operations needed for discovery.

The server's Deployment must reference that ServiceAccount at `spec.template.spec.serviceAccountName`. In the example, the server needs credentials to read the Kubernetes API; do not mechanically disable token mounting on the server without an alternative authentication method.

Roles are namespaced; a RoleBinding can reference a ServiceAccount in another namespace. RBAC permissions are additive, so inspect any other bindings for the same identity. See [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

For the discovery function in this lesson, there is no need to grant workload modification or Secret listing permissions. If the server performs other functions, document the reason and separate those functions' permission requirements.

## 5. Restricting Network Paths to the Server

### 5.1. Exposing via an Internal Service

The lab's custom server build will listen for HTTPS on port 8443. The Service maps port 443 to this port:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: kubernetes-discovery
  namespace: platform-discovery
spec:
  type: ClusterIP
  selector:
    app: kubernetes-discovery
  ports:
    - name: https
      port: 443
      targetPort: 8443
      protocol: TCP
```

Port 8443 here is the lab's choice. Configure the server process accordingly; naming the Service port `https` alone does not enable TLS.

Using ClusterIP keeps Service exposure internal per the cluster network model. Restricting in-cluster callers still requires dedicated policies. Also check whether the system has any Ingress, Gateway, NodePort, hostPort, or other exposure paths to the same backend.

### 5.2. Allowing Only a Specific Group of Pods to Connect

Illustrative policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: discovery-ingress-from-orders
  namespace: platform-discovery
spec:
  podSelector:
    matchLabels:
      app: kubernetes-discovery
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: shop
          podSelector:
            matchLabels:
              app: orders
              discovery-client: "true"
      ports:
        - protocol: TCP
          port: 8443
```

Both selectors are inside the same `from` item: the source must simultaneously belong to the `shop` namespace and carry the specified Pod labels. Splitting them into two items widens the allowed source set via OR semantics.

The policy targets Pod port 8443, matching the Service's `targetPort`. Verify that the cluster network actually supports and enforces NetworkPolicy; merely creating the policy object successfully does not prove traffic is blocked.

NetworkPolicies are additive: another policy can allow additional sources. Connections are also subject to the source Pod's egress policies if present. Rules and combination semantics are described in [Kubernetes NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

This example only configures ingress. If the environment restricts egress as well, allow the exact dependent connections such as caller to server, server to Kubernetes API, DNS, and the JWT verification key provider. Do not open all egress just to hide an unidentified connection failure.

### 5.3. Labels Are Part of Operational Policy

The policy above assumes workload creation and label modification permissions are controlled. Someone able to create a Pod labeled `app: orders` in the `shop` namespace could make that Pod satisfy the network condition.

Therefore, treat labels as network source selection metadata. HTTP authentication still needs to verify caller credentials. For tighter trust boundaries, evaluate workload identity and mTLS using platform mechanisms.

## 6. Adding HTTP Authentication and Authorization

There are two common layouts:

| Layout | What to control |
| --- | --- |
| Protect directly inside a custom server build | Security dependencies, filter chain, token configuration, and server TLS |
| Protect at a proxy or gateway in front | Proxy authentication mechanism, path to backend, and whether callers can bypass proxy |

If using a proxy, the backend must accept connections only from designated components. An endpoint behind a proxy requiring login while another Service can call the backend directly does not establish a complete security boundary.

The example below chooses in-server protection to clearly illustrate per-request decisions. The Discovery Server source published by Spring uses WebFlux; see the [project dependency declaration](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/main/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-discoveryserver/pom.xml). When deploying, work with the exact chosen release rather than using the development branch as a deployment version.

### 6.1. Prerequisites for a Custom Build

Add OAuth2 Resource Server support to a server project already managing compatible versions:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

This is an illustrative dependency for the lesson's Spring Boot 3.x base. The build needs the Spring Security components for Resource Server and corresponding JWT verification. Do not assume an arbitrary prebuilt Discovery Server image already contains this dependency or automatically loads the Java classes below.

Simply passing `spring.security.user.password` or an environment variable with a security-sounding name does not prove endpoints are protected. Behavior still depends on the classpath and security configuration actually loaded. See [Spring Boot Spring Security integration](https://docs.spring.io/spring-boot/reference/web/spring-security.html).

### 6.2. The Lab's Access Token Contract

The lab uses an access token with these conditions:

| Attribute | Illustrative condition |
| --- | --- |
| Signature | Valid against the trusted token issuer's keys |
| `iss` | Matches configured issuer |
| `aud` | Contains value `discovery-api` |
| Expiration | Token is still valid per time validators |
| Permission | Contains scope `discovery.read` |

These values must be aligned with the token issuer. A syntactically readable JWT is not enough to satisfy the contract.

Abbreviated claim example, not a real usable token:

```json
{
  "iss": "https://identity.example.internal",
  "sub": "orders-service",
  "aud": ["discovery-api"],
  "scope": "discovery.read"
}
```

Use an access token issued for the appropriate API and audience. Do not substitute an ID token or a token meant for another API merely because it is also in JWT format.

### 6.3. Security Filter Chain and Validator

```java
package example.discovery.security;

import java.util.List;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.JwtClaimValidator;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusReactiveJwtDecoder;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;

@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
public class DiscoveryEndpointSecurity {

    @Bean
    SecurityWebFilterChain discoverySecurity(ServerHttpSecurity http) {
        return http
                .securityContextRepository(
                        NoOpServerSecurityContextRepository.getInstance())
                .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
                .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
                .authorizeExchange(authorize -> authorize
                        .pathMatchers(HttpMethod.GET,
                                "/actuator/health/liveness",
                                "/actuator/health/readiness")
                        .permitAll()
                        .pathMatchers(HttpMethod.GET,
                                "/apps", "/apps/*", "/app/*/*")
                        .hasAuthority("SCOPE_discovery.read")
                        .anyExchange()
                        .denyAll())
                .oauth2ResourceServer(oauth2 ->
                        oauth2.jwt(Customizer.withDefaults()))
                .build();
    }

    @Bean
    ReactiveJwtDecoder discoveryJwtDecoder(
            @Value("${app.security.jwt.issuer}") String issuer,
            @Value("${app.security.jwt.jwk-set-uri}") String jwkSetUri,
            @Value("${app.security.jwt.audience}") String audience) {

        NimbusReactiveJwtDecoder decoder =
                NimbusReactiveJwtDecoder.withJwkSetUri(jwkSetUri).build();

        JwtClaimValidator<List<String>> audienceValidator =
                new JwtClaimValidator<>("aud",
                        values -> values != null && values.contains(audience));

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(issuer),
                audienceValidator));

        return decoder;
    }
}
```

Properties under `app.security.jwt` are custom example properties read by the `@Value` parameters. They are not built-in security configuration property names of Spring Cloud Kubernetes.

The audience validator is combined with the default validator with issuer, preserving time and issuer checks. The decoder still verifies signatures. Spring Security maps scopes to authorities with the `SCOPE_` prefix; see [JWT Resource Server for WebFlux](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html).

The rules allow only GET on the listed paths and deny everything else. Rule order must be maintained intentionally because rules are evaluated in order. See [request authorization in WebFlux](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html).

The sample keeps the default CSRF mechanism. The discovery endpoints permitted here only use GET; there is no need to disable CSRF application-wide solely for those requests.

The two probe endpoints are allowed without a token by lab decision. A later section restricts the health info exposed; discovery data still requires read permission.

### 6.4. Data Scope After Authentication

In the sample, `discovery.read` allows reading the entire catalog published by this server. That scope does not automatically create a per-service or per-namespace filter.

If `orders` should see only `catalog`, design additional data-level policies or deploy servers with separate scopes. Handle all of these together:

- Full catalog at `/apps`.
- Instance list at `/apps/{name}`.
- Single-instance lookup at `/app/{name}/{instanceid}`.
- Any additional discovery paths actually required by the version or active features.

Blocking one specific lookup path alone can still leave data visible via the full catalog. Conversely, restricting endpoints without considering how HTTP DiscoveryClient operates can break callers. Verify the full discovery flow of the chosen client/server, including catalog watch if enabled.

## 7. Enabling TLS and Restricting Health Endpoints

Additional illustrative configuration for the custom server build:

```yaml
server:
  port: 8443
  ssl:
    enabled: true
    certificate: file:/var/run/discovery-tls/tls.crt
    certificate-private-key: file:/var/run/discovery-tls/tls.key

app:
  security:
    jwt:
      issuer: https://identity.example.internal
      jwk-set-uri: https://identity.example.internal/oauth2/jwks
      audience: discovery-api

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
      show-components: never
```

The issuer URL and JWK Set URI are illustrative addresses; replace them with your actual identity provider's addresses. Connections fetching keys must also use appropriate TLS and trust settings.

Spring Boot supports configuring TLS with certificates and private keys per the [embedded web server guide](https://docs.spring.io/spring-boot/how-to/webserver.html#howto.webserver.configure-ssl). The certificate serving discovery must have a SAN matching the name callers use, such as:

```text
kubernetes-discovery.platform-discovery.svc.cluster.local
```

The domain suffix above is a lab assumption. Callers must trust the CA issuing the certificate; never treat disabling certificate verification as a long-term fix for trust or hostname errors.

### 7.1. Mounting TLS Material from a Secret

Excerpt of the Pod template in the Deployment:

```yaml
spec:
  serviceAccountName: discovery-reader
  containers:
    - name: discovery-server
      volumeMounts:
        - name: discovery-tls
          mountPath: /var/run/discovery-tls
          readOnly: true
      readinessProbe:
        httpGet:
          scheme: HTTPS
          path: /actuator/health/readiness
          port: 8443
      livenessProbe:
        httpGet:
          scheme: HTTPS
          path: /actuator/health/liveness
          port: 8443
  volumes:
    - name: discovery-tls
      secret:
        secretName: discovery-serving-tls
```

This is an excerpt placed under `spec.template` of the Deployment, not a complete Deployment. The Secret `discovery-serving-tls` must be prepared in `platform-discovery` with keys containing the certificate and private key matching the configured paths. Custom image, configuration, labels, and other deployment fields must be added accordingly.

Kubernetes read permissions for discovery remain scoped to the designed Role. Kubelet mounting a declared Secret into a Pod does not mean the discovery process needs API permissions to list all Secrets.

### 7.2. Health and Management Data

Actuator has its own exposure and authorization mechanisms. Actuator's exposure configuration does not close the discovery controller's `/apps` routes. See [endpoints and Kubernetes probes in Spring Boot](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

In the example:

- Only Actuator health is exposed over HTTP.
- No health details or component lists are returned.
- Only the two probe routes are permitted by the filter chain without a token.
- Root `/actuator/health` and other management routes are not in the permit rule.

Verify probes work after enabling TLS, changing ports, or updating network policies. A passing probe indicates its health check passes; separate tests are needed to prove JWT and discovery permissions are enforced.

## 8. Reducing Published Data and Protecting Credentials

### 8.1. Metadata Should Contain Only Needed Information

You can evaluate server-side metadata configuration as follows:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        metadata:
          add-labels: false
          add-annotations: false
          add-ports: false
          add-pod-labels: false
          add-pod-annotations: false
```

This is an illustrative choice when callers do not need extra metadata. Before applying, verify which metadata is currently used for filtering or instance selection; turning off a field callers rely on can alter behavior. Properties are listed in the [Spring Cloud Kubernetes appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

These rules do not remove the need to authorize responses. Authorized callers still receive service names, hosts, and ports per the discovery contract.

Do not place passwords, access tokens, or private keys in labels/annotations. Any configuration value sourced from a Secret must also remain confidential after the application loads it into memory or environment variables.

### 8.2. Managing Tokens and Keys

Decisions required for the lab when moving to an operational environment:

| Data type | Management approach to define |
| --- | --- |
| TLS private key | Store in a controlled Secret mechanism; mount only to components that need it |
| Caller access token | Issued per caller identity, with appropriate lifetime and renewal mechanism |
| JWT verification public key | Retrieved from a trusted source, with a key-rotation handling plan |
| Caller-side trusted CA | Distributed and updated per certificate lifecycle process |
| Token-issuing credentials | Restrict access permissions, scope, and usage locations |

Secrets use base64 to encode data; base64 does not provide secrecy. Manage access permissions, storage, and Secret usage according to [Kubernetes Secrets good practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

Do not put tokens into query URLs or log contents. Prefer credential passing mechanisms that avoid printing values to terminals, command logs, or error reports. Reading credentials from a file also requires appropriate file permissions, mount permissions, and lifetime limits.

### 8.3. Integrating Credentials into HTTP DiscoveryClient

The caller's configured URL must point to the protected HTTPS endpoint. In addition to the URL and CA trust, a mechanism is needed to attach the access token or appropriate credentials to discovery requests.

Steps to define for the HTTP client version in use:

1. Integration point for supplying authentication headers or using connection identity.
2. How the caller obtains a token with the audience and permissions meant for discovery.
3. How the token is renewed before expiration.
4. How failures to obtain tokens or perform discovery are handled.
5. How to ensure every required discovery path goes through that mechanism.

Do not infer that configuring OAuth2 Resource Server on the server automatically issues tokens to callers. In this lesson's example, the two sides hold different responsibilities: the server validates tokens, while callers must send valid credentials.

## 9. Access Control Test Matrix

Before testing, ensure you have the custom server, configuration, certificates, token issuer, ServiceAccount, Service, and policies ready. The network plugin must enforce NetworkPolicy.

The table below lists **expected design outcomes**, not already-executed results:

| Source and credential | Request | Expectation |
| --- | --- | --- |
| Allowed orders Pod, no token | GET /apps | 401 |
| Allowed orders Pod, bad signature or expired token | GET /apps | 401 |
| Allowed orders Pod, wrong issuer or audience token | GET /apps/catalog | 401 |
| Allowed orders Pod, valid token missing discovery.read | GET /apps/catalog | 403 |
| Allowed orders Pod, token with sufficient permissions | GET /apps/catalog | 200 if handler and data work properly |
| Allowed orders Pod, token with sufficient permissions | GET /app/catalog/{instanceid} | Access allowed; result also depends on instance existing |
| Pod missing allowed labels | GET /apps | Blocked at network layer |
| Pod in another namespace | GET /apps | Blocked at network layer |
| Allowed Pod, no auth header | GET /actuator/health/readiness | No JWT required; health code depends on state |
| Allowed Pod, valid discovery token | GET /actuator/env | Denied by HTTP rules |

A network-blocked connection typically does not produce an HTTP 403 from the application. Distinguish timeouts, TCP errors, TLS errors, and responses from the security filter.

### 9.1. Inspect Policies and Selected Resources

```powershell
kubectl -n platform-discovery get service kubernetes-discovery -o yaml
kubectl -n platform-discovery get pods -l app=kubernetes-discovery --show-labels
kubectl -n platform-discovery describe networkpolicy discovery-ingress-from-orders
kubectl -n shop get pods --show-labels
```

Cross-check target Pods, target ports, and selectors against actual resources. Also review all policies applying to the server and callers in the lab environment to spot other rules widening or blocking connections.

### 9.2. Testing from an Allowed Pod

Suppose a test Pod named `discovery-allowed` in `shop` carries labels `app: orders` and `discovery-client: "true"`. The Pod has `curl`, the CA at `/run/discovery-client/ca.crt`, and the needed mounts.

Test a request missing a token:

```powershell
kubectl -n shop exec discovery-allowed -- curl --silent --show-error --connect-timeout 3 --max-time 10 --cacert /run/discovery-client/ca.crt --output /dev/null --write-out "%{http_code}" https://kubernetes-discovery.platform-discovery.svc.cluster.local/apps
```

Per the security sample, expect 401. Do not use TLS verification bypass flags to make this test pass a certificate error.

To test a token with sufficient permissions, prepare a separate file containing only the Authorization header line at `/run/discovery-client/authorization.header`. The token must be issued through the lab's flow; never copy real values into lesson materials or logs.

With a `curl` version supporting reading headers from a file:

```powershell
kubectl -n shop exec discovery-allowed -- curl --silent --show-error --connect-timeout 3 --max-time 10 --cacert /run/discovery-client/ca.crt --header @/run/discovery-client/authorization.header --output /dev/null --write-out "%{http_code}" https://kubernetes-discovery.platform-discovery.svc.cluster.local/apps/catalog
```

The command only prints the HTTP status code. The header file remains sensitive data; restrict read permissions and lifetime according to the token lifecycle.

If an allowed request returns an empty list, check discovery scope and data separately. A 200 code does not prove business-ready instances exist.

### 9.3. Testing from a Denied Pod

Prepare Pod `discovery-denied` in `shop` with similar tools and CA, but lacking the full set of labels permitted by the policy:

```powershell
kubectl -n shop exec discovery-denied -- curl --silent --show-error --connect-timeout 3 --max-time 10 --cacert /run/discovery-client/ca.crt --output /dev/null --write-out "%{http_code}" https://kubernetes-discovery.platform-discovery.svc.cluster.local/apps
```

The goal is to prove the request does not reach the HTTP handler due to the network layer. Depending on enforcement, you may see a timeout or connection error; record both exit code and error message. If you receive 401 from Discovery Server itself, the network path is still allowing that request to reach the server.

Port-forwarding from an operator machine can be useful for inspecting HTTP, but does not replace testing from a real source Pod for NetworkPolicy verification.

### 9.4. Verifying Server Permissions

```powershell
kubectl auth can-i list services -n shop --as=system:serviceaccount:platform-discovery:discovery-reader
kubectl auth can-i list secrets -n shop --as=system:serviceaccount:platform-discovery:discovery-reader
```

With the lesson's Role design and no extra bindings, expect `yes` and `no` respectively. The account executing the command needs impersonation permissions for `--as`; an impersonation permission error does not allow concluding the server's ServiceAccount lacks discovery permissions.

## 10. Diagnosing by Failure Boundary

| Symptom | Scope to check first |
| --- | --- |
| Timeout from an allowed Pod | NetworkPolicy, caller egress, selectors, target port, and routing |
| TLS handshake fails | CA trust, SAN, URL hostname, expiration, and TLS config |
| Can read `/apps` without a token | Loaded security chain, actual route, and whether another path reaches backend |
| Valid token yet receives 401 | Issuer, audience, signature, expiration, key source, and clock skew |
| Valid token yet receives 403 | Scope, authority mapping, and matching rules |
| Server logs Kubernetes API 403 | ServiceAccount, RoleBinding, and resources the server reads |
| Pod with wrong labels can still connect | Whether policy selects target Pods, whether another policy opens access, whether CNI enforces it |
| Probes fail after security change | Scheme, port, health route, and corresponding permit rule |
| One caller group sees another group's data | Server scope, HTTP permissions, and data-filtering design |
| Enabling new policy causes server to lose data | Blocked dependency paths, especially API server or JWT key source |

Track 401 counts, 403 counts, TLS errors, allowed requests, and Kubernetes read errors separately. Logs should include timestamp, normalized route, decision, and correlation ID; limit logging service names or instance IDs if they constitute sensitive data.

Never log Authorization headers, private keys, or full discovery responses in normal logs. If adding rate limits to protect server resources, pick the enforcement point and bounds based on caller needs; exceeding limits can return 429 per configured policy. This lesson does not assume Discovery Server has a built-in rate-limit property.

## 11. Policy Changes and Configuration Updates

Endpoint protection must be preserved across changes:

- Changing `orders`'s namespace or labels must be reconciled with network policies.
- Changing issuer, audience, or scopes must be coordinated with the token issuer and callers.
- Rotating TLS keys must ensure the server loads new material and callers still trust the certificate chain.
- Narrowing server scope requires checking impact on catalogs used by active callers.
- Adding endpoints or enabling catalog watch requires intentionally updating rules.

Non-sensitive values can be managed with ConfigMaps and sensitive material with appropriate Secrets. However, a Kubernetes resource change or Configuration Watcher event does not prove the security filter chain, JWT decoder, or TLS loader has applied the new values. Identify the reload, refresh, or rollout mechanism supported by your build and verify behavior after updates.

If using a proxy or gateway, inspect both the exposed entry path and any direct backend path. Adding an outer protection mechanism must go hand in hand with closing bypass paths around it.

## 12. Design Self-Check Before Deployment

A complete design should be able to answer:

1. Which resources and in which namespaces is the server allowed to read?
2. Who can create or modify workloads matching network selectors?
3. What credentials authenticate callers, and which audience are tokens issued for?
4. Does read permission apply to the entire catalog or is there per-caller filtering?
5. Do all active discovery endpoints share the same protection policy?
6. At what detail level are management APIs and probes exposed?
7. How do callers obtain, renew, and safeguard credentials?
8. When tokens, certificates, or policies change, which components must reload or roll out?
9. Which tests prove unauthorized callers are actually denied?
10. When access fails, is observability sufficient to distinguish network, TLS, HTTP, and Kubernetes API failures?

Restricting discovery endpoint access means coordinating data scope, network connectivity, and HTTP identity permissions. With Spring Cloud Kubernetes, verify each boundary separately to ensure the catalog is exposed accurately to the callers that truly need it.
