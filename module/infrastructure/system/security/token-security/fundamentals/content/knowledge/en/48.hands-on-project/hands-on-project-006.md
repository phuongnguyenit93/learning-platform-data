# Protect Endpoints with Method Security

> **Chapter:** Hands-on Project  
> **Module:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS  
> **Context:** Master trust models and secure token lifecycles; distinguish JWTs, opaque tokens, access tokens, and refresh tokens in authentication, authorization, and OAuth 2.0/OIDC; issuance, claim validation, scopes, audience, storage, revocation, and preventing token theft or replay.

## Project Objectives

Build an **Orders API** with Java and Spring Boot, using OAuth 2.0 Resource Server to validate JWT access tokens and Spring Method Security to protect individual business operations.

Upon completion, the application has two endpoints:

- `GET /api/orders/{orderId}`: only principals with scope `orders.read` and belonging to the matching tenant can read the order.
- `POST /api/orders/{orderId}/cancel`: only principals with scope `orders.cancel` and belonging to the matching tenant can cancel the order.

The project must prove the following cases:

- No token: returns `401 Unauthorized`.
- Invalid token, wrong issuer, or wrong audience: rejected at the authentication step.
- Valid token missing scope: returns `403 Forbidden`.
- Token with scope but tenant does not own the order: returns `403 Forbidden`.
- Token with matching scope and tenant: operation succeeds.
- Service is invoked through a Spring proxy so method security actually executes.

The project uses JWTs for illustration. With opaque access tokens, you can replace the JWT decoder with introspection while keeping the same method authorization rules at the service layer.

## 1. Architecture and Processing Flow

~~~mermaid
flowchart TD
    C["Client sends Bearer access token"] --> F["Spring Security Filter Chain"]
    F --> V["JWT Decoder<br/>signature + issuer + audience + time"]
    V -->|Valid| A["JwtAuthenticationToken<br/>subject + tenant + authorities"]
    V -->|Invalid| X["401 Unauthorized"]
    A --> E["Orders Controller"]
    E --> M["OrderService Spring proxy"]
    M --> P["@PreAuthorize"]
    P --> S["Scope check"]
    P --> T["Tenant/object policy"]
    S -->|Missing scope| D["403 Forbidden"]
    T -->|Wrong tenant| D
    S -->|Pass| T
    T -->|Pass| R["Repository + business logic"]
    R --> O["HTTP response"]
~~~

Each layer has distinct responsibilities:

| Component | Responsibility |
|---|---|
| Authorization Server | Authenticates users/clients and issues access tokens |
| JWT decoder | Verifies signature, issuer, audience, and lifetime |
| SecurityContext | Holds the verified principal and authorities |
| Controller | Receives HTTP requests and delegates to services |
| Method security | Evaluates scopes and policies before running business logic |
| OrderAccessPolicy | Matches the tenant in the token against the order's tenant |
| Repository | Reads and updates data |
| Test suite | Proves allow/deny behavior at both HTTP and method layers |

Method security is an authorization layer at the service boundary. It does not replace JWT validation, tenant membership verification, or business state checks.

## 2. Environment Requirements

- Java 17 or higher.
- Maven 3.9 or higher.
- Spring Boot 3.x.
- An Authorization Server/OIDC Provider capable of issuing JWT access tokens and publishing JWKS.
- A Java-capable IDE, or a terminal with Maven.

Examples use Spring Boot 3.5.0 and Spring Security versions managed by Spring Boot. If your repository already has a custom version catalog or parent POM, use the Spring Boot/Security versions supported by your project and keep the equivalent configuration.

## 3. Initialize Project and Dependencies

Create a Maven project with the structure:

~~~text
token-method-security-lab/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/com/example/orders/
    │   │   ├── OrdersApplication.java
    │   │   ├── config/
    │   │   │   ├── SecurityConfig.java
    │   │   │   └── RequiredAudienceValidator.java
    │   │   ├── order/
    │   │   │   ├── OrderEntity.java
    │   │   │   ├── OrderRepository.java
    │   │   │   ├── OrderResponse.java
    │   │   │   ├── OrderService.java
    │   │   │   └── OrderController.java
    │   │   └── security/
    │   │       └── OrderAccessPolicy.java
    │   └── resources/
    │       └── application.yml
    └── test/
        └── java/com/example/orders/
            ├── OrderEndpointSecurityTest.java
            └── RequiredAudienceValidatorTest.java
~~~

Create `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>token-method-security-lab</artifactId>
    <version>1.0.0</version>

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
            <artifactId>spring-boot-starter-security</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-jpa</artifactId>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <scope>runtime</scope>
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

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Create the application class:

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

## 4. Configure Issuer, Audience, and JWKS

Create `src/main/resources/application.yml`:

~~~yaml
spring:
  datasource:
    url: jdbc:h2:mem:orders;DB_CLOSE_DELAY=-1;DB_CLOSE_ON_EXIT=FALSE
    username: sa
    password:
    driver-class-name: org.h2.Driver

  jpa:
    hibernate:
      ddl-auto: create-drop
    open-in-view: false

  h2:
    console:
      enabled: false

security:
  jwt:
    issuer: https://auth.example.test/realms/orders-lab
    audience: orders-api
    jwk-set-uri: https://auth.example.test/realms/orders-lab/protocol/openid-connect/certs
~~~

The three values—issuer, audience, and JWKS URI—are sample configurations. When running against a real Authorization Server, replace them with registered issuer and JWKS URIs verified from a trusted configuration source. Never read the JWKS URI from a claim or header sent by the request.

- `issuer`: the `iss` value accepted by the API.
- `audience`: identifier of the Orders API.
- `jwk-set-uri`: endpoint containing public keys to verify JWT signatures.

Never put client secrets or private keys into committed configuration files. This lab uses a resource server verifying access tokens; the private signing key belongs to the Authorization Server.

## 5. Enable Spring Method Security and Validate JWTs

Create `RequiredAudienceValidator.java`:

~~~java
package com.example.orders.config;

import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;

public final class RequiredAudienceValidator
        implements OAuth2TokenValidator<Jwt> {

    private final String requiredAudience;

    public RequiredAudienceValidator(String requiredAudience) {
        this.requiredAudience = requiredAudience;
    }

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        if (jwt.getAudience().contains(requiredAudience)) {
            return OAuth2TokenValidatorResult.success();
        }

        OAuth2Error error = new OAuth2Error(
            "invalid_token",
            "Required audience is missing",
            null
        );

        return OAuth2TokenValidatorResult.failure(error);
    }
}
~~~

This validator requires the token audience to contain `orders-api`. It does not verify signature or issuer by itself; those checks are combined in the decoder.

Create `SecurityConfig.java`:

~~~java
package com.example.orders.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(resourceServer -> resourceServer
                .jwt(jwt -> {
                    // Authorities from scopes are mapped by default
                    // to SCOPE_<scope-name>.
                })
            );

        return http.build();
    }

    @Bean
    JwtDecoder jwtDecoder(Environment environment) {
        String jwkSetUri =
            environment.getRequiredProperty("security.jwt.jwk-set-uri");
        String issuer =
            environment.getRequiredProperty("security.jwt.issuer");
        String audience =
            environment.getRequiredProperty("security.jwt.audience");

        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(jwkSetUri).build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audienceValidator =
            new RequiredAudienceValidator(audience);

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTime,
                audienceValidator
            )
        );

        return decoder;
    }
}
~~~

`@EnableMethodSecurity` enables interceptors for `@PreAuthorize`, `@PostAuthorize`, and other method security annotations. `JwtValidators.createDefaultWithIssuer` checks the issuer and default time validators; `RequiredAudienceValidator` adds audience validation.

The `STATELESS` configuration suits APIs using bearer access tokens rather than session cookies. If the application uses cookie authentication or browser sessions, evaluate CSRF according to the actual architecture before disabling CSRF protection.

In the configuration above, the `scope` claim is mapped by Spring Resource Server into authorities prefixed with `SCOPE_`. For example, `orders.read` becomes `SCOPE_orders.read`.

## 6. Create Order Data

Create `OrderEntity.java`:

~~~java
package com.example.orders.order;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    private String id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private String status;

    protected OrderEntity() {
    }

    public OrderEntity(String id, String tenantId, String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getTenantId() {
        return tenantId;
    }

    public String getStatus() {
        return status;
    }

    public void cancel() {
        this.status = "CANCELLED";
    }
}
~~~

Create `OrderRepository.java`:

~~~java
package com.example.orders.order;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, String> {
}
~~~

Create response DTO `OrderResponse.java`:

~~~java
package com.example.orders.order;

public record OrderResponse(
    String id,
    String tenantId,
    String status
) {
    public static OrderResponse from(OrderEntity order) {
        return new OrderResponse(
            order.getId(),
            order.getTenantId(),
            order.getStatus()
        );
    }
}
~~~

In a real application, it is not always necessary to return the tenant ID in the response. The DTO here keeps the field so the lab makes test data easy to observe; remove this field if the API contract does not need to expose the tenant.

## 7. Write the Tenant Access Policy

Create `OrderAccessPolicy.java`:

~~~java
package com.example.orders.security;

import java.util.Optional;

import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

import com.example.orders.order.OrderRepository;

@Component("orderAccess")
public class OrderAccessPolicy {

    private final OrderRepository repository;

    public OrderAccessPolicy(OrderRepository repository) {
        this.repository = repository;
    }

    public boolean canAccess(
            Authentication authentication,
            String orderId
    ) {
        Optional<String> tenantId = verifiedTenant(authentication);

        if (tenantId.isEmpty()) {
            return false;
        }

        return repository.findById(orderId)
            .map(order -> order.getTenantId().equals(tenantId.get()))
            .orElse(false);
    }

    private Optional<String> verifiedTenant(
            Authentication authentication
    ) {
        if (!(authentication instanceof JwtAuthenticationToken jwtAuth)) {
            return Optional.empty();
        }

        String tenantId =
            jwtAuth.getToken().getClaimAsString("tenant_id");

        if (tenantId == null || tenantId.isBlank()) {
            return Optional.empty();
        }

        return Optional.of(tenantId);
    }
}
~~~

The policy reads `tenant_id` solely from the `JwtAuthenticationToken` created by the resource server after the token is verified. It does not trust `X-Tenant-Id`, query parameters, or a tenant ID in the request body.

In real multi-tenant systems, membership and tenant status must be verified per policy. If a user can belong to multiple tenants, the claim must represent a validly selected tenant context or the service must look up membership server-side. When the tenant cannot be verified, the policy returns `false` to deny access.

This example queries the order's tenant for illustration. For large datasets, optimize with repository queries containing a tenant predicate and appropriate transactions, provided the tenant ID still comes from the verified `Authentication`.

## 8. Protect Business Logic in OrderService

Create `OrderService.java`:

~~~java
package com.example.orders.order;

import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
@Transactional(readOnly = true)
public class OrderService {

    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.read') " +
        "and @orderAccess.canAccess(authentication, #orderId)"
    )
    public OrderResponse getOrder(
            @P("orderId") String orderId
    ) {
        OrderEntity order = repository.findById(orderId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND,
                "Order not found"
            ));

        return OrderResponse.from(order);
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.cancel') " +
        "and @orderAccess.canAccess(authentication, #orderId)"
    )
    @Transactional
    public OrderResponse cancelOrder(
            @P("orderId") String orderId
    ) {
        OrderEntity order = repository.findById(orderId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND,
                "Order not found"
            ));

        order.cancel();
        return OrderResponse.from(repository.save(order));
    }
}
~~~

Both methods enforce two independent conditions:

- `hasAuthority(...)` verifies the access token's scope.
- `@orderAccess.canAccess(...)` verifies the principal's tenant against the order's tenant.

`@P("orderId")` helps SpEL resolve the method parameter name reliably. You can use the `-parameters` compiler option per project conventions, provided parameter names are preserved in bytecode.

Method security works when calls pass through a Spring proxy. The controller injects `OrderService` from the Spring context so calls pass through the proxy. Never instantiate the service with `new` or invoke protected methods via self-invocation within the same bean.

## 9. Create the REST Controller

Create `OrderController.java`:

~~~java
package com.example.orders.order;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    public OrderResponse getOrder(
            @PathVariable String orderId
    ) {
        return orderService.getOrder(orderId);
    }

    @PostMapping("/{orderId}/cancel")
    public OrderResponse cancelOrder(
            @PathVariable String orderId
    ) {
        return orderService.cancelOrder(orderId);
    }
}
~~~

The controller does not read scopes or tenant headers itself. It forwards the request to the service protected by method security. This allows other callers such as message consumers or internal services to share the same policy if they also invoke the bean through the proxy with an appropriate `Authentication`.

## 10. Write Endpoint Security Tests

Use `MockMvc` and Spring Security Test to construct a simulated JWT `Authentication` on the request. Create `OrderEndpointSecurityTest.java`:

~~~java
package com.example.orders;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import com.example.orders.order.OrderEntity;
import com.example.orders.order.OrderRepository;

@SpringBootTest
@AutoConfigureMockMvc
class OrderEndpointSecurityTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository repository;

    @BeforeEach
    void seedOrders() {
        repository.deleteAll();
        repository.save(
            new OrderEntity("order-a1", "tenant-a", "NEW")
        );
        repository.save(
            new OrderEntity("order-b1", "tenant-b", "NEW")
        );
    }

    @Test
    void requestWithoutTokenIsUnauthorized() throws Exception {
        mvc.perform(get("/api/orders/order-a1"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void tenantACanReadOwnOrderWithReadScope() throws Exception {
        mvc.perform(get("/api/orders/order-a1")
                .with(jwt()
                    .jwt(token -> token
                        .subject("alice")
                        .claim("tenant_id", "tenant-a"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_orders.read")
                    )))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("order-a1"))
            .andExpect(jsonPath("$.status").value("NEW"));
    }

    @Test
    void missingScopeIsForbidden() throws Exception {
        mvc.perform(get("/api/orders/order-a1")
                .with(jwt()
                    .jwt(token -> token
                        .subject("alice")
                        .claim("tenant_id", "tenant-a"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_profile.read")
                    )))
            .andExpect(status().isForbidden());
    }

    @Test
    void tenantACannotReadTenantBOrder() throws Exception {
        mvc.perform(get("/api/orders/order-b1")
                .with(jwt()
                    .jwt(token -> token
                        .subject("alice")
                        .claim("tenant_id", "tenant-a"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_orders.read")
                    )))
            .andExpect(status().isForbidden());
    }

    @Test
    void tenantACanCancelOwnOrderWithCancelScope() throws Exception {
        mvc.perform(post("/api/orders/order-a1/cancel")
                .with(jwt()
                    .jwt(token -> token
                        .subject("alice")
                        .claim("tenant_id", "tenant-a"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_orders.cancel")
                    )))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("CANCELLED"));
    }

    @Test
    void readScopeCannotCancelOrder() throws Exception {
        mvc.perform(post("/api/orders/order-a1/cancel")
                .with(jwt()
                    .jwt(token -> token
                        .subject("alice")
                        .claim("tenant_id", "tenant-a"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_orders.read")
                    )))
            .andExpect(status().isForbidden());
    }

    @Test
    void missingTenantClaimIsDenied() throws Exception {
        mvc.perform(get("/api/orders/order-a1")
                .with(jwt()
                    .jwt(token -> token.subject("alice"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_orders.read")
                    )))
            .andExpect(status().isForbidden());
    }
}
~~~

These tests verify that the filter chain, controller, and method security work together with a test-constructed `Authentication`. They do not verify real JWT signatures because `jwt()` creates a simulated `Authentication` and bypasses the decoder/JWKS.

## 11. Test the Audience Validator

Create `RequiredAudienceValidatorTest.java`:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;

import com.example.orders.config.RequiredAudienceValidator;

class RequiredAudienceValidatorTest {

    private final RequiredAudienceValidator validator =
        new RequiredAudienceValidator("orders-api");

    private Jwt tokenWithAudience(List<String> audiences) {
        Instant now = Instant.now();

        return Jwt.withTokenValue("test-token")
            .header("alg", "RS256")
            .issuer("https://auth.example.test/realms/orders-lab")
            .subject("alice")
            .audience(audiences)
            .issuedAt(now)
            .expiresAt(now.plusSeconds(300))
            .build();
    }

    @Test
    void acceptsOrdersApiAudience() {
        var result = validator.validate(
            tokenWithAudience(List.of("orders-api"))
        );

        assertTrue(result.getErrors().isEmpty());
    }

    @Test
    void rejectsDifferentAudience() {
        var result = validator.validate(
            tokenWithAudience(List.of("inventory-api"))
        );

        assertFalse(result.getErrors().isEmpty());
    }

    @Test
    void acceptsOrdersApiInAudienceArray() {
        var result = validator.validate(
            tokenWithAudience(
                List.of("orders-api", "reporting-api")
            )
        );

        assertTrue(result.getErrors().isEmpty());
    }
}
~~~

This unit test validates the audience validator in isolation. To verify issuer, signature, and lifetime, test the decoder with JWTs signed by a test key or a test Authorization Server. Never use the `jwt()` post-processor to conclude that the decoder validated a real token.

## 12. Run the Project and Call the API

Run the tests:

~~~bash
mvn test
~~~

Run the application:

~~~bash
mvn spring-boot:run
~~~

To call the real API, you need an Authorization Server matching the `issuer`, `audience`, and JWKS URI in the configuration. Issue an access token with equivalent claims:

~~~json
{
  "iss": "https://auth.example.test/realms/orders-lab",
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders.read orders.cancel",
  "tenant_id": "tenant-a",
  "exp": 1893456000
}
~~~

This is an illustrative payload, not a usable token. Real tokens must be signed by the Authorization Server and verified by the resource server.

Call the endpoint with a real access token:

~~~bash
curl -i \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  http://localhost:8080/api/orders/order-a1
~~~

Cancel the order:

~~~bash
curl -i -X POST \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  http://localhost:8080/api/orders/order-a1/cancel
~~~

Never put real tokens into source code, shell history, tickets, or shared logs. If using an interactive terminal, obtain tokens from a secret manager or secure login tool.

## 13. Expected Results Table

| Request | Token Scope | Tenant Claim | Order Tenant | Result |
|---|---|---|---|---|
| GET order-a1 | orders.read | tenant-a | tenant-a | 200 |
| GET order-b1 | orders.read | tenant-a | tenant-b | 403 |
| GET order-a1 | profile.read | tenant-a | tenant-a | 403 |
| GET order-a1 | orders.read | missing | tenant-a | 403 |
| POST cancel order-a1 | orders.cancel | tenant-a | tenant-a | 200 |
| POST cancel order-a1 | orders.read | tenant-a | tenant-a | 403 |
| GET order-a1 | No token | — | tenant-a | 401 |
| GET order-a1 | JWT with wrong issuer/audience/signature | tenant-a | tenant-a | 401 |

In this lab, wrong-tenant requests return 403. Other APIs may choose 404 to minimize leaking resource existence; if choosing that approach, maintain consistent behavior between out-of-tenant resources and nonexistent resources.

## 14. Pitfalls to Actively Test

### Protecting Only the Controller

If checks are placed only in the controller, a message consumer or another service can invoke the service directly and bypass controls. Placing `@PreAuthorize` on service methods ensures every call routed through the Spring proxy enforces the same policy.

### Instantiating the Service with `new`

If a test creates `new OrderService(repository)`, the method security interceptor will not run. Tests must inject the Spring-managed bean or go through HTTP endpoints as shown in this project.

### Self-Invocation

A method inside the same bean calling `this.otherProtectedMethod()` can bypass the proxy. Move protected methods into a separate bean or structure calls so they pass through the Spring proxy.

### Trusting Tenant Headers

Try sending `X-Tenant-Id: tenant-b` while the JWT carries `tenant_id=tenant-a`. The lab's policy ignores headers, so the request is still evaluated strictly by the verified tenant claim.

### Removing the Audience Validator

Temporarily remove `RequiredAudienceValidator`, then send a token with a valid issuer and signature whose audience targets another API. Decoder tests must catch this misconfiguration. Never let test-only modifications reach production.

### Confusing Roles and Scopes

`SCOPE_orders.read` is an authority mapped from a scope. `ROLE_ORDER_MANAGER` is an authority following role convention. Never use `hasRole('SCOPE_orders.read')` or prepend `ROLE_` to scopes.

### Using an ID Token Instead of an Access Token

ID tokens typically carry the OIDC client as their audience. The Orders API must reject tokens lacking the `orders-api` audience and accept only access tokens matching the configured profile.

## 15. Extending the Project

Once the baseline tests pass, you can extend along these directions:

1. **Role claim:** add `roles: ["ORDER_MANAGER"]`, write a converter mapping it to `ROLE_ORDER_MANAGER`, and require both scope and role for cancellations.
2. **Membership lookup:** verify that the user still belongs to the tenant in a database or policy service rather than relying solely on a tenant claim snapshot.
3. **Opaque token:** replace the JWT decoder with `OpaqueTokenIntrospector`, validating `active`, issuer, audience, and scopes from the introspection response.
4. **Token revocation:** add tests for when an access token or session is revoked; define cache TTL and propagation SLA.
5. **Token exchange:** enable Orders Service to obtain a new token for Inventory API with audience `inventory-api` and scope `inventory.read`.
6. **Audit:** log allow/deny events with pseudonymized subject references; never log raw tokens or Authorization headers.
7. **Database isolation:** add tenant predicates or PostgreSQL Row-Level Security as a database-layer defense.
8. **Concurrency:** run concurrent requests for tenant A and tenant B to detect SecurityContext or tenant context leaks.

When adding role claims, keep semantics distinct: scopes define API capabilities; roles represent business responsibilities; tenant and object policies define data boundaries.

## 16. Completion Criteria

- [ ] Application starts and configures Resource Server.
- [ ] JWT decoder verifies signature, issuer, audience, and timestamps.
- [ ] `@EnableMethodSecurity` is enabled.
- [ ] `GET` requires `SCOPE_orders.read`.
- [ ] `POST cancel` requires `SCOPE_orders.cancel`.
- [ ] Tenant policy reads the tenant from the verified `Authentication`.
- [ ] Tenant A cannot read or cancel orders belonging to tenant B.
- [ ] Missing-token test returns 401.
- [ ] Missing-scope or wrong-tenant tests return 403.
- [ ] Valid tests return data or update status accurately.
- [ ] Tests explicitly note that the `jwt()` post-processor skips signature/JWKS validation.
- [ ] Never log raw access tokens, refresh tokens, or secrets.

## 17. Summary

This project combined JWT verification in Spring Security Resource Server with service-layer authorization using `@PreAuthorize`. The JWT decoder validates signature, issuer, audience, and lifetime; Spring maps scopes into authorities; `OrderAccessPolicy` checks the tenant; and `OrderService` executes business logic only after all conditions pass.

The key point is that method security must execute through a Spring proxy and check permissions on the specific resource. A token with a valid signature or matching scope must still never read another tenant's data. The test suite must clearly distinguish method authorization tests using simulated JWTs from decoder tests using real signed JWTs.

**Expected outcome:** endpoints execute business logic only when the access token comes from a trusted issuer, targets the right audience, is within its validity window, carries the required scope, and the principal is authorized to operate on that exact tenant/resource.
