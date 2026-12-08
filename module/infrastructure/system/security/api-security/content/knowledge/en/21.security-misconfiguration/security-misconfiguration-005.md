# Unintentionally public admin endpoints

In the **Security misconfiguration** chapter of the `SECURITY_API_SECURITY` module, an admin endpoint is any API or interface capable of changing configurations, managing accounts, viewing sensitive operational data, running administrative jobs, or controlling system state. An administrative endpoint becomes unintentionally public when it can be reached from a network or identity outside its intended scope. The root cause rarely lies in a single line of code; it typically stems from gateway settings, reverse proxies, management ports, route mappings, security filter chains, deployment environments, or infrastructure changes.

An endpoint named `/admin` is not naturally safe simply because it seems hard to guess; an endpoint without `admin` in its name can still perform administrative actions. You must identify the entire administrative surface, explicitly decide who may access it from where, enforce server-side authentication and authorization, and verify from realistic network vantage points. Never treat hiding links in the UI, renaming URLs, or blocking only in the frontend as security controls.

## 1. Why are public admin endpoints high risk?

Administrative endpoints typically hold broader privileges than regular business APIs. If exposed, attackers can alter configurations, create or escalate accounts, view secrets, read logs containing sensitive data, execute operational commands, trigger exports, shut down services, or modify system state.

Examples of functions that normally require strict protection:

| Function group | Endpoint example | Impact of unauthorized access |
|---|---|---|
| Identity management | `POST /internal/users/{id}/roles` | Privilege escalation, creating admin accounts |
| System configuration | `PATCH /ops/configuration` | Altering behavior or disabling controls |
| Secret management | `GET /ops/secrets` | Exposing service credentials and tokens |
| Operations | `POST /ops/jobs/{id}/retry` | Triggering resource-heavy jobs or side effects |
| Data | `POST /ops/exports` | Extracting bulk data or cross-tenant data |
| System | `POST /ops/cache/flush` | Causing outages or sudden load spikes |
| Diagnostics | `GET /actuator/env`, `GET /debug/heapdump` | Exposing environment variables, configs, in-memory data |
| Feature control | `PATCH /admin/features/{name}` | Enabling unready features or bypassing workflows |

Names and paths in this table are illustrative. Even a read-only endpoint can have major impact if it returns credentials, topology, customer information, or data enabling follow-on exploitation.

### 1.1. Distinguishing public APIs and admin APIs

A public API is designed to serve users or partners under a public contract. “Public” here refers to intended reachability, not that every request is permitted. An admin API is a control surface intended for operators or services with specific privileges.

An internal API is not automatically safe just because it lacks public documentation. It can still be reached via misconfigured gateway routes, ingresses, service meshes, SSRF, compromised workloads, or leaked credentials. An internal network is a path-restriction layer, not a replacement for authentication and authorization.

### 1.2. Separating four security questions

For each admin operation, answer separately:

1. **Exposure:** from which networks or entry points can requests reach the endpoint?
2. **Authentication:** how does the server verify the operator's or service's identity?
3. **Authorization:** does that identity hold permission for the exact action on the exact resource?
4. **Audit:** how does the system record who did what, where, when, and with what outcome?

Addressing only one question does not solve the other three. For example, binding an endpoint solely to a private interface reduces Internet reachability, yet does not prevent a compromised internal workload from invoking the administrative endpoint.

## 2. Inventorying the entire administrative surface

Before changing configurations, build a list of administrative endpoints and interfaces from multiple sources. Searching for annotations or `/admin` paths is insufficient because endpoints such as actuators, debug routes, metrics, GraphQL mutations, job controllers, or internal APIs may not carry administrative names.

An inventory should include:

- Administrative REST controllers and routes.
- Spring Boot Actuator or custom health/metrics/diagnostic endpoints.
- Swagger/OpenAPI UI, GraphiQL, GraphQL introspection, and administrative mutations.
- Debug, profiling, heap dump, thread dump, config, and environment endpoints.
- Job schedulers, retry queues, event replay, and data export/import endpoints.
- Admin UIs, support consoles, and their backing API endpoints.
- Internal service APIs, service mesh admin ports, and management ports.
- Kubernetes dashboards, internal control APIs, and operator/agent endpoints.
- Webhooks, callbacks, or endpoints accepting operational commands.

For each operation, document:

| Attribute | Question to answer |
|---|---|
| Operation ID | What is the stable identifier in the API contract? |
| Method/path | What are the actual method and route after rewrites? |
| Owner | Which team or service is responsible? |
| Purpose | What is the specific administrative function? |
| Data/action | What data is read, what state is modified, and what downstreams are called? |
| Principal | Which operator, support agent, or workload identity is used? |
| Permission | Which specific scope/role/action is required? |
| Network exposure | Gateway, ingress, VPN, private network, or localhost? |
| Environment | Production, staging, test, or local? |
| Audit | Which events are recorded and where are they stored? |
| Test | Which test proves the endpoint is not unintentionally public? |

Clearly mark endpoints as `public-by-design`, `admin-private`, `service-only`, or `disabled`. Every exception needs an owner and justification. Unclassified endpoints must never default to public.

## 3. Pathways that expose admin endpoints

### 3.1. Gateway or reverse proxy misrouting

An administrative route can land on a public listener when gateway configuration uses wildcards such as `/api/*`, `/**`, or forwards all traffic to a service. Newly added service routes can also become public automatically through existing catch-all rules.

Conceptual example of a dangerous configuration:

```text
Public listener :443
  /api/**  -> application-service:8080
  /**      -> application-service:8080

Application routes
  /api/orders/**
  /admin/**
  /actuator/**
```

If the service lacks its own security rules, `/admin/**` or `/actuator/**` becomes reachable from the Internet even if the team believes they are internal-only.

Inspect route match order, path rewrites, trailing slashes, URL encoding, duplicate slashes, and methods. Gateways may normalize paths differently from applications; a rule blocking `/admin` yet allowing `/admin/`, `%61dmin`, or a post-rewrite route can create a vulnerability if the two layers interpret paths differently.

### 3.2. Management ports opened on unintended interfaces

Many frameworks allow running management endpoints on a separate port. A separate port does not mean private. If the process binds to all interfaces (`0.0.0.0` or `::`) and firewalls/security groups open that port, the endpoints become reachable from external networks.

Check both IPv4 and IPv6 bindings, container port mappings, Kubernetes Services, LoadBalancers, NodePorts, host networking, and firewall rules. Never inspect only the main application port.

### 3.3. Staging/debug configurations deployed to production

`dev`, `test`, or `debug` profiles may enable endpoints, verbose errors, mock authentication, or full actuator exposure. If environment variables, profile activation, or Helm values are wrong, those settings can run in production.

Do not rely solely on a profile name to assume safety. Inspect effective runtime configuration and ensure production policies apply even if an incorrect profile is selected.

### 3.4. Security filter chains failing to match admin endpoints

In applications with multiple security filter chains, ordering and matchers determine which chain handles a request. An API-focused chain may fail to match `/actuator/**`, or a default chain may accidentally permit unauthenticated requests. When new endpoints are added, older matchers may not cover them.

In Spring Security, check `securityMatcher`, `requestMatchers`, `@Order` ordering, and fallback chains. Ensure every request traverses a chain with explicit authentication rules; never leave endpoints in an uncovered gap.

### 3.5. Confusing CORS or UI hiding with authorization

CORS is a browser policy controlling which origins' JavaScript may read responses. CORS does not prevent `curl`, server-side scripts, or non-browser clients from calling endpoints. Hiding admin buttons, omitting menu items, or leaving routes out of OpenAPI likewise does not block direct requests.

Admin endpoints must still enforce server-side authentication and authorization. If the admin UI uses cookies/sessions, address CSRF; if using bearer tokens, protect tokens and enforce authorization like any other API.

### 3.6. IP allowlists bypassed or misconfigured

An IP allowlist can serve as an extra layer of protection, provided you know which IP is actually trusted. Behind a proxy, do not read `X-Forwarded-For` or `X-Real-IP` from arbitrary requests to make access decisions; trust only headers overwritten by verified proxies. If clients can supply those headers directly, attackers can spoof allowlisted addresses.

IP allowlists also do not verify operator identity and may be shared via NAT/VPN or change with infrastructure. Combine network segmentation with strong authentication and fine-grained permissions.

### 3.7. Internal endpoints reached via indirect paths

Endpoints not directly public can still be called through SSRF, compromised services, open proxies, webhooks, or URL-fetch features. If an admin service trusts any request originating from an internal subnet, an SSRF vulnerability in another service can turn into administrative access.

Do not inspect only public ingresses. Identify which services are allowed to connect to admin ports and restrict egress/ingress via workload identity or network policies.

## 4. Designing a dedicated admin plane

For systems with substantial administrative functionality, separate the admin plane from the public application plane architecturally and operationally. Separation reduces the risk that a public route change inadvertently opens administrative endpoints.

A reference model:

```mermaid
flowchart LR
    U[Operator] --> VPN[Identity-aware access / VPN]
    VPN --> AG[Admin gateway]
    AG --> AUTH[Strong authentication + MFA]
    AUTH --> POL[Admin authorization]
    POL --> ADM[Admin API / management port]
    ADM --> AUD[Audit pipeline]
    ADM --> SYS[Managed services]
    C[Public client] --> PG[Public gateway]
    PG --> API[Public API]
    API --> SYS
```

Layers can include:

- Separate DNS/hostname for the admin console.
- Separate listener or gateway with a strict route allowlist.
- Private network, VPN, or identity-aware proxy to restrict entry points.
- Workload/service identities for internal calls.
- Dedicated security policies for the admin API.
- Independent audit pipeline and alerting for sensitive actions.

Deploying a separate cluster is not required for every system. What matters is that admin endpoints have explicit exposure, identity, and authorization boundaries independent of public API wildcard routes.

### 4.1. Network restriction is defense in depth

Exposing the admin API solely over a VPN or private gateway significantly shrinks the attack surface. However, a compromised VPN account or hijacked workload inside the private network can still call endpoints. Every request must therefore verify principal and permissions.

Network policies should restrict sources to specific workloads, namespaces, or security groups rather than permitting the entire private CIDR where possible. For service-to-service traffic, combine workload identity or mTLS with action- and resource-level authorization.

### 4.2. Avoid ambiguous shared policies on public and admin listeners

If sharing an application process is unavoidable, clearly separate route matchers, authentication mechanisms, and authorization rules. If using a separate port, govern its bind address, service exposure, and firewall rules independently. Port separation alone does not create a security boundary if both ports share the same ingress or permissive security chain.

## 5. Authentication for admin endpoints

Admin endpoints require explicit identity verification. Depending on the architecture, use OIDC/OAuth 2.0 for operators, mTLS or workload identity for services, and step-up mechanisms for sensitive actions.

### 5.1. Do not share a single secret across all operators

Individual accounts support traceability and per-person revocation. Avoid a shared `admin/admin` account, a shared API key in a wiki, or ownerless tokens. Credentials must be stored in a secret manager with rotation and revocation procedures.

For humans, use a centralized identity provider, MFA, and appropriate session policies. For workloads, use machine identities with explicit audience, issuer, expiry, and scopes; avoid embedding long-lived credentials in images or source code.

### 5.2. MFA and step-up authentication

Require MFA for admin consoles and high-impact operations. For actions such as changing permissions, reading secrets, exporting sensitive data, or rotating credentials, require recent step-up authentication close to the time of the action.

Do not simply check an `amr` or `mfa=true` claim if the issuer is untrusted or the token is stale. Verify issuer, audience, signature, expiration, and authentication context semantics per your identity provider. Step-up must bind to the specific session or transaction.

### 5.3. Tokens with proper audience and scopes

Tokens issued for the public API must not automatically work against the admin API. Require a dedicated audience/resource server or explicit administrative scopes for the admin API. Service tokens should grant only needed operations rather than broad scopes like `admin:*` without justification.

Verify issuer, audience, expiration, signature, algorithm allowlist, and required claims. Reject tokens signed by the same issuer if their audience is not the admin service.

### 5.4. Service-to-service authentication

Inter-service calls require trustworthy workload identities, such as mTLS or short-lived workload tokens. The admin API must distinguish which service is allowed to call which operation. “Request came from inside the cluster” is not a principal.

With mTLS, verify the certificate chain, SAN/identity, and trust domain. Do not check merely for the presence of any certificate. Authorization must still map service identities to specific permissions.

## 6. Function- and resource-based authorization

Authentication answers who is calling; authorization decides whether they may perform the action. Admin APIs should not rely on a single `isAdmin` flag for every operation when functions carry varying sensitivity levels.

### 6.1. Least privilege by action

Separate permissions by function, for example:

| Permission | Scope |
|---|---|
| `ops:health:read` | View overall health status |
| `ops:metrics:read` | View approved operational metrics |
| `ops:jobs:retry` | Retry jobs within assigned scope |
| `ops:users:manage` | Manage users within an organization's scope |
| `ops:roles:grant` | Grant/revoke roles; may require extra approval |
| `ops:secrets:rotate` | Rotate designated secrets |
| `ops:config:write` | Modify specific configuration groups |
| `ops:data:export` | Create exports within granted scope |

These scope names are examples. Each permission requires an owner, resource scope, and granting rules. Never infer admin rights from email domains, group names, or client-supplied headers.

### 6.2. Object-level authorization still applies to admins

Operators may only manage a single tenant, region, service group, or project set. Do not let `support` or `ops` roles automatically access all tenants. Enforce resource scopes and relationships per object.

For example, a support agent authorized to view order statuses for tenant A must not read payment details or secrets for tenant B. Admin APIs must still enforce tenant boundaries and property-level authorization.

### 6.3. Separating read and write

Permission to view metrics does not imply permission to modify configurations. Permission to view users does not imply permission to reset MFA or grant roles. Separate read/write permissions and split high-impact actions into distinct operations to minimize default privileges.

### 6.4. Break-glass access

Emergencies may require temporary privileges beyond daily permissions. Break-glass access requires:

- Clear activation criteria and a mandatory reason/ticket.
- Strong authentication and step-up verification.
- Minimal permission scope and short duration.
- Immutable auditing, real-time alerts, and post-incident review.
- Automatic revocation upon expiration.

Never use break-glass as a shared admin account or a shortcut around normal access approvals.

## 7. Configuring Spring Boot Actuator securely

Spring Boot Actuator exposes operational endpoints such as health, info, metrics, env, configprops, beans, mappings, heapdump, and loggers depending on version and configuration. Some endpoints expose sensitive data or allow state changes. Expose only what is truly needed.

### 7.1. Expose only required endpoints

Basic configuration example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  endpoint:
    health:
      show-details: "when-authorized"
```

Do not use `include: "*"` in production without evaluating every endpoint. Do not expose `env`, `configprops`, `heapdump`, `threaddump`, `mappings`, or `loggers` publicly just for debugging convenience. Endpoint names and capabilities vary by version and dependencies; check the exact Spring Boot version in use.

Public or load-balancer health checks should return minimal information. Component details, dependencies, or internal metadata should be reserved for authorized operational principals.

### 7.2. Separating the management port and restricting network access

You can configure a dedicated management port:

```yaml
management:
  server:
    port: 8081
```

A separate port isolates only the listener. Configure network controls so only monitoring systems or the admin gateway can connect. If binding to loopback, verify topology: in containers, sidecars or probes from other pods may fail to reach loopback if designed across pods. Never bind to all interfaces assuming an unpublished port is safe; verify actual services, ingresses, and firewalls.

### 7.3. Dedicated SecurityFilterChain for Actuator

Illustrative example using Spring Security 6 and a JWT resource server:

```java
@Bean
@Order(1)
SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher(EndpointRequest.toAnyEndpoint())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(EndpointRequest.to("health", "info")).permitAll()
            .anyRequest().hasAuthority("SCOPE_ops:admin"))
        // Exempt CSRF for management endpoints only when using bearer tokens
        // in the Authorization header and not cookie/session/browser auth.
        .csrf(csrf -> csrf.ignoringRequestMatchers(EndpointRequest.toAnyEndpoint()))
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
        .build();
}

@Bean
@Order(2)
SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
        .build();
}
```

Adapt this example to your application's authentication model and health endpoint policy. The `EndpointRequest` matcher binds policies to Actuator endpoints rather than relying solely on raw paths. The first chain must be ordered before the application chain; the fallback chain must still define explicit rules for remaining requests. If using cookies/sessions for a browser admin UI, evaluate CSRF separately; never disable CSRF globally just to shorten API examples.

The CSRF exemption in this example is appropriate only when the Actuator chain uses bearer tokens explicitly set by the client in the `Authorization` header and rejects browser auto-sent credentials such as cookies or HTTP Basic. If endpoints can be invoked via sessions/cookies or browser-managed credentials, keep CSRF protection and configure appropriate token/origin policies. Do not copy this exemption into the application chain.

`health` and `info` should use `permitAll` only when their responses are trimmed and public visibility fits the threat model. Otherwise, require authentication or restrict them via the monitoring network. `SCOPE_ops:admin` is an illustrative authority; configure the converter to map actual scope claims to the authorities checked by Spring Security.

### 7.4. Prevent diagnostic endpoints from leaking secrets

Even when Actuator is protected, restrict its payload contents. Never place passwords, tokens, private keys, connection strings, or secrets in `info`, health details, error messages, or custom diagnostic endpoints. Masking is a secondary safeguard; best practice is keeping secrets out of diagnostic payloads altogether.

## 8. Protecting admin routes at the gateway and reverse proxy

The gateway is a key exposure-control layer. Configuration should follow a route allowlist rather than forwarding all service paths to the public.

### 8.1. Separating listeners and route tables

Use a public listener that declares only business routes, and an admin listener that declares administrative routes with separate identity/network policies. If sharing a listener is unavoidable, give admin routes explicit rules, verify matching order, and still enforce security policies at the application.

Conceptual policy example:

```text
PUBLIC_GATEWAY:
  allow:
    - GET /v1/catalog/**
    - POST /v1/orders
    - GET /v1/orders/{id}
  deny:
    - /admin/**
    - /ops/**
    - /actuator/**
    - /debug/**

ADMIN_GATEWAY:
  allow:
    - /ops/health
    - /ops/jobs/**
    - /ops/users/**
  require:
    - approved identity provider
    - MFA / step-up where required
    - operation-specific scope
```

This is an illustrative example; actual syntax depends on the gateway. A `deny` rule on the public gateway does not replace application authorization and must not be the sole protection for admin operations.

### 8.2. Checking path normalization and rewrites

Test path variants that gateways and backends may interpret differently:

- `/admin`, `/admin/`, and case variations if routers are case-sensitive.
- Double slashes, dot segments, and encoded slashes.
- Percent encoding or Unicode characters in paths.
- Different HTTP methods on the same route.
- Rewrites from `/ops` to `/internal/admin`.
- Header overrides or routes selected via custom host/path headers.

Do not rely on simple path regexes if the gateway and framework normalize paths differently. Standardize on a single canonical path and test end-to-end through the production-like proxy chain.

### 8.3. Trusting proxy headers properly

Accept forwarded headers only from trusted proxies and configure proxies to overwrite client-supplied values. Never use `X-Forwarded-For`, `X-Forwarded-Host`, or `X-Forwarded-Proto` directly in authorization decisions if the header's origin is unverified.

In particular, never treat a forwarded IP as sole proof that a caller is an operator. Network identity and user/service identity are distinct layers.

## 9. Deploying on Kubernetes and cloud platforms

In Kubernetes, admin endpoints can become public via `LoadBalancer`/`NodePort` Services, Ingresses, Gateway APIs, port-forwarding, `hostNetwork`, or service mesh routes. Inspect both manifests and runtime state; a service named `internal-admin` can still be externally exposed.

### 9.1. Services and Ingress

- Point public Ingresses strictly to business services intended to be public.
- Use `ClusterIP` or private load balancers for admin services per architecture.
- Never create `NodePort` or public `LoadBalancer` services for management ports without explicit approval.
- Audit both IPv4/IPv6 ingresses, cloud security groups, and firewall rules.
- Avoid wildcard routes targeting all ports of a pod.

`ClusterIP` restricts exposure only within the cluster's network model; it does not replace authentication. Other pods in the cluster can reach the service if network policies allow.

### 9.2. NetworkPolicy and workload identity

NetworkPolicies can restrict ingress to approved namespaces, pod selectors, or CIDRs. Verify whether the CNI actually enforces policies; having a NetworkPolicy YAML does not guarantee enforcement if the CNI lacks support or selectors fail to match pods.

Combine network policies with workload identity/mTLS and per-operation authorization. Avoid granting `cluster-admin` service accounts to workloads. Kubernetes RBAC and application authorization are separate domains: permission to call the Kubernetes API does not imply permission to call the application's admin API, and vice versa.

### 9.3. ConfigMaps, Secrets, and deployment drift

Manage admin exposure in reviewed manifests/Helm/Kustomize/IaC. Prevent production configs from inheriting dev values containing `exposure.include: "*"` or debug flags. Secrets should never reside in ConfigMaps or startup logs.

CI/CD can inspect manifests to detect:

- Unapproved `LoadBalancer`/`NodePort` admin Services.
- Public Ingresses pointing to management services.
- Management ports published to hosts.
- Actuators exposing sensitive endpoints.
- Debug profiles or permissive security configs in production overlays.
- Missing NetworkPolicies or selectors failing to match workloads.

Static manifest scanning is only the first step; inspect live resources after deployment because cloud controllers, admission policies, or manual edits can make runtime state differ from the repo.

## 10. Admin UI, API documentation, and GraphQL

An admin UI is merely a client of the admin API, not an authorization layer. If the UI hides a “Delete user” button while the endpoint permits any authenticated user to call it, a vulnerability still exists.

### 10.1. Swagger/OpenAPI and GraphiQL

API documentation UIs or GraphiQL can reveal routes, schemas, and mutations. They do not need to be disabled in every environment, but should be restricted by environment, identity, and network. Introspection can follow policy; even with introspection disabled, resolver-level authorization must still be complete.

### 10.2. GraphQL admin mutations

GraphQL often uses a single endpoint for both public and admin queries. You cannot simply block `/admin/**`; authorization must be checked in resolvers/services for each sensitive mutation and field. Test aliases, fragments, nested resolvers, and batching so no branch bypasses policy.

### 10.3. CSRF and sessions for browser admin UIs

If an admin UI relies on cookies automatically sent by browsers, enforce CSRF protection on state-changing actions, appropriate `Secure`, `HttpOnly`, and `SameSite` cookie attributes, and origin checks per design. CORS does not replace CSRF. If using bearer tokens stored in the browser, assess XSS risk and token protection.

## 11. Auditing and controlling administrative actions

Every impactful admin action requires auditing. An audit record should capture:

- Actor or workload identity.
- Relevant tenant, project, or resource scope.
- Action/operation and resource ID.
- Timestamp, source gateway, or correlation ID.
- Allow/deny outcome and policy decision code.
- Justification/ticket for break-glass or approval-required operations.
- Redacted before/after values where needed for investigation.

Never record passwords, tokens, private keys, OTPs, or full secrets in audit logs. Protect audit stores from modification or deletion by the very admins being monitored; use write-only/restricted permissions, proper retention, and alerts on audit pipeline disruptions.

For high-risk operations such as granting admin roles, rotating signing keys, exporting multi-tenant data, or altering network policies, consider two-person approval (four-eyes), step-up authentication, and real-time notifications. Low-risk read-only actions do not require identical heavyweight workflows; classify by impact and reversibility.

## 12. Testing that admin endpoints are not unintentionally public

Testing must occur from realistic vantage points: Internet/public network, internal user network, admin VPN, workload namespaces, and service identities. Calling endpoints solely from localhost does not prove real-world exposure.

### 12.1. External testing

In staging or authorized test environments, attempt to access every admin hostname, path, and port from an untrusted network. Expected results are unroutability or rejection before any data leaks. Never run arbitrary scans against systems outside authorized testing scope.

Verify:

- Admin routes do not exist on the public gateway.
- Management ports are closed on public IPs, LoadBalancers, and NodePorts.
- Path/rewrite variants do not bypass rules.
- Unprotected HTTP methods cannot alter state.
- Public health responses do not disclose dependencies, hosts, versions, or secrets beyond policy.

### 12.2. Testing authentication and authorization

For each operation, execute these cases:

| Caller | Expected result |
|---|---|
| No credentials | `401` or rejected per contract |
| Token with invalid signature/issuer/audience/expiry | Rejected |
| Authenticated user without admin scope | `403` or `404` per policy |
| Operator with read scope calling write operation | Rejected |
| Operator with scope targeting wrong tenant/resource | Rejected |
| Workload identity not granted the operation | Rejected |
| Expired/revoked break-glass grant | Rejected |
| Authorized operator with valid MFA context | Only granted actions succeed |

Tests must go beyond status codes. Verify that no side effects, events, jobs, or database mutations occur when a request is rejected.

### 12.3. Testing runtime configuration

Post-deployment, verify effective exposure:

- List active listeners, bind addresses, and ports.
- Inspect rendered gateway/Ingress route tables.
- Inspect Service types, endpoints, security groups, and NetworkPolicies.
- Verify the exact list of exposed Actuator endpoints.
- Check production profiles and environment variables.
- Confirm security filter chains actually match each admin route.
- Verify audit events are emitted for both allow and deny outcomes.

Automate these via deployment smoke tests and policy-as-code. Retain test results as release evidence with timestamps, environments, and commit/deployment IDs.

### 12.4. Minimal test matrix

| Surface | Check | Expected result |
|---|---|---|
| Public gateway | Request `/admin`, `/ops`, `/actuator` | Not exposed or rejected |
| Management port | Connect from public network | Connection refused/unreachable |
| Path rewrite | Encoded slash, trailing slash, rewrite | No policy bypass |
| Actuator | Call sensitive endpoint without credentials | Rejected |
| Security chain | New route without specific matcher | Fallback still requires authentication |
| Authorization | Read-only scope calls write operation | Rejected |
| Tenant scope | Operator A accesses tenant B resource | Rejected without explicit grant |
| Proxy headers | Client spoofs `X-Forwarded-For` | Does not alter identity/allowlist decision |
| Kubernetes | Admin service unintentionally gets LoadBalancer | Caught by CI/runtime policy |
| Audit | Admin action allow/deny | Event logs actor, action, result, and correlation ID |

## 13. Responding when an admin endpoint is found public

When an admin endpoint is discovered to be unintentionally public, respond in priority order:

1. Block exposure immediately at the gateway, load balancer, or firewall to stop further access.
2. Determine whether the endpoint enforced authentication/authorization or was completely open.
3. Collect access logs, audit logs, gateway logs, and deployment history for the exposure window.
4. Identify unauthorized requests, actors, source IPs, affected resources, and executed side effects.
5. Revoke or rotate potentially exposed credentials; invalidate suspicious tokens/sessions.
6. Audit changes to accounts, roles, configurations, secrets, exports, jobs, and data.
7. Fix policies in both application and infrastructure, and add regression tests.
8. Redeploy and verify from both the public network and unauthorized internal networks.

Never delete logs or simply close a port and declare the incident over. Assess whether the endpoint was accessed prior to discovery and whether any data or credentials were compromised.

## 14. Common misconfigurations

| Mistake | Consequence | Remediation |
|---|---|---|
| Relying on obscure paths | Attackers can probe routes or find them in bundles/logs | Server-side authentication and authorization |
| Hiding admin links in UI | Endpoints can still be called directly | Protect every operation at the backend |
| Using CORS alone | Non-browser clients can still invoke APIs | Separate CORS; enforce full authn/authz |
| Public gateway wildcard forwarding | New admin routes are exposed automatically | Route allowlists and explicit deny on admin paths |
| Management port bound to all interfaces | Secondary port opened to external networks | Proper bind, network policy, firewall, and runtime tests |
| Actuator exposing `*` | Leaks config, metrics, or control endpoints | Expose only needed endpoints and protect details |
| Security filter chain missing routes | Requests fall into permissive policies | Clear matchers/ordering/fallbacks and integration tests |
| Trusting client `X-Forwarded-For` | Source IP spoofing | Trust only verified proxies that overwrite headers |
| Letting any cluster service call admin API | Compromised workloads can administer the system | Workload identity, mTLS, and narrow permissions |
| Using one `admin` role for everything | Overly broad privileges and poor auditability | Action/resource-scoped permissions, least privilege |
| Not auditing admin actions | Difficult investigation and attribution | Durable auditing, alerts, and retention |
| Testing only on localhost | Misses ingress/cloud exposure | Test from public and multiple network vantage points |

## 15. Pre-release review checklist

- [ ] Maintain a complete inventory of REST, Actuator, debug, GraphQL, admin UI, job, and internal APIs.
- [ ] Classify every endpoint as `public`, `admin-private`, `service-only`, or `disabled`.
- [ ] Document owner, principal, permission, and network exposure for each admin API.
- [ ] Public gateway uses a route allowlist; no wildcard forwarding to admin services.
- [ ] Management ports, IPv4/IPv6 bindings, container ports, and cloud exposures are verified.
- [ ] Admin plane has an isolated entry point or verified dedicated security policy.
- [ ] Every admin request authenticates identity; never rely on private networks alone.
- [ ] Tokens carry appropriate issuer/audience/scopes; operators use MFA/step-up per risk.
- [ ] Permissions are split by action and resource; object/tenant scopes remain enforced.
- [ ] Break-glass grants are time-bound, justified, audited, and automatically revoked.
- [ ] Actuator exposes only required endpoints; health/info do not leak sensitive details.
- [ ] `SecurityFilterChain` matchers, ordering, and fallbacks are verified by integration tests.
- [ ] CORS, CSRF, cookies, and browser sessions match the threat model.
- [ ] Proxy headers are trusted only from verified proxies.
- [ ] Kubernetes Services, Ingresses, NetworkPolicies, workload identities, and RBAC are reviewed.
- [ ] OpenAPI/GraphQL/admin UI are never treated as authorization layers.
- [ ] Critical admin actions emit audit events, correlation IDs, and appropriate alerts.
- [ ] Tests cover public networks, unauthorized principals, and wrong scopes/tenants.
- [ ] CI/runtime policies detect unexpectedly exposed admin routes or ports.

## Conclusion

Unintentionally public admin endpoints usually result from misaligned layers of configuration: gateways, management ports, security filter chains, cloud exposure, and workload permissions. Start with an inventory, separate the admin plane, restrict entry points at the network layer, enforce per-operation authentication and authorization in the application, and audit every critical action. Testing from public networks and inspecting runtime configurations post-deployment catch drift before administrative endpoints become entry points into the system.
