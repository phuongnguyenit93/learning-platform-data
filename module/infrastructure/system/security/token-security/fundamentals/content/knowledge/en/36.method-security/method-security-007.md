# SpEL and user data

An Invoice API application has a method to read an invoice:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_invoice:read') and " +
    "@invoiceGuard.canRead(authentication, #invoiceId)")
public InvoiceDto getInvoice(@P("invoiceId") String invoiceId) {
    return invoiceService.load(invoiceId);
}
~~~

In the expression above, **SpEL (Spring Expression Language)** is a **developer-authored policy fixed in source code**. The `invoiceId` value comes from the URL chosen by the caller, so **it must not be trusted simply because it appears inside a `@PreAuthorize` expression**. The policy needs to verify: the OAuth 2.0 token is a valid access token, carries the `invoice:read` scope, and the verified subject/tenant **is genuinely allowed to read the requested invoice**.

Problems arise when developers confuse **user data passed as a *value*** with **user data concatenated into *executable SpEL code***. For example, taking a policy string from a request and running `SpelExpressionParser.parseExpression(...)` with access to application beans and types creates a **dangerous trust boundary**; CSRF, JWT signatures, or scopes do not turn an attacker's string into trusted policy code.

The lesson **"SpEL and user data"** belongs to the **Method security** chapter of the **Security Token Security Fundamentals** module. It focuses on **Spring Security 6 / Java 17**, how SpEL works in `@PreAuthorize`, `@PostAuthorize`, `@PreFilter`, and `@PostFilter`, parameter binding, reading principal/authorities from verified JWT or opaque tokens, preventing expression injection, protecting per-object/per-tenant permissions, proxy/AOP limitations, and negative authorization testing.

**Principle:** **Method security SpEL must be trusted logic; user-supplied data may only be passed as parameters for permission checks—never as the source of an expression or a self-granted authority.** Token validation at the **Resource Server** and business authorization at the **method/data boundary** complement each other and never replace one another.

## 1. Trust model from access token to method decision

~~~mermaid
flowchart TD
    A["Client sends Authorization: Bearer ..."] --> B{"Resource Server verifies token?"}
    B -- "Bad signature, inactive, expired, wrong aud" --> X["401 invalid_token"]
    B -- "Valid token" --> C["Authentication: verified principal + authorities"]
    C --> D["Method security evaluates @PreAuthorize"]
    E["invoiceId from path/body: user-controlled value"] --> D
    D --> F{"Scope and @invoiceGuard.canRead?"}
    F -- "No" --> Y["403/404 per API policy; no side effects"]
    F -- "Yes" --> G["Service/repository executes tenant/owner-scoped query"]
    G --> H["Returns only data caller is allowed to view"]
~~~

| Input | Trust level | Handling |
|---|---|---|
| Bearer access token from header | **Untrusted** upon receipt | Verify JWS/JWT or opaque introspection before creating `Authentication` |
| `scope`/`scp` in **verified token** | Issued by AS per grant; still check issuer/audience/type | Map to `SCOPE_*` and compare against route/method permissions |
| `authentication`/`principal` | Trusted **within a properly configured pipeline** | Read verified identity; still enforce actor/tenant checks |
| `invoiceId` from path | **User-controlled** | Normalize/validate ID and check permissions on that exact object |
| `tenantId` from request header/body | **User-controlled** | Selector only; compare against trusted tenant memberships/claims |
| `amount`, `beneficiary` | **User-controlled** | Business policy and transaction authorization, not just roles |
| Annotation SpEL literal | **Trusted application code** | Review/test like security policy code |
| Policy string from DB/config/remote UI | **Depends on edit permissions and provenance** | Never evaluate via privileged SpEL; requires dedicated trust model, validation, and sandbox |

**Proper flow:**

~~~text
Untrusted HTTP request
     |
     +--- access token  --> verified OAuth Authentication
     |                        |
     |                        +--- issuer, audience, exp, scope...
     |
     +--- invoiceId    --> method argument (untrusted value)
                              |
                              v
Trusted, static @PreAuthorize expression
                              |
                              v
Trusted policy bean checks validated actor + object ownership
                              |
                              v
Database query constrained to tenant + accessible resource
~~~

Never construct `GrantedAuthority("SCOPE_invoice:admin")` from an `X-Scope` header or `{"role":"admin"}` body. Attackers control the request; only tokens issued by a trusted AS and verified by the RS may produce scope authorities per the security contract.

## 2. What is SpEL, and where does Spring Security use it?

**Spring Expression Language (SpEL)** lets you express conditional logic using expressions: comparison and Boolean operators, property reads, method calls, and Spring bean access within an appropriate **evaluation context**.

In method security, Spring provides common checkpoints:

~~~java
@PreAuthorize("hasAuthority('SCOPE_invoice:read')")
public InvoiceDto readInvoice(String invoiceId) { /* ... */ }

@PostAuthorize("returnObject != null and returnObject.ownerId == authentication.name")
public InvoiceDto readAndCheckResult(String invoiceId) { /* ... */ }

@PreFilter(value = "filterObject != null", filterTarget = "invoiceIds")
public void processIds(java.util.List<String> invoiceIds) { /* ... */ }

@PostFilter("filterObject != null")
public java.util.List<InvoiceDto> getVisibleInvoices() { /* ... */ }
~~~

**These snippets illustrate syntax and evaluation timing only**, not a complete authorization design: `@PostAuthorize` must avoid null/nested property pitfalls, and `@PreFilter`/`@PostFilter` filter in-memory collections without replacing query-level data isolation.

### Check timing

| Annotation | Timing | Typical SpEL data | Risks to remember |
|---|---|---|---|
| **`@PreAuthorize`** | Before method body | `authentication`, `principal`, arguments `#id` | Must check object and scope **before side effects** |
| **`@PostAuthorize`** | After method returns result | `returnObject` and authentication | Method may have **read/written or caused side effects** before denial |
| **`@PreFilter`** | Before method, filters supported collection arg | `filterObject` | Possible mutation/collection incompatibility and does not protect other call sites |
| **`@PostFilter`** | After method, filters returned collection | `filterObject` | Unauthorized data already loaded; pagination/performance/leak risks |

### Key variables and names

- `authentication`: the current Spring Security `Authentication` object.
- `principal`: the principal inside the authentication context; concrete type depends on JWT, opaque, session, or custom adapter.
- `#invoiceId`: method parameter **bound by name** `invoiceId`.
- `returnObject`: method return value (typically used in post-authorization).
- `filterObject`: current element of the collection being filtered.
- `@invoiceGuard`: reference to a **trusted Spring bean** named `invoiceGuard`, never an annotation chosen by an attacker.

**Do not assume every SpEL expression has all variables in every context**: method security, web authorization, Thymeleaf, and data-binding SpEL have different evaluation contexts. Here we discuss Spring Security 6 **method security SpEL**.

## 3. Enabling method security properly

In Spring Security 6, method-protection annotations are enforced only when the application activates method security, typically with `@EnableMethodSecurity`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
~~~

Spring's method security infrastructure then uses AOP interceptors to evaluate annotations on method calls passing through the **active interception mechanism**.

### Sign of misconfiguration

~~~java
// Annotation present, but Method Security not enabled:
@PreAuthorize("hasAuthority('SCOPE_invoice:write')")
public void updateInvoice(String id) {
    repository.update(id); // May be called unguarded!
}
~~~

Without `@EnableMethodSecurity` or an equivalent configuration, annotations **do not enforce anything**. Always test an under-privileged caller and verify the method **does not execute**.

### Method security does not replace HTTP security

~~~text
HTTP SecurityFilterChain:
  Check authentication, trusted JWT/introspection, route permissions.

Method Security:
  Check method-level authority + actor/resource/business conditions.

Data access:
  Scope database read/write to tenant/owner and resource constraints.
~~~

An API can use all three. If checks live only in the UI/router while service methods are invoked by batch workers, messaging consumers, or another controller, method/domain permissions remain critical.

## 4. Passing method arguments into SpEL: `#invoiceId` is a value, not code

Method:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_invoice:read') and " +
    "@invoiceGuard.canRead(authentication, #invoiceId)")
public InvoiceDto getInvoice(@P("invoiceId") String invoiceId) {
    return invoiceRepository.get(invoiceId);
}
~~~

The developer wrote a **static expression**. When Spring evaluates it, `#invoiceId` resolves to the **argument value**. If an attacker sends a SpEL-like string, it remains a **data string** passed into `canRead`, not executed:

~~~text
Request:
  GET /api/invoices/<some-untrusted-id>

Method argument:
  invoiceId = "<some-untrusted-id>"

Expression:
  @invoiceGuard.canRead(authentication, #invoiceId)

Evaluation:
  trusted Java policy method called with a String argument
  (not parsing the String as a second SpEL program).
~~~

**Ensure the policy bean does not itself call `parseExpression(invoiceId)` or concatenate the ID into unparameterized queries.** Passing input into SpEL as `#variable` is safe, yet **how downstream code uses that input** must also remain safe.

### Named parameters

SpEL must know which parameter `invoiceId` refers to. Common approaches:

~~~java
import org.springframework.security.core.parameters.P;

@PreAuthorize("@invoiceGuard.canRead(authentication, #invoiceId)")
public InvoiceDto find(@P("invoiceId") String invoiceId) {
    return invoiceRepository.get(invoiceId);
}
~~~

Or compile with Java `-parameters` so Spring has parameter name metadata:

~~~text
javac -parameters ...

public InvoiceDto find(String invoiceId)
                      // #invoiceId via parameter name metadata
~~~

Some security/DI annotations and languages such as Kotlin have their own discovery rules. **Do not write SpEL using `#invoiceId` and assume Java bytecode always preserves parameter names**: if unresolved, it may evaluate to `null` or fail expression evaluation, causing 403/500 or wrong authorization decisions if policies mishandle null.

### When to use `@P`?

- Libraries/modules built without guaranteed `-parameters`.
- Code passing through interfaces/proxies with inconsistent parameter naming.
- Tests showing `#id` fails to resolve in method security context.
- Wanting the public contract of authorization parameter names to remain stable when refactoring Java parameter names.

For examples using `@P("invoiceId")`, test that your Spring Security version recognizes that exact annotation.

## 5. User data must never become expression source

**This is the most important safety boundary in this lesson.** There is a huge difference between:

~~~java
// RIGHT DIRECTION: expression is a developer-reviewed constant string.
@PreAuthorize("@invoiceGuard.canRead(authentication, #invoiceId)")
public InvoiceDto read(String invoiceId) {
    return service.read(invoiceId);
}
~~~

and evaluating an expression authored by an untrusted caller/subject:

~~~java
// DANGEROUS: treating HTTP input as a SpEL program.
// Never do this in a production API.
var parser = new org.springframework.expression.spel.standard.SpelExpressionParser();
var expression = parser.parseExpression(request.getParameter("policy"));
Object result = expression.getValue(privilegedEvaluationContext);
~~~

In the second example, an attacker controls **expression syntax**. Depending on the `EvaluationContext`, method invocation capabilities, type references, bean resolvers, and Java process privileges, this can lead to **authorization bypass, internal object access, unintended behavior, or even code execution**. You do not need exploit payloads to see that a **full expression engine** is not a data parser.

### Anti-patterns to eliminate

| Anti-pattern | Why is it dangerous? | Replacement |
|---|---|---|
| `parseExpression(request.getParameter("rule"))` | Caller defines policy code | Use an allowlisted enum or application-fixed policies |
| Interpolating `invoiceId` into a SpEL template and parsing it | Data can alter expression syntax | Pass `#invoiceId` as a variable |
| Loading SpEL from user-editable DB tables | "Data" becomes privileged executable policy | Use a restricted policy DSL through a reviewed authorization service |
| Letting custom expressions call arbitrary beans | Exposes operations never intended for authorization | Define narrow policy bean interfaces and test |
| Using SpEL to concatenate SQL/JPQL strings | Can introduce query-layer injection | Parameterized queries / typed repository methods |
| Using user-supplied roles/scopes in `@PreAuthorize` | Caller grants themselves authorities | Read authorities solely from trusted `Authentication` |
| Using `#requestBody.isAdmin` as proof of permission | Attacker-controlled Boolean | Check subject/scope/ACL from trusted sources |
| Converting arbitrary policy strings into `hasAuthority(...)` | Policy drift and injection risk | Compile-time constants and typed policy services |

### What if dynamic policies are required?

Not every "configurable rule" requirement is forbidden, but the **model must change**:

1. Allow only **trusted administrators/policy deployments** to modify rules, with review, audit, and versioning.
2. If users need to filter data, offer **typed query parameters** such as `status`, `dateFrom`, `category`; never accept arbitrary SpEL.
3. If a custom DSL is required, restrict **operators, properties, depth, size, and evaluator capabilities**, and test that no path reaches arbitrary Java methods, types, or beans.
4. Design **policy-as-code** or a dedicated authorization service with clear permissions and isolation; never hand a privileged ApplicationContext to a dynamic expression evaluator.
5. Never re-evaluate a string produced from a `#variable`; that turns data back into code.

**Even though `SimpleEvaluationContext` restricts certain SpEL capabilities, do not assume it is an "absolute sandbox" for arbitrary attacker expressions.** The safest rule is **never executing caller-controlled expressions** at an API authorization boundary.

## 6. Authentication and principal: which data may be used in SpEL?

Commonly seen expressions:

~~~java
@PreAuthorize("isAuthenticated()")
@PreAuthorize("hasAuthority('SCOPE_invoice:read')")
@PreAuthorize("authentication.name == #userId")
@PreAuthorize("@invoiceGuard.canRead(authentication, #invoiceId)")
~~~

The first three **do not mean the same thing**:

- `isAuthenticated()`: authentication is considered valid by Spring; **does not prove permission to read an invoice**.
- `hasAuthority('SCOPE_invoice:read')`: token/session was mapped to the matching authority; **does not prove object ownership**.
- `authentication.name == #userId`: compares a configured principal name against a **request-supplied userId**; valid only for self-service policies where users act solely on **themselves**, and still requires distinguishing issuer/user/client/tenant.
- `@invoiceGuard.canRead(...)`: a policy bean can check token identity and the **database object** at the proper trust boundary.

### Verified token pipeline in this module

~~~text
JWT:
  BearerTokenAuthenticationFilter
  -> JwtAuthenticationProvider
  -> trusted JwtDecoder (JWS signature + iss/aud/exp/nbf/profile)
  -> JwtAuthenticationConverter (SCOPE_* authorities)
  -> JwtAuthenticationToken
  -> Method security evaluation.

Opaque:
  BearerTokenAuthenticationFilter
  -> OpaqueTokenAuthenticationProvider
  -> trusted AS introspection (active=true + metadata)
  -> mapped OAuth2AuthenticatedPrincipal/authorities
  -> Method security evaluation.
~~~

**Never extract the token string from `Authorization` and Base64URL-decode it inside a policy bean to "quickly grab the subject".** For JWTs, `JwtDecoder` must run first; for opaque tokens, AS introspection and the RS token contract determine trusted metadata.

## 7. Spring Security 6 Resource Server: verify the token before evaluating SpEL

Method security depends directly on the `Authentication` built by Spring. A flawed authentication chain can cause a syntactically valid `hasAuthority(...)` expression to **trust permissions from the wrong issuer or audience**.

### Example JWT Resource Server for the Invoice API

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
          jwk-set-uri: https://auth.example.test/oauth2/jwks
~~~

`issuer-uri` and `jwk-set-uri` are examples for a registered trusted issuer. Specific discovery/direct JWKS configuration varies by Spring Boot/Security version; never fetch an arbitrary JWKS URI from `jku` or `iss` inside an **unverified** token.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableMethodSecurity
class InvoiceApiMethodSecurity {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http)
            throws Exception {
        http
            .securityMatcher("/api/invoices/**")
            // Assumes the API accepts Authorization: Bearer only.
            // If browser cookie authentication is used, do not disable CSRF like this.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(rs -> rs.jwt(withDefaults()));
        return http.build();
    }
}
~~~

Applications should add **a secure catch-all chain** for routes outside `/api/invoices/**` if present, with proper matcher ordering and policies for BFF/session routes. `STATELESS` does not automatically enforce scopes/audience; `authenticated()` only requires a valid `Authentication`. Specific checks are enforced by `JwtDecoder` validators and method guards.

### Decoder with explicit issuer, timestamp, and audience validation

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtIssuerValidator;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
class InvoiceJwtTrustConfiguration {
    private static final String ISSUER =
        "https://auth.example.test";
    private static final String JWKS =
        "https://auth.example.test/oauth2/jwks";

    @Bean
    JwtDecoder invoiceJwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(JWKS)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience() != null &&
            jwt.getAudience().contains("invoice-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Unexpected access-token audience",
                    null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                new JwtIssuerValidator(ISSUER),
                new JwtTimestampValidator(Duration.ofSeconds(10)),
                audience));
        return decoder;
    }
}
~~~

**Scope:** The example uses `RS256` and `10s` skew as an **illustrative policy**, not mandatory parameters. In production, also check token purpose/type (`at+jwt` per RFC 9068 where applicable), `iat`/max lifetime per profile, DPoP/mTLS sender binding, and revocation policies. When calling `setJwtValidator`, preserve **all required validators** because it can replace the default chain.

### Opaque tokens must also be verified

If the AS issues **opaque reference tokens**, Spring can use `oauth2ResourceServer(rs -> rs.opaqueToken(...))` and `OpaqueTokenIntrospector`. Verify `active=true` (JSON Boolean), AS endpoint/TLS/RS credentials, and `iss`, `aud`, `exp`, `scope` metadata per contract.

**Never switch from `JwtDecoder` to introspection based on dots in a caller-sent token**; the route/issuer/resource profile must be chosen from trusted configuration. An introspection result of `active=false` must never build an `Authentication` with scopes.

### Guards must still check the verified token's scope

When `scope=invoice:read` is verified, Spring typically produces `GrantedAuthority("SCOPE_invoice:read")`. However:

- `scope=invoice:read-all` is not equivalent to `invoice:read`.
- `hasRole("invoice:read")` checks the `ROLE_` namespace by default, **not** `hasAuthority("SCOPE_invoice:read")`.
- Self-declared `scope` from request bodies/headers **must never be used**.
- An ID token can also be a signed JWT, yet **must not be accepted as an access token** at an RS.
- Scope and audience do not automatically grant permissions on individual invoices or tenants.

## 8. Safe policy beans: identity from token, object ID from method argument

**A readable and testable design** keeps SpEL expressions short and delegates complex logic to a Java policy service:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_invoice:read') and " +
    "@invoiceGuard.canRead(authentication, #invoiceId)")
public InvoiceDto getInvoice(@P("invoiceId") String invoiceId) {
    return invoiceRepository.getInvoiceForAuthorizedCaller(invoiceId);
}
~~~

An `invoiceGuard` example for a **JWT user-delegated route** appears below. For opaque tokens or M2M, use a different identity adapter/policy per contract rather than casting every `Authentication` to `JwtAuthenticationToken`.

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

interface InvoiceAccessRepository {
    boolean userCanRead(
        String invoiceId, String issuer,
        String tenantId, String subject);
}

@Component("invoiceGuard")
public final class InvoiceGuard {
    private static final String ISSUER =
        "https://auth.example.test";

    private final InvoiceAccessRepository accessRepository;

    public InvoiceGuard(InvoiceAccessRepository accessRepository) {
        this.accessRepository = accessRepository;
    }

    public boolean canRead(
            Authentication authentication, String invoiceId) {
        if (!(authentication instanceof JwtAuthenticationToken jwtAuth)
            || !authentication.isAuthenticated()) {
            return false;
        }

        if (invoiceId == null || invoiceId.isBlank() ||
            invoiceId.length() > 80) {
            return false;
        }

        Jwt jwt = jwtAuth.getToken();

        // JwtAuth comes solely from a trusted decoder/provider.
        String issuer = jwt.getIssuer() == null
            ? null : jwt.getIssuer().toString();
        String subject = jwt.getSubject();
        String tenantId = jwt.getClaimAsString("tenant_id");

        if (!ISSUER.equals(issuer) ||
            subject == null || subject.isBlank() ||
            tenantId == null || tenantId.isBlank()) {
            return false;
        }

        // DB query must constrain by issuer/tenant/subject.
        // Never use String concatenation to build SQL.
        return accessRepository.userCanRead(
            invoiceId, issuer, tenantId, subject);
    }
}
~~~

**Assumptions of the example that must be reviewed:** the AS issues tokens containing `tenant_id` trusted by the RS under the token profile; the actor is an end-user rather than client credentials; `jwt.getSubject()` identifies a user within that issuer; the repository enforces real permissions; method security is enabled and calls go through the proxy.

### Repository checking all conditions

**Parameterized** JPQL example when the model explicitly stores issuer/subject/tenant:

~~~java
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

interface InvoiceReadPolicyRepository {

    @Query("""
        select case when count(i) > 0 then true else false end
        from InvoiceEntity i
        where i.id = :invoiceId
          and i.issuer = :issuer
          and i.tenantId = :tenantId
          and i.ownerSubject = :subject
          and i.deleted = false
        """)
    boolean existsOwnedInvoice(
        @Param("invoiceId") String invoiceId,
        @Param("issuer") String issuer,
        @Param("tenantId") String tenantId,
        @Param("subject") String subject);
}
~~~

`InvoiceEntity`, fields, and repository interfaces are **illustrative models**; real products may use memberships/ACLs rather than ownership alone. Query parameters are **values**; never concatenate `invoiceId` or `tenantId` into JPQL/SQL.

### Avoiding TOCTOU between guard and data access

If `canRead(...)` runs one query and the method body loads the object with `findById(invoiceId)` lacking tenant/owner constraints, a concurrent permission change or mapping bug can introduce a **time-of-check to time-of-use** flaw.

**Prefer ensuring that the data read or update query inside the method body also carries authorization predicates**:

~~~text
Pre-authorization:
  canRead(verified actor, invoiceId) == true

Business read:
  SELECT invoice
  WHERE id=:invoiceId
    AND tenant_id=:trustedTenant
    AND owner/ACL condition satisfied

Business write:
  update state atomically under tenant/ACL/version constraints;
  re-check high-risk permissions at commit when required.
~~~

For payment/admin actions, authorization often requires transaction binding, step-up checks, idempotency, optimistic locking, or database constraints—not just a service pre-check.

## 9. DTOs, paths, and headers: structured input is still untrusted

A DTO deserialized by Jackson into a Java object is still **attacker-chosen values**:

~~~java
public record ApproveInvoiceRequest(
    String invoiceId,
    long amountMinorUnits,
    String beneficiaryAccountId,
    String tenantId,
    boolean adminApproved  // User-controlled; NEVER an authority.
) {}
~~~

Do not use:

~~~java
// WRONG: a Boolean from the body is not a permission.
@PreAuthorize("#request.adminApproved")
public void approve(ApproveInvoiceRequest request) { /* ... */ }
~~~

An attacker can simply send `"adminApproved": true`. Spring SpEL reads the property and receives a Boolean, yet **the source of that Boolean is the request body**, not a trusted approval act.

### Recommended expression

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_invoice:approve') and " +
    "@invoiceGuard.canApprove(authentication, #request)")
public ApprovalResult approve(
        @P("request") ApproveInvoiceRequest request) {
    return invoiceApprovalService.approve(request);
}
~~~

`canApprove` must check:

- Caller comes from a verified **access token** with the right issuer/audience/grant/client.
- Subject/tenant membership per **trusted identity**, never trusting `request.tenantId()` as membership proof.
- Invoice belongs to a tenant/resource the actor may access; subject holds approval rights.
- Amount/beneficiary in the **request** match policy, limits, and actual transaction state.
- For sensitive actions, **step-up/recent authentication** and transaction-specific approval when required.
- Retries/duplicate requests are handled via idempotency/business state.

### Bean Validation differs from authorization

~~~java
public record InvoiceIdInput(
    @jakarta.validation.constraints.NotBlank
    @jakarta.validation.constraints.Size(max = 80)
    String invoiceId
) {}
~~~

`@NotBlank`/`@Size` validate input shape; **they do not mean the invoice ID belongs to the caller**. A syntactically valid ID can still belong to another tenant.

### Do not treat path tenant as a trusted tenant

~~~text
GET /tenants/org-B/invoices/INV-99
  pathTenant = org-B         (caller-selected)
  tokenTenant = org-A       (verified but check entitlement)
  invoiceTenant = org-B

Incorrect:
  if pathTenant == invoiceTenant: allow

Correct:
  verify caller membership/entitlement in pathTenant,
  then query object under that tenant and scope.
~~~

If a token permits multiple tenants, use a **trusted membership/authorization store** to verify the selected tenant rather than merely matching a string claim against the path. Avoid trusting `X-Tenant-ID` from a gateway unless the gateway strips/overwrites caller headers and uses authenticated transport.

## 10. SpEL with `#variable` and bean methods: keep expressions short

A complex expression:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_invoice:read') and " +
    "authentication.name == #request.userId and " +
    "#request.amount < 1000000 and " +
    "#request.tenantId == principal.claims['tenant_id']")
public void doSomething(ApproveInvoiceRequest request) { /* ... */ }
~~~

carries several risks:

1. `authentication.name` may be a **client ID or sub depending on converter**, not necessarily an end-user.
2. `#request.userId`, `amount`, and `tenantId` are all caller-controlled; comparing two values does not confer permission.
3. `principal.claims` does not exist on every principal type (JWT/opaque/session differ).
4. Business logic stuffed into SpEL is hard to test/trace and prone to null/type-coercion bugs.
5. Amounts/times/ACLs can change during processing.

**A more reviewable approach:**

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_invoice:approve') and " +
    "@invoiceGuard.canApprove(authentication, #request)")
public ApprovalResult approve(@P("request") ApproveInvoiceRequest request) {
    return approvalService.applyWithBusinessConstraints(request);
}
~~~

For sensitive conditions, the policy bean can return a **deny-by-default Boolean** or a typed authorization decision with internal reason codes, auditing, and metrics. Never leak account/tenant existence details to callers in error messages.

### Do not rely on implicit coercion

~~~text
token scope = "invoice:read"
request.amount = "1000000"  (String)

SpEL expression:
  #request.amount < 2000000

Problem:
  implicit type conversion or evaluation error may depend on type/
  binding configuration, not a reviewed financial policy.
~~~

Prefer typed `long`/`BigDecimal` with currency/minor-unit checks; never use arithmetic or string comparisons in expressions as a substitute for domain validation.

### Explicit null checks

~~~java
@PreAuthorize(
    "#invoiceId != null and " +
    "hasAuthority('SCOPE_invoice:read') and " +
    "@invoiceGuard.canRead(authentication, #invoiceId)")
public InvoiceDto getInvoice(@P("invoiceId") String invoiceId) {
    // ...
}
~~~

**SpEL supports short-circuit Boolean operators**, yet preventing an expression from crashing when `#invoiceId=null` is not enough: `invoiceGuard` should still **deny on null/blank IDs itself**, because it might be invoked elsewhere. Never write policies that fail open when data is missing or expression evaluation errors.

### Should regexes be used directly in SpEL?

SpEL supports pattern matching, yet if inputs are long and a regex exhibits catastrophic backtracking, evaluation can become a CPU DoS. For IDs/tokens/scopes, shape validation belongs in Java code with **length limits, allowlisted formats, and bounded work**; SpEL should focus on policy orchestration.

## 11. `@PostAuthorize`: when authorization data exists only after loading the result

Sometimes owner/tenant is known only after querying:

~~~java
@PostAuthorize(
    "returnObject != null and " +
    "@invoiceGuard.canRead(authentication, returnObject.id)")
public InvoiceDto getInvoice(String invoiceId) {
    return invoiceRepository.findById(invoiceId);
}
~~~

`returnObject` is the method's **actual return value**, unlike `#invoiceId` which is an argument. `@PostAuthorize` checks **after the method has run** but before the proxy returns the result to the caller when interception is active.

### Benefits

- Can inspect object attributes known only after loading.
- Useful for certain **read-only** paths or legacy code that cannot query ownership before loading.
- Can pass `returnObject` together with `authentication` to a policy bean rather than comparing arbitrary properties directly.

### Important limitations

| Situation | Risk |
|---|---|
| Method already wrote to the database | Post-method denial **is not guaranteed to roll back side effects** if transaction boundaries mismatch |
| Method sent email/payment/webhook | Cannot "recall side effects" simply because `@PostAuthorize` denied |
| Method cached data before post-check | Cache may contain unauthorized data |
| Method returns a lazy JPA entity | Property access may trigger lazy loading/errors/N+1 depending on transaction |
| Method returns null | Expressions without null guards may error or fail unclearly |
| Method returns object with nested tenant | Reading the wrong property or trusting unverified inputs risks object leaks |

**Do not use `@PostAuthorize` as the sole protection for commands with side effects.** For writes, prefer **`@PreAuthorize` + domain authorization + transaction constraints**.

### If using `@PostAuthorize` for reads

A safer policy structure example:

~~~java
@PostAuthorize(
    "returnObject != null and " +
    "@invoiceGuard.canViewReturned(authentication, returnObject)")
public InvoiceDto findInvoice(@P("invoiceId") String invoiceId) {
    return invoiceRepository.findInvoiceProjection(invoiceId);
}
~~~

The policy bean reads the **trusted principal** and typed projection, verifying issuer/subject/tenant/object. Queries should still filter by tenant/owner at the DB so sensitive data is not loaded excessively into service caches or logs.

## 12. `@PreFilter` and `@PostFilter` do not replace row-level authorization

Spring method security provides filter annotations to **filter collections**. They can be useful in certain cases, but are easily confused with query-level security.

### Pre-filtering an input list

~~~java
@PreFilter(
    value = "@invoiceGuard.canRead(authentication, filterObject)",
    filterTarget = "invoiceIds")
public java.util.List<InvoiceDto> getInvoices(
        @P("invoiceIds") java.util.List<String> invoiceIds) {
    return invoiceRepository.findVisibleInvoices(invoiceIds);
}
~~~

`filterObject` refers to **each element** of the collection argument being filtered. If a user passes a list of IDs and holds permission for only some of them, the list may be filtered before entering the method body.

**Risks:**

- If the business endpoint requires **all-or-nothing**, silently stripping invalid IDs can mask errors or produce misleading reports. In that case, **denying the entire request** is more accurate.
- Filtering can issue **many DB checks** (N+1), causing high overhead on long lists.
- Behavior with immutable collections, arrays, Maps, Streams, and proxy versions may differ; test with the exact input types.
- The method still needs tenant/owner-scoped queries when reading data, not just pre-filtering.

### Post-filtering results

~~~java
@PostFilter("@invoiceGuard.canViewReturned(authentication, filterObject)")
public java.util.List<InvoiceDto> listInvoices() {
    return invoiceRepository.loadCandidateInvoices();
}
~~~

`filterObject` refers to **each returned item**. However:

- `loadCandidateInvoices()` may already have **read excessive sensitive data** into database/application memory.
- Pagination, sorting, counts, and cursors break if filtered after fetching.
- Applying to unsupported result types can cause errors or skip the guard.
- N+1 authorization checks can slow the API or leak timing information.
- With Spring Data `Page<Invoice>`, **do not assume `@PostFilter` filters a Page properly while preserving pagination**; push ACLs into the **repository query**.

### Query-level authorization is preferred when possible

~~~text
Safer list query:
  SELECT invoice
  FROM invoices
  WHERE tenant_id = :trustedTenant
    AND (owner_subject = :verifiedSub
         OR EXISTS authorized_delegation(...))
  ORDER BY created_at DESC
  LIMIT :pageSize OFFSET :offset

Benefits:
  - only authorized rows enter application
  - correct pagination/count semantics
  - fewer authorization checks
  - less risk of side-channel/cache leakage
~~~

**Filter annotations are useful utilities, not the default data-authorization design for every collection result.**

## 13. Proxy/AOP and self-invocation: annotations may not run

With **proxy-based method security**, Spring wraps calls going through the proxy with a security interceptor. If a method in the same class calls another method via `this`, the internal call typically **bypasses the proxy**, so `@PreAuthorize` on the target method may not apply.

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;

@Service
public class InvoiceApprovalService {

    public void processBatch(java.util.List<String> invoiceIds) {
        for (String id : invoiceIds) {
            this.approveOne(id);  // Self-invocation, can bypass AOP.
        }
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_invoice:approve') and " +
        "@invoiceGuard.canApproveId(authentication, #invoiceId)")
    public void approveOne(@P("invoiceId") String invoiceId) {
        // Never assume this annotation always runs via this.approveOne(...).
        performBusinessApproval(invoiceId);
    }
}
~~~

**This is an anti-pattern example**, with `performBusinessApproval` as a business placeholder. If the batch endpoint lacks equivalent authorization, it can bypass the guard.

### Architectural fix

Move the protected method into a **separate Spring bean** and invoke it via the injected bean:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;

@Service
public class SecuredInvoiceApproval {

    @PreAuthorize(
        "hasAuthority('SCOPE_invoice:approve') and " +
        "@invoiceGuard.canApproveId(authentication, #invoiceId)")
    public void approveOne(@P("invoiceId") String invoiceId) {
        // Business-layer authorization must still be enforced
        // inside the transaction, even after the method guard passes.
        writeAuthorizedApproval(invoiceId);
    }
}

@Service
public class InvoiceApprovalBatch {
    private final SecuredInvoiceApproval secured;

    public InvoiceApprovalBatch(SecuredInvoiceApproval secured) {
        this.secured = secured;
    }

    public void processBatch(java.util.List<String> invoiceIds) {
        for (String id : invoiceIds) {
            secured.approveOne(id);  // Passes through injected proxy.
        }
    }
}
~~~

`writeAuthorizedApproval` and supporting beans are placeholders. In production, ensure the **batch actor has a valid authentication context**, each operation enforces appropriate permissions, and database writes are constrained.

### Easily overlooked cases

| Case | What to check |
|---|---|
| Calling `this.securedMethod()` in the same class | Proxy-based interception may be bypassed |
| `private` method or method uninterceptable by proxy mode | Annotation may not be applied |
| `final` method or `final` class under class-based proxies | May fail to generate interception depending on proxy mode |
| Annotation on interface/superclass | Verify inheritance/override rules, JDK/CGLIB proxy mode, and Spring version |
| Test calls bean directly while production calls internally | Need integration tests matching real call paths |
| Using AspectJ weaving instead of proxies | Different semantics; must configure and test the real mode |
| Protected method called in constructor/initializer | May execute before proxies/filters are ready |

Do not guess that an annotation "looks right": write **unauthorized-caller tests** for **every entry path** (controller, batch, scheduler, message consumer) and assert zero DB/external side effects.

## 14. Threads, async, schedulers, and reactive SecurityContext

`SecurityContextHolder` typically stores `SecurityContext` using a strategy suited to the execution flow. With **Servlet MVC**, the default strategy is tied to the request thread; if work shifts to another thread, never assume `Authentication` automatically follows.

### Async boundary

~~~java
@PreAuthorize("hasAuthority('SCOPE_invoice:export')")
public void scheduleExport(String invoiceId) {
    exportExecutor.submit(() -> {
        // Do not assume the HTTP request's SecurityContext
        // will be present on this async thread.
        exportFile(invoiceId);
    });
}
~~~

The pre-submit method guard checks the initial request, yet work executing later may need to:

- Re-check **issuer, subject/client, tenant, resource, and export permission** at execution time if policy requires.
- Carry a verified **trusted, minimal actor context** rather than passing raw Bearer tokens into message queues/logs.
- Or use an appropriate `DelegatingSecurityContext...` propagation mechanism if needed, with proper lifecycle/cancellation and without extending authentication past `exp`.
- When a scheduler/service account performs work, define an explicit **workload identity** rather than spoofing a user ID from a message body.
- Bound job authorization TTLs and handle revocation/account disablement before committing.

**Do not use `MODE_INHERITABLETHREADLOCAL` or a global shared SecurityContext as a blanket workaround**: thread pools reuse threads, risking cross-request identity leaks if contexts are not carefully managed.

### Reactive differs from Servlet

With **Spring WebFlux**, SecurityContext is typically bound to the **Reactor Context**, unlike Servlet's thread-local strategy. Reactive method security has its own requirements and can use `@EnableReactiveMethodSecurity` with supported reactive publisher return types.

**Do not copy a Servlet `SecurityContextHolder.getContext()` example into a reactive pipeline and treat it as a reliable authority source.** Documentation and integration tests must match the exact execution model.

### Background jobs without a user token

If a job obtains an access token via `client_credentials`:

~~~text
Actor = client/workload identity
Scope = batch:export
No delegated end-user subject by default.
~~~

Never synthesize `Authentication(name="user:an")` while a job runs just to pass a user-only guard. If the business flow requires delegated processing, use a **signed/authorized work request** or a grant model with appropriate TTL, audience, and revocation.

## 15. Permissions at check time vs. write time: TOCTOU, transactions, and side effects

A method:

~~~java
@PreAuthorize("@invoiceGuard.canApproveId(authentication, #invoiceId)")
public void approveInvoice(@P("invoiceId") String invoiceId) {
    paymentGateway.sendApproval(invoiceId);
    repository.markApproved(invoiceId);
}
~~~

has potential pitfalls even when `@PreAuthorize` runs:

1. Permissions may be revoked **after the check** and before the side effect.
2. Invoice status/amount/beneficiary may change mid-flight.
3. The external API already received the request when the DB transaction fails; DB rollback does not undo external calls.
4. The caller can retry and execute the action twice without idempotency.
5. If `@PreAuthorize` checks only scope without checking owner/tenant, a valid token can still approve a resource not belonging to the caller.

### Protecting at the transaction boundary

~~~text
PRE-CONDITIONS (trusted):
  token valid + correct issuer/aud/type
  required SCOPE_invoice:approve
  actor matches tenant/approval policy

ATOMIC DATABASE WRITE:
  UPDATE invoice
  SET state = APPROVED, version = version + 1
  WHERE id = :invoiceId
    AND tenant_id = :trustedTenant
    AND status = PENDING
    AND version = :expectedVersion
    AND actor has approval entitlement

EXTERNAL SIDE EFFECT:
  Prefer outbox/event state machine + idempotency key,
  not uncontrolled call before transaction commit.
~~~

### Parameterized JPA query for write authorization

~~~java
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

interface InvoiceApprovalRepository {
    @Modifying
    @Query("""
        update InvoiceEntity i
        set i.status = 'APPROVED',
            i.version = i.version + 1
        where i.id = :invoiceId
          and i.tenantId = :tenant
          and i.status = 'PENDING'
          and i.version = :expectedVersion
        """)
    int approvePendingInvoice(
        @Param("invoiceId") String invoiceId,
        @Param("tenant") String trustedTenant,
        @Param("expectedVersion") long expectedVersion);
}
~~~

This query illustrates **state/version/tenant constraints**, but **does not by itself prove the actor holds entitlement**. Verify the actor via policy/ACL within the transaction or add matching predicates/transaction controls. Success occurs when **affected rows = 1**; otherwise handle conflict/denial. Never concatenate raw `invoiceId`/`tenant` into JPQL.

### `@Transactional` and `@PreAuthorize` advisor ordering

In Spring, multiple advisors/interceptors have specific ordering. Never assume by default that `@PreAuthorize` always executes inside or outside the database transaction as desired. Verify configured ordering/transaction settings; test side effects and rollbacks explicitly.

**Most importantly:** If `@PostAuthorize` denies after the method already called an external payment provider, **denial will not undo the transaction**. Authorization for impactful actions must happen **before** side effects, and data mutations must carry invariant constraints.

## 16. Error semantics: fail-closed SpEL and distinguishing `401`/`403`

A request can fail at multiple layers:

| Scenario | Detecting layer | Appropriate handling |
|---|---|---|
| Missing access token | Resource Server authentication | `401 Unauthorized`, Bearer challenge |
| JWT bad signature/wrong issuer/expired | `JwtDecoder` | `401 invalid_token` |
| Opaque introspection `active=false` | `OpaqueTokenIntrospector` | `401 invalid_token` |
| Valid Bearer token lacking `SCOPE_invoice:read` | Method/route authorization | `403 insufficient_scope` where appropriate |
| Token has scope, but non-owner | `invoiceGuard`/service policy | `403` or `404` per privacy policy |
| `#invoiceId` unbound/SpEL null error/missing method | Method security evaluation | **Block execution**, alert on misconfiguration; HTTP code per exception mapping |
| AS introspection timeout/503 | Token validation infrastructure | Fail closed, typically return appropriate service error, never fabricate a principal |
| Policy DB unreachable | Business authorization | Fail closed, never treat DB error as "owner=true" |
| Rate limit / dependency overload | Infrastructure | Retry/backoff per policy, never bypass guards |

### Do not fail open when an expression errors

~~~java
// Do NOT do this:
boolean allowed;
try {
    allowed = evaluateSecuritySpel();
} catch (Exception e) {
    allowed = true;  // DANGEROUS
}
~~~

If the method security evaluator encounters a parse error, type mismatch, bean lookup failure, or permission service timeout, the result **must never default to allow**. Error handling must separate **authorization failures** from **operational errors**, and never expose internal messages (bean names, queries, token claims) to clients.

### `hasAuthority` returning false is not parser injection

`hasAuthority("SCOPE_invoice:write")` returning false for a token having only `SCOPE_invoice:read` is the **correct decision**, not a bug where "SpEL parsed the wrong value." Never open `permitAll()` to silence 403s before checking:

1. Did the AS issue the write scope to the token?
2. Did the JWT/opaque converter read `scope`/`scp` and apply the `SCOPE_` prefix properly?
3. Are audience and token type correct?
4. Does the route/method guard intentionally require a higher permission?
5. Does the actor hold domain permission on the object?

### Error responses must not be an oracle

Do not return responses such as:

~~~text
Invoice INV-99 exists and belongs to organization payroll-prod.
Your JWT token had scope invoice:read but lacks ROLE_GLOBAL_ADMIN.
SpEL bean invoiceGuard failed to load internal SQL table ...
~~~

Such details can leak data existence, tenant identities, and internal architecture. Callers need an appropriate error code; sensitive diagnostics belong in authorized, token-redacted audit logs.

## 17. Performance and observability: avoid thousands of unguarded policy bean calls

Simple SpEL evaluation is rarely the bottleneck; the risk lies in **policy methods calling the DB or remote authorization services** on every evaluation:

~~~text
@PreAuthorize("@invoiceGuard.canRead(authentication, #invoiceId)")
     |
     +-- SELECT canRead from database

@PostFilter("@invoiceGuard.canRead(authentication, filterObject.id)")
     |
     +-- 1 DB query PER RESULT ITEM (N+1 risk)
~~~

### Safe performance strategies

| Technique | Benefit | Security guardrail |
|---|---|---|
| **Query-level tenant/owner filter** | DB returns only permitted rows, avoids N+1 | Predicate must use trusted actor/tenant |
| **Batch ACL check** | Reduces DB round trips | Never reuse object A's decision for object B |
| **Policy caching** | Lowers latency | Key by issuer/actor/tenant/object/action/version with proper TTL and invalidation |
| **Index tenant/owner/status** | Fast permission queries | Does not replace authorization checks |
| **Cap list/filter input size** | Mitigates DoS when users send thousands of IDs | Enforce at ingress/service; never silently skip authorization |
| **Circuit breaker on policy service** | Keeps dependencies stable | When no trusted decision is available, **deny/fail closed** |
| **Early route scope check** | Rejects missing-scope requests before DB lookup | Method/data object guards must still check |
| **Transactional authorization** | Reduces pre-write races | Atomic state/tenant/ACL constraints, external idempotency |

### Useful metrics

~~~text
method_authorization_decision_total{policy="invoice.read",result="deny"}
method_authorization_duration_seconds{policy="invoice.read"}
method_security_expression_error_total{policy="invoice.read"}
method_security_missing_context_total{entry="async-export"}
object_authorization_denied_total{resource="invoice"}
scope_authority_missing_total{scope="invoice:read"}
authorization_policy_db_latency_seconds{policy="invoice.read"}
method_guard_bypass_test_fail_total{path="batch-approval"}
~~~

These are **illustrative metric names**, not built into Spring by default. Use bounded-cardinality labels; **never attach raw tokens, `jti`, invoiceId, subject, email, arbitrary tenantId, or SpEL strings from requests** to metric labels.

### Logging

Audit logs may record **decision code, route, policy version, correlation ID, trusted issuer alias**, and a permitted pseudonymous actor identifier. Never log raw `Authorization`, refresh tokens, client secrets, full JWT payloads, or query contents containing PII.

If investigating token theft/replay, maintain a **separate security audit** with access controls, retention, and redaction. Logging "to debug the converter" can turn logs into a place where attackers steal Bearer tokens.

## 18. Test matrix for SpEL and user data

Illustrative setup:

~~~text
Authorization Server: https://auth.example.test
Invoice Resource Server: aud=invoice-api
Expected user-delegated JWT: iss trusted, RS256, not expired
GET /api/invoices/{id}: requires SCOPE_invoice:read
POST /api/invoices/{id}/approve: requires SCOPE_invoice:approve

Trusted actor:
  issuer=https://auth.example.test
  sub=user:an
  tenant_id=org-A
  scope=invoice:read invoice:approve

Objects:
  INV-42: org-A, owner=user:an, status=PENDING
  INV-99: org-B, owner=user:binh, status=PENDING

Method security:
  @EnableMethodSecurity active
  @PreAuthorize(expression is developer-controlled)
  @invoiceGuard checks trusted actor and DB constraints
~~~

| Test case | Input / condition | Expected outcome |
|---|---|---|
| **Valid JWT + right object** | `sub=An`, `SCOPE_invoice:read`, ID `INV-42` | Allow read if all other policies pass |
| **Valid JWT + wrong object** | `sub=An`, ID `INV-99` owned by Bình | Deny; do not leak other tenant's data |
| **Read scope only calling approve** | JWT missing `SCOPE_invoice:approve` | 403 before side effects |
| **Scope substring** | `invoice:read-all` while guard requires `invoice:read` | Do not treat as equivalent |
| **Scope wrong namespace** | Has `ROLE_invoice:read` while guard requires `SCOPE_invoice:read` | Deny; fix mapping, never `permitAll` |
| **JWT invalid signature** | Attacker alters `scope=invoice:approve` | 401 before method guard runs |
| **JWT `alg=none`** | No trusted signature | Reject |
| **JWT wrong issuer** | Token from attacker issuer | Reject before authority mapping |
| **JWT wrong audience** | Token `aud=payroll-api` | Reject before method |
| **Expired JWT** | `now>=exp`, per clock-skew policy | Reject |
| **JWT future `nbf`** | Before not-before time | Reject |
| **ID token as access token** | OP ID token for RP `invoice-web` | Reject by token purpose/audience |
| **Refresh token sent to Invoice RS** | Token not of access-token class | Reject |
| **Opaque introspection inactive** | `active=false` | Do not create Authentication with scopes |
| **Opaque introspection 401** | Invalid RS credentials | Fail closed, alert; create no authorities |
| **Opaque introspection timeout** | No authoritative response | Fail closed, never allow due to AS outage |
| **Opaque wrong audience** | `active=true` yet `aud=payroll-api` | Reject |
| **Missing `@EnableMethodSecurity`** | Annotation present yet interceptor inactive | Integration test FAILS; do not assume annotation is active |
| **Proxy self-invocation** | `this.approveOne()` | Test detects bypass path; fix architecture |
| **Private protected method** | Annotation on unintercepted method | Test fails or configuration disallows |
| **Final method in unsupported proxy mode** | Method invoked outside interceptor | Test fails; fix proxy/design |
| **Batch entry path** | Job invokes service bypassing controller | Must still enforce workload/actor authorization |
| **Async context absent** | `@Async`/executor lacking valid SecurityContext | Fail closed; never spoof admin principal |
| **Scheduler without user identity** | Job runs under service account | Workload policy; never assign fake user |
| **`#invoiceId` binds properly** | With `@P("invoiceId")` | Policy receives exact argument value |
| **`#invoiceId` unbound** | Missing metadata, expression gets null/error | Deny; regression test catches flaw |
| **`invoiceId=null`** | API/method receives null | Guard denies; no wildcard query |
| **`invoiceId=""`** | Blank ID | Deny |
| **Oversized ID** | User sends megabyte-long string | Input length validation, bounded resources |
| **Cross-tenant ID** | Path `/org-B/...`, org-A token | Deny unless verified entitlement |
| **ID looks like SpEL** | User passes string with operators/quotes | Remains an argument value; never parsed as expression |
| **Role from body** | `{"role":"ADMIN"}` | Never produces `ROLE_ADMIN` |
| **Scope from header** | `X-Scope: invoice:approve` | Never produces `SCOPE_invoice:approve` |
| **Tenant from header** | `X-Tenant-ID: org-B` | Never trusted as membership proof |
| **Approval Boolean from DTO** | `adminApproved=true` | Never treated as privileged approval |
| **String price/amount** | `"1000000"` instead of long/BigDecimal | Validate typed schema; no implicit auth coercion |
| **Malicious nested DTO** | Input object with unexpected fields | Reject/ignore per binding policy; grants no permissions |
| **User-provided SpEL rule** | `policy` from request passed to `parseExpression` | Never evaluate in privileged context |
| **User-edited DB policy** | Rule string in DB editable by tenant admin | Never use unrestricted SpEL; require safe DSL/admin trust review |
| **SpEL expression parse error** | Broken bean/method reference | Fail closed, alert configuration |
| **Null expression result** | Guard returns null / no valid Boolean | Never treat as allow |
| **Bean method throws** | Policy DB fails | Fail closed, execute no side effects |
| **Bean name collision** | App has wrong/overridden `invoiceGuard` bean | Startup/integration test verifies exact bean/policy |
| **Principal name is client ID** | `authentication.name=invoice-web` | Never treat as user:an for owner ACL |
| **Multi-issuer same sub** | AS-A sub=123, AS-B sub=123 | Separate identities by issuer/tenant |
| **Client credentials on user route** | Service has read scope but no user-sub | Deny per user-delegated policy |
| **Delegated user route valid grant** | Verified user sub/tenant | May proceed to object ACL check |
| **`@PostAuthorize` null return** | Method returns null | Fail closed / explicit not-found handling |
| **`@PostAuthorize` after write** | Method mutated DB before denial | Security design FAILS; use pre-authorization/atomic constraints |
| **`@PostFilter` large record sets** | Query loads entire org then filters | Performance & privacy test FAILS; use query-level tenant filter |
| **`@PreFilter` silent drop** | Request approves 10 IDs, 3 filtered out | Under all-or-nothing requirement, deny whole request |
| **Immutable collection** | `List.of(...)` input passed through prefilter | Test framework behavior; avoid unsupported mutation |
| **Cross-tenant list** | Query 100 records across org-A/B | Only authorized records loaded/returned per policy |
| **Time-of-check/use race** | Ownership changes between guard and query | Atomic/constrained DB operation blocks |
| **Stale JWT scope** | Admin just revoked approve, old JWT still valid | Revocation/dynamic policy per security SLO |
| **Stale authorization cache** | Policy cache still allows after ACL change | Proper invalidation/TTL/decision policy |
| **Missing DPoP proof** | Sender-bound token without proof | Reject before method |
| **mTLS cert mismatch** | Token bound to cert A, request presents cert B | Reject |
| **Bearer token replay** | Attacker holds unexpired token | Threat test demonstrates need for sender binding/revocation/TTL |
| **Cookie JWT CSRF** | Cross-site unsafe POST with auth cookie | CSRF guard at cookie boundary blocks |
| **Method 403 yet DB modified** | Controller/service wrote before guard or async side effect | Test FAILS: require zero side effects |
| **Method 403 yet webhook sent** | External effect ran before check | Test FAILS: redesign transaction/outbox |
| **Error message leaks owner** | Denial returns actual owner of invoice | Security privacy test FAILS |
| **Raw token in logs** | Full `Authentication`/`Authorization` logged | Redaction test FAILS |
| **`@WithMockUser` replacing real JWT test** | Fake ROLE_ADMIN → method passes | Does not prove JWT issuer/audience/signature verification |
| **MockMvc `jwt()` succeeds** | Spring Security Test injects mock authentication | Proves test authorization mapping only, not end-to-end crypto |

### Testing the layers properly

~~~text
Unit:
  InvoiceGuard.canRead(...) with verified actor fixtures
  + null/tenant/owner/ID schema cases.

Method security:
  @EnableMethodSecurity, real proxied Spring bean,
  missing scope -> deny BEFORE method body side effect.

Web:
  MockMvc jwt() helper for authority rules,
  with explicit warning that decoder is bypassed.

JWT integration:
  signed test JWS, trusted test JWKS,
  expected iss/aud/exp/type and correct method guard.

Opaque integration:
  test AS introspection endpoint, active=true/false,
  RS credentials, schema, audience, expiry and outage.

Data:
  DB rows across tenants and owners;
  wrong-tenant requests cause zero unauthorized reads/writes.

Async / batch:
  actor context and revocation/expiry policy,
  no internal-call bypass, no unaudited service-admin fallback.
~~~

**Important point:** A **SpEL unit test** can check expression parsing and Boolean logic, yet **does not prove JWT cryptography or HTTP security is enabled properly**. Conversely, a token signature test does not prove `invoiceGuard`'s owner/tenant policy.

## 19. Reusable Java/Spring Security tests

### With Spring Security Test: testing method authorization

A test framework can use `@WithMockUser` to create a mock security context:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.security.test.context.support.WithMockUser;

// Example in a Spring Boot integration test with a proxied Spring bean:
@Test
@WithMockUser(
    username = "user:an",
    authorities = {"SCOPE_invoice:read"})
void methodScopeIsPresent() {
    // Test can verify a simple hasAuthority expression.
    // If InvoiceGuard specifically requires JwtAuthenticationToken,
    // this mock Authentication is NOT sufficient for canRead().
}
~~~

**Distinctions:**

- `@WithMockUser(authorities="SCOPE_invoice:read")` creates mock authorities to test the method guard, without **JWT signature/AS trust**.
- `@WithMockUser(roles="ADMIN")` typically creates `ROLE_ADMIN`, not `SCOPE_invoice:read`.
- If the guard requires `JwtAuthenticationToken`, use the **matching authentication type/test helper** or a verified JWT fixture per your test pipeline; never weaken production guards to accept any mock principal.

### MockMvc with JWT authorities

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Inside a test method with mockMvc injected.
mockMvc.perform(
    get("/api/invoices/INV-42")
        .with(jwt().jwt(jwt -> jwt
            .subject("user:an")
            .claim("tenant_id", "org-A")
            .claim("iss", "https://auth.example.test")
            .claim("aud", java.util.List.of("invoice-api")))
            .authorities(
                new org.springframework.security.core.authority.SimpleGrantedAuthority(
                    "SCOPE_invoice:read"))))
    .andExpect(status().isOk());
~~~

A `200` result requires fixture `INV-42` to actually belong to that user/tenant and appropriate mock repository/DB setup. **Spring Security Test's `jwt()` constructs a test Authentication without verifying a JWT signature via `JwtDecoder`.** Therefore, add separate integration tests using **JWS signed by a test AS** and trusted JWKS to verify the security trust chain.

### Test preventing self-invocation with side-effect spies

~~~java
// Pseudocode test assertions:
given authenticated caller WITHOUT SCOPE_invoice:approve
when invoke public batch entrypoint that leads to approveOne(...)
then:
  access is denied by an enforced policy
  invoiceRepository.approve(...) called zero times
  paymentGateway.send(...) called zero times
~~~

The test must invoke the **production-like bean/path**, not merely use reflection to call the annotated method in isolation. If the test catches a bypass, fix `this.approveOne()` or move protection into a domain service that cannot be bypassed.

### Test ensuring user expressions are never executed

~~~text
Given:
  request invoiceId = a string with quotes, parentheses,
  expression-like characters, and unusual Unicode.

When:
  @PreAuthorize("@invoiceGuard.canRead(authentication, #invoiceId)")

Then:
  InvoiceGuard receives the SAME string as data,
  validates length/format, and returns false if invalid.
  No SpelExpressionParser evaluates that string as code.
~~~

No dangerous payloads are needed in the lesson. The test goal is to ensure **data remains data** and policies never parse or compile an attacker-controlled string as SpEL.

## 20. Practical scenario: Invoice approval and request data

A system has:

~~~text
AS issuer: https://auth.example.test
Invoice RS audience: invoice-api

User An:
  iss=https://auth.example.test
  sub=user:an
  tenant_id=org-A
  scope=invoice:read invoice:approve

User Bình:
  iss=https://auth.example.test
  sub=user:binh
  tenant_id=org-B
  scope=invoice:read

Invoice INV-42:
  tenant=org-A
  owner=user:an
  status=PENDING
  amount=1,200,000 VND

Invoice INV-99:
  tenant=org-B
  owner=user:binh
  status=PENDING

API:
  POST /api/invoices/{invoiceId}/approve
  BODY: { "tenantId": "...", "adminApproved": true, ... }
~~~

**Requirement:** Only actors with the `invoice:approve` scope, tenant/object permissions, and matching approval policy may transition invoice state. Callers are allowed to **select invoiceId and provide a body**, but **must never self-assert permissions**.

### Insecure design

~~~java
@PreAuthorize("#request.adminApproved")
public void approve(ApproveInvoiceRequest request) {
    repository.markApproved(request.invoiceId());
}
~~~

An attacker simply sends `adminApproved=true`. Everything inside `#request` is user-controlled; a field named "adminApproved" does not become a trusted privilege simply because SpEL reads it.

### Layered design

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_invoice:approve') and " +
    "@invoiceGuard.canApprove(authentication, #invoiceId, #request)")
public ApprovalResult approve(
        @P("invoiceId") String invoiceId,
        @P("request") ApproveInvoiceRequest request) {

    // Service/DB must still enforce transaction-safe
    // tenant, state, amount, beneficiary and idempotency constraints.
    return approvalService.approveUnderPolicy(invoiceId, request);
}
~~~

`canApprove` must use the **trusted actor** and **resource state**. `request.tenantId()` can be used as the selected tenant **after verifying the actor has membership/entitlement**; it can never serve directly as proof. `request.adminApproved` is ignored as an authority.

### 15 practice questions

**Q1. Is `#invoiceId` coming from the URL treated as self-executing SpEL code?**

**No**, when bound as an argument variable of **a static SpEL expression**. It is a value passed to the guard. Risk arises if a developer **concatenates/re-parses that string as an expression or SQL**.

**Q2. Why is `@PreAuthorize("#request.adminApproved")` dangerous?**

That Boolean can be sent by the caller. SpEL checks **untrusted data** rather than checking approval from a trusted authorization system.

**Q3. If a token has `scope=invoice:approve` and `aud=payroll-api`, is the annotation scope check enough?**

**No.** The Resource Server must reject wrong-audience tokens **before** mapping authorities and invoking methods.

**Q4. With Bình's token, can sending `tenantId=org-A` in the body approve INV-42?**

**No.** A tenant selector in the body does not prove Bình is a member or delegate in org-A. The guard/service must check issuer/subject/membership/object policy.

**Q5. Why is `hasAuthority("SCOPE_invoice:approve")` insufficient for tenant B's INV-99?**

It only proves the AS granted the token the "approve" operation under the contract; it does not prove the actor has permission **on INV-99**.

**Q6. If `@EnableMethodSecurity` is omitted, do annotations still take effect?**

Do not assume an interceptor is active. Enable the proper mechanism and write negative integration tests lacking scope to prove the method does not run.

**Q7. If `processBatch()` calls `this.approveOne()`, does `@PreAuthorize` run?**

**Possibly not** in proxy-based mode because self-invocation bypasses the proxy. Extract a separate bean / call properly through the proxy and keep guards at domain boundaries.

**Q8. If `@PostAuthorize` denies after the method already called a payment provider, do side effects automatically roll back?**

**Not guaranteed.** External side effects do not undo themselves. For commands/financial operations, authorize before execution and use transactional/outbox/idempotency policies.

**Q9. Is `@PostFilter` suitable for filtering a Page containing thousands of invoices across all tenants?**

**Not a good default.** Data may already be loaded into memory, pagination/counts break, plus N+1 ACL checks and privacy risks. Filter tenant/owner inside the DB query.

**Q10. When Spring reports `#invoiceId` is null despite an ID in the HTTP path, what should you do?**

Check `@P("invoiceId")`/`-parameters` binding, proxy/interface metadata, and tests; **never** let policies fail open when IDs are null.

**Q11. If an AS-issued access token is stolen, does `@PreAuthorize` stop the attacker?**

Not necessarily. An attacker holding a valid **Bearer token** can carry the same scopes. You need TTLs, revocation, DPoP/mTLS sender binding, and API/domain abuse controls per threat model.

**Q12. If a SpEL rule is read from a user-editable configuration box, what must be done?**

Never execute it in a privileged `EvaluationContext`. Use fixed policies or a constrained DSL and control configuration source, permissions, auditing, validation, and sandboxing.

**Q13. Is `authentication.name` always the end-user subject?**

**No.** Converters may use `sub`/`client_id` or principals depending on JWT/opaque/session. With multiple issuers, subjects typically need issuer/tenant scoping.

**Q14. If the policy DB is temporarily down, may approvals be allowed to preserve availability?**

**No.** Without a trustworthy authorization decision, deny/fail closed and report appropriate operational errors.

**Q15. When can `@PostAuthorize` be considered?**

When checking attributes of a **read-only result** after loading, with no side effects prior to denial, and after verifying performance/DB privacy. For writes, prefer pre-authorization and atomic domain constraints.

## 21. Production checklist: SpEL and user data

### A. Trust sources of SpEL and inputs

1. **Expressions are trusted code:** Are `@PreAuthorize`/`@PostAuthorize` developer/security-reviewed logic, never receiving SpEL programs from requests?
2. **Untrusted input is values only:** Are path/query/body/headers bound via `#parameter` or typed methods, never concatenated into SpEL strings to parse?
3. **No privileged `parseExpression` on attacker inputs:** Are `BeanResolver`/`TypeLocator`/uncontrolled method invocations withheld from user-authored expressions?
4. **Dynamic policies have a trust model:** If policies come from DB/config, are edit permissions, versioning, review, DSL limits, and evaluator capabilities controlled?
5. **No roles/scopes from body:** Are `request.isAdmin`, `request.role`, `X-Scope` prevented from becoming `GrantedAuthority`?
6. **Proper method argument binding:** Are `@P("invoiceId")` or `-parameters` tested; does missing `#param` fail to become wildcard/allow?
7. **Input shape validation:** Are null/blank/length/format, type coercion, and regex complexity validated with Java/Bean Validation?
8. **No double-parsing data:** Do policy beans avoid taking ID/JSON/filter strings and re-parsing them into concatenated SpEL, SQL, or JPQL?
9. **Fail closed on SpEL errors:** Do nulls, bean lookup/type mismatches, timeouts, or evaluation exceptions deny the operation?
10. **No SpEL replacing domain logic:** Are complex conditions moved into typed policy beans with reviewed inputs/outputs?

### B. Token security and principal

11. **JWT/opaque tokens verified:** Are AS issuer/JWKS or introspection endpoints trusted rather than Base64-decoding and self-granting authorities?
12. **Exact issuer:** Is `iss` allowlisted rather than auto-fetching token-supplied issuer/JWKS?
13. **Audience/resource binding:** Does `aud` include the exact RS; does a matching scope fail to rescue a wrong-audience token?
14. **Token type:** Are OAuth access tokens kept distinct from OIDC ID tokens and refresh tokens?
15. **Lifetime:** Are `exp`/`nbf`/`iat` and clock skew properly configured, rejecting expired tokens?
16. **Standard scope mapping:** Are `scope`/`scp` mapped to `SCOPE_*` per contract without substring matching or confusing with `ROLE_*`?
17. **Grant/user/workload semantics:** Do `client_credentials` avoid fabricating an end-user; is `authentication.name` not assumed to be a user across all token profiles?
18. **Multi-issuer identity:** Are subjects bound to issuer/tenant so AS-A `sub=123` is never confused with AS-B `sub=123`?
19. **Sender-binding and replay:** Are DPoP/mTLS proofs verified when required by profile, preventing sender-constrained tokens from running as plain Bearer tokens?
20. **Revocation/state:** Offline JWTs do not automatically reflect newly revoked scopes; do TTLs/denylists/introspection/dynamic ACLs meet SLOs?

### C. Method security, AOP, and business authorization

21. **`@EnableMethodSecurity` active:** Do startup/integration tests confirm annotations are actually enforced?
22. **Method intercepted:** Are guards never placed solely on unproxied private/final/self-invoked methods?
23. **Called via trusted beans:** Do internal batch/scheduler/controller paths all pass through appropriate security/domain guards?
24. **No permission logic outside trust boundary:** Do guards run before side effects; can unauthenticated callers reach privileged services?
25. **Scope AND object policy:** Is `hasAuthority('SCOPE_invoice:read')` paired with permissions on invoice ID/owner/tenant?
26. **Object ID is a selector:** Are path IDs checked against database ownership/ACL rather than treated as proof of permission?
27. **Tenant header/body is a selector:** Do memberships/entitlements come from a trusted identity/authorization store?
28. **Parameterized repository queries:** No SQL/JPQL injection; do queries constrain issuer/tenant/owner/permission within the same data operation?
29. **Transaction-safe writes:** Are version/state/owner/tenant checked at the write boundary, handling TOCTOU and concurrency?
30. **No `@PostAuthorize` after side effects:** For payments/emails/webhooks, post-method denial cannot roll back?
31. **Filters do not leak data:** Do `@PreFilter`/`@PostFilter` account for N+1/pagination/immutable collections/size limits, preferring query-level ACLs?
32. **Safe async context:** Is SecurityContext never lost/mixed across threads; do schedulers have workload identities and expiry/revocation policies?
33. **Correct reactive execution model:** Does WebFlux/Reactor avoid copying Servlet thread-local assumptions?
34. **Method+HTTP guards coordinated:** Are private APIs protected across `SecurityFilterChain`/method/domain layers with default deny and clear matcher ordering?
35. **CSRF aligned with credential transport:** Do BFF/session-cookie routes have CSRF protection rather than disabling it globally because downstream uses JWTs?

### D. Testing, operations, and monitoring

36. **Unit policy tests:** Null/blank/wrong tenant/wrong subject/wrong scope, and expression-like inputs remain mere data?
37. **Method proxy integration tests:** Cover self-invocation, batch entry points, private/final limits, and `@EnableMethodSecurity`?
38. **Crypto integration tests:** Signed test JWTs with AS/JWKS verifying issuer/audience/type/expiry, not just `@WithMockUser` or `jwt()`?
39. **Opaque integration tests:** `active=false`, AS auth failures, missing claims, timeouts, and cache/revocation semantics tested?
40. **No-side-effect assertions:** Denied requests perform zero DB writes, zero webhooks/payments, and spawn zero async jobs?
41. **Identity/tenant privacy:** Never disclose owner/tenant of denied records; clear 403/404 policy?
42. **Metrics do not leak credentials:** Never log raw tokens, `jti`, CSRF/refresh tokens, client secrets, or full SpEL evaluation contexts?
43. **Bounded performance:** Do guard DB/remote calls have timeouts, batching, and limits; no N+1 when filtering very large lists?
44. **Proper authorization cache lifecycle:** Keys by verified issuer/subject/tenant/object/action/policy version, TTL, and invalidation after ACL changes?
45. **Incident runbook:** Procedures for token theft, revocation propagation, authorization policy outage, route bypass, proxy self-invocation, and owner/tenant leaks?

**In summary:** Spring Security SpEL is a **policy expression language**; user data may only serve as **values to inspect**, never as SpEL code executing in a privileged context. `@PreAuthorize` needs both **trusted scopes from a verified access token** and **permissions on the specific object**; `@PostAuthorize`/`@PostFilter` should be used only after understanding side effects, latency, and data leakage. Proxies/AOP, async contexts, transaction boundaries, and row-level data access are where a seemingly valid expression can still **fail to protect an API** if the architecture is not tested.

## 22. Glossary, standards, and references

### Glossary

| Term | Meaning in this lesson |
|---|---|
| **SpEL** | Spring Expression Language, language for evaluating policy expressions |
| **Method security** | Enforcing authentication/authorization on intercepted Java method calls |
| **`@PreAuthorize`** | Evaluates condition before executing the method |
| **`@PostAuthorize`** | Evaluates condition using `returnObject` after the method returns a result |
| **`@PreFilter`/`@PostFilter`** | Filters method argument/result collection elements using an expression |
| **`#invoiceId`** | Method argument variable, which may hold attacker-controlled data |
| **`@invoiceGuard`** | Spring bean referenced by an expression to call a typed policy |
| **`Authentication`/`principal`** | Authentication outcome inside SecurityContext |
| **`GrantedAuthority`** | Specific permission such as `SCOPE_invoice:read` attached to Authentication by Spring |
| **BOLA/IDOR** | Unauthorized object access due to missing owner/tenant/resource checks |
| **TOCTOU** | Time-of-check to time-of-use: permissions or state changing between check and execution |
| **Fail closed** | Do not execute operations when no trustworthy authorization decision is available |
| **AOP/proxy interception** | Mechanism intercepting method calls to enforce security annotations |

### Standards and technical sources

- **Spring Security Reference — Method Security:** `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, `@PreFilter`, `@PostFilter`, proxies/AOP, method expressions, and parameter names.
- **Spring Security Reference — Authorization Architecture:** `Authentication`, `GrantedAuthority`, `AuthorizationManager`, and how Spring applies authorization decisions to requests/methods.
- **Spring Security Reference — OAuth 2.0 Resource Server JWT:** `JwtDecoder`, `NimbusJwtDecoder`, `JwtAuthenticationConverter`, scope/authority mapping, and issuer/audience validators.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Token:** `OpaqueTokenIntrospector`, `active`, and authorities from introspection.
- **Spring Framework Reference — Spring Expression Language (SpEL):** expression parsing/evaluation, variables, method/property access, `StandardEvaluationContext`, and `SimpleEvaluationContext`.
- **Spring Security Reference — Testing Method Security / Testing Servlet Security:** `@WithMockUser`, `MockMvc`, `jwt()`, method-security integration tests, and mock limitations.
- **Spring Framework Reference — AOP/Proxying Mechanisms:** proxy boundaries, self-invocation, proxy modes, and method interception.
- **Spring Framework Reference — Transaction Management:** transaction boundaries, advisor ordering, rollback, and data consistency.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** AS/Client/RS roles, access tokens, `scope`, and grant semantics.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer credentials, `401 invalid_token`, `403 insufficient_scope`, and token theft/replay.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access token type, issuer, audience, scope, and validation requirements.
- **RFC 7519 — JSON Web Token (JWT):** `iss`/`sub`/`aud`/`exp`/`nbf`/`iat` and NumericDate.
- **RFC 7515 — JSON Web Signature (JWS)** and **RFC 7517 — JSON Web Key (JWK):** trusted signing-key verification, JOSE headers, and JWKS.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, scopes/claims, endpoint authorization, and cache considerations.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant revocation and propagation to RS.
- **RFC 8725 — JSON Web Token Best Current Practices:** token purpose/algorithm confusion, issuer/audience isolation, and JWT security.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token theft/replay, audience restriction, and refresh security.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** binding access tokens to the exact Resource Server.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens, `cnf.jkt`, proof `jti`/`iat`/`ath`/`htm`/`htu`.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** `cnf.x5t#S256` and certificate binding.
- **OpenID Connect Core 1.0:** ID tokens intended for Relying Parties and authentication events; never substitute for OAuth access tokens at an RS.
- **OWASP Authorization Cheat Sheet:** deny by default, least privilege, authorization tests, object-level permissions, and service boundaries.
- **OWASP API Security Top 10:** Broken Object Level Authorization, Broken Function Level Authorization, missing access controls, and sensitive operations.
- **OWASP Injection Prevention Cheat Sheet:** parameterized data access; never turn untrusted input into executable expressions/queries.
- **OWASP OAuth 2.0 Cheat Sheet:** issuer/audience/scope trust, bearer token handling, revocation, and sender constraints.
