# Never Trust Client-Supplied Identity Headers

> **Chapter:** API gateway  
> **Module:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS — trust models and token lifecycle, JWT, opaque tokens, access/refresh tokens in authentication, authorization, and OAuth 2.0/OIDC.

## Learning Objectives

After this lesson, learners can:

1. Explain why HTTP headers such as **X-User-Id**, **X-Role**, **X-Authenticated-User**, or **X-Forwarded-User** sent by a client do not prove identity.
2. Identify trust boundaries among client, API gateway, identity provider, and backend services.
3. Design access token verification flows, validate claims/scope/audience, strip spoofed headers, and propagate identity context safely.
4. Distinguish two architectures: backends verifying access tokens directly vs. backends receiving identity context from the gateway over an authenticated channel.
5. Test scenarios involving identity spoofing, privilege escalation, gateway bypass, and proxy misconfiguration.

## 1. The Problem: Any Client Can Set Any Header

HTTP headers are request data. On the path from a browser, mobile app, script, or external host to an API gateway, a client can add headers with arbitrary names and values:

~~~http
GET /api/orders/me HTTP/1.1
Host: api.example.com
X-User-Id: 1
X-Role: ADMIN
X-Authenticated-User: alice
~~~

The strings **1**, **ADMIN**, and **alice** in the example above are merely *assertions by the sender*. If the gateway or backend treats them as verified identity, an attacker can impersonate another user or claim administrator privileges.

A common mistake:

~~~text
Client sets X-User-Id: victim
         |
         v
API gateway forwards the header untouched
         |
         v
Orders Service reads X-User-Id and returns victim's orders
~~~

The flaw is not in the header name; the flaw lies in deciding to **trust unverified data as a security identity**. Renaming it to **X-Internal-User**, **X-Auth-User**, or **X-Verified-Subject** is equally unsafe if clients can still send that value and the system trusts it.

### Separating Data from Authentication Proof

| Received Information | What Can It Be Used For? | Conditions for Trust |
|---|---|---|
| **X-User-Id**, **X-Role** from the Internet | Untrusted request data; usually must be stripped | Must never be used directly as principal or permissions |
| **Authorization: Bearer ...** | Credential to initiate authentication | Must verify valid token, right issuer, audience, expiration, and permissions |
| Claim **sub** in a JWT | Token's subject identifier | Trustworthy only after verifying signature, algorithm, issuer, audience, and related constraints |
| Claim **scope/scp** or permissions in a token | Input for authorization | Use only after authentication and mapping per API policy |
| Gateway-generated identity header | Identity context for trusted services | Gateway must verify the identity source itself and strip client-sent values; backend authenticates gateway and blocks bypass access |
| **X-Forwarded-For**, **Forwarded**, **X-Forwarded-Proto** | Proxy metadata about original IP/protocol | Trust only managed proxy chains; never replaces user authentication |

**Principle:** The system must verify *who confirmed the identity and how*, rather than merely looking at whatever username appears in a request.

## 2. Trust Boundaries in an API Gateway Architecture

~~~mermaid
flowchart LR
    C["Client / Internet<br/>Request + arbitrary headers"] -->|HTTPS| G["API gateway<br/>Strip spoofed headers<br/>Verify access token"]
    I["Authorization Server / IdP<br/>JWKS or introspection"] -->|Verification info| G
    G -->|mTLS / controlled internal network| S["Orders Service<br/>Verify origin + authorize"]
    C -.->|"Spoofed X-Role: ADMIN"| G
~~~

Three boundaries must be distinguished:

- **Client → Gateway:** By default, all client-controlled headers are untrusted. HTTPS protects requests in transit, yet does not turn self-asserted headers into identity proof.
- **Gateway → Backend:** The gateway may enforce authentication, yet backends must verify the request truly came from a trusted gateway. Services must not expose an alternate entry path letting attackers send spoofed identity headers directly.
- **IdP/Authorization Server → Gateway or Backend:** JWTs are verified with appropriate keys/algorithms; opaque access tokens are checked via a protected introspection mechanism. Only after verification can principals, scopes, and tenant context be established.

Simply placing a gateway in front of all APIs **is not enough** to guarantee the trust boundary. If a backend remains exposed to the Internet, a secondary ingress, another load balancer, or an unclosed debug port, attackers can bypass the gateway.

## 3. Attack Scenarios and Consequences

### 3.1. Identity Spoofing

A backend reads a user ID directly from a header to query data:

~~~java
// Wrong: callers can set X-User-Id themselves.
@GetMapping("/orders/me")
public List<Order> myOrders(@RequestHeader("X-User-Id") String userId) {
    return orderService.findByOwner(userId);
}
~~~

User A simply changes the header to B's ID to request B's data if no further check exists. This becomes a **broken object level authorization (BOLA/IDOR)** vulnerability.

### 3.2. Privilege Escalation

A service uses **X-Role: ADMIN** to permit administrative operations. Unprivileged clients can add that header themselves. Even if the gateway verifies an access token, leaving client-supplied role headers intact can subvert authorization.

### 3.3. Identity Source Confusion Across Proxies

Multi-tier architectures like CDN → ingress → gateway → service may share header names. If layers **append**, **preserve**, or interpret headers differently, the backend may pick the client-attached value. Duplicate headers, differing casing, multi-valued headers, and underscore handling must all be tested against your actual stack.

### 3.4. Gateway Bypass and Internal Network Abuse

A service configured to trust **X-Verified-Subject** from the gateway is inadvertently exposed directly through another Ingress. Attackers call the service directly and supply this header, bypassing gateway policies entirely. Placing backends inside a VPC, private subnet, or Kubernetes cluster is a useful control, yet does not itself prove the caller's identity.

## 4. Secure Request Handling Flow at the Gateway

The gateway needs a clear workflow in the right sequence:

1. **Receive request and normalize headers:** reject malformed headers, unsupported header names, or ambiguities that cause divergent parsing between gateway and backend.
2. **Strip client-supplied internal identity data:** remove all internal headers the system plans to use for principal/permissions, including multi-valued cases. Maintain a per-application header list rather than just one common name.
3. **Extract a valid credential:** e.g., an access token from **Authorization: Bearer**; restrict accepted credential locations and handle missing/duplicate/malformed cases.
4. **Verify the token:** validate signature or introspection, issuer, audience, timestamps, and relevant policies.
5. **Construct the security principal from verified results:** take user or client identifier, scopes, tenant, and permitted claims; never read from prior identity headers.
6. **Enforce gateway policies:** require scope, route, quota, and matching conditions. Backends must still enforce object/resource permissions.
7. **Forward securely:** either preserve the access token for backend self-verification, or build fresh context headers only over a gateway-authenticated channel; log selectively without leaking tokens.

Illustrative pseudocode:

~~~text
handle(request):
    remove_all_inbound_values(request, [
        "X-User-Id",
        "X-Role",
        "X-Authenticated-User",
        "X-Forwarded-User",
        "X-Verified-Subject",
        "X-Verified-Scope"
    ])

    bearer = parse_single_bearer_token(request.Authorization)
    if bearer is missing or invalid_format:
        return 401

    claims = validate_access_token(
        bearer,
        trusted_issuer,
        expected_api_audience,
        allowed_algorithms,
        current_time
    )
    if claims invalid:
        return 401

    if not permitted(claims.scopes, request.method, request.path):
        return 403

    // Only the gateway may create this context after authentication.
    request["X-Verified-Subject"] = claims.sub
    request["X-Verified-Scope"] = normalize(claims.scopes)

    forward_to_backend_over_authenticated_channel(request)
~~~

The pseudocode illustrates one implementation approach; it is **insufficient** if the backend trusts headers from any source. The backend must authenticate the gateway's connection/workload identity (e.g., mTLS) and reject external requests arriving via other paths. If the backend verifies access tokens directly, internal identity headers can be omitted and the principal taken straight from the token.

### Concrete Access Token Verification

For **JWT access tokens**, verify at minimum:

- Accept only allowed algorithms and verification keys bound to a trusted issuer; never let an arbitrary token-specified algorithm dictate trust.
- Verify signature, **iss**, **aud**, **exp**, **nbf** (if present), bounded clock skew, and application requirements.
- Understand **sub** as the subject identified by the issuer; do not assume it is an end user if the token was issued to a service/client.
- Verify **scope/scp**, principal type, and tenant when required by the API; never infer admin rights from usernames alone.
- Keep in mind signed JWTs may remain valid until expiration; when early revocation is needed, apply suitable strategies such as short-lived tokens, status checks, or controlled denylists.

For **opaque access tokens**, resource servers/gateways cannot infer claims from the token string; call **introspection** over a secure channel, confirm the token is active along with issuer/resource/scope, and enforce corresponding policies.

**OIDC ID tokens do not replace API access tokens.** ID tokens primarily represent the authentication result for an OIDC client; APIs need an access token issued for that resource, with matching audience and permissions. **Refresh tokens** request new tokens at the designated endpoint; never use them as bearer credentials to call business APIs.

## 5. Two Strategies for Propagating Identity to Backends

| Criterion | Backend Verifies Access Token Itself | Gateway Creates Trusted Identity Context |
|---|---|---|
| Source of principal | Backend verifies JWT or introspection | Gateway verifies token and generates context |
| Strengths | Backend enforces token checks itself, reducing reliance on identity headers | Fits legacy services; centralizes part of IdP integration |
| Security requirements | Each backend verifies issuer, audience, scope, and business permissions properly | Gateway must strip client headers, protect hop with mTLS/workload identity; backend trusts only gateway |
| Risks to watch | Inconsistent validator configs across services | Gateway bypass, spoofed internal headers, proxy config drift |
| Best fit | Modern services with OAuth2 Resource Server | Systems with strict agreed identity-context contracts and tightly controlled boundaries |

Both approaches still require **authorization where data is used**. The gateway can check whether the caller may access **GET /orders/**; Orders Service must still verify that the specific order belongs to the caller or delegated permissions.

If the gateway passes context instead of tokens, use an explicit contract listing allowed fields, version, issuer/origin, and usage scope. Across multiple hops or trust domains, use a short-lived **signed identity assertion** with a backend-specific audience and replay protection; signatures matter only if backends verify them fully. Avoid putting unnecessary access tokens or JWTs into logs, URLs, and custom headers.

## 6. Java/Spring Security Configuration and Code Examples

### 6.1. Avoiding Identity Headers as the Principal

A safer pattern with Spring Boot using **OAuth2 Resource Server JWT** is deriving identity from the **Jwt** verified by Spring Security:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.com/realms/demo
          audiences: orders-api
~~~

~~~java
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Configuration
class ApiSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/me")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }
}

@RestController
class MeController {
    @GetMapping("/orders/me")
    Map<String, String> me(@AuthenticationPrincipal Jwt jwt) {
        return Map.of("subject", jwt.getSubject());
    }
}
~~~

Conditions for this example: the project includes **spring-boot-starter-oauth2-resource-server**, the IdP issues JWT access tokens with matching issuer/audience, and the **orders.read** permission maps to authority **SCOPE_orders.read**. This endpoint merely illustrates the subject source. A real orders endpoint must also restrict data by verified subject/tenant and business rules.

Even if a request includes **X-User-Id: administrator**, the controller reads **jwt.getSubject()** from the valid access token. With opaque tokens, configure resource server introspection and read the principal from the verified **Authentication** rather than assuming type **Jwt**.

### 6.2. Sanitizing Headers at a Reverse Proxy

The NGINX snippet below illustrates **stripping** inbound identity headers along the proxy path; empty quotes tell NGINX not to forward the corresponding header:

~~~nginx
location /api/ {
    proxy_set_header X-User-Id "";
    proxy_set_header X-Role "";
    proxy_set_header X-Authenticated-User "";
    proxy_set_header X-Forwarded-User "";
    proxy_set_header X-Verified-Subject "";
    proxy_set_header X-Verified-Scope "";

    proxy_pass http://orders_backend;
}
~~~

This is **only header sanitization**—it does not perform JWT verification, introspection, authorization, or backend link protection. Production systems must also configure proper gateway authentication, block direct backend access, enforce TLS/mTLS, maintain a comprehensive header list, and test against your exact proxy version. If the gateway emits context headers, header generation must happen **after authentication** and never retain client-sent values.

## 7. Required Security Tests

Below are test cases you can automate against the gateway and backend. Assume **GET /api/orders/me** requires a valid access token with scope **orders.read**, and **POST /api/admin/reconcile** is restricted to principals holding administrative permissions per policy.

| Test Case | Input | Expected Outcome |
|---|---|---|
| No token, user spoofing | **X-User-Id: admin**, no Authorization | **401 Unauthorized**, no data returned |
| No token, role spoofing | **X-Role: ADMIN**, no Authorization | **401 Unauthorized** |
| Invalid/expired token | Fake Bearer, invalid JWT signature, or expired | **401 Unauthorized** |
| Valid token, wrong audience | Access token meant for another API | **401 Unauthorized** |
| Valid token, missing scope | User token without admin rights + **X-Role: ADMIN** | **403 Forbidden**, no privilege escalation |
| User A token, spoofed user B header | Bearer A + **X-User-Id: B** | Data/subject stays A; object policy enforced |
| ID token used to call API | OIDC ID token instead of right-audience access token | Rejected per resource server policy |
| Direct call to backend | Bypass gateway, send **X-Verified-Subject: admin** | Connection blocked or rejected for lacking valid gateway identity |
| Multi-valued/variant header names | Duplicate headers, mixed casing, or unusual encoding | Client-supplied value never selected |
| Gateway forwarding | Valid request via official path | Backend receives correct principal from verified token or trusted gateway channel |

Example API calls to uncover header-trust bugs:

~~~bash
# No access token: identity spoofing via headers must have no effect.
curl -i "https://api.example.com/api/orders/me" \
  -H "X-User-Id: admin" \
  -H "X-Role: ADMIN"

# Regular user access token: headers must not escalate privileges.
curl -i -X POST "https://api.example.com/api/admin/reconcile" \
  -H "Authorization: Bearer <regular-user-access-token>" \
  -H "X-Role: ADMIN" \
  -H "X-Verified-Subject: admin"
~~~

Note: **401** means missing/invalid authentication; **403** means authenticated yet lacking permission. Exact HTTP statuses depend on policy and API conventions, yet requests must never succeed solely on spoofed identity headers. For bypass tests, connect over an independent network path directly to the backend rather than calling the gateway URL again.

### Questions for System Review

- Which headers currently alter **Principal**, user ID, tenant, or roles in backends? Who is originally allowed to create them?
- Does the gateway **strip all inbound values** of those headers before adding verified values?
- Does the gateway properly verify **access tokens**, **iss**, **aud**, expiration, scope, and block wrong token types?
- Can backends be called directly via another Ingress, NodePort, admin port, service mesh, or alternate route?
- Do backends verify the **gateway's workload identity** before trusting identity context?
- Are there tests for duplicate headers, case-insensitive names, multiple proxy hops, and tenant crossing?
- Do logs/traces record **Authorization**, refresh tokens, session cookies, or sensitive data?

## 8. Takeaways

**Client-supplied identity headers are untrusted input.** Identity and permissions must come from an authenticated credential or context generated by a trusted component after authentication. The gateway must strip spoofable headers, validate API-appropriate access tokens, and transmit context over protected channels; backends must authenticate the origin, prevent bypasses, and authorize down to individual resources.

With OAuth 2.0/OIDC systems, always distinguish **access tokens**, **ID tokens**, **refresh tokens**, **JWTs**, and **opaque tokens**. How a token is encoded never changes the core principle: *clients must never dictate the identity that servers trust*.
