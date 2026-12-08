# OpenAPI Security Schemes and Contract Testing

OpenAPI describes an API's HTTP contract: endpoints, methods, parameters, request/response schemas, errors, and the authentication mechanisms clients must use. The security portion of OpenAPI publishes which credentials are accepted and which operations require which credentials or scopes. However, an OpenAPI document only describes the contract; it does not verify tokens, check roles, or protect endpoints inside a Spring application.

Therefore, two layers must be verified together:

1. **Document contract:** OpenAPI declares the correct security schemes, credential locations, OAuth flows, scopes, and per-operation security requirements.
2. **Runtime contract:** Spring Security and application authorization actually accept/reject requests as documented, including missing credentials, invalid tokens, missing scopes, and unauthorized object access.

If the two layers drift apart, clients may construct invalid requests, generated SDKs may handle credentials incorrectly, docs may promise a public endpoint while runtime returns 401, or docs may claim an OAuth scope is required while the service fails to enforce it. Contract tests catch drift before release.

## 1. What Makes Up the OpenAPI Security Model?

OpenAPI has two main building blocks:

- **Security Scheme Object:** describes the credential type and how clients transmit it.
- **Security Requirement Object:** binds one or more schemes to the entire API or a specific operation.

Security schemes are declared under §components.securitySchemes§. Security requirements are declared at the root §security§ level or at the operation §security§ level.

Common scheme types:

| OpenAPI Type | Purpose | Example |
|---|---|---|
| §http§ with §scheme: bearer§ | Bearer token, typically an access token | OAuth access token or JWT |
| §http§ with §scheme: basic§ | HTTP Basic authentication | Internal API or legacy integration |
| §apiKey§ in header | API key sent in an HTTP header | §X-API-Key§ |
| §apiKey§ in cookie | Credential stored in a cookie | Session cookie |
| §apiKey§ in query | Key sent in a query parameter | Use only for legacy compatibility; leaks easily via URLs/logs |
| §oauth2§ | OAuth 2.0 flows and scopes | Authorization Code, Client Credentials |
| §openIdConnect§ | OpenID Connect discovery | Identity provider publishing discovery URL |
| §mutualTLS§ | TLS client certificate | Service-to-service or PKI environments |

Choose the scheme that matches runtime behavior. Never declare bearer authentication just because a token looks like a JWT if the service actually uses session cookies. Never declare OAuth scopes if runtime checks a different role without mapping those scopes.

### 1.1. Declaring Bearer Authentication

OpenAPI 3.1 example:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT

security:
  - bearerAuth: []
~~~

§bearerFormat: JWT§ is only an informational hint for tooling and readers; it does not force runtime to use JWTs nor replace signature, issuer, audience, or expiry verification.

With HTTP bearer, clients typically send:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer eyJ...
~~~

Never place access tokens in query strings. A token is a secret bearer credential; anyone holding it can exercise its granted permissions.

### 1.2. Declaring an API Key in a Header

~~~yaml
components:
  securitySchemes:
    partnerKey:
      type: apiKey
      in: header
      name: X-API-Key

security:
  - partnerKey: []
~~~

§name§ must match the exact header read by the server. If the Spring filter checks §X-Partner-Key§ while OpenAPI documents §X-API-Key§, generated clients will send invalid credentials.

API keys typically identify an application/client or integration. They do not necessarily identify an end user and do not describe per-object permissions. Runtime must still verify key validity, client/audience binding, tenant scope, and permissions.

### 1.3. Declaring OAuth 2.0 and Scopes

~~~yaml
components:
  securitySchemes:
    oauth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://identity.example.test/oauth2/authorize
          tokenUrl: https://identity.example.test/oauth2/token
          scopes:
            orders:read: Read permitted orders
            orders:write: Create or update permitted orders
            orders:cancel: Cancel permitted orders
~~~

OAuth scopes should describe permissions by operation or functional group. Scopes are part of the authorization contract; possessing an access token does not imply having every scope.

For client-to-service access, Client Credentials can be declared:

~~~yaml
components:
  securitySchemes:
    serviceOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://identity.example.test/oauth2/token
          scopes:
            inventory:read: Read inventory
            inventory:reserve: Reserve inventory
~~~

Do not declare flows clients are not allowed to use. Authorization Code suits interactive user applications; Client Credentials suits confidential clients/service identities. Do not use the password grant for new designs.

### 1.4. Declaring OpenID Connect or Mutual TLS

~~~yaml
components:
  securitySchemes:
    oidc:
      type: openIdConnect
      openIdConnectUrl: https://identity.example.test/.well-known/openid-configuration
    serviceCertificate:
      type: mutualTLS
~~~

The OpenID Connect scheme references a discovery document. Mutual TLS describes client certificate authentication; verifying certificate chains, trust stores, subject/SAN, rotation, and identity mapping still belongs to runtime/infrastructure configuration.

## 2. Applying Security Requirements at the Right Level

A root-level security requirement applies by default to all operations unless an operation declares its own security.

~~~yaml
security:
  - bearerAuth: []

paths:
  /orders:
    get:
      summary: List orders
      responses:
        "200":
          description: Success
~~~

The `GET` operation inherits the bearer requirement from the root. This works well when most endpoints require authentication.

### 2.1. Public Operations Override Security with an Empty Array

~~~yaml
paths:
  /health:
    get:
      security: []
      responses:
        "200":
          description: Service is healthy
~~~

§security: []§ means the operation requires no security schemes in the OpenAPI contract, even when root security is configured. Use this for health checks or genuinely public endpoints. Do not confuse it with §security: [{}]§; the two have distinct semantics.

### 2.2. Operations Allowing Anonymous or Bearer Access

~~~yaml
paths:
  /catalog:
    get:
      security:
        - {}
        - bearerAuth: []
      responses:
        "200":
          description: Public catalog or personalized catalog
~~~

An empty Security Requirement Object (§{}§) represents the option of no authentication. A list of requirement objects represents OR alternatives. The example above allows either anonymous requests or requests carrying bearer credentials.

Use this configuration only when the endpoint intentionally supports anonymous behavior. With a valid token, runtime may return personalized data; without a token, it returns only public data. Contract tests should cover both branches and ensure invalid tokens are not silently treated as anonymous if policy requires rejection.

### 2.3. Multiple Schemes in One Requirement Object Mean AND

~~~yaml
security:
  - bearerAuth: []
    partnerKey: []
~~~

A single requirement object listing both §bearerAuth§ and §partnerKey§ means clients must satisfy both schemes. This is AND semantics.

By contrast:

~~~yaml
security:
  - bearerAuth: []
  - partnerKey: []
~~~

Two separate requirement objects in the list mean OR semantics: clients may send either bearer or partner key. This distinction is easy to misconfigure and creates vulnerabilities if an API intends to require two credentials while the spec declares either alone suffices.

### 2.4. Scopes in Requirements

~~~yaml
paths:
  /orders:
    get:
      security:
        - oauth:
            - orders:read
    post:
      security:
        - oauth:
            - orders:write
~~~

The scope list attached to an OAuth scheme specifies the scopes required for that operation. Runtime must enforce those scopes rather than only verifying token validity.

If an operation requires multiple scopes within one requirement object, clients must hold all listed scopes. If alternatives between distinct scope sets are needed, model them as separate requirement objects and verify OR/AND semantics carefully.

## 3. Security Schemes Do Not Replace Object-Level Authorization

OpenAPI can declare a bearer scheme and scope §orders:read§, yet that scope usually only means the principal may invoke the order-reading function in general. It does not prove the user may read any order ID.

For example:

- User A holds §orders:read§ but may read only orders belonging to tenant A.
- User B holds the same scope but may read only orders belonging to tenant B.
- A service account holds §orders:read§ but may read only inventory for its assigned warehouse.
- A support operator may read a case only with an active assignment and valid purpose.

The contract should describe operation-level security schemes and scopes. Object authorization must still be enforced at runtime using principal, tenant, owner, relationships, and object state. Document this clearly in operation descriptions so integrators understand scopes do not grant cross-object access.

### 3.1. Distinguishing Authentication, Function Authorization, and Object Authorization

| Layer | Question | Example Check |
|---|---|---|
| Authentication | Who is calling? | Valid token signature, matching issuer/audience |
| Function authorization | May the principal call this operation? | Holds scope §orders:cancel§ |
| Object authorization | May the principal act on this object? | Order belongs to principal's tenant/assignment |
| Business rules | Does current state permit the action? | Only cancel orders in PENDING state |

OpenAPI security requirements mainly capture credentials and publishable function scopes. Never treat them as proof that every object or business state transition is protected.

## 4. Synchronizing OpenAPI with Springdoc

If a project uses `springdoc-openapi`, specs can be generated from Java annotations and configuration. Establish one clear source of truth: annotations, customizers, or a separately maintained OpenAPI file. Avoid duplicating declarations across places where security requirements can drift out of sync.

### 4.1. Document-Level Bearer Scheme Declaration

~~~java
@Configuration
@OpenAPIDefinition(
    info = @Info(title = "Orders API", version = "1.0.0"),
    security = @SecurityRequirement(name = "bearerAuth")
)
@SecurityScheme(
    name = "bearerAuth",
    type = SecuritySchemeType.HTTP,
    scheme = "bearer",
    bearerFormat = "JWT"
)
public class OpenApiConfiguration {
}
~~~

This declares the bearer scheme and applies a default OpenAPI-level requirement. Public endpoints must override security on their operations rather than appearing protected in the generated spec.

### 4.2. OAuth Scheme and Per-Operation Scopes

~~~java
@SecurityScheme(
    name = "oauth",
    type = SecuritySchemeType.OAUTH2,
    flows = @OAuthFlows(
        clientCredentials = @OAuthFlow(
            tokenUrl = "https://identity.example.test/oauth2/token",
            scopes = {
                @OAuthScope(
                    name = "inventory:read",
                    description = "Read permitted inventory"
                ),
                @OAuthScope(
                    name = "inventory:reserve",
                    description = "Reserve permitted inventory"
                )
            }
        )
    )
)
@Configuration
public class OAuthOpenApiConfiguration {
}
~~~

On the controller operation:

~~~java
@Operation(
    summary = "Read inventory",
    security = @SecurityRequirement(
        name = "oauth",
        scopes = {"inventory:read"}
    )
)
@GetMapping("/api/inventory")
public InventoryPage listInventory() {
    // Application logic
}
~~~

The scheme name in the annotation must match the Security Scheme Object name. Scope names must match those issued in access tokens and mapped by Spring Security authorities.

### 4.3. Marking Public Operations

~~~java
@Operation(
    summary = "Health check",
    security = {}
)
@GetMapping("/health")
public HealthResponse health() {
    return new HealthResponse("UP");
}
~~~

Annotation syntax can vary across `swagger-annotations`/`springdoc` versions. After generating the spec, always inspect the output OpenAPI JSON/YAML; never assume an annotation produced an empty security array or overrode the global requirement properly.

### 4.4. Inspecting Generated Documents

Fetch the runtime document from the configured endpoint—commonly §/v3/api-docs§—or inspect the OpenAPI artifact built with the application. Verify:

- Do schemes have the right name, type, scheme, and credential location?
- Is bearer documented accurately as HTTP bearer?
- Do OAuth flows list the right authorization/token URLs and scopes?
- Do protected operations carry security requirements?
- Do public operations have an empty security array when overriding root security?
- Are scopes attached to the right operations?
- Are internal or test endpoints absent unless intended?
- Do server URLs avoid pointing accidentally to production/staging?

Auto-generated docs are build outputs that require testing. A deleted annotation or a reordered customizer can silently alter the contract while controllers keep working.

## 5. Mapping Security Schemes to Spring Security

OpenAPI documents how clients send credentials; Spring Security verifies credentials and builds `Authentication`. Verify the mapping between both layers explicitly.

### 5.1. Bearer JWT Resource Server

A Spring Security configuration can use OAuth2 Resource Server:

~~~java
@Configuration
@EnableMethodSecurity
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health", "/v3/api-docs/**").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt())
            .build();
    }
}
~~~

Illustrative bearer JWT configuration. In production environments, configure decoder/issuer, audience validation, key rotation, clock skew, and claim mapping per your identity provider. Do not merely check that a JWT parses; verify signatures and required claims.

Spring Security maps OAuth scopes to authorities prefixed with §SCOPE_§ by default—for example, §orders:read§ becomes §SCOPE_orders:read§. If the application uses a custom converter, tests must exercise that converter, since non-default mappings can cause OpenAPI scopes to diverge from runtime authorities.

### 5.2. Function Authorization with Method Security

~~~java
@Service
public class OrderQueryService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderPage listOrders() {
        // Query only records visible to the current principal
    }
}
~~~

Method security protects functions in the service layer, even when invoked from another controller. Still, scope annotations do not replace permission checks on individual orders.

### 5.3. Object-Level Authorization

~~~java
@Service
public class OrderService {

    public Order getOrder(UUID orderId, CurrentPrincipal principal) {
        Order order = orderRepository.findById(orderId)
            .orElseThrow(NotFoundException::new);

        orderAuthorization.requireCanRead(principal, order);
        return order;
    }
}
~~~

The authorization service must check tenant, owner, membership, assignment, or ACL rules per policy. Never treat a client-supplied order ID as proof of permission. Scoping queries by tenant/principal directly at the repository reduces accidental reads of wrong objects and avoids detached checks.

### 5.4. API Key Authentication

If OpenAPI declares §type: apiKey§, runtime must configure a filter/resolver reading the exact declared header, cookie, or query parameter. The filter must:

- Extract the key from the exact published location and name.
- Look up the credential record or verify the secret per design.
- Check active status, expiry, revocation, and client/tenant binding.
- Construct a trusted principal/client identity.
- Map explicit permissions; never grant full privileges to keys by default.
- Never log raw keys.
- Reject invalid keys with a consistent response.

Never treat an API key as a substitute for user authorization when an API operates on user data. For partner integrations, map keys to dedicated tenant/service principals and constrained scopes.

### 5.5. Cookie Sessions and CSRF

If runtime relies on session cookies, documentation must accurately reflect cookie-based authentication and related CSRF requirements. Because browsers attach cookies automatically, state-changing operations need appropriate CSRF protection. Declaring an API key in a cookie does not fully document CSRF behavior; add explicit security documentation and browser/session tests.

Never declare a bearer scheme when runtime only reads session cookies. That misleads generated clients into sending `Authorization` headers the server ignores, or confuses integrators about how credentials are transmitted.

## 6. Contract Testing: Verifying Documentation and Runtime

Security contract testing can be structured into four layers:

1. **Document validation:** the OpenAPI file is valid, referenced schemes exist, and security requirements are well-formed.
2. **Policy review/tests:** every operation's security requirement, scope, and public exception matches approved policy.
3. **Runtime integration tests:** send real HTTP requests to the Spring application with valid/invalid credentials and check statuses, headers, and bodies.
4. **Schema conformance:** actual responses—including `401`/`403`/`429` error responses—match published schemas and contracts.

Static validation alone proves only syntactic/structural validity of the spec, not that endpoints are actually protected. Runtime tests alone prove only tested requests, not that OpenAPI accurately documents the contract for consumers. Both are required.

### 6.1. Minimum Test Matrix

| Case | Credential | Scope/Permission | Expected Outcome |
|---|---|---|---|
| Protected operation, no token | Absent | — | 401 |
| Token with invalid signature/issuer/audience | Invalid | — | 401 |
| Expired token | Expired | — | 401 |
| Valid token, matching scope | Valid | Required scope | Passes authn/authz; proceeds to object/business checks |
| Valid token, missing scope | Valid | Missing scope | 403 |
| Valid scope, foreign tenant object | Valid | Scope present | 403 or 404 per anti-enumeration policy |
| Public operation, no token | Absent | — | Accessible per contract |
| Public operation, valid token | Valid | Optional | Defined anonymous/personalized behavior |
| Public operation, invalid token | Invalid | — | Rejected or anonymous fallback per published policy; never silently ignore invalid credentials if contract requires rejection |
| Revoked API key | Revoked | — | Rejected |
| AND scheme | Only one credential present | Partial | Rejected |
| OR scheme | One accepted credential present | Valid alternative | Passes authn; still checks authorization |

Status codes follow common conventions, yet must stay consistent with your API contract and anti-enumeration policy. `401` generally signals unauthenticated; `403` signals authenticated without permission. Some APIs return `404` to conceal resource existence.

### 6.2. Testing Scheme Semantics

Beyond individual requests, verify the OpenAPI structure itself:

- Root security is inherited when operations do not override it.
- Operations with §security: []§ are genuinely public.
- One requirement object containing two schemes enforces AND semantics.
- Two separate requirement objects enforce OR semantics.
- OAuth scopes match exact names and operations.
- Scopeless operations do not accidentally drop bearer requirements.
- Referenced security schemes exist in `components`.
- No misspelled scheme names or unregistered scopes exist.

These contract errors rarely surface in happy-path tests.

## 7. Integration Test Example with Spring MockMvc

Use test tokens produced by Spring Security Test to verify authority mappings and endpoint policies. The example below assumes the §SCOPE_§ authority prefix.

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderSecurityContractTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void protectedEndpointRequiresAuthentication() throws Exception {
        mockMvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void readScopeCanCallListEndpoint() throws Exception {
        mockMvc.perform(get("/api/orders")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }

    @Test
    void writeOnlyScopeCannotReadOrders() throws Exception {
        mockMvc.perform(get("/api/orders")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:write"))))
            .andExpect(status().isForbidden());
    }
}
~~~

These tests verify authorization rules inside the application context. The JWT request post-processor creates a mock `Authentication`; it does not verify real JWT signatures, issuers, audiences, or decoder configuration like an HTTP request bearing a real token. Add HTTP server integration tests using tokens issued by a test identity provider/issuer to exercise the complete authentication chain.

### 7.1. Testing Object Authorization

~~~java
@Test
void readScopeCannotReadOrderFromAnotherTenant() throws Exception {
    mockMvc.perform(get("/api/orders/{id}", foreignTenantOrderId)
            .with(jwt()
                .jwt(jwt -> jwt.claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
        .andExpect(status().isNotFound());
}
~~~

This example assumes the policy returns `404` to hide out-of-scope objects. If your API returns `403`, adjust the expectation accordingly. Tests must set up distinct tenant A/B fixtures and assert responses leak no tenant B data.

### 7.2. Testing Challenges and Error Schemas

For bearer authentication, verify `401` responses include the contract's challenge headers—such as §WWW-Authenticate: Bearer§ when following RFC 6750. Verify error bodies conform to your published schema (such as Problem Details) without exposing stack traces, tokens, or sensitive claims.

For insufficient scopes, verify `403` and the matching error code. If the server includes §WWW-Authenticate§ with §error="insufficient_scope"§, ensure advertised scopes are accurate and disclose nothing beyond policy.

## 8. Contract Tests for the OpenAPI Document

You can parse the OpenAPI file in CI and assert security requirements across critical operations. Example using Swagger Parser:

~~~java
class OpenApiSecurityDocumentTest {

    @Test
    void ordersEndpointDeclaresBearerSecurity() {
        OpenAPI api = new OpenAPIV3Parser()
            .readLocation("src/main/resources/openapi.yaml", null, null)
            .getOpenAPI();

        assertNotNull(api);
        assertNotNull(api.getComponents().getSecuritySchemes());
        assertTrue(api.getComponents().getSecuritySchemes()
            .containsKey("bearerAuth"));

        Operation getOrders = api.getPaths()
            .get("/api/orders")
            .getGet();

        assertNotNull(getOrders);
        assertNotNull(getOrders.getSecurity());
        assertTrue(getOrders.getSecurity().stream()
            .anyMatch(requirement -> requirement.containsKey("bearerAuth")));
    }
}
~~~

This example checks one specific operation. In larger projects, maintain a policy manifest or route inventory to assert every operation, including public exceptions. When OpenAPI is generated by Springdoc, test the live §/v3/api-docs§ output or built artifact rather than an unused static source file.

### 8.1. Checking Public Operations

~~~java
Operation health = api.getPaths().get("/health").getGet();
assertNotNull(health);
assertNotNull(health.getSecurity());
assertTrue(health.getSecurity().isEmpty());
~~~

Note that parsers and doc generators may represent inherited security differently. When root security exists, public operations must carry an explicit empty security array to override it; a `null` value may indicate inheritance from root so the operation remains protected in the spec. If the spec has no root security, adjust test assertions accordingly. Always inspect the resolved OpenAPI output to verify semantics.

### 8.2. Static Linting and Schema Validation

Integrate checks such as:

~~~bash
npx @stoplight/spectral-cli lint openapi.yaml
openapi-generator-cli validate -i openapi.yaml
~~~

Configure rulesets to catch:

- Unreferenced security schemes or misspelled scheme names.
- Protected operations missing security requirements outside approved public exceptions.
- Unregistered OAuth scopes.
- Query API keys or tokens declared outside approved exceptions.
- Security requirements with inverted AND/OR semantics relative to design.
- Missing `401`/`403` response schemas or descriptions.
- Server URLs, OAuth URLs, or OpenID discovery URLs pointing to the wrong environment.

Tailor lint rules to your project's contract; do not enforce "every operation must require bearer" if valid health checks, webhooks, or public endpoints exist.

## 9. Verifying Response Schemas and Error Contracts

Security contracts extend beyond request headers. Clients need to know how to handle responses when credentials are missing or access is denied.

Each protected operation should document relevant responses per actual runtime behavior:

~~~yaml
responses:
  "200":
    description: Success
  "401":
    description: Missing or invalid authentication
    content:
      application/problem+json:
        schema:
          $ref: "#/components/schemas/Problem"
  "403":
    description: Authenticated principal lacks permission
    content:
      application/problem+json:
        schema:
          $ref: "#/components/schemas/Problem"
~~~

If an endpoint can return `404` to conceal out-of-scope objects, `429` on rate limits, or `503` when unavailable, document those responses too. Never list `401`/`403` merely as boilerplate if runtime returns a different status; contract tests will catch mismatches.

### 9.1. Keep Sensitive Details Out of Error Responses

Error responses must not contain tokens, raw claims, secret key IDs, SQL, stack traces, or data from objects the caller cannot access. Return stable error codes such as §AUTHENTICATION_REQUIRED§, §INSUFFICIENT_SCOPE§, or §RESOURCE_NOT_ACCESSIBLE§ alongside an opaque request ID for investigation.

## 10. Contract Testing with Generated Clients and Consumers

OpenAPI commonly drives client SDK generation, mock servers, and integration docs. Changes to security schemes alter how SDKs attach credentials.

Whenever the contract changes, verify:

- Generated clients attach bearer tokens in the exact `Authorization` header.
- API key clients use the published header/cookie/query location.
- OAuth clients request the right scopes and flows.
- Public operations do not accidentally force SDKs to send tokens.
- Operations requiring two schemes are configured properly by SDKs.
- `401`/`403` error responses deserialize against the expected schema.
- Refresh/retry logic does not loop endlessly on `401`/`403`.
- Clients do not log tokens during request debugging.

Consumer-driven contract tools like Pact can supplement consumer/provider interaction testing, yet they do not replace OpenAPI document validation or security integration tests. Pact contracts should also include negative security cases where promised as part of behavior.

## 11. Organizing Tests in CI/CD

An effective pipeline may look like:

~~~mermaid
flowchart TD
    A[OpenAPI source or generated document] --> B[Parse and schema validation]
    B --> C[Security lint and policy assertions]
    C --> D[Build Spring application]
    D --> E[Runtime authentication tests]
    E --> F[Scope and object authorization tests]
    F --> G[Response schema and status contract tests]
    G --> H[Generate client and compile smoke test]
    H --> I[Publish artifact only when checks pass]
~~~

Run checks against the exact document version published on release. If Springdoc generates OpenAPI from annotations, build the app and inspect §/v3/api-docs§ under a test profile to validate the actual runtime artifact.

### 11.1. Preventing Security Drift

Maintain a policy inventory:

| Operation | Scheme | Scope | Public? | Runtime Test |
|---|---|---|---|---|
| GET §/api/orders§ | bearerAuth/oauth | orders:read | No | Valid/missing scope |
| POST §/api/orders§ | bearerAuth/oauth | orders:write | No | Valid/missing scope |
| GET §/health§ | None | — | Yes | Anonymous succeeds |
| POST §/webhooks/provider§ | Signature scheme/custom | — | Depends | Valid/invalid signature |

Every operation needs a test owner and expected behavior. When adding routes, CI can require developers to classify public vs. protected and add matching tests. Never infer an endpoint is public merely because an annotation is missing—it could be an oversight.

### 11.2. Reviewing Security Across Versions

When releasing §/v2§, never assume security matches §/v1§. Check:

- Have security schemes or scopes changed?
- Did new endpoints omit security requirements?
- Are older scopes still compatible?
- Are API key migrations or new OAuth audiences configured properly?
- Do deprecated operations still enforce authentication as before?
- Are OpenAPI versions and generated SDKs published in sync?

## 12. Common Mistakes

| Mistake | Consequence | How to Catch It |
|---|---|---|
| Declaring a scheme without attaching security requirements | Docs make operations look public | Scan every operation |
| Unintended operation overrides of root security | Private endpoints lose requirements in docs | Test inheritance/overrides |
| Confusing §security: []§ with §security: [{}]§ | Incorrect public/protected semantics | Assert parsed structure and behavior |
| Putting two schemes in one object when OR was intended | Clients forced to send both | Test AND/OR |
| Splitting two schemes into two objects when AND was intended | One credential suffices | Test requirement alternatives |
| Docs scopes differ from authority mapping | SDK sends right token yet runtime returns 403 | Scope contract tests |
| Declaring bearer while runtime reads cookies | Clients send credentials in wrong place | End-to-end auth tests |
| Wrong API key name/location | Integrations fail authentication | Header/query contract tests |
| Testing only valid tokens | Misses unprotected endpoints | Negative tests |
| Testing only scopes without object checks | BOLA/tenant leakage | Cross-object/tenant tests |
| MockMvc tests using `jwt()` without testing decoder | Misses issuer/audience/signature misconfigs | Real-token HTTP integration tests |
| Omitting `401`/`403` documentation | Clients mis-handle error responses | Response schema tests |

## 13. Pre-Release Checklist

- [ ] OpenAPI version and security scheme types match runtime.
- [ ] Scheme names, bearer/API-key locations, and header names match exactly.
- [ ] OAuth flows, token URLs, authorization URLs, and scopes match the environment.
- [ ] Root security is declared accurately and operation overrides are intentional.
- [ ] §security: []§ and anonymous alternatives are clearly distinguished.
- [ ] AND/OR semantics across multiple schemes are verified.
- [ ] Scopes in OpenAPI match Spring Security authority mappings.
- [ ] Authentication verifies signatures, issuer, audience, expiry, and credential status per policy.
- [ ] Function authorization is tested per method/operation.
- [ ] Object/tenant authorization is tested across multiple principals and resources.
- [ ] Public endpoints work anonymously; protected endpoints reject uncredentialed requests.
- [ ] `401`/`403`/`404`/`429`/`503` responses are documented accurately when applicable.
- [ ] Error responses omit tokens, sensitive claims, SQL, and stack traces.
- [ ] The OpenAPI document is parsed, linted, and tested in CI.
- [ ] Runtime OpenAPI output is verified if generated by Springdoc.
- [ ] Generated clients send credentials properly and parse error contracts accurately.
- [ ] Regression tests run whenever routes, scopes, schemes, or API versions change.

An OpenAPI security scheme is a machine-readable specification of how clients authenticate; security requirements attach that specification to operations and scopes. Contract tests must verify both document structure and real Spring Security behavior: missing/invalid credentials, missing scopes, public exceptions, AND/OR schemes, and object/tenant access. When both sides are validated together in CI alongside response schemas and generated clients, the API contract becomes reliable for integrators and operations teams alike.
