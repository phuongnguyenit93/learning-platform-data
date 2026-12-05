# Configuring the Resource Server

This hands-on lesson builds a **Spring Boot Resource Server** that receives Bearer opaque access tokens, calls the Authorization Server (AS) via introspection, validates the audience, maps scopes to authorities, and protects APIs under least privilege. The result is a configuration suitable as a foundation for a real service, complete with tests verifying both authentication and authorization.

A Resource Server does not need to decode opaque tokens. It needs to know which AS to trust, which introspection endpoint it is permitted to call, how to authenticate itself to the AS, which resource/audience the token must target, which scopes are required for each endpoint, and how to behave when the AS cannot return a trustworthy result.

The lesson **“Configuring the Resource Server”** belongs to the **Hands-On Project** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. Its scope covers request architecture, the AS introspection contract, project structure, dependencies/configuration, SecurityFilterChain, audience validation, scope mapping, controllers, test strategy, deployment, observability, and troubleshooting.

## 1. Objectives and Architecture

### 1.1. Target Outcomes

After this hands-on lesson, an Orders API must:

- Accept access tokens via Authorization: Bearer.
- Reject requests missing a token.
- Send tokens to the correct introspection endpoint over TLS.
- Authenticate the Resource Server with the AS using a dedicated credential.
- Accept only tokens where `active` is Boolean true.
- Verify that the token is intended for the Orders API via audience metadata or a confirmed resource-specific introspection contract.
- Map scopes to authorities such as SCOPE_orders.read.
- Authorize by HTTP method/route.
- Keep tenant, ownership, and business rule checks in the domain layer.
- Fail closed when a token cannot be verified.
- Include tests distinguishing mock authentication from real introspection integration.

### 1.2. Components

| Component | Responsibility |
| --- | --- |
| OAuth client | Requests access tokens from the AS and sends tokens to the API |
| Authorization Server | Issues, manages, revokes tokens, and provides introspection |
| Orders Resource Server | Introspects tokens, verifies audience/scope, and protects endpoints |
| Orders domain service | Enforces tenant, ownership, and business policies |
| Secret manager | Supplies AS client credentials to the RS |
| Metrics/logging | Tracks introspection, authentication, and authorization |

### 1.3. Request Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant DB as Orders Domain

    C->>RS: GET /api/orders (Bearer opaque token)
    RS->>AS: POST /introspect (token + RS authentication)
    AS-->>RS: active, aud, scope, sub, exp
    Note over RS: Validate active, audience and expiry contract
    RS->>RS: Map scope to SCOPE_orders.read
    RS->>RS: Authorize route
    RS->>DB: Check tenant and object permissions
    DB-->>RS: Authorized result
    RS-->>C: 200 response
~~~

If introspection returns active=false, the audience is wrong, or required metadata is missing/malformed, the request is rejected before the controller runs. If the token is valid for Orders but lacks orders.read, that is an authorization failure and normally returns 403.

### 1.4. Distinguishing Two Credential Layers

There are two credential types in the flow:

- **Client access token:** sent to the Orders API.
- **RS introspection client credential:** sent to the AS so the RS is permitted to call the protected introspection endpoint.

Never use an end user's access token as the RS client secret. Never embed the introspection client secret in browser/mobile applications.

## 2. Finalizing the Contract with the Authorization Server

Before configuring Spring, agree on the contract between the AS and RS. Spring cannot guess your organization's custom metadata or semantics.

### 2.1. Introspection Request

RFC 7662 defines a form-encoded request with a `token` parameter. Schematic example:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.internal
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=synthetic_opaque_access_token&token_type_hint=access_token
~~~

The AS must protect this endpoint and allow only callers granted introspection permission. Connections must use TLS with standard certificate validation.

### 2.2. Sample Introspection Response

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders.read orders.write",
  "aud": "https://api.example.internal/orders",
  "iss": "https://auth.example.internal",
  "exp": 1893456000
}
~~~

This is an illustrative response. In RFC 7662, many metadata fields such as sub, client_id, scope, aud, iss, and exp are optional. The AS–RS contract must specify which fields are always present, their data types, semantics, issuer/resource binding, and behavior when fields are missing.

### 2.3. Minimum Contract to Confirm

| Field/Behavior | Must Be Agreed On |
| --- | --- |
| active | Required, Boolean; inactive tokens create no principal |
| sub | Whether required; namespace and stability |
| client_id | Whether returned for user/delegated/client credentials |
| scope | Space-delimited string or another representation |
| aud | String or array; expected resource identifier; multi-audience policy |
| exp | Whether returned; Unix timestamp seconds or another contract |
| iss | Whether returned; issuer alias/trust configuration |
| Sender binding | DPoP/mTLS metadata if used |
| Error behavior | Caller unauthorized, rate limit, timeout, malformed response |
| Revocation | Within what timeframe introspection returns active=false after revocation |
| Availability | SLA, rate limits, timeouts, and capacity |

### 2.4. active=true Is Not Enough to Allow a Request

The RS must check resource binding. If the response includes `aud`, compare it by exact match with the audience configured for the service. If the AS does not return `aud`, accept it only when a **resource-specific introspection contract** proves the AS validates caller/resource context and never returns active=true for tokens belonging to other resources. Never assume every AS behaves that way.

### 2.5. Inactive Token vs. Unavailable AS

- active=false: the AS returned a valid decision that the token is inactive.
- Timeout, DNS, TLS, 429, 5xx: the RS has no trustworthy token decision.
- AS caller 401/403: a configuration or permission error on the Resource Server itself.
- Malformed JSON/missing active: protocol/contract failure.

Never cache a timeout as active=false, never create a principal from a response missing `active`, and never fail open when the AS errors.

## 3. Creating the Spring Boot Project

### 3.1. Technical Baseline

The examples target:

- Java 17 or higher.
- Spring Boot 3.x.
- Spring Security 6.x.
- Servlet stack with Spring MVC.
- Maven.
- An AS test environment with an introspection endpoint.

Verify exact APIs against your minor version. Some introspector classes may change or be replaced across Spring Security releases.

### 3.2. Directory Structure

~~~text
orders-resource-server/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/com/example/orders/
│   │   │   ├── OrdersApplication.java
│   │   │   ├── security/
│   │   │   │   ├── ResourceServerSecurity.java
│   │   │   │   ├── IntrospectionConfiguration.java
│   │   │   │   └── AudienceCheckingOpaqueTokenIntrospector.java
│   │   │   ├── api/
│   │   │   │   └── OrderController.java
│   │   │   └── domain/
│   │   │       └── OrderAuthorizationService.java
│   │   └── resources/
│   │       └── application.yml
│   └── test/
│       └── java/com/example/orders/
│           ├── ResourceServerAuthorizationTest.java
│           └── AudienceIntrospectorTest.java
└── README.md
~~~

Package names are examples only. Separate security adapters from domain logic to make testing and changing AS integration easier.

### 3.3. Maven Dependencies

~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>${SPRING_BOOT_VERSION}</version>
    <relativePath/>
</parent>

<properties>
    <java.version>17</java.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Use Spring Boot dependency management to align Spring Security artifacts. Do not arbitrarily pin a Spring Security version that diverges from the Boot BOM.

## 4. Configuring application.yml

### 4.1. Externalize Introspection Settings

~~~yaml
server:
  port: 8080

spring:
  application:
    name: orders-resource-server
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_RS_CLIENT_ID}
          client-secret: ${OAUTH_RS_CLIENT_SECRET}

security:
  oauth2:
    resource:
      expected-audience: ${ORDERS_EXPECTED_AUDIENCE}
      allow-additional-audiences: false
~~~

Placeholders must be supplied by the runtime environment or a secret manager. Never write real credentials into YAML files, Docker images, Git, or sample logs.

### 4.2. Local Environment Example

~~~text
OAUTH_INTROSPECTION_URI=https://auth.test.example/oauth2/introspect
OAUTH_RS_CLIENT_ID=orders-resource-server
OAUTH_RS_CLIENT_SECRET=<injected-test-secret>
ORDERS_EXPECTED_AUDIENCE=https://api.test.example/orders
~~~

These values are hypothetical configuration. Use endpoints and credentials issued by the AS owner for the corresponding environment.

### 4.3. Do Not Let the Client Decide the Expected Audience

ORDERS_EXPECTED_AUDIENCE is trusted deployment configuration. Never take the expected audience from:

- The Host header.
- X-Forwarded-Host or Forwarded without a trusted-proxy design.
- Query parameters.
- Request bodies.
- Client-supplied tenant headers.
- Any `aud` value sent separately by the client outside the introspection response.

If an attacker can choose the expected audience, the validator no longer binds tokens to a fixed resource.

### 4.4. Environment Separation

Use resource identifiers appropriate to each environment:

~~~text
Development: https://api.dev.example/orders
Staging:     https://api.staging.example/orders
Production:  https://api.example/orders
~~~

Do not share a single audience just for testing convenience. AS issuers, client registrations, resource grants, and secrets also need corresponding environment policies.

## 5. Configuring SecurityFilterChain

### 5.1. Basic Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ResourceServerSecurity {

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
~~~

This configuration uses the introspector created by Spring Boot from the spring.security.oauth2.resourceserver.opaquetoken properties. It demonstrates scope-based route authorization.

This is a baseline to verify the authentication/authorization path. If the system requires audience validation inside the application, use the custom introspector/decorator in the next section and wire it into the DSL.

### 5.2. Configuration with an Audience-Checking Introspector

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ResourceServerSecurity {

    @Bean
    SecurityFilterChain api(
            HttpSecurity http,
            OpaqueTokenIntrospector audienceCheckedIntrospector)
            throws Exception {

        return http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(audienceCheckedIntrospector)))
            .build();
    }
}
~~~

In this configuration, the audienceCheckedIntrospector bean will be created in Section 6. When a custom introspector is wired into the DSL, it is responsible for calling the AS and validating the audience.

### 5.3. Stateless Sessions

Bearer-token APIs typically use SessionCreationPolicy.STATELESS so Spring Security does not create an HTTP session storing authentication across requests. Every request must carry a valid credential.

Stateless does not mean no CSRF assessment is needed. Disable CSRF only when the API genuinely receives Bearer tokens via the Authorization header and browsers do not automatically send cookie-style credentials for that flow. If using cookie/BFF/session authentication, evaluate CSRF separately.

### 5.4. CORS Is a Separate Configuration

CORS decides which browser origins are allowed to call the API; it does not verify access tokens. CORS does not replace authentication, audience validation, or authorization.

### 5.5. Do Not Leave All Routes Open

anyRequest().denyAll() prevents new endpoints from accidentally becoming public when a developer forgets to add a rule. Public health/readiness endpoints should be configured explicitly per network/management-port policy.

## 6. Validating Audience in OpaqueTokenIntrospector

### 6.1. Why Use a Decorator?

Opaque tokens have no JWT payload for the RS to read directly. The AS returns metadata via introspection. A decorator preserves Spring's introspection behavior while adding resource-specific validation before a principal is created for the request.

### 6.2. Audience Decorator Code

~~~java
package com.example.orders.security;

import java.util.Collection;
import java.util.HashSet;
import java.util.Set;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2ErrorCodes;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;
    private final Set<String> allowedAudiences;
    private final boolean allowAdditionalAudiences;

    public AudienceCheckingOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience,
            Set<String> allowedAudiences,
            boolean allowAdditionalAudiences) {

        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
        this.allowedAudiences = Set.copyOf(allowedAudiences);
        this.allowAdditionalAudiences = allowAdditionalAudiences;

        if (expectedAudience == null || expectedAudience.isBlank()
                || !this.allowedAudiences.contains(expectedAudience)) {
            throw new IllegalArgumentException(
                "Expected audience must be present in the configured allowlist"
            );
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            this.delegate.introspect(token);

        Set<String> audiences =
            parseAudiences(principal.getAttribute("aud"));

        boolean containsExpected =
            audiences.contains(this.expectedAudience);

        boolean allValuesApproved =
            this.allowedAudiences.containsAll(audiences);

        boolean accepted = containsExpected
            && allValuesApproved
            && (this.allowAdditionalAudiences || audiences.size() == 1);

        if (!accepted) {
            throw new OAuth2AuthenticationException(
                new OAuth2Error(
                    OAuth2ErrorCodes.INVALID_TOKEN,
                    "Token is not intended for this resource server",
                    null
                )
            );
        }

        return principal;
    }

    private Set<String> parseAudiences(Object rawAudience) {
        if (rawAudience instanceof String value) {
            if (value.isBlank()) {
                return Set.of();
            }
            return Set.of(value);
        }

        if (rawAudience instanceof Collection<?> values) {
            if (values.isEmpty()) {
                return Set.of();
            }

            Set<String> result = new HashSet<>();
            for (Object value : values) {
                if (!(value instanceof String audience)
                        || audience.isBlank()) {
                    return Set.of();
                }
                result.add(audience);
            }
            return result;
        }

        return Set.of();
    }
}
~~~

This code applies exact string equality, supports `aud` as either a String or a collection of strings, and rejects missing/malformed values. Multi-audience tokens are accepted only when explicitly enabled in configuration and all recipients are in the allowlist.

This sample code targets Spring Security 6.x and Java 17. Compile against your actual version; if the AS returns a different schema, write an adapter matching the contract. Do not cast arbitrarily or fall back to `client_id`, `iss`, or `scope`.

### 6.3. Creating the Introspector Bean

For Spring Security versions with the SpringOpaqueTokenIntrospector builder API:

~~~java
package com.example.orders.security;

import java.util.Set;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector audienceCheckedIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${security.oauth2.resource.expected-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(introspectionUri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new AudienceCheckingOpaqueTokenIntrospector(
            delegate,
            expectedAudience,
            Set.of(expectedAudience),
            false
        );
    }
}
~~~

Creating the delegate directly avoids circular dependencies when the application defines a custom OpaqueTokenIntrospector bean. The SpringOpaqueTokenIntrospector API depends on the Spring Security minor version; if your version lacks this builder, use the introspector implementation supported by that version while keeping the same contract and decorator.

In this example, Set.of(expectedAudience) with allowAdditionalAudiences=false accepts only a single exact audience. If the system requires multiple recipients, declare an explicit allowlist from trusted configuration and review the blast radius before enabling it.

### 6.4. Audience Does Not Replace Scope

Once audience passes, Spring must still check scope. A token intended for Orders that only holds orders.read must not be allowed to call a POST endpoint requiring orders.write.

### 6.5. Audience Does Not Replace Tenant/Object ACLs

A token with the right audience and scope may still lack access to a specific order. Domain services must verify tenant, ownership, sharing rules, and business state from a trusted data source.

## 7. Scopes and GrantedAuthority

### 7.1. Default Mapping

Spring Security Resource Server normally maps scopes from introspection metadata to authorities prefixed with `SCOPE_`.

For example, if the AS returns:

~~~json
{
  "active": true,
  "scope": "orders.read orders.write",
  "aud": "https://api.example/orders"
}
~~~

The principal may be granted:

~~~text
SCOPE_orders.read
SCOPE_orders.write
~~~

Scopes are coarse-grained grants. They do not automatically grant access to every object or tenant.

### 7.2. Route Authorization

| HTTP method | Route | Required authority |
| --- | --- | --- |
| GET | /api/orders/** | SCOPE_orders.read |
| POST | /api/orders/** | SCOPE_orders.write |
| DELETE | /api/orders/** | SCOPE_orders.delete |
| GET | /actuator/health | Dedicated public/management policy |

With only the read scope, a POST request must be rejected.

### 7.3. Do Not Map Scopes to Broad Roles

Do not grant ROLE_ADMIN merely because a token carries the orders.write scope. If the business requires a role hierarchy, define explicit mappings/policies with dedicated tests. Avoid custom converters that grant authorities when scopes are missing or malformed.

### 7.4. Method Security

Additional rules can be placed at the service boundary:

~~~java
@Service
public class OrderQueryService {

    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderSummary getOrder(String orderId) {
        // Load and authorize the specific order.
        return loadAuthorizedOrder(orderId);
    }
}
~~~

Method security adds defense-in-depth; it does not replace route rules or object-level authorization.

## 8. Controller and Domain Authorization

### 8.1. Sample Controller

~~~java
package com.example.orders.api;

import java.util.Map;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    @GetMapping("/me")
    public Map<String, String> currentPrincipal(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {

        return Map.of("subject", principal.getName());
    }
}
~~~

Use OAuth2AuthenticatedPrincipal to read the principal from opaque introspection. Do not cast the principal to Jwt because this token is not a JWT.

### 8.2. Object-Level Authorization

A real service needs object-level checks:

~~~java
@Service
public class OrderAuthorizationService {

    public Order loadAuthorizedOrder(
            String orderId,
            String trustedTenantId,
            String subject) {

        Order order = loadOrder(orderId);

        if (!order.tenantId().equals(trustedTenantId)) {
            throw new AccessDeniedException("Order is outside the caller tenant");
        }

        if (!canRead(subject, order)) {
            throw new AccessDeniedException("Caller cannot read this order");
        }

        return order;
    }
}
~~~

This is domain pseudocode; trustedTenantId must come from a trustworthy identity/tenant context, never directly from an arbitrary client-supplied header.

### 8.3. Do Not Let the Controller Decide the Tenant

Audience identifies the resource; scope defines the coarse-grained grant; tenant and object ACLs govern specific data. Each layer has its own source of truth and tests.

## 9. Error Handling

### 9.1. Expected HTTP Behavior

| Scenario | Typical Outcome | Meaning |
| --- | --- | --- |
| Missing Bearer token on protected route | 401 | Unauthenticated |
| Inactive/expired token | 401 invalid_token | Invalid credential |
| Wrong audience or missing when required | 401 invalid_token | Token not intended for RS |
| Valid token lacking scope | 403 | Authenticated but unauthorized |
| Tenant/object ACL deny | 403 or 404 per disclosure policy | Domain authorization deny |
| AS timeout/5xx | Fail closed; API status per integration contract | No trusted decision |
| Wrong RS introspection credential | Integration/config incident | Failure between RS and AS |

Spring Security handles authentication failures by default via the authentication entry point; some introspection errors may be mapped to 401. If the API contract requires distinguishing dependency outages with 503, implement a custom exception translation/entry point and test it carefully. Regardless of which status is returned, never create an Authentication when introspection does not succeed.

### 9.2. Do Not Leak Introspection Details to Clients

Never return the AS endpoint, client ID/secret, raw response, or exception stack to callers. Log internal reason codes such as AS_TIMEOUT, AS_CALLER_UNAUTHORIZED, TOKEN_INACTIVE, WRONG_AUDIENCE, and INSUFFICIENT_SCOPE.

### 9.3. Fail Closed

If the AS is unreachable and no cached positive result remains fresh per policy, the RS must not let the request proceed. Never decode an opaque token like a JWT, never synthesize a principal, and never fall back to allow-all.

## 10. Controlled Introspection Caching

### 10.1. Start Without Caching in the Lab

Run direct introspection first to verify the contract and correctness. Add caching only when measured latency/capacity requirements justify it.

### 10.2. Cache Key

If caching is added, the key must bind to the issuer/resource context and token fingerprint:

~~~text
issuer_alias
+ resource_server_alias
+ HMAC(cache_secret, raw_token)
~~~

Do not use the raw bearer token as the key if Redis/logs/debug tooling could expose keys.

### 10.3. Cache Value

Store the metadata needed to re-enforce policies:

- active state.
- audience/resource binding.
- scopes.
- expiry.
- subject/client references if needed.
- sender-binding metadata if applicable.
- fetched time and absolute cache expiry.
- revocation generation/version if available.

Never cache a bare Boolean active=true while discarding audience and expiry.

### 10.4. TTL

Positive cache TTL must be bounded by policy and remaining expiry:

\[
TTL_{positive} =
\max(0,\min(TTL_{policy}, exp-now-\Delta_{clock}))
\]

If the AS does not return `exp`, the contract must provide a bounded lifetime/cache cap or disable positive caching. A cache hit must never extend the absolute expiry.

### 10.5. Revocation Race

A newer deny marker must beat an older in-flight introspection response. Use generation/fencing or conditional writes if your architecture is exposed to this race. When the cache/deny channel is unavailable, follow the approved fail-closed policy.

## 11. Configuring Timeouts and Connection Behavior

### 11.1. Set Introspection Timeouts

Set connect timeouts, response/read timeouts, and overall request budgets aligned with your API latency SLO. Never let each inbound request block a thread indefinitely when the AS hangs.

### 11.2. Connection Pooling

Use proper HTTP client connection pooling; bound max connections and pending acquisitions. Monitor pool saturation and AS latency.

### 11.3. Retries

Do not blindly retry every error. Introspection uses POST but semantically queries state; if retrying, bound attempts, retry only transient failures per policy, and enforce a deadline and jitter. Never retry invalid tokens or AS caller 401/403 responses.

### 11.4. Circuit Breaker/Bulkhead

A resilience layer may be used once failure policies are defined. An open circuit must never turn a token into valid. Shadow/telemetry calls should be isolated from the critical authentication path.

### 11.5. AS Rate Limits

Monitor 429s, tune concurrency/caching, and coordinate quotas with the AS owner. Never increase retry rates to bypass rate limits.

## 12. Protecting the Introspection Client Credential

### 12.1. Dedicated Credential per Resource Server

Create a dedicated client registration for the Orders RS with least privilege to call only the required introspection endpoint. Never share one admin client credential across all microservices.

### 12.2. Storing Secrets

- Use a secret manager or platform workload identity.
- Never commit secrets to Git.
- Never bake secrets into container images.
- Never log HTTP Authorization headers.
- Never pass secrets in command-line arguments if process lists/audits can expose them.
- Rotate per policy and rehearse rotation.
- Assign an owner and alert before credential expiration if credentials expire.

### 12.3. Client Authentication Method

Examples use HTTP Basic only when required by the AS contract and security policy. Where appropriate, consider private_key_jwt or mTLS based on AS capabilities and threat model. Never choose an auth method unsupported by the AS.

### 12.4. TLS

Validate certificate chains and hostnames. Never disable certificate validation to work around truststore issues. When using an internal CA, install the proper trust chain and maintain a rotation plan.

## 13. Testing the Resource Server

### 13.1. Test Dependencies

~~~xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

### 13.2. Testing Route Authorization with Mock Opaque Tokens

~~~java
@Test
void readScopeCanAccessOrders() throws Exception {
    mockMvc.perform(get("/api/orders/me")
            .with(opaqueToken()
                .attributes(attributes -> {
                    attributes.put("sub", "user-42");
                    attributes.put(
                        "aud",
                        "https://api.example/orders"
                    );
                })
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )))
        .andExpect(status().isOk());
}
~~~

`opaqueToken()` in Spring Security Test creates a mock authentication for filter/authorization tests. It **does not call the AS**, does not test HTTP introspection, and does not prove client authentication, timeouts, the audience decorator, or cache behavior.

### 13.3. Testing Missing Scope

~~~java
@Test
void missingWriteScopeIsForbidden() throws Exception {
    mockMvc.perform(post("/api/orders")
            .with(opaqueToken()
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )))
        .andExpect(status().isForbidden());
}
~~~

### 13.4. Testing the Audience Decorator

The decorator can be unit-tested using a mock delegate returning DefaultOAuth2AuthenticatedPrincipal:

~~~java
@Test
void rejectsTokenForAnotherAudience() {
    OAuth2AuthenticatedPrincipal principal =
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of("aud", "https://api.example/billing"),
            List.of()
        );

    OpaqueTokenIntrospector delegate = token -> principal;

    OpaqueTokenIntrospector checked =
        new AudienceCheckingOpaqueTokenIntrospector(
            delegate,
            "https://api.example/orders",
            Set.of("https://api.example/orders"),
            false
        );

    assertThrows(
        OAuth2AuthenticationException.class,
        () -> checked.introspect("synthetic-token")
    );
}
~~~

This unit test verifies audience logic, but does not prove the real AS response matches the schema. Contract/integration tests are still required.

### 13.5. Testing Real HTTP Introspection

Use a test AS environment or HTTP mock server to verify:

- Form-encoded POST request includes the token.
- RS caller authentication is accurate.
- active=false is rejected.
- active=true with matching audience proceeds.
- active=true with wrong audience is rejected.
- Missing/malformed active or aud is rejected per contract.
- AS 401/403, 429, 5xx, and timeouts do not create a principal.
- Expired/revoked tokens receive inactive from the AS.
- TLS certificate validation works.

### 13.6. Testing Through the Full Filter Chain

| Case | Expected |
| --- | --- |
| Missing token | 401 |
| Inactive opaque token | 401 |
| Token with right audience, right scope | 200 |
| Token with wrong audience | 401 |
| Token missing scope | 403 |
| Token with right scope but wrong tenant | Domain deny |
| AS timeout | Fail closed |
| Unknown route | Deny |
| Fresh cache hit | Per verified metadata |
| Expired cache entry | Re-introspect or fail closed |

## 14. Running the Application Locally

### 14.1. Prerequisites

Required:

- JDK matching the project baseline.
- Maven wrapper or Maven.
- AS test endpoint.
- RS test client ID/secret.
- Synthetic token for Orders and synthetic token for another resource.
- Expected audience for Orders.

Never use production credentials or real user tokens in the lab.

### 14.2. Build

~~~bash
./mvnw clean verify
~~~

On Windows:

~~~powershell
.\mvnw.cmd clean verify
~~~

### 14.3. Run

~~~bash
./mvnw spring-boot:run
~~~

On Windows:

~~~powershell
.\mvnw.cmd spring-boot:run
~~~

The application must receive the configured environment variables. If a required variable is missing, fail startup or configuration validation; never substitute an empty secret.

### 14.4. Sending a Request with a Synthetic Token

~~~bash
curl -i \
  -H "Authorization: Bearer <ORDERS_OPAQUE_TOKEN>" \
  http://localhost:8080/api/orders/me
~~~

The token is a placeholder only. Never paste real tokens into shell history, tickets, or shared terminal logs.

### 14.5. Negative Request

~~~bash
curl -i \
  -H "Authorization: Bearer <BILLING_OPAQUE_TOKEN>" \
  http://localhost:8080/api/orders/me
~~~

The Billing token must be rejected by the Orders RS even if the AS returns active=true, when audience policy determines that the token is not intended for Orders.

## 15. Observability

### 15.1. Recommended Metrics

| Metric | Purpose |
| --- | --- |
| oauth_introspection_requests_total | Introspection call count |
| oauth_introspection_duration_seconds | AS latency |
| oauth_introspection_errors_total | Network/protocol/caller errors |
| oauth_introspection_active_total | Active/inactive decisions |
| oauth_audience_mismatch_total | Wrong audience |
| oauth_missing_audience_total | Missing audience |
| oauth_insufficient_scope_total | Insufficient scope |
| oauth_authentication_failures_total | Authentication failures |
| oauth_authorization_denials_total | Authorization denials |
| oauth_introspection_cache_hits_total | Cache hits if caching is enabled |
| oauth_revocation_propagation_seconds | Revocation to stable deny |

These are metrics instrumented by the application/platform; not all are available by default in Spring Security.

### 15.2. Labels

Use bounded labels such as service alias, issuer alias, route template, result, environment, and client class. Never use raw tokens, token hashes, subjects, emails, arbitrary full audience URIs, or exception messages as metric labels.

### 15.3. Log Event

Example log entry:

~~~json
{
  "event": "oauth_resource_server_authentication",
  "resource_alias": "orders-api",
  "issuer_alias": "as-primary",
  "result": "DENIED",
  "reason_code": "WRONG_AUDIENCE",
  "route": "/api/orders/{id}",
  "trace_id": "synthetic-trace-42"
}
~~~

Never log the Authorization header, raw tokens, full introspection responses, client secrets, or refresh tokens.

### 15.4. Alerts

- AS introspection p95/p99 exceeds SLO.
- AS 429/5xx/timeouts spike.
- RS client authentication fails.
- Wrong-audience synthetic probe is accepted.
- Missing audience increases after an AS deployment.
- Cache age exceeds revocation budget.
- Revocation propagation exceeds security objective.
- Unexplained 401/403 spike after rollout.

Distinguish dependency errors from invalid-token events to avoid client refresh storms.

## 16. Troubleshooting

### 16.1. Every Request Returns 401

Check:

1. Whether the Authorization header uses proper Bearer format.
2. Whether the introspection URI matches the environment.
3. Whether the RS client ID/secret is injected properly.
4. Whether the AS allows the RS client to call introspection.
5. Whether TLS truststore/hostname validation is correct.
6. Whether the AS returns Boolean active true or false.
7. Whether the token is expired/revoked.
8. Whether the audience decorator's expected audience matches the contract.
9. Whether clock offset is abnormal.

Never disable the audience validator just because all requests return 401. Inspect the actual introspection metadata and resource identifier first.

### 16.2. Requests with Valid Audience Return 403

Check:

- Whether the AS scope format matches the contract.
- Whether the scope string includes orders.read.
- Whether the authority converter adds the `SCOPE_` prefix properly.
- Whether route matchers and HTTP methods are accurate.
- Whether additional method security rules apply.
- Whether tenant/object ACLs are denying the request.

### 16.3. Introspection Endpoint Returns 401/403

This is typically an RS caller authentication/authorization failure, not necessarily a bad end-user token. Check client credentials, authentication method, AS client registration, introspection permissions, and secret rotation.

### 16.4. AS Timeout or 503

Check DNS/TLS, AS health, connection pool, timeout budgets, rate limits, and network paths. Never fall back to unverified tokens. If caching is enabled, use only entries that remain fresh per policy; never extend TTL during an AS outage.

### 16.5. Scopes Do Not Appear

Check whether the AS granted the scope, whether introspection returns `scope`, whether the scope string uses the right delimiter, and whether a custom converter overrides default authorities. Never grant default permissions when scopes are missing.

### 16.6. Audience Is Missing

Check the AS contract, token resource request/issuance policy, and response schema. If audience is mandatory, never bypass it by using client_id or removing the validator. Clarify resource-specific introspection guarantees with the AS owner if the deployment omits `aud`.

## 17. Deployment and Hardening

### 17.1. Secret Injection

Supply introspection credentials via a secret manager/Kubernetes Secret with encryption/access controls or workload identity. Restrict secret read access by service account. Never place secrets in image layers.

### 17.2. Network Policy

Allow the RS to call only required AS endpoints. Do not expose the introspection endpoint to the public internet unless required by the architecture. Restrict egress and audit callers.

### 17.3. TLS and Certificate Rotation

Validate the TLS peer. If using a private CA or mTLS, manage truststore/client certificate rotation, overlap windows, and pre-expiry alerts.

### 17.4. Resource-Specific Client Registration

Each RS should have its own client registration or a clearly justified trust design. Limit introspection privileges and monitor client usage.

### 17.5. Configuration Validation

Fail startup when the introspection URI, client ID, secret, or expected audience is missing. Reject URIs outside the approved AS endpoint list. Never log secret values when validation fails.

### 17.6. Management Endpoints

Isolate management ports/networks if needed. Expose only reviewed health/readiness/metrics endpoints; never expose `env`, `configprops`, `heapdump`, or sensitive actuator endpoints publicly.

## 18. Complete Walkthrough

Follow in order:

1. Create a Spring Boot project with Web, OAuth2 Resource Server, Actuator, and test dependencies.
2. Lock in Java/Spring versions and the AS introspection contract.
3. Provision a dedicated RS client registration in the AS test environment.
4. Generate a synthetic opaque token with the Orders audience and `orders.read` scope.
5. Generate a synthetic token with the Billing audience.
6. Externalize the introspection URI, RS client credentials, and expected audience.
7. Configure a stateless, deny-by-default SecurityFilterChain.
8. Configure the OpaqueTokenIntrospector delegate and audience decorator.
9. Verify scope mapping to `SCOPE_orders.read`.
10. Create `/api/orders/me` using OAuth2AuthenticatedPrincipal.
11. Create a write route requiring `SCOPE_orders.write`.
12. Add domain tenant/object ACLs.
13. Test matching audience + matching scope.
14. Test wrong audience, missing token, inactive token, and insufficient scope.
15. Test AS caller 401/403, 429, 5xx, timeouts, and malformed responses.
16. Test `opaqueToken()` mocks separately from real HTTP introspection contract tests.
17. Add metrics/log redaction.
18. Load-test introspection and evaluate caching before enabling a cache.
19. Rehearse revoking a synthetic token and verify stable denial.
20. Deploy to staging, run synthetic probes, and review security evidence prior to canary.

## 19. Production Checklist

### AS Contract

- [ ] Introspection endpoint uses TLS.
- [ ] RS client authentication method is agreed upon.
- [ ] RS client has only necessary permissions.
- [ ] `active` is Boolean and the contract is clear.
- [ ] Scope format and mapping are confirmed.
- [ ] Audience metadata/resource-specific guarantees are confirmed.
- [ ] Expiry/revocation semantics are confirmed.
- [ ] AS error/rate-limit/availability behavior is documented.
- [ ] Synthetic test tokens exist for positive/negative cases.

### Resource Server

- [ ] Opaque token support is configured.
- [ ] Expected audience comes from trusted configuration.
- [ ] Audience validation runs before controllers.
- [ ] Missing/malformed/wrong audiences are rejected when required.
- [ ] Multi-audience policy is explicit.
- [ ] Scope mapping and route authorization are accurate.
- [ ] anyRequest().denyAll() or a reviewed equivalent is configured.
- [ ] Tenant/object ACLs reside in the domain layer.
- [ ] Stateless sessions match the API architecture.
- [ ] CSRF/CORS are evaluated per credential transport.
- [ ] AS timeouts/malformed responses create no principal.
- [ ] No fallback to JWT decoding or fail-open behavior.

### Secrets and Operations

- [ ] Introspection secrets are absent from Git/images/logs.
- [ ] Secret rotation has been rehearsed.
- [ ] TLS certificate validation is enabled.
- [ ] Network egress to the AS is restricted.
- [ ] Timeouts/pools/concurrency are bounded.
- [ ] Retries/backoff do not cause storms.
- [ ] Cache TTL is bounded by `exp`/revocation objective if caching is used.
- [ ] Deny markers win over stale positives.
- [ ] Metrics/log labels contain no tokens/PII.
- [ ] Alerts and runbooks are updated.

### Testing and Release

- [ ] Unit tests for audience/scope mapping pass.
- [ ] Filter-chain tests for 401/403/200 pass.
- [ ] Real HTTP introspection contract tests pass.
- [ ] AS caller credential failures are distinguished.
- [ ] AS timeouts/5xx fail closed.
- [ ] Wrong-audience synthetic tokens are rejected.
- [ ] Revocation propagation is measured.
- [ ] AS/introspection load tests pass.
- [ ] Staging probes pass.
- [ ] Rollback plan preserves authentication and audience validation.

## 20. Conclusion

A Resource Server using opaque access tokens needs a clear pipeline: receive the Bearer token, introspect at a trusted AS, verify `active`, audience/resource, expiry, and sender binding per contract, map scopes to authorities, and then enforce route and domain permissions. Each step answers a different security question; you cannot substitute scope for audience, role for object ACL, or a default allow for AS availability.

Spring Security provides the introspection and authorization foundation, yet the application must still configure resource identity, scope policies, tenant/object rules, secret handling, timeouts, error semantics, and tests. Use mock opaque authentication for fast authorization testing, but maintain real integration/contract tests proving the RS calls the right AS and handles metadata accurately. Deploy to production only after negative tests, revocation behavior, observability, and rollback plans are all verified.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, grants, access tokens and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Authorization header and Bearer error semantics.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation endpoint and lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection request, active state and optional metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource-specific token requests.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated/downstream tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth deployment hardening.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** introspection, principal and authorities.
- **Spring Security Reference — Authorization:** request and method authorization.
- **Spring Security Test Reference — MockMvc and opaqueToken():** test support and mock-authentication boundary.
- **Spring Boot Reference — OAuth2 Resource Server Configuration:** externalized introspection properties.
- **OWASP API Security Top 10:** broken authentication and object-level authorization.
- **OWASP Authorization Cheat Sheet:** deny-by-default and least privilege.
- **OWASP Secrets Management Cheat Sheet:** protecting AS client credentials.
- **OWASP Logging Cheat Sheet:** preventing credential exposure in logs.
