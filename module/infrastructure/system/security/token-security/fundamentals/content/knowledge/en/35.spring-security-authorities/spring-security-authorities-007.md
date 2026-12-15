# Claim Mapping in Spring Security Authorities

## 1. What Is Claim Mapping and Why Does It Matter?

In OAuth 2.0/OIDC systems, the **authorization server (AS)** issues **access tokens** and the **resource server (RS)** decides whether an API call is permitted. With Spring Security, authorization decisions usually rely on **`GrantedAuthority`** instances inside the authenticated **`Authentication`** object.

**Claim mapping** is the process of translating information issued by the AS in a token or trusted metadata — such as **scope**, **scp**, **roles**, or **permissions** — into a set of **`GrantedAuthority`** objects that Spring Security can evaluate in rules like:

~~~java
.hasAuthority("SCOPE_orders.read")
.hasAuthority("PERM_orders.approve")
.hasRole("ADMIN")
~~~

For example, the AS issues an access token with the claim:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders.read orders.write",
  "exp": 1795403600
}
~~~

Once the token is **validly authenticated**, Spring Security can map:

~~~text
JWT scope claim: "orders.read orders.write"
                |
                v
GrantedAuthority:
  SCOPE_orders.read
  SCOPE_orders.write
~~~

Crucial point: **a string named role or scope inside a JWT does not automatically become a valid permission**. Before mapping, the token must pass checks for **signature or introspection**, **issuer**, **audience**, **expiration**, **token type**, and protocol rules. After mapping, the API must still verify **permissions on the specific resource**.

This lesson focuses on Spring Security authorities for **resource servers**, specifically **`JwtGrantedAuthoritiesConverter`**, **`JwtAuthenticationConverter`**, custom claims, and opaque tokens. The final section distinguishes this claim mapping from authority mapping in **`oauth2Login`/OIDC login**.

### 1.1. Claim, Scope, Role, Permission, and Authority

| Concept | Meaning | Example |
|---|---|---|
| **Claim** | Attribute provided by a token or authentication source | iss, sub, aud, scope, roles |
| **Scope** | Scope granted by the AS to a client during authorization | orders.read |
| **Role** | Group of responsibilities/functions per app or org policy | ADMIN, SUPPORT |
| **Permission** | Specific operational right on a resource type or action | orders.approve |
| **GrantedAuthority** | Authority string placed in `Authentication` by Spring Security | SCOPE_orders.read, ROLE_ADMIN |
| **Business authorization** | Decision whether a principal is allowed access to a specific record | User A may only read A's orders |

A **scope** is not inherently a **role**; a **role** does not inherently permit every business action. They must be mapped according to a predefined policy, never by arbitrarily concatenating strings from every claim.

## 2. Where Claim Mapping Sits in Spring Security Resource Server

For a Spring Security Servlet application handling Bearer access tokens:

~~~mermaid
flowchart TD
    A[HTTP Authorization: Bearer access_token] --> B[BearerTokenAuthenticationFilter]
    B --> C[AuthenticationManager]
    C --> D[JwtAuthenticationProvider]
    D --> E[JwtDecoder verifies JWT]
    E --> F{iss, aud, signature, exp, and policy valid?}
    F -- No --> X[401 / invalid_token]
    F -- Yes --> G[JwtAuthenticationConverter]
    G --> H[JwtGrantedAuthoritiesConverter / Custom mapper]
    H --> I[JwtAuthenticationToken with GrantedAuthority]
    I --> J[SecurityContext]
    J --> K[AuthorizationFilter / Method Security]
    K --> L{Authorized?}
    L -- No --> Y[403 / insufficient_scope or denied]
    L -- Yes --> M[Controller + business permission checks]
~~~

Exact paths may vary across versions and filter chain configurations; the diagram emphasizes **verifying credentials first, mapping permissions second**.

Common classes:

| Component | Responsibility |
|---|---|
| **BearerTokenAuthenticationFilter** | Extracts bearer token from request and initiates authentication |
| **JwtDecoder** | Verifies signature, claims, and configured validators per policy |
| **JwtAuthenticationProvider** | Produces `Authentication` result using decoder and converter |
| **JwtAuthenticationConverter** | Converts verified `Jwt` into `JwtAuthenticationToken` |
| **JwtGrantedAuthoritiesConverter** | Builds `GrantedAuthority` instances from `scope`/`scp` or configured claim |
| **JwtAuthenticationToken** | Holds `Jwt` principal, authorities, and principal name |
| **AuthorizationFilter / @PreAuthorize** | Reads authorities to make access decisions |
| **OpaqueTokenIntrospector** | Fetches opaque token state/claims from trusted AS, with customizable mapping |

### 2.1. Authentication Differs from Authorization

- **Authentication:** Is the token valid, issued by a trusted issuer, intended for this API, and unexpired?
- **Claim mapping:** Translates verified metadata into authorities understood by Spring Security.
- **Authorization:** Are authorities sufficient for the method/route, and is the user authorized for the actual data object?

A JWT with scope **orders.read** yet **aud=billing-api** must be rejected by the `orders-api` RS; do not map scopes first and treat it as valid. A JWT with valid `aud` and scope accessing someone else's order must also be rejected by business authorization.

## 3. How Does Spring Security Map Scopes by Default?

When using JWT Resource Server, **`JwtGrantedAuthoritiesConverter`** typically recognizes **`scope`** or **`scp`** claims as supported by Spring Security. For string scopes, it splits values and prepends the **SCOPE_** prefix.

### 3.1. Scope as a Space-Separated String

~~~json
{
  "sub": "user-42",
  "scope": "orders.read orders.write"
}
~~~

Result:

~~~text
SCOPE_orders.read
SCOPE_orders.write
~~~

A matching rule:

~~~java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
~~~

**Do not write `hasAuthority("orders.read")`** when the converter prepends `SCOPE_`. Authority names must match actual mapping output.

### 3.2. `scp` as a List

Some ASes use an **`scp`** claim containing a list:

~~~json
{
  "sub": "user-42",
  "scp": ["orders.read", "orders.write"]
}
~~~

Under common configuration, Spring Security converts this into the same **`SCOPE_orders.read`** and **`SCOPE_orders.write`** authorities.

**Do not assume every issuer uses the same claim name and data type**. Another AS might use string `scope`, array `scp`, object `permissions`, or namespaced custom claims. Confirm the issuer's claim contract and configure the converter explicitly.

### 3.3. What If the Token Has No `scope`/`scp`?

Under default configuration, missing matching scope claims typically results in **no scope-mapped authorities**. The token may still authenticate if cryptographically valid with required claims; afterwards, endpoints requiring **SCOPE_orders.read** will deny due to missing permissions.

This is **fail-closed behavior for scope authorization**, not a reason to assign default permissions such as `ROLE_USER`, `ROLE_ADMIN`, or `ALL`.

### 3.4. Issuer-Granted Scope Does Not Mean the User Owns All Resources

The AS grants scopes to the client/authorization context. The resource server must still know the **subject**, tenant, target object, and related policies. Authorization:

~~~text
Has SCOPE_orders.read
    +
Order belongs to permitted tenant
    +
User or client is permitted to read specific orderId
    =
Allow reading order
~~~

Checking authorities solely at the route layer leaves **BOLA/IDOR** vulnerabilities if the business service fails to check resource ownership.

## 4. Distinguishing `hasAuthority`, `hasRole`, and Prefixes

Spring Security evaluates **`GrantedAuthority`** by exact string values. Prefixing affects how rules are checked:

| Expression | Authority value typically required by rule |
|---|---|
| **hasAuthority("SCOPE_orders.read")** | SCOPE_orders.read |
| **hasAuthority("PERM_orders.approve")** | PERM_orders.approve |
| **hasAuthority("ROLE_ADMIN")** | ROLE_ADMIN |
| **hasRole("ADMIN")** | ROLE_ADMIN (under default role prefix) |
| **hasRole("ROLE_ADMIN")** | Avoid this form when `hasRole` prepends the prefix automatically |
| **hasAnyAuthority("SCOPE_a", "SCOPE_b")** | At least one exact authority match |

Note: the role prefix can be customized in some setups; the table above describes common behavior with default **`ROLE_`**. If the system changes the default role prefix, update both rules and converters consistently.

Example:

~~~text
Actual GrantedAuthority:
  SCOPE_orders.read

Rule:
  hasRole("orders.read")

Result:
  No match, because the rule typically looks for ROLE_orders.read.
~~~

Never convert all scopes to **`ROLE_`** just to use `hasRole`; that risks conflating application roles with OAuth permissions delegated to a client.

## 5. Customizing Claim and Prefix with `JwtGrantedAuthoritiesConverter`

### 5.1. Reading a Custom Claim

Suppose a trusted AS issues tokens with a **`permissions`** claim:

~~~json
{
  "iss": "https://identity.example.test",
  "aud": ["orders-api"],
  "sub": "user-42",
  "permissions": ["orders.read", "orders.approve"]
}
~~~

You can configure a converter to read only `permissions` and apply a custom prefix:

~~~java
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

JwtGrantedAuthoritiesConverter permissionsConverter =
    new JwtGrantedAuthoritiesConverter();

permissionsConverter.setAuthoritiesClaimName("permissions");
permissionsConverter.setAuthorityPrefix("PERM_");
~~~

Expected output:

~~~text
PERM_orders.read
PERM_orders.approve
~~~

Note that configuring **a single `JwtGrantedAuthoritiesConverter`** for `permissions` **replaces the claim source read by that converter**, rather than automatically merging with default scopes. If the app needs **both scopes and permissions**, design a composite converter explicitly.

In Spring Security versions offering a setter to configure how string authority claims are split, you can customize the delimiter. However, a **string array** claim structure is usually less ambiguous than an arbitrary delimited string. Verify the exact API of your version.

### 5.2. Applying `JwtAuthenticationConverter` in `SecurityFilterChain`

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {

    @Bean
    JwtAuthenticationConverter jwtAuthenticationConverter() {
        JwtGrantedAuthoritiesConverter permissions =
            new JwtGrantedAuthoritiesConverter();

        permissions.setAuthoritiesClaimName("permissions");
        permissions.setAuthorityPrefix("PERM_");

        JwtAuthenticationConverter converter =
            new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(permissions);
        return converter;
    }

    @Bean
    SecurityFilterChain apiChain(
            HttpSecurity http,
            JwtAuthenticationConverter jwtConverter
    ) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders/approve/**")
                    .hasAuthority("PERM_orders.approve")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(jwt -> jwt.jwtAuthenticationConverter(jwtConverter))
            );

        return http.build();
    }
}
~~~

This snippet highlights only claim mapping. A complete application must also configure **`JwtDecoder`, issuer/audience validators, HTTPS, CSRF/session policies, and coverage across `SecurityFilterChain`s**. The example does not implicitly guarantee those parts are properly set up.

### 5.3. Claim Source Rules Must Be Clear

Before using any claim to grant permissions, determine:

1. Which **trusted AS or identity authority** created that claim, and under what policy?
2. Is it a permission for the **current resource server** or another application?
3. Is the valid data type a string, list, or map?
4. Are values within an **allowlist** accepted by the API?
5. Can **users edit** the claim themselves in their profile?
6. When issuer/tenant changes, does the claim's interpretation change?

A claim named **`roles`** that users can edit on a profile page **is not a trustworthy authorization source**. Specify claim provenance clearly before using it to grant permissions.

## 6. Merging Scope and Permission with a Controlled Converter

Many APIs need simultaneously:

- Scope delegated by the AS to the client, e.g., **orders.read**.
- Application permission, e.g., **orders.approve**, issued solely from a trusted source.

Java configuration illustrating both namespaces:

~~~java
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Set;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

public class AuthorityMappingFactory {

    public static JwtAuthenticationConverter converter() {
        JwtGrantedAuthoritiesConverter scopes =
            new JwtGrantedAuthoritiesConverter();

        Set<String> allowedPermissions =
            Set.of("orders.read", "orders.approve", "orders.cancel");

        Converter<Jwt, Collection<GrantedAuthority>> mapping = jwt -> {
            Set<GrantedAuthority> result =
                new LinkedHashSet<>(scopes.convert(jwt));

            // Defense in depth: converter does not replace JwtDecoder validators.
            if (!"https://identity.example.test"
                    .equals(jwt.getClaimAsString("iss"))
                    || !jwt.getAudience().contains("orders-api")) {
                return result;
            }

            Object raw = jwt.getClaims().get("permissions");
            if (raw instanceof Collection<?> permissions) {
                for (Object value : permissions) {
                    if (value instanceof String permission
                            && allowedPermissions.contains(permission)) {
                        result.add(new SimpleGrantedAuthority(
                            "PERM_" + permission
                        ));
                    }
                }
            }
            return result;
        };

        JwtAuthenticationConverter converter =
            new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(mapping);
        return converter;
    }
}
~~~

This snippet uses Java syntax supporting pattern matching for `instanceof`; choose a compatible Java version. Returning **default scope permissions** when a permission claim is invalid is possible, though **`JwtDecoder` must reject wrong-issuer/audience tokens before the converter runs**. The check inside the converter is *defense in depth*, **not the token verification mechanism**.

If application policy requires the `permissions` claim to **always conform to schema**, reject the token in a validator or authentication layer per contract rather than silently ignoring malformed values. The example chooses not to grant **PERM_** on malformed values to prevent privilege escalation during mapping.

### 6.1. Why Check Data Types?

A token may contain:

~~~json
{
  "permissions": [
    "orders.approve",
    123,
    {"name": "ADMIN"}
  ]
}
~~~

A mapper should never call **`toString()`** on arbitrary elements and treat the result as an authority. Only **predefined String values** should grant permissions, and claims with unusual structure should be checked against a dedicated schema.

### 6.2. Avoiding Dropped Scopes with Custom Mapping

If you replace the default converter with one that reads only `permissions`, endpoints expecting **SCOPE_orders.read** may return 403 even when the JWT carries the scope. This is not necessarily a token error; **the converter may have dropped the default scope source**. Resolve this by merging both sources in a composite converter as shown, or designing rules around one standardized namespace.

### 6.3. Permissions Must Not Be Granted from Request Parameters

Request:

~~~http
GET /api/orders/42?role=ADMIN HTTP/1.1
Authorization: Bearer <ACCESS_TOKEN>
~~~

The parameter **role=ADMIN** is caller-controlled input and must not become a `GrantedAuthority`. Similarly, `X-Role`, `X-Tenant`, or JSON body fields are not permission sources absent an explicit, tightly controlled authentication boundary.

## 7. Mapping Roles from Nested Claims

Some identity providers issue roles inside structured claims instead of scopes. Illustrative example:

~~~json
{
  "iss": "https://identity.example.test/tenant-a",
  "aud": ["orders-api"],
  "sub": "user-42",
  "realm_access": {
    "roles": ["offline_access", "viewer"]
  },
  "resource_access": {
    "orders-api": {
      "roles": ["viewer", "operator"]
    },
    "billing-api": {
      "roles": ["billing-admin"]
    }
  }
}
~~~

Names like **realm_access/resource_access** illustrate structures found in systems such as Keycloak; **these are not mandatory claims across all JWT/OAuth tokens**.

If `orders-api` should accept only roles under **resource_access.orders-api.roles**, reading roles across all applications can grant wrong privileges. In particular, **billing-admin** must never become administrative rights in Orders.

### 7.1. Application-Scoped Inspection Pseudocode

~~~text
jwt = JWT already verified for issuer, audience, timestamps, type

resourceAccess = jwt.claim("resource_access")
appRoles = resourceAccess["orders-api"]["roles"]

for role in appRoles:
    if role is string and in allowlist {"viewer", "operator"}:
        grant "ROLE_ORDERS_" + uppercase(role)

Result:
    ROLE_ORDERS_VIEWER
    ROLE_ORDERS_OPERATOR
~~~

Validate types at **every nested level** of the object and define clear behavior when claims are missing. Never read roles from **billing-api**, never prefix every realm role with `ROLE_`, and never turn arbitrary strings into **ROLE_ADMIN**.

### 7.2. Resource/Tenant Authorization

Even when a token holds **ROLE_ORDERS_OPERATOR**, a request to modify an order belonging to another tenant must still be denied by business policy. Enforce:

~~~text
Valid issuer
  + Valid audience
  + ROLE_ORDERS_OPERATOR granted from trusted source
  + User authorized for specific tenant/order
  = Allow operation per policy
~~~

Never treat a global role as cross-tenant permission unless policy explicitly intends it.

## 8. Principal Claim Name and Authorities Are Separate Concerns

Beyond converting claims to authorities, **`JwtAuthenticationConverter`** can select a claim to serve as the principal name.

Example:

~~~java
JwtAuthenticationConverter converter =
    new JwtAuthenticationConverter();

converter.setPrincipalClaimName("sub");
~~~

By default **`sub`** is used. You may switch to another claim if the system has an explicit identity contract, such as a stable account ID. However:

- **preferred_username** and email can change, collide across issuers, or be user-controlled.
- **sub** is typically unique only **within the scope of an issuer**, not across the entire Internet.
- **Principal name does not automatically create `GrantedAuthority`**. A principal name containing `admin` does not mean the principal holds `ROLE_ADMIN`.
- With multiple issuers, map durable identities by the **`(iss, sub)`** pair or a trusted internal ID after verification rather than `sub` alone.

Changing the principal claim name to make logs readable **does not replace** an identity and authorization model.

## 9. Verifying the JWT Before Applying Claim Mapping

**Claim mapping is not JWT validation.** A developer can write a strict converter yet still introduce a critical vulnerability if the decoder accepts tokens with the wrong issuer, audience, or token type.

Recommended order:

1. Resolve the **trusted issuer** configuration and allowed key/algorithm set.
2. Verify the token signature and **iss** against the configured issuer.
3. Validate **exp, nbf**, bounded clock skew, profile requirements, and token type.
4. Verify **aud** contains the current resource server.
5. If sender-constrained, verify key/certificate proof-of-possession per DPoP/mTLS via dedicated components.
6. Only once the token is accepted, translate trusted claims into **`GrantedAuthority`**.
7. Finally enforce route, method, and **business authorization**.

~~~mermaid
flowchart TD
    A[Receive access token] --> B[Decoder checks signature, issuer, exp, nbf]
    B --> C{Valid?}
    C -- No --> X[401]
    C -- Yes --> D[Audience, token type, binding if needed]
    D --> E{Right API and token type?}
    E -- No --> X
    E -- Yes --> F[Claim mapping per issuer/tenant policy]
    F --> G[Authentication with GrantedAuthority]
    G --> H[HTTP / Method authorization]
    H --> I{Sufficient permissions?}
    I -- No --> Y[403]
    I -- Yes --> J[Per-object business authorization]
~~~

### 9.1. Configuring an Audience Validator

In Spring Security, **`issuer-uri`** typically helps construct the decoder and verify the issuer where supported. However, **application-specific audience** should not be assumed to be verified automatically in every setup. Declare a decoder with a dedicated validator:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://identity.example.test";
    String jwksUri = "https://identity.example.test/oauth2/jwks";

    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withJwkSetUri(jwksUri).build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience().contains("orders-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token", "Audience is not accepted", null
                )
            );

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            issuerAndTime, audience
        )
    );
    return decoder;
}
~~~

This is a minimal example. Add **signing algorithm policy, token type, mandatory claims, and tenant or client binding** as required by your system. Never fetch JWKS URLs dynamically from unverified **`iss, jku, x5u`** fields; use only the JWKS URI of allowed issuers.

### 9.2. Why Not Use an ID Token as an Authority Source for APIs?

An **OIDC ID token** attests authentication event details to a client and normally carries **`aud` equal to `client_id`**, not the API. If an API checks only the JWT signature and maps a `roles` claim from an ID token to `ROLE_ADMIN`, it creates **token confusion**: a login token gets used as an API token.

Resource servers should accept only **valid access tokens** targeted to their own audience and enforce token-profile/type checks. Even if an ID token contains a `roles` claim, that **never justifies** submitting it to an API as an access token.

## 10. Claim Mapping with Opaque Tokens and Introspection

With **opaque access tokens**, the resource server does not decode JWTs directly. Instead, an **`OpaqueTokenIntrospector`** queries the AS via a trusted endpoint to learn whether the token is **`active`** and obtain returned attributes. The provider uses the principal/authorities to build **`BearerTokenAuthentication`**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Authorization: Bearer OPAQUE
    RS->>AS: Introspection over trusted channel
    AS-->>RS: active, scope, sub, metadata if any
    RS->>RS: Accept per AS/resource policy
    RS->>RS: Map attributes to authorities
    RS->>RS: Route and object authorization
    RS-->>C: Result
~~~

Claim mapping for opaque tokens follows the same rule as JWTs: **use only metadata supplied by a trusted AS**, verify the right resource/audience, and never trust arbitrary claim structures. **`active=true`** alone is insufficient to grant broad permissions.

### 10.1. Customizing `OpaqueTokenIntrospector`

One extension approach wraps a configured **delegate introspector** that authenticates to the AS, then adds allowed authorities. Java-like pseudocode:

~~~java
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Set;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class PermissionMappingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    public PermissionMappingIntrospector(
            OpaqueTokenIntrospector delegate
    ) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate already validated introspection response from trusted AS.
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);

        Set<GrantedAuthority> authorities =
            new LinkedHashSet<>(principal.getAuthorities());

        // Enforce resource/issuer policy externally
        // if the AS does not return matching metadata.
        Object raw = principal.getAttribute("permissions");

        if (raw instanceof Collection<?> permissions) {
            for (Object item : permissions) {
                if ("orders.approve".equals(item)) {
                    authorities.add(
                        new SimpleGrantedAuthority(
                            "PERM_orders.approve"
                        )
                    );
                }
            }
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            principal.getName(),
            principal.getAttributes(),
            authorities
        );
    }
}
~~~

**Do not copy this snippet into production without AS/issuer selection and audience enforcement.** The wrapper only maps **metadata already accepted by the delegate**; it does not prove the introspection endpoint is right, enforce HTTPS on behalf of the delegate, or check token types automatically.

If the introspection payload lacks the `permissions` claim, do not grant `PERM_orders.approve`. If data policy requires that claim, fail per policy rather than assigning permissions automatically.

### 10.2. Avoiding Permission Leaks Through Introspection Caches

If caching introspection results or principals/authorities, the cache key must include the **trusted AS and an appropriate token digest/identifier**, along with relevant distinguishing context. Never use a global cache where two identical token strings from different ASes return the first AS's permissions for the second AS.

Cache TTL also affects **revocation**: if a token is revoked at the AS yet an old `active` response and authorities remain cached, the RS may continue accepting it until cache expiry.

## 11. `oauth2Login`/OIDC Authorities Differ from Resource Server

Spring Security supports two easily confused modes:

1. **OAuth2 Resource Server:** API receives an **access token** in the `Authorization` header; verifies JWT/opaque tokens and creates `Authentication` to protect APIs.
2. **OAuth2 Login/OpenID Connect Login:** web app redirects users to an IdP and creates a **local login session** after the callback; authorities can involve **`OAuth2UserAuthority`**, **`OidcUserAuthority`**, UserInfo data, and **`GrantedAuthoritiesMapper`** or a custom user service.

Both flows can coexist inside one application yet do not share claim semantics automatically.

| Case | Input Data | Common Extension Points |
|---|---|---|
| JWT Resource Server | Verified JWT access token | JwtGrantedAuthoritiesConverter, JwtAuthenticationConverter |
| Opaque Resource Server | Introspection metadata from AS | OpaqueTokenIntrospector wrapper/custom authorities |
| OAuth2 Login | OAuth2 user attributes from IdP | GrantedAuthoritiesMapper, OAuth2UserService |
| OIDC Login | ID token + UserInfo per OIDC | GrantedAuthoritiesMapper, OidcUserService |

When an application uses **OIDC login to create a session cookie**, a role attached to the **web session principal** does not mean a resource server in another service automatically holds that authority. APIs receiving access tokens require their own token validation policies.

Never send an **OIDC ID token** to a resource server in place of an access token simply to read a convenient role claim.

## 12. Applying Authorities in HTTP and Method Authorization

### 12.1. HTTP Authorization with Scope and Permission

~~~java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        JwtAuthenticationConverter authorityConverter
) throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(
                HttpMethod.GET, "/api/orders/**"
            ).hasAuthority("SCOPE_orders.read")

            .requestMatchers(
                HttpMethod.POST, "/api/orders/*/approve"
            ).hasAuthority("PERM_orders.approve")

            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt ->
            jwt.jwtAuthenticationConverter(authorityConverter)
        ));

    return http.build();
}
~~~

This is an abbreviated configuration; add appropriate imports, decoder, HTTPS, and session/CSRF policies. Verify **request matchers** against every real path and method; if a broad rule precedes a narrow rule, the application may grant broader access than intended.

### 12.2. Method Security

In applications using **`@EnableMethodSecurity`**, services can be protected:

~~~java
@PreAuthorize("hasAuthority('PERM_orders.approve')")
public void approveOrder(
        String orderId,
        Authentication authentication
) {
    // Must still verify orderId belongs to the tenant/scope
    // that this principal is authorized to approve.
    orderPolicy.requireCanApprove(authentication, orderId);
    orderRepository.approve(orderId);
}
~~~

Relying solely on **`@PreAuthorize`** to check a string permission without verifying `orderId` can leave unauthorized object-access bugs. Sensitive actions may require **step-up authentication**, account status checks, and separation of duties.

### 12.3. Composite Permissions: Which Condition Is Needed?

Example: an order approval endpoint requires **both scope and permission**:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders.write') " +
    "and hasAuthority('PERM_orders.approve')"
)
public void approveOrder(String id) {
    // Continue checking tenant/owner/business policy.
}
~~~

Here `scope` expresses delegated client permission, whereas `permission` expresses the principal's business capability. Combining with **AND** versus **OR** must be defined by authorization policy, not chosen out of coding convenience.

## 13. Multi-Issuer and Multi-Tenant: Mapping Must Be Context-Aware

A resource server may accept tokens from two issuers:

~~~text
Issuer A: https://identity.company.example.test
Issuer B: https://partner-login.example.test

Both contain the claim:
  roles = ["admin"]

Yet "admin" from Issuer A and Issuer B do not necessarily
have the same meaning or access rights to orders-api.
~~~

If the converter maps every **`roles`** value to **`ROLE_ADMIN`** without checking issuer and audience, partners may receive unintended internal admin privileges.

Mitigations:

- **Allowlist issuers** configured from a trusted source; select decoder/manager per allowed issuer, then verify signature and exact `iss`.
- Configure **audience/tenant** per API/issuer; prevent cross-use of tokens issued for another application.
- For each issuer, specify exact **claim paths, role prefixes, and permission allowlists**. Build separate converters per **`AuthenticationManager`/issuer** if they differ.
- Never treat **`kid`** as a global key identifier; cache JWKS/decoders per issuer.
- Identify external users by **`(iss, sub)`** when linking accounts.
- For tenant-specific roles, verify the token actually carries a **trusted tenant**, then check the resource. Never trust `tenantId` from queries/headers to grant elevated privileges.

### 13.1. Distinguishing Issuer from Permission Source

A token from a trusted issuer **does not automatically make every claim usable for permissions**. Claims like `name`, `nickname`, `email`, `locale`, or profile metadata may be user-editable. Never map those fields into administrative roles.

Claim provenance may depend on **authorization policy at the AS**, e.g., permissions assigned solely by a trusted internal role service. A signed JWT only proves the issuer signed the payload; if the issuer copies untrusted role data from a request, the resource server can still grant wrong permissions.

## 14. Common Claim Mapping Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only JWT signature then mapping roles | Wrong-issuer/audience tokens receive permissions | Decoder validates `iss`, `aud`, `exp`, token type before mapping |
| Using `hasRole("orders.read")` with `SCOPE_orders.read` | 403 due to prefix mismatch | Use `hasAuthority` with exact mapped name |
| Assigning `ROLE_ADMIN` for any `roles="admin"` | Roles from another tenant/issuer become internal admin | Allowlist issuer, claim path, role, and API scope |
| Treating email/username as an authority | Accounts can alter profile attributes to escalate privileges | Use only permission claims from trusted sources |
| Mapping every claim to `GrantedAuthority` | Auxiliary claims interpreted as unintended permissions | Allowlist claim names, values, types, and prefixes |
| Replacing default converter to read only `permissions` | Scopes are dropped; API returns 403 | Explicitly combine scopes + permissions |
| Using JSON request data as roles | Privilege escalation | Grant permissions solely from verified `Authentication` |
| Using OIDC ID token instead of access token | Token substitution/cross-JWT confusion | Resource server requires access token with matching `aud`/type |
| Assuming opaque introspection `active=true` is enough | Tokens from wrong AS/resource receive permissions | Verify trusted endpoint, audience, and policy |
| Skipping type checks on nested claims | Nondeterministic exceptions/logic, wrong permission grants | Validate schema and fail closed |
| Equating `ROLE_ADMIN` with `SCOPE_admin` arbitrarily | Conflates user roles with client delegated scopes | Keep namespaces and rules separate |
| Checking only route scopes | Users read/write another tenant's data | Enforce object-level business authorization |
| Ignoring issuer when `sub` matches | Mixes accounts across multiple IdPs | Use `(iss, sub)` or trusted internal principal |
| Caching authorities without token/issuer binding | Stale or cross-AS permissions reused | Bind cache key and TTL to AS/token/policy |
| Falling back to `ROLE_USER` on malformed permission claims | Tokens lacking valid claims still get permissions | Clear policy: reject or empty authorities |
| Not testing real validators | Mapper unit tests PASS while decoder is broken | Include signed JWT/introspection integration tests |

## 15. Testing Claim Mapping

### 15.1. Converter Unit Tests

Isolate the converter as an independently testable component. Simple example for **default scope**:

~~~java
import java.time.Instant;
import java.util.Collection;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import static org.assertj.core.api.Assertions.assertThat;

class ScopeMappingTest {

    @Test
    void mapsScopeToGrantedAuthorities() {
        Jwt jwt = Jwt.withTokenValue("unit-test-placeholder")
            .header("alg", "RS256")
            .claim("iss", "https://identity.example.test")
            .claim("aud", List.of("orders-api"))
            .claim("sub", "user-42")
            .claim("scope", "orders.read orders.write")
            .issuedAt(Instant.now())
            .expiresAt(Instant.now().plusSeconds(300))
            .build();

        JwtGrantedAuthoritiesConverter converter =
            new JwtGrantedAuthoritiesConverter();

        Collection<GrantedAuthority> authorities =
            converter.convert(jwt);

        assertThat(authorities)
            .extracting(GrantedAuthority::getAuthority)
            .containsExactlyInAnyOrder(
                "SCOPE_orders.read", "SCOPE_orders.write"
            );
    }
}
~~~

**Limitation of this test:** `Jwt.withTokenValue` builds a test `Jwt` object; it **does not verify signatures or audience**. This unit test proves only that the converter reads scopes properly. All `JwtDecoder` invariants must be tested separately.

### 15.2. Testing Custom Permission Mapping

Cover these cases:

1. **Valid claim**: `permissions=["orders.approve"]` → yields `PERM_orders.approve`.
2. **Missing claim**: no `permissions` → yields no extra permissions.
3. **Wrong claim type**: `permissions` is a number or object → grants no permissions.
4. **Value outside allowlist**: `permissions=["admin:all"]` → grants neither `ROLE_ADMIN` nor broad privileges.
5. **Both scope and permission present** → both `SCOPE_` and `PERM_` are present.
6. **Different issuer/audience** → decoder rejects; never rely solely on converter.
7. **Nested roles for another application** → grants no authorities for `orders-api`.
8. **Two tokens with same `sub` from different issuers** → identities and permissions do not mix.
9. **Changed principal claim name** → authorities are not affected unexpectedly.
10. **Cache/revocation** → authorities do not outlive token/policy validity.

### 15.3. MockMvc Tests and Integration Tests Are Not Interchangeable

Spring Security Test supports creating mock `Authentication` via **`jwt()`**. This is handy for testing route and method authorization, yet **does not automatically invoke the real `JwtDecoder`** and can bypass production converters if mock authorities are supplied directly.

Example:

~~~java
mockMvc.perform(get("/api/orders/42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read")
        )))
    .andExpect(status().isOk());
~~~

This test proves the rule works with `SCOPE_orders.read`, **not that real issuer JWTs are parsed/mapped properly**.

Include:

- **Converter unit tests**: all claim shapes and permission values.
- **Web authorization tests**: routes/methods return 401 or 403 when permissions are missing.
- **Decoder/filter integration tests**: send `Authorization: Bearer` with **JWTs signed by test keys**, trusted test JWKS, and varying `iss`/`aud`/`exp`. Verify the converter runs only after JWT validation.
- **Opaque introspection tests**: test AS returning active/scopes/permissions; verify source checks and caching/revocation.
- **Multi-issuer tests**: same role strings across different issuers/tenants; verify no incorrect permission grants.

### 15.4. Expected HTTP Behavior Matrix

| Request | Condition | Expectation |
|---|---|---|
| GET /api/orders/42 | Valid access token, right `aud`, has `SCOPE_orders.read`, right owner | Allowed |
| GET /api/orders/42 | No token | 401 on protected route |
| GET /api/orders/42 | Invalid JWT signature | 401 |
| GET /api/orders/42 | Wrong JWT issuer | 401 |
| GET /api/orders/42 | JWT `aud` lacks `orders-api` | 401 |
| GET /api/orders/42 | Expired JWT | 401 |
| GET /api/orders/42 | Valid token missing required scope | 403 |
| POST /api/orders/42/approve | Has `PERM_orders.approve`, missing required scope if policy requires both | 403 |
| POST /api/orders/42/approve | Has right scope, permission, and order access | Allowed |
| GET /api/orders/42 | Has scope yet wrong tenant/owner | Business authorization denies |
| GET /api/orders/42 | ID token sent instead of access token | Rejected per token type/`aud` |
| POST /api/orders/42/approve | `permissions` mistyped or outside allowlist | `PERM_orders.approve` not granted |
| POST /api/orders/42/approve | Role from unknown issuer or other app | Local permission not granted |
| POST /api/orders/42/approve | Inactive opaque token | 401 |

## 16. Monitoring and Operations

Observe events by specific cause rather than merely seeing "403":

- **authentication_invalid_token**: bad signature/issuer/expiration/token type.
- **authentication_audience_mismatch**: access token not intended for this API.
- **authority_claim_missing**: required claim source absent.
- **authority_claim_schema_invalid**: claim structure violates contract.
- **authority_mapping_denied**: role/permission outside allowlist.
- **authorization_scope_denied**: missing `SCOPE_`.
- **authorization_permission_denied**: missing `PERM_`/`ROLE_`.
- **business_resource_denied**: valid claims yet principal lacks rights on the specific object.
- **opaque_introspection_unavailable**: AS or introspection channel unavailable.

Log request ID, **verified** issuer, audience, policy ID, endpoint, required authority, and error category. Never log **raw access tokens, refresh tokens, `Authorization` headers, private keys, or sensitive full JWT claims**. When token correlation is needed, use a non-credential fingerprint/digest per storage and security policy.

### 16.1. When the API Returns 401

Check the decoder/introspection before inspecting mappers:

1. Is the token an **access token**, or did the client mistakenly send an ID token?
2. Are **`iss`** and the key/JWKS source correct?
3. Does **`aud`** contain the current API?
4. Is the token unexpired and using an allowed algorithm?
5. Is an upstream proxy forwarding the `Authorization` header?

### 16.2. When the API Returns 403

Check:

1. Which **`GrantedAuthority`** values are in `Authentication`? Log approved authority names only if necessary.
2. Does the JWT use **`scope`**, **`scp`**, **`permissions`**, or nested claims?
3. Did the converter preserve default scopes when adding permissions?
4. Does the rule use **`hasRole`** or **`hasAuthority`**, and do prefixes match?
5. Do route matchers or method security have rules overriding/requiring extra permissions?
6. Did the business service deny based on tenant, owner, or actual data?

### 16.3. Changing Mapping Policies

When migrating from scopes to permissions or renaming claims:

- Coordinate versions between the **claim-issuing AS** and **authority-mapping RS**.
- Define a transition window for older access tokens without broadening privileges uncontrollably.
- Audit claim provenance before adding `ROLE_` or `PERM_` prefixes.
- Test contracts across all affected issuers/tenants and APIs.
- Monitor changes in 401/403 rates and anomalous permission events post-deployment.

## 17. End-to-End Scenario: Approving an Order

Suppose the Orders API allows reading orders with scope **orders.read** and approving an order when all of the following hold:

- Client was granted **orders.write**.
- Principal holds permission **orders.approve**.
- The order belongs to an allowed tenant and is in an approvable state.

Valid access token:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders.read orders.write",
  "permissions": ["orders.approve"],
  "tenant_id": "tenant-a",
  "exp": 1795403600
}
~~~

After mapping:

~~~text
Authentication principal: (iss, sub)
GrantedAuthority:
  SCOPE_orders.read
  SCOPE_orders.write
  PERM_orders.approve
~~~

Final decision:

~~~mermaid
flowchart TD
    A[POST /api/orders/42/approve] --> B{Token valid, right iss/aud?}
    B -- No --> X[401]
    B -- Yes --> C{Has SCOPE_orders.write?}
    C -- No --> Y[403]
    C -- Yes --> D{Has PERM_orders.approve?}
    D -- No --> Y
    D -- Yes --> E{Order 42 belongs to tenant and allowed by policy?}
    E -- No --> Y
    E -- Yes --> F[Execute approval]
~~~

If an attacker crafts a JWT with **permissions=["orders.approve"]** signed with an untrusted key, the decoder must reject it **before mapping**. If a token is signed by the trusted issuer yet has **aud=billing-api**, Orders API must also reject it. If the token is valid with sufficient authorities yet order 42 belongs to another tenant, the service must deny it.

The four defense layers — **token validation, claim mapping, authorization rules, and business policy** — must never substitute for one another.

## 18. Self-Check Questions

1. How does claim mapping differ from JWT signature verification and business authorization?
2. Why does **scope="orders.read orders.write"** typically produce **SCOPE_orders.read** and **SCOPE_orders.write**?
3. How does **`hasRole("ADMIN")`** differ from **`hasAuthority("ROLE_ADMIN")`** under the default prefix?
4. If you customize `JwtGrantedAuthoritiesConverter` to read **`permissions`**, what can happen to default scopes?
5. How can you combine both **`SCOPE_`** and **`PERM_`** without granting permissions for values outside an allowlist?
6. Why must a JWT from an unknown issuer containing `roles=["admin"]` not receive `ROLE_ADMIN`?
7. Why can't **`sub`** be treated as globally unique across multiple issuers?
8. What is the difference between **`oauth2ResourceServer().jwt()`** and **`oauth2Login()`** when building authorities?
9. If opaque introspection returns `active=true`, what else must the resource server check?
10. Why can't a valid ID token automatically serve as an API access token?
11. When `permissions` has an object value instead of a string array, how should the mapper respond?
12. Why doesn't MockMvc's **`jwt()`** test prove the production `JwtDecoder` is working properly?
13. In a multi-tenant model, why is checking order owner/tenant still required when `SCOPE_orders.read` is present?
14. When renaming a claim from `roles` to `permissions`, what must be tested to avoid losing valid rights or granting unintended new ones?
15. Where do DPoP/mTLS or revocation mechanisms relate to claim mapping, and why don't authorities prevent token replay on their own?

**Key takeaway:** In Spring Security, **claim mapping** converts **verified and trusted claims** into **`GrantedAuthority`** instances. Default configuration typically generates **`SCOPE_`** from **`scope`/`scp`**; custom roles/permissions require **`JwtGrantedAuthoritiesConverter`, `JwtAuthenticationConverter`**, or an equivalent mapper for opaque tokens. Checks for **issuer, audience, expiration, token type, claim provenance, tenant, and resource-level authorization** must always be designed independently rather than delegated to the converter.

## References

- **Spring Security Reference — OAuth 2.0 Resource Server JWT:** verifying JWTs and mapping authorities.
- **Spring Security API — JwtGrantedAuthoritiesConverter:** claim sources, prefixes, and converting claims to `GrantedAuthority`.
- **Spring Security API — JwtAuthenticationConverter and JwtAuthenticationToken:** principal, authorities, and JWT authentication.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** introspection and converting metadata to authorities.
- **Spring Security Reference — OAuth2 Login / OpenID Connect Login:** `OAuth2UserAuthority`, `OidcUserAuthority`, `GrantedAuthoritiesMapper`, and `OidcUserService`.
- **Spring Security Reference — Authorize HTTP Requests / Method Security:** `hasAuthority`, `hasRole`, `@PreAuthorize`, and permission checks.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** scopes, clients, authorization, and access tokens.
- **RFC 6750 — Bearer Token Usage:** `Authorization` header and `insufficient_scope` errors.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `exp` claims.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` and opaque token metadata.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access token claims, audience, and token type.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting access/refresh tokens and preventing token substitution/replay.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained access tokens.
