# Trust Boundaries Between Platform, Broker, Application, and Provider

A service broker following the Open Service Broker API (OSB API) sits between multiple systems with different permissions and data. The platform calls the broker to provision, update, bind, or deprovision resources. Applications receive credentials or endpoints from bindings. The broker in turn calls a database provider, cloud API, Kubernetes, or SaaS platform to create and manage real resources.

Every connection is a **trust boundary**. A component is only trusted within the scope of its verified identity, permissions, and data. The fact that a request comes from the platform does not mean every field in the request is valid; the fact that the broker has authenticated the platform does not mean the broker is allowed to access every tenant; the fact that an application receives credentials does not mean the application has administrative rights on the provider.

This lesson builds a security model across four domains: platform, service broker, consumer application, and resource provider. The focus is on determining who authenticates whom, who is allowed to do what, which data can be trusted, where secrets travel, and how to prevent a failure in one domain from spreading to another.

## 1. The Four Trust Domains and Data Flows

A typical service broker system has four domains:

| Domain | Component | Responsibility | Sensitive Data / Permissions |
|---|---|---|---|
| Platform | Cloud Foundry, Kubernetes platform service catalog, or marketplace | Sends OSB requests and manages instance/binding lifecycle | Platform identity, tenant/org/space/namespace, service IDs, plan IDs |
| Broker | Spring Boot + Spring Cloud Open Service Broker | Authenticates requests, checks permissions, orchestrates operations, and manages mappings | Broker database, operation store, secret references, provider credentials |
| Application | Application bound to a service instance | Uses the issued endpoint and credentials | Binding credentials, TLS trust, granted data permissions |
| Provider | Database, storage, Kubernetes API, cloud API, or SaaS | Creates, updates, revokes, and provides real resources | Provider service account, API token, resource IDs, tenant/project scope |

Flows that need protection:

```mermaid
flowchart LR
    PLATFORM[Platform]
    BROKER[Spring Cloud Service Broker]
    APP[Bound application]
    PROVIDER[Resource provider]
    STORE[(Broker state and secret store)]

    PLATFORM -->|OSB API over TLS + broker authentication| BROKER
    BROKER -->|Validate identity, tenant and operation| STORE
    BROKER -->|Provider API over TLS + scoped credential| PROVIDER
    PROVIDER -->|Resource state and operation result| BROKER
    BROKER -->|Binding response: endpoint and scoped credentials| PLATFORM
    PLATFORM -->|Inject binding data / mount / route| APP
    APP -->|Service protocol over TLS + binding credential| PROVIDER
```

The broker-to-provider and application-to-provider flows may go through the same endpoint, but they must use different identities. The broker uses a service identity with limited administrative permissions to provision resources; the application uses a binding identity that only has permissions to access the granted data or functionality.

## 2. Identifying Trust Boundaries

Before writing code, define the following boundaries:

1. **Platform → Broker:** Is the platform allowed to call this OSB endpoint? Which platform, organization, space, or namespace does the request belong to?
2. **Broker → Provider:** Does the broker have permission to operate on the right account, project, region, and resource scope?
3. **Platform → Application:** How is binding data injected into the application? Who can read environment variables, secret volumes, or workload identity?
4. **Application → Provider:** What operations do the binding credentials allow, on which resources, and for how long?
5. **Operator → Broker/Provider:** Who can access the dashboard, broker database, secret store, and administrative APIs?

A request may be valid at one boundary but invalid at another. For example, an authenticated platform might send a properly formatted `service_instance_id`, yet that instance belongs to another tenant. The broker must check authorization and ownership before calling the provider.

### 2.1. Authentication and Authorization

Two concepts must be kept separate:

- **Authentication:** Verifying the caller's identity, such as a platform credential, mTLS client certificate, or workload identity.
- **Authorization:** Determining which resources, tenants, and operations that identity is allowed to perform.

TLS encrypts and verifies the server endpoint; mTLS also authenticates the client certificate. HTTP Basic or a bearer token authenticates the caller at the application layer. Neither mechanism automatically replaces authorization checks in the broker's business logic.

For example, a valid platform credential may call the broker, but a `DELETE /v2/service_instances/{id}` request must still verify that the instance ID belongs to the right platform scope, is in a state that can be deprovisioned, and that the service/plan query matches the stored data.

## 3. Protecting the Platform → Broker Flow

This is the resource lifecycle control boundary. If an attacker can call OSB endpoints, they can create resources that incur costs, read metadata, generate credentials, or delete databases.

### 3.1. Platform Authentication

Common approaches:

| Mechanism | How It Works | When Appropriate |
|---|---|---|
| HTTP Basic over TLS | The platform sends username/password in the Authorization header; the broker verifies the credential | Common integration method when registering a service broker |
| OAuth 2.0 bearer token | The platform sends an access token; the broker validates signature, issuer, audience, expiry, and scope | When the platform and broker share an identity provider |
| Mutual TLS (mTLS) | Both sides verify certificates during the TLS handshake | Private network systems or requirements for certificate-based workload identity |
| API gateway/service mesh | The gateway authenticates the client and forwards the verified identity to the broker | When the organization already has a centralized identity layer |

The OSB API does not mandate a single universal authentication/authorization mechanism for all broker endpoints. A specific platform may require HTTP Basic or OAuth2 when registering a broker; both sides must agree on the mechanism and credentials. Spring Cloud Open Service Broker does not automatically configure security for endpoints, so the application must set up Spring Security or an appropriate security gateway. Do not assume that merely enabling the starter protects the endpoints.

With HTTP Basic, send only over HTTPS. Do not put passwords in URLs, query strings, source code, or logs. Use separate credentials per platform/environment and support controlled rotation.

With OAuth 2.0, the broker must verify at least the issuer, signature, audience, expiration, and scope. Do not simply decode a JWT and trust its claims. If using an opaque token, the introspection endpoint must also be called over a trusted connection.

With mTLS, verify the certificate chain, SAN/identity, expiration, revocation status per policy, and map the certificate to a platform principal. Do not trust a header containing a certificate subject if requests can reach the broker directly without passing through the authenticated proxy.

### 3.2. Platform and Tenant Authorization

After authentication, the broker needs to determine the request scope. A single broker may serve multiple platforms, organizations, or tenants; therefore, the instance ID alone is often not enough to establish ownership.

A safe query key might include:

```text
platform_id + tenant_id + service_instance_id
```

For a binding:

```text
platform_id + tenant_id + service_instance_id + binding_id
```

`platform_id` and `tenant_id` must come from the authenticated identity or a trusted broker mapping. Do not take the tenant scope from an arbitrary field in the JSON body and treat it as proof that the caller is authorized to access that tenant.

Example check before deprovisioning:

```java
public Mono<StoredServiceInstance> loadOwnedInstance(
        AuthenticatedPlatform platform,
        String serviceInstanceId) {

    return instanceRepository.findByPlatformIdAndInstanceId(
                    platform.platformId(), serviceInstanceId)
            .switchIfEmpty(Mono.error(
                    new ServiceInstanceDoesNotExistException(serviceInstanceId)));
}
```

`AuthenticatedPlatform`, `StoredServiceInstance`, and `InstanceRepository` are application-defined models/repositories. The example shows that queries must be bound to the authenticated principal. If the broker intentionally hides the existence of resources belonging to other tenants, it can return the same not-found error to avoid leaking resource IDs.

### 3.3. Endpoint and HTTP Layer Protection

OSB endpoints must be protected consistently, including catalog, instance, binding, and last operation. Depending on the platform, the catalog endpoint might use a separate authentication mechanism, but the catalog should not be public by default if it exposes service IDs, plan IDs, or internal details.

In addition to authentication, configure:

- HTTPS at the ingress or directly on the broker; trust proxy headers only from proxies on an allowlist.
- Request body size limits, header size limits, connection timeouts, and request rate limits.
- Dedicated rate limits for provision, update, bind, and delete because they have side effects or costs.
- Validation of `Content-Type`, API version, and parameter JSON schemas.
- Rejection of unauthenticated requests before running event flows or calling providers.
- Keeping actuator, debug endpoints, heap dumps, or management endpoints off the same public route as the OSB API.

## 4. OSB Context and Headers Do Not Create Trusted Identity on Their Own

OSB requests can include `context`, `bind_resource`, `previous_values`, `parameters`, and several metadata headers. This data is useful for business logic, but it must be evaluated based on its source and trust level.

| Data | Meaning | Trust Rule |
|---|---|---|
| `context` | Platform metadata about organization, space, namespace, or platform instance | Use only after the request is authenticated; validate schema and cross-check against broker mappings |
| `bind_resource` | Consumer/resource details sent by the platform during bind | Use for routing and configuration; do not treat as proof of ownership without verification |
| `parameters` | Configuration sent by the user/platform | Always validate against schema, allowlists, and business policies |
| `previous_values` | Pre-update values supplied by the platform | Use as comparison input, verified against broker-stored state |
| `X-Broker-API-Version` | OSB API version used by the platform | Use for compatibility, not authentication |
| `X-Broker-API-Request-Identity` | Request identity for tracing | Use for correlation/audit, not as a principal |
| `X-Broker-API-Originating-Identity` | Originating user identity forwarded by the platform | Trust only over an authenticated platform channel and per the configured identity contract |

In particular, never treat `context.organization_guid`, `context.space_guid`, `bind_resource.app_guid`, or `X-Broker-API-Originating-Identity` as an authenticated identity merely because they appear in the request. A spoofed caller can send arbitrary JSON/headers if the endpoint is unprotected. Authenticate the platform first, then interpret metadata according to the trust contract.

`X-Broker-API-Originating-Identity` may contain JSON data encoded according to the OSB convention. Encoding is neither encryption nor a digital signature. If the broker needs to trust the end-user identity, it must verify the platform source and how the platform guarantees the integrity of that header.

## 5. Protecting the Broker → Provider Flow

The broker typically holds broader permissions than a consumer application because it must create and manage resources. This is a high-value credential; if leaked, an attacker could access multiple tenants or mass-delete resources.

### 5.1. Use Dedicated Provider Identities

Do not use application credentials to call provider management APIs. Separate at least:

- **Broker service identity:** Used to provision, inspect, update, and deprovision resources.
- **Application binding identity:** Used by an application to access a specific database/schema/volume/log stream.
- **Operator identity:** Used by human operators, with separate administrative permissions and auditing.

Provider credentials should be scoped to an account, project, namespace, region, or resource group. For example, a broker managing PostgreSQL can use a service account permitted only to create databases/users in a single cluster without broader cloud infrastructure admin privileges.

### 5.2. Protecting Connections and Credentials

- Use TLS when the broker calls provider APIs; verify the server certificate and hostname.
- Use mTLS or workload identity if the provider supports it.
- Prefer short-lived tokens or auto-refreshing credentials over long-lived static keys.
- Never disable certificate validation in production.
- Configure timeouts, bounded retries, and circuit breakers to prevent hung requests from holding connections.
- Never pass provider credentials through request parameters or binding responses.
- Separate provider credentials by environment and tenant if the provider model allows.

### 5.3. Verifying Ownership Before Destructive Operations

Before deleting a resource, the broker must verify that the resource ID belongs to the instance and tenant being processed. Never simply interpolate a resource name from input into a CLI command or provider API call.

Example resource metadata/tags:

```json
{
  "managed_by": "spring-cloud-service-broker",
  "broker_instance_id": "pg-orders-01",
  "platform_id": "cf-east",
  "tenant_id": "org-82"
}
```

Tags are supporting evidence, not the sole source of truth. The broker should cross-check tags against the stored resource ID record, provider account, and tenant scope. When discrepancies occur, route to reconciliation/manual review rather than deleting based on a similar name.

## 6. Protecting the Application → Provider Flow

After binding succeeds, the platform delivers credentials or access details to the application. This is a different boundary from broker-to-provider: the application needs least-privilege access to use the service, not resource lifecycle admin rights.

### 6.1. Per-Binding Credentials

Example create-binding response:

```json
{
  "credentials": {
    "hostname": "db.internal.example",
    "port": 5432,
    "database": "orders",
    "username": "app_orders_01",
    "password": "<generated-secret>",
    "sslmode": "verify-full"
  }
}
```

Each binding should have its own identity, or at minimum clearly scoped credentials. If two applications share one administrative database account, the broker cannot revoke one application's access without affecting the other.

Best practices:

- Create a dedicated database user or token per binding when supported by the provider.
- Grant permissions only on the databases/schemas/tables or API scopes the consumer needs.
- Use read-only permissions if the application only needs to read.
- Maintain an expiry/rotation policy and a revocation mechanism on unbind.
- Never return provider admin keys, cloud access keys, or overly broad Kubernetes service account tokens to applications.
- Never reuse the same passwords across dev, staging, and production.

### 6.2. Delivering Credentials to Applications

The platform may inject binding credentials via environment variables, mounted secret files, or a secret integration mechanism. Environment variables are convenient, but they can be exposed through process inspection, crash dumps, diagnostic endpoints, or configuration logs.

Applications should:

- Read secrets from the binding/secret mount using the mechanism supported by the platform.
- Never log the entire environment or binding object.
- Never put credentials into exception messages, tracing baggage, or metrics labels.
- Never store secrets in container images, source control, or build artifacts.
- Restrict secret read permissions inside the container/pod.
- Use TLS and verify the server certificate when connecting to the provider.

### 6.3. Revoking on Unbind

Unbinding must revoke the binding's identity: revoke tokens, disable database users, remove ACLs, or detach volume/log registrations according to policy. If a resource is shared, the broker revokes only that binding's permissions and must not delete the resource while other bindings still use it.

When credentials are rotated, the broker needs to coordinate with the platform/application to update secrets as supported. Do not delete old credentials before a safe transition process is in place if doing so could cause unexpected application downtime.

## 7. Designing Spring Security for Broker Endpoints

Spring Cloud Open Service Broker provides controllers and protocol handling, but the application must configure authentication/authorization. The configuration depends on the web stack: Spring MVC uses servlet security; Spring WebFlux uses reactive security.

### 7.1. Spring Security Example with WebFlux and HTTP Basic

This is an illustrative skeleton for a broker accepting requests from a single platform credential. In production, credentials must come from a secret manager or secure configuration; never hardcode them in source code.

```java
@Configuration
@EnableWebFluxSecurity
public class BrokerSecurityConfiguration {

    @Bean
    SecurityWebFilterChain brokerSecurity(
            ServerHttpSecurity http,
            ReactiveAuthenticationManager authenticationManager) {

        return http
                .csrf(ServerHttpSecurity.CsrfSpec::disable)
                .authenticationManager(authenticationManager)
                .authorizeExchange(exchange -> exchange
                        .pathMatchers("/v2/**").authenticated()
                        .anyExchange().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

`ReactiveAuthenticationManager` must be implemented by the application to verify credentials and construct a principal representing the platform. For a multi-platform broker, the principal should carry the platform ID so the business layer can use it for tenant scoping. This example does not configure fine-grained per-instance authorization; that step must still be performed in the service/use case.

Do not blindly disable CSRF across the entire application. For machine-to-machine APIs that do not use cookie sessions, CSRF may be disabled for that specific API chain. If the application also has a web UI using sessions/cookies, separate the security chains and keep CSRF enabled for the browser session portion as appropriate.

### 7.2. Spring Security Example with Spring MVC

For the servlet stack, use `SecurityFilterChain`:

```java
@Configuration
@EnableWebSecurity
public class BrokerServletSecurityConfiguration {

    @Bean
    SecurityFilterChain brokerSecurity(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/v2/**")
                .authorizeHttpRequests(authorize -> authorize
                        .anyRequest().authenticated())
                .httpBasic(Customizer.withDefaults())
                .csrf(csrf -> csrf.disable())
                .build();
    }
}
```

This example requires a configured `UserDetailsService` or authentication provider to verify broker credentials. If using multiple security chains, declare `@Order` and explicit matchers so OSB requests do not fall through to a weaker chain.

### 7.3. Do Not Confuse Authentication with Business Authorization Checks

The security filter chain verifies that the caller has a valid principal. The service layer must still check:

- Is the principal allowed to operate on this platform/tenant?
- Does the instance or binding ID belong to the principal's scope?
- Is the operation permitted in the current state?
- Does the plan support the corresponding update/bind/fetch operation?
- Is the consumer identity authorized to receive these binding credentials?

Do not place all authorization logic inside controllers; the use case/domain service is where complete information about the resource and its state lives to make the decision.

## 8. Managing Secrets Across the Full Lifecycle

Secrets appear in many places: platform credentials, provider API keys, database passwords, binding tokens, TLS private keys, and encryption keys. Each category needs its own owner, storage, rotation, and revocation policy.

| Secret | Used By | Appropriate Storage | Lifecycle |
|---|---|---|---|
| Platform → broker credential | Platform and broker | Protected secret manager / configuration store | Rotate when changing platform credentials or on suspected leak |
| Broker → provider credential | Broker | Secret manager, workload identity, or short-lived token | Auto-refresh/rotate; revoke when broker identity changes |
| Binding credential | Consumer application | Provider secret store and platform secret injection | Create on bind, rotate per policy, revoke on unbind |
| TLS private key/certificate | Broker, platform, provider | Certificate manager / secret store | Renew before expiry, rotate on compromise |
| Encryption/HMAC key | Broker data layer | KMS/HSM/secret manager | Key versioning, rotation, and re-encryption process |

### 8.1. Never Write Secrets to Logs

Fields prone to exposure:

- `Authorization` header.
- `credentials` in binding responses.
- `parameters` containing passwords/tokens.
- Provider API request/response bodies.
- JDBC URLs containing username/password.
- Environment variables and configuration dumps.

Redact using an allowlist of fields permitted in logs rather than trying to enumerate every secret name. For example, log operation ID, service instance ID, binding ID, provider status code, and elapsed time; omit raw bodies and authentication headers.

### 8.2. Encrypting and Securing the Secret Store

The secret store must enforce permissions by service identity and tenant scope. The broker should read only the secrets needed for the current operation. Applications must not access provider admin credentials or another binding's secrets.

If the broker stores encrypted credentials in its database, encryption keys must be managed separately from the database. Use envelope encryption with a KMS where appropriate, version keys, and maintain a rotation process. Never store encryption keys in the same table as ciphertext.

## 9. Protecting Data in the Broker Database

The broker database often holds sensitive mappings: provider resource IDs, tenant IDs, parameters, operation history, credential references, and resource state.

- Encrypt database connections with TLS.
- Use a dedicated database account for the broker, granting privileges only on the required schemas/tables.
- Separate migration, runtime, and read-only reporting privileges.
- Encrypt sensitive fields or store secrets outside the database and keep only references.
- Enable backup encryption and restrict restore/export permissions.
- Never use production data containing real secrets in dev/test environments.
- Audit access to credential tables and the operation store.
- Apply a retention policy to purge unneeded payloads/secrets while keeping minimal tombstones to guarantee idempotency and cleanup.

For a multi-tenant broker, every query and update must include the tenant scope. Database row-level security (RLS) can be added as defense in depth, but do not use RLS to replace authorization checks in the application.

## 10. Securing Platform and Provider Integrations

### 10.1. Cloud Foundry

In Cloud Foundry, the platform registers a broker using a configured endpoint and credentials. The broker receives context such as organization/space and app binding metadata. Requests from the Cloud Controller must be authenticated against the registered credentials, and organization/space must then be mapped to an internal tenant.

Do not treat `organization_guid` or `space_guid` in the request body as self-proving access rights. The broker must verify that they belong to the platform principal and use the mapping saved at instance creation. For log drains or route services, returned URLs must be accessed securely by the platform and must not embed long-lived tokens that could leak through the log router.

### 10.2. Kubernetes

When a broker integrates with Kubernetes, use a dedicated ServiceAccount or workload identity for the broker. Never use `cluster-admin` if the broker only needs to create resources within a namespace.

Best practices:

- Use Role/RoleBinding rather than broad ClusterRoleBinding if operations are namespace-scoped.
- Isolate namespaces or projects per tenant when required by the deployment model.
- Restrict Secret read permissions; grant access only to controllers that need them.
- Never return the broker's Kubernetes service account token or kubeconfig in binding credentials.
- Use short-lived projected service account tokens or cloud workload identity when supported by the cluster.
- Verify namespace, owner references, and resource labels before updating/deleting.
- Do not trust client-supplied namespaces or labels without verifying ownership.

If the platform uses CSI volumes, the broker should only return volume mount details according to the configured contract and driver; CSI administrative rights remain with the platform/provider and are never transferred to the consumer application.

## 11. Attack Scenarios and Defenses

| Scenario | Risk | Defense |
|---|---|---|
| Calling OSB endpoints unauthenticated | Unauthorized resource provisioning/deletion | Mandatory authentication, TLS, and rate limiting |
| Spoofing tenant in `context` | Cross-tenant access | Derive scope from authenticated principal, cross-check mapping |
| Using another tenant's instance ID | Reading/deleting the wrong resource | Query with platform/tenant scope and verify ownership |
| Exposing provider admin key via binding | Consumer gains full provider admin access | Issue per-binding credentials with least privilege |
| Leaking secrets via logs/traces | Credential theft | Redaction, never log sensitive bodies/headers |
| Sending malicious parameters | Injection, command execution, or resource abuse | Schema validation, allowlists, parameterized APIs/SQL, quotas |
| Calling provider API via user-controlled URL | SSRF or metadata endpoint access | Never accept arbitrary provider URLs; endpoint allowlists and egress policies |
| Replaying old requests | Duplicate resource creation/deletion or cost | Idempotency, operation state, and authorization |
| Stolen credentials | Prolonged unauthorized access | Short-lived tokens, rotation, revocation, and auditing |
| Abusing async endpoints | Flooding operations/workers | Rate limits, quotas, bounded queues, and backpressure |
| Misconfigured TLS | MITM or data leakage | Verify certificates/hostnames, CA management, and rotation |
| Compromised operator account | Mass deletion or secret exfiltration | MFA, least privilege, approvals for destructive actions, and auditing |

## 12. Boundary-by-Boundary Security Checklist

| Boundary | Verification Question |
|---|---|
| Platform → Broker | Are TLS and authentication enforced? Is the principal mapped to a platform ID? Are rate limits and request size limits in place? |
| Request → Domain | Are context, parameters, bind_resource, and previous_values validated? Is tenant scope derived from a trusted source? |
| Broker → Provider | Are credentials least-privilege? Are account/region/resource IDs verified? Does TLS validate certificates? |
| Broker → Database/Secret Store | Does the runtime identity have minimal privileges? Are secrets encrypted and audited? |
| Platform → Application | Are binding credentials delivered via a secure secret mechanism? Can reader access be restricted? |
| Application → Provider | Are credentials scoped per binding? Are TLS, rotation, and revocation in place? |
| Operator → System | Are MFA, role separation, auditing, and controls for destructive actions enforced? |

## 13. Security Testing

Build a test suite covering both the HTTP layer and domain authorization:

1. Requests missing credentials must be rejected before invoking service implementations or providers.
2. Valid credentials whose platform ID does not own the instance must not be able to read or delete that instance.
3. A tenant in `context` differing from the stored tenant must be detected.
4. `bind` requests lacking consumer permissions or targeting the wrong app must be rejected.
5. Parameters with fields outside the allowlist or out-of-range values must be rejected before any side effects.
6. Binding responses must never contain broker/provider admin credentials.
7. Logs and traces must not contain Authorization headers, passwords, or tokens.
8. Provider 401/403 responses must be distinguished from resource-not-found; never retry infinitely.
9. Expired TLS certificates or mismatched hostnames must cause connections to fail.
10. Request retries/replays must not create extra resources or bypass authorization.
11. Unbinding one binding must not revoke another binding's credentials.
12. The Kubernetes service account has only the required permissions within the assigned namespace.

Example WebFlux endpoint test using WebTestClient:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class BrokerSecurityIntegrationTests {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void catalogRequiresPlatformAuthentication() {
        webTestClient.get()
                .uri("/v2/catalog")
                .exchange()
                .expectStatus().isUnauthorized();
    }
}
```

This illustrative test assumes a security configuration requiring HTTP Basic with no anonymous access configured. In a real system, add tests with valid credentials, invalid credentials, and cross-tenant authorization. Do not stop at verifying `401`; verify that the provider mock receives no requests when authentication/authorization fails.

## 14. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming the starter protects endpoints automatically | Broker APIs may be callable without authorization | Configure Spring Security or a security gateway |
| Authenticating without authorizing | A valid platform can access other tenants | Bind the principal to a platform/tenant scope |
| Trusting `context` as an identity | Callers can spoof org/space/namespace | Authenticate the platform and cross-check metadata |
| Using request identity as a principal | Trace IDs can be forged or vary across retries | Use the authentication principal; use trace IDs only for correlation |
| Passing broker provider credentials to apps | Apps receive overly broad permissions | Separate per-binding credentials with least privilege |
| Logging raw requests/responses | Leaks passwords/tokens and sensitive context | Redact by allowlist, never log sensitive bodies |
| Disabling TLS validation | Vulnerable to MITM | Verify certificates and hostnames |
| Using `cluster-admin` for the broker | A broker compromise affects the entire cluster | Namespace-scoped Role/RoleBinding for required resources only |
| Deleting resources by name alone | Can delete the wrong tenant/resource | Verify provider ID, account, tenant, and ownership |
| Disabling CSRF application-wide | Browser session endpoints can be attacked | Disable only for the appropriate machine-to-machine API chain |

## 15. Implementation Checklist

- [ ] Document trust boundaries and data flows across platform, broker, app, provider, and operator.
- [ ] Authenticate the platform over TLS using an agreed mechanism.
- [ ] Separate authentication from authorization and enforce tenant scope in domain services.
- [ ] Never trust context, bind_resource, parameters, or originating identity without verifying the source.
- [ ] Separate broker provider identity, application binding identity, and operator identity.
- [ ] Issue least-privilege provider credentials scoped by account/project/namespace.
- [ ] Use TLS/mTLS or workload identity where appropriate; never disable certificate validation.
- [ ] Issue dedicated per-consumer binding credentials with rotation and revocation.
- [ ] Store secrets in a secret manager or proper encryption mechanism; never hardcode them.
- [ ] Redact Authorization headers, credentials, sensitive parameters, and provider responses from logs.
- [ ] Protect the broker database, operation store, backups, and secret store.
- [ ] Limit request size, rate, concurrency, and async queue depth.
- [ ] Verify ownership before updates/deletes and reconciliation.
- [ ] Configure Spring Security appropriately for MVC or WebFlux.
- [ ] Test unauthenticated access, cross-tenant access, replays, secret leakage, and provider permissions.

## 16. References

- [Open Service Broker API v2.17 Specification](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/spec.md)
- [Spring Cloud Open Service Broker 4.4.1 — Reference Guide](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/)
- [Spring Security — Reactive Applications](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [Spring Security — Servlet Applications](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [OWASP API Security Top 10](https://owasp.org/API-Security/)

The Spring Security examples in this lesson are illustrative skeletons for HTTP Basic on WebFlux or MVC. Production applications must connect the authentication manager/provider to a credential store or identity provider, design platform/tenant-scoped authorization, and test on the chosen web stack.
