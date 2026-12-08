# Combining or Separating Container Security and Spring Security

Apache Tomcat and Spring Security can both participate in authenticating and authorizing a Java web application, yet they **are not two interchangeable layers**. Tomcat implements the security model defined by Jakarta Servlet, using `security-constraint`, `login-config`, `Realm`, and container Authenticators. Spring Security implements most of its mechanisms inside a Servlet Filter chain inside the web application, using `SecurityFilterChain`, `Authentication`, `SecurityContext`, and `AuthorizationManager`.

In Tomcat operations, misconfiguring the boundary between the two layers produces confusing symptoms: browsers prompting for passwords twice; Tomcat returning 401 before Spring filters run; users authenticated by Tomcat yet seen as anonymous by Spring; accounts holding `admin` in the Realm yet lacking the `ROLE_ADMIN` authority; or URLs left open in `web.xml` while the app assumes Spring Security protects them.

This lesson explains how to choose **one clear owner for authentication**, when to use container-managed security, when to delegate to Spring Security, and how to coordinate intentionally with a pre-authentication model when container-side Realms/SSO already exist. Examples target Tomcat 11, Jakarta Servlet 6.1, and modern Spring Security versions using `SecurityFilterChain`. For other Tomcat or Spring Security branches, verify Java/Servlet compatibility and configuration APIs before applying.

## 1. Separating authentication, authorization, and request protection

Three distinct questions are often lumped together:

1. **Authentication:** Who is sending the request? How is identity proven—password, SSO session, mTLS certificate, or token?
2. **Authorization:** What actions is that identity permitted to perform on specific resources?
3. **Request security:** Are HTTPS, CSRF tokens, security headers, session fixation controls, and 401/403 error handling required?

Tomcat and Spring Security cover different scopes:

| Capability | Tomcat / Jakarta Servlet | Spring Security |
|---|---|---|
| Container-based authentication | `Realm` and Authenticator via `login-config` | Can consume container identity via pre-authentication |
| URL policy | `security-constraint` in `web.xml` or Servlet annotations | `authorizeHttpRequests` in `SecurityFilterChain` |
| Current identity | `request.getUserPrincipal()`, `getRemoteUser()` | `SecurityContextHolder` and `Authentication` |
| Roles | `request.isUserInRole()` against Realm roles | `GrantedAuthority`, `hasRole`, `hasAuthority` |
| Authentication flows | BASIC, FORM, CLIENT-CERT, DIGEST, and container-supported mechanisms | Form login, HTTP Basic, OAuth2/OIDC, bearer tokens, pre-authentication, etc. |
| Service-layer authorization | Not the primary model of Servlet constraints | `@PreAuthorize` and method/service authorization |
| CSRF/session fixation | Servlet API and selected container features | Built-in protections tailored for browser flows |
| Configuration scope | Container/Host/Context and deployment descriptor | Application-specific Spring configuration |

This compares responsibilities rather than claiming Tomcat offers only one security model or that Spring Security is always required. For simple applications, Servlet security can suffice. For apps with API tokens, multiple identity sources, dynamic business permissions, or method security, Spring Security is typically a better fit.

## 2. Security ordering in the request path

Inside a WAR running on Tomcat, requests first traverse the Connector and Catalina components to resolve Host, Context, and Servlet mappings. If `web.xml` defines a security constraint requiring container authentication, Tomcat enforces that policy through its Authenticator/Realm **before** handing the request to the application's Servlet Filters.

Once the request enters an application with Spring Security, a container-registered Servlet Filter routes the request to `DelegatingFilterProxy`, and then `FilterChainProxy` selects a matching `SecurityFilterChain`. A Spring chain can run authentication, CSRF, session, and authorization checks before reaching Controllers/Servlets.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant T as Tomcat Connector
    participant C as Catalina & Authenticator
    participant R as Tomcat Realm
    participant F as Servlet FilterChain
    participant S as Spring Security
    participant A as App Servlet/Controller

    U->>T: HTTPS request
    T->>C: Select Host, Context, URL
    opt Container security-constraint present
        C->>R: Authenticate and check roles
        R-->>C: Principal and permissions or denied
    end
    alt Container allows request
        C->>F: Continue into application
        F->>S: DelegatingFilterProxy / FilterChainProxy
        S->>S: Authentication, CSRF, authorization
        alt Spring allows
            S->>A: Execute Controller/Servlet
            A-->>U: HTTP response
        else Spring denies
            S-->>U: 401, 403, or login redirect
        end
    else Container denies
        C-->>U: 401, 403, or login redirect
    end
~~~

This diagram shows generalized logic without depicting every Valve, wrapper, dispatcher type, or async/error path. Core takeaway: **a request blocked by Tomcat cannot be "passed through" later by Spring Security**, because the application never gets to execute.

Conversely, when Tomcat admits a request to the Servlet layer and Spring blocks it, `web.xml` cannot override Spring's decision. When both layers protect the same URL, a request must satisfy **both** policies. That can serve as defense in depth, yet becomes hard to reason about without a shared identity and role contract.

## 3. Container-managed security: Realm and security-constraint

**Container-managed security (CMS)** uses Servlet specification mechanisms to declare protected resources. In Tomcat, `Realm` looks up users, credentials, and roles. A Realm can be attached at `Engine`, `Host`, or `Context`; a parent Realm is inherited unless overridden by a child.

Common Realms include:

- `UserDatabaseRealm`: identities from a `UserDatabase` resource, usually backed by `conf/tomcat-users.xml`.
- `DataSourceRealm`: queries users/roles via a JDBC DataSource.
- `JNDIRealm`: integrates LDAP directories.
- `CombinedRealm`: evaluates multiple Realms sequentially.
- `LockOutRealm`: wraps a Realm to mitigate brute force with conditional temporary lockouts.
- Custom Realms supporting organization-specific identity models.

Tomcat 11 still documents `JAASRealm`, yet current docs mark it **deprecated** and slated for removal in Tomcat 12. Do not pick `JAASRealm` for new long-term designs without a migration plan.

### Declaring URL protection in WEB-INF/web.xml

Suppose only users with role `OPS` may access all HTTP methods under `/ops/*`:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Ops area</web-resource-name>
        <url-pattern>/ops/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>OPS</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Operations</realm-name>
</login-config>

<security-role>
    <role-name>OPS</role-name>
</security-role>
~~~

Place these elements inside `<web-app>` per the matching Jakarta Servlet schema—for example, Servlet 6.1 on Tomcat 11. Do not restrict only to `GET` via `<http-method>GET</http-method>` if `POST`, `PUT`, and `DELETE` must also be protected. Missing HTTP method coverage is a serious authorization flaw.

Each element has a distinct purpose:

- `web-resource-collection` selects URL patterns and any explicitly listed methods.
- `auth-constraint` lists allowed roles. Omitting `auth-constraint` differs from an empty `auth-constraint` (which denies access).
- `user-data-constraint` enforces transport rules such as `CONFIDENTIAL`.
- `login-config` selects the authentication method; here, HTTP Basic.
- `security-role` declares role names used by the application.

HTTP Basic sends credentials in HTTP headers, **without encrypting passwords via Base64**. Require HTTPS on untrusted networks, even behind a proxy.

### Configuring Realm at the Tomcat level

Example Realm placed inside `server.xml` under Host or Engine (requires a configured `UserDatabase` resource):

~~~xml
<Realm className="org.apache.catalina.realm.LockOutRealm">
    <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
           resourceName="UserDatabase" />
</Realm>
~~~

This is an illustrative configuration, **not a default production user store**. Keep real passwords out of documentation and Git; enforce organizational password policies, credential hashing, and managed user stores. For LDAP or `DataSourceRealm`, configure connections and credentials via environment secret channels.

On a Host serving multiple WARs, a Host/Engine Realm affects multiple applications. Conversely, a WAR's `web.xml` does not create the underlying identity source. Review Realm configuration and deployment descriptors together.

### Permissions via Servlet API

When Tomcat itself authenticates requests, the application can use:

~~~java
java.security.Principal user = request.getUserPrincipal();
boolean ops = request.isUserInRole("OPS");

if (user == null || !ops) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}
~~~

This illustrates the API only; do not rely on manual checks like this in place of `security-constraint` across other endpoints. Keep policy anchored in a clear source of truth and test all URLs/methods.

## 4. Spring Security: security configured inside the application

When Spring Security owns security, Tomcat still secures infrastructure (Connectors, TLS, session cookies, Manager/Host Manager, network), **but you omit overlapping container `login-config` or `security-constraint` declarations on routes Spring manages**, unless intentionally coordinated.

Spring Security uses the chain:

~~~text
Servlet Filter registration
    -> DelegatingFilterProxy ("springSecurityFilterChain")
        -> FilterChainProxy
            -> First matching SecurityFilterChain
                -> Authentication filters
                -> SecurityContext
                -> CSRF/session/header/authorization filters
                    -> Servlet, DispatcherServlet, Controller
~~~

`DelegatingFilterProxy` bridges the Servlet container lifecycle to a Spring Bean; `FilterChainProxy` executes Spring Security filters. An application can define multiple `SecurityFilterChain` beans to protect APIs and browser UIs separately; **only the first matching chain** runs for a request.

### Spring Security example for a web application

Java configuration example once Spring Security is initialized inside the Spring `ApplicationContext`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class SecurityConfiguration {
    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/assets/**", "/login").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults());

        return http.build();
    }
}
~~~

This snippet illustrates policy configuration only; it omits `UserDetailsService`, `AuthenticationProvider`, or user storage. Real projects must provide an authentication backend (database, LDAP, OIDC, etc.). In Spring Boot, filter registration happens via auto-configuration. In non-Boot Spring Framework WARs, register the Spring Security filter exactly once, such as through `AbstractSecurityWebApplicationInitializer` or supported Servlet config.

Key points:

- `requestMatchers` evaluates URLs per your Spring Security version's matcher model; understand servlet path and request dispatcher interactions.
- `permitAll` allows access to the URL while keeping other Spring security filters active for headers and protections; this is generally safer than bypassing filters entirely.
- `hasRole("ADMIN")` checks the `ROLE_ADMIN` authority by Spring default convention.
- `@EnableMethodSecurity` enables policies at the service layer, not just URLs.
- `anyRequest().authenticated()` acts as a catch-all rule; never leave a chain without a default fallback rule.

Never combine a `web.xml` `<security-constraint>` requiring BASIC with Spring form login on the same URL, or Tomcat will challenge users before Spring's login page can render.

### Method/service-level authorization

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class ReportService {
    @PreAuthorize("hasAuthority('report:read')")
    public Report findForCurrentUser(String reportId) {
        // Still must verify permissions on the specific data/report.
        return loadAuthorizedReport(reportId);
    }
}
~~~

This is a skeleton; `Report` and `loadAuthorizedReport` must be implemented by the application. Method security applies to Spring-managed beans invoked through AOP proxies. Do not assume `@PreAuthorize` executes on internal self-invocations or objects instantiated directly with `new` outside Spring.

## 5. Three architectural options

Instead of "enabling both just to be safe," choose one clear architecture:

| Option | Identity owner | Primary authorization owner | When appropriate |
|---|---|---|---|
| A. Container-only | Tomcat Realm/Authenticator | `web.xml`, Servlet API, and container policy | Traditional WARs, BASIC/FORM/CLIENT-CERT, simple URI/role policies |
| B. Spring Security-only | `AuthenticationManager`/provider or OAuth2/OIDC/JWT in Spring | Spring `SecurityFilterChain` and method security | Modern Spring apps, APIs, and complex business permissions |
| C. Container auth + Spring pre-auth | Tomcat or container-integrated SSO | Spring checks business authorities after receiving authenticated `Principal` | Existing container Realm, SSO/mTLS that must be reused |

You can also split applications into separate WARs/Contexts: for example, `/internal-tools` using container BASIC with a Realm, and `/shop` using Spring Security. Policies stay cleanly separated. Configure Host/Context carefully, and never assume sharing a Realm shares sessions or Spring's `SecurityContext`.

### Decision criteria

Consider:

- Does the current system depend on a Tomcat Realm or external SSO?
- Are OAuth2 login, OIDC, bearer JWTs, or diverse API clients needed?
- Are permissions based on owners/tenants/specific resources or only static roles?
- Should identity lifecycle be decoupled from WAR deployments?
- Who manages password policies, MFA, certificates, sessions, and auditing?
- Are you willing to maintain a custom bridge between Tomcat `Principal` and Spring `Authentication`?
- What downtime and migration risks are acceptable?

Fewer moving parts are easier to operate if policy requirements are met. Defense in depth adds value when two layers own **distinct, tested responsibilities**, not when two layers present competing login prompts.

## 6. Combining container authentication with Spring pre-authentication

This is an intentional hybrid pattern:

1. Tomcat authenticates users via a Realm, such as an LDAP-backed Realm or CLIENT-CERT.
2. Tomcat attaches the authenticated identity to the request, exposing `getUserPrincipal()` and `isUserInRole()`.
3. Spring Security uses a **pre-authentication filter** to translate the container-verified `Principal` into an `Authentication` in `SecurityContext`.
4. Spring loads application-specific authorities (if needed) and enforces URL/service-method rules.

~~~mermaid
flowchart TD
    A["Request with session/certificate/credential"] --> B["Tomcat Authenticator + Realm"]
    B -->|"Unauthenticated"| X["401/403 or login redirect"]
    B -->|"Authenticated"| C["Request.getUserPrincipal()"]
    C --> D["Spring J2eePreAuthenticatedProcessingFilter"]
    D --> E["PreAuthenticatedAuthenticationProvider"]
    E --> F["UserDetailsService or map container roles"]
    F --> G["Spring SecurityContext"]
    G --> H["authorizeHttpRequests / @PreAuthorize"]
    H -->|"Allowed"| I["Controller/Service"]
    H -->|"Denied"| J["403 or entry point response"]
~~~

Spring Security provides `J2eePreAuthenticatedProcessingFilter` to extract identity from Servlet requests. `PreAuthenticatedAuthenticationProvider` can use an `AuthenticationUserDetailsService` to load permissions; to map container roles, `J2eeBasedPreAuthenticatedWebAuthenticationDetailsSource` pairs with `Attributes2GrantedAuthoritiesMapper`.

**This does not turn on automatically when adding Spring Security dependencies.** You must register the filter and provider in the right order, enforce the trust boundary, and test role mapping and session handling. Consult guides for your exact Spring Security version before implementing a live bridge.

### Mandatory conditions for a trustworthy bridge

- Spring must trust only `getUserPrincipal()` authenticated by Tomcat, never usernames from query parameters or client-supplied headers.
- When deriving roles from the container, define mappable roles and `GrantedAuthority` mappings explicitly.
- When loading roles from an app database, define refresh/revocation and caching policies.
- Null principals or unknown users from the provider must **fail closed**—never fall back to a default privileged user.
- Principal changes in Tomcat or re-authentication must update Spring's `SecurityContext` rather than keeping stale identity indefinitely.
- If Spring uses sessions, coordinate container `HttpSession` lifecycles with `SecurityContext` persistence.

Never mark an `Authentication` as authenticated solely because an `X-User` header is present. Attackers can spoof headers unless proxies strip and overwrite them on every entry path. Pre-authentication is safe only when **the preceding layer genuinely authenticates** and no backend bypass exists.

## 7. Mapping Principals, roles, and authorities

Tomcat Realms and Spring Security use parallel concepts with different representations:

| Tomcat / Servlet | Spring Security | Notes |
|---|---|---|
| `java.security.Principal` | `org.springframework.security.core.Authentication` | `Authentication` implements `Principal`, yet does not imply Realm origin |
| `getUserPrincipal()` | `SecurityContextHolder.getContext().getAuthentication()` | With Spring's request wrapper active, Servlet methods can reflect Spring `Authentication` |
| `isUserInRole("OPS")` | `hasRole("OPS")` | Spring looks for `ROLE_OPS` by default; map accurately |
| Container role `OPS` | `GrantedAuthority` `ROLE_OPS` | Names do not match automatically without a mapping step |
| Realm credential/principal cache | Spring `SecurityContext`/session repository | Two separate lifecycles; not automatically synced |

Spring Security integrates with the Servlet API via a request wrapper; inside a request processed by Spring Security, `getUserPrincipal()` and `isUserInRole()` can reflect Spring's `Authentication` and authorities. That **does not prove Tomcat's Realm changed roles** or that the Servlet container and Spring share a permission store.

Role bridge example:

~~~text
Tomcat role:        OPS
       ↓ trusted mapping
Spring authority:  ROLE_OPS
       ↓ hasRole("OPS")
Spring decision:   Granted
~~~

For finer-grained permissions like `invoice:approve`, map them into `GrantedAuthority` values per app policy instead of stuffing per-invoice permissions into global Realm roles.

## 8. When to separate instead of combining?

### Separating by web application

One Tomcat instance can host distinct Contexts:

~~~text
Tomcat
├── /ops-console/   -> security-constraint + Tomcat Realm
└── /shop/          -> Spring Security filter chain
~~~

Advantages:

- Each WAR has a clear, single authentication model.
- Each application owns its endpoints, roles, and error handling.
- Easy to migrate `/shop` to Spring Security/OIDC without touching legacy apps.

Note: an Engine/Host Realm may still be configured, though `/shop` does not have to use it just because it exists. Moreover, administrative roles `manager-gui` or `admin-gui` for Tomcat Manager/Host Manager **must never be reused** as business application permissions.

### Separating by URL within the same WAR

You can route `/legacy/*` through container constraints and `/api/*` through Spring Security, but exercise extreme caution:

- Audit container URL patterns and Spring `requestMatchers` across **all HTTP methods**.
- Ensure each policy enforces default-deny in its own domain.
- Never allow a Filter/Controller to consume a `Principal` from the other mechanism unchecked.
- Handle shared paths like `/login`, `/logout`, `/error`, assets, health checks, and async dispatches deliberately.

Splitting into separate Contexts is usually far simpler than running two authentication systems in one WAR, especially when sessions and SSO are involved.

## 9. Sessions and login mechanisms do not sync automatically

Tomcat creates and manages `HttpSession`/`JSESSIONID`. Spring Security can store `SecurityContext` inside `HttpSession`, yet does not replace container-level session ID issuance.

When Tomcat FORM authentication runs, the container manages login persistence and saved requests. When Spring form login runs, Spring manages its own authentication/session lifecycle. Enabling both without a bridge can cause requests to:

- pass Tomcat while Spring sees anonymous;
- authenticate in Spring yet hit a Tomcat login constraint;
- display two login pages, inconsistent logout flows, or conflicting cookies/redirects;
- log out of one layer while remaining authenticated in the other.

### Session fixation, logout, and CSRF

When using Spring Security with cookie/session logins:

- By default in Servlet 3.1+ environments, Spring Security defends against session fixation by rotating the session ID on successful authentication.
- CSRF protection is enabled by default for unsafe browser requests. Form login and logout must include CSRF tokens properly.
- With default CSRF enabled, Spring Security logout typically requires `POST` instead of `GET`.
- Tomcat's `Secure`, `HttpOnly`, `SameSite`, and timeout cookie settings must align with HTTPS, reverse proxies, and login flows.
- Logout must clear all relevant authentication state (Spring `SecurityContext`, session, cookies, and upstream SSO state if required).

Do not disable CSRF globally merely because a form `POST` hits 403. Check whether the request sent the token, whether it expired, and whether the endpoint is genuinely a stateless bearer-token API. For APIs using `Authorization` bearer headers without automatically sent cookies, CSRF risk differs from browser sessions; base disabling CSRF on a concrete threat model.

### Stateless APIs

For REST APIs accepting JWTs/bearer tokens, Spring Security is typically configured as a resource server with `STATELESS` session policy. In this setup, **avoid** simultaneously requiring Tomcat FORM login or session-based Realms on those APIs.

Spring's `STATELESS` policy governs only how Spring Security manages authentication sessions. It does not stop other application code or Servlets/JSPs from creating an `HttpSession`, nor guarantee Tomcat Connectors/Realms ignore session state.

## 10. Which layer owns authentication, authorization, and error responses?

In hybrid setups, clarify **which layer produces error responses**:

| Error | Layer that may emit it | Client symptom |
|---|---|---|
| Container BASIC missing credentials | Tomcat Authenticator | 401 with `WWW-Authenticate` |
| Container FORM unauthenticated | Tomcat Authenticator | Redirect to container-managed login page |
| Principal present, missing `security-constraint` role | Tomcat Authenticator/Realm | 403 |
| Spring requires login | `AuthenticationEntryPoint` | 401 (API) or login redirect (browser) |
| Spring `Authentication` present, insufficient permission | `AccessDeniedHandler` | Typically 403 |
| Missing or invalid CSRF token | Spring CSRF filter | Typically 403 |
| Proxy cannot reach Tomcat | Reverse proxy/load balancer | Often 502/503/504 |

Once Tomcat blocks a request, Spring filters never run. Do not enable only `org.springframework.security` logging and conclude requests never reached the server. Check both access logs and container logs.

If `web.xml` error pages or Spring MVC exception handlers are used, check the `ERROR` dispatcher type too; an error dispatch can hit Spring's `authorizeHttpRequests` rules and be rejected a second time. Configure error handling to prevent 401/403/redirect loops.

## 11. Registering the filter exactly once on Tomcat

Spring Security protects requests only if `FilterChainProxy` actually sits in the web application's Servlet filter chain. A frequent cause of "security configured yet endpoints remain public" is an unregistered filter or registration restricted to specific URLs/dispatchers.

### Non-Boot Spring Framework WARs

Java configuration commonly uses `AbstractSecurityWebApplicationInitializer` to register `DelegatingFilterProxy`. Legacy `web.xml` setups may declare (fragment inside `<web-app>`):

~~~xml
<filter>
    <filter-name>springSecurityFilterChain</filter-name>
    <filter-class>
        org.springframework.web.filter.DelegatingFilterProxy
    </filter-class>
</filter>

<filter-mapping>
    <filter-name>springSecurityFilterChain</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ASYNC</dispatcher>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
~~~

`DelegatingFilterProxy` looks up the Spring Bean of the same name—typically `springSecurityFilterChain`—rather than instantiating authentication providers itself. Depending on app architecture, ensure the Spring root context and Security config initialize before handling requests.

Use **one registration method only**. Never combine this `web.xml` snippet, `AbstractSecurityWebApplicationInitializer`, and Spring Boot auto-registration at the same time. Duplicate registration can trigger double authentication, double CSRF validation, broken logouts, or corrupted state.

For Spring Boot WARs on external Tomcat, `SpringBootServletInitializer` and auto-configuration normally handle registration, though you should still inspect the built artifact and any `FilterRegistrationBean` customizations. Spring Boot executable JARs with embedded Tomcat do not use `web.xml` like traditional WARs.

### Ordering and dispatcher types

Filter mapping and Servlet filter order affect behavior:

- A logging Filter placed before Spring sees the unwrapped request.
- A Filter placed after Spring sees Spring Security's `getUserPrincipal()`.
- `ASYNC` and `ERROR` flows need matching dispatcher mappings and Spring authorization rules covering those dispatches.
- `FORWARD`/`INCLUDE` also matter when using internal dispatching, though enabling every dispatcher type blindly can trap errors/forwards in redirect loops.

Change Filter ordering only with a clear reason and tests. Spring Security maintains a **strict internal ordering among its own filters**; inserting custom filters via `addFilterBefore`/`addFilterAfter` must respect authentication, CSRF, authorization, and exception translation positions.

## 12. Multiple SecurityFilterChains: partitioning URLs without leaving gaps

An app serving both an API and a web UI can define two chains with different authentication styles:

- `/api/**`: bearer tokens, no form login.
- Remaining web URLs: cookie sessions and form login.

Illustrative example for modern Spring Security:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class TwoChainsConfiguration {
    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated()
            )
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            );
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());
        return http.build();
    }
}
~~~

This example is incomplete for production: the resource server needs issuer/JWK verification and JWT validation criteria, and the web app needs a user source, CSRF integration, and error handling. For non-cookie APIs, establish a reasoned CSRF policy instead of copying `csrf.disable()` blindly.

**Chain selection rule:** `securityMatcher` selects **which chain** runs, while `requestMatchers` inside a chain selects **authorization rules**. Only the **first matching chain** executes for a request. Declaring only `/api/**` without a fallback chain leaves other URLs unprotected by Spring Security.

Never assume a request matching no chain is blocked by default. It may fall straight through to the application unless another policy catches it. Include a catch-all chain with default-deny or default-authenticated per requirements.

## 13. HTTPS, reverse proxies, and trust boundaries

In production, requests usually traverse a load balancer or Apache HTTP Server/Nginx before reaching Tomcat. Even with correct auth code, failures arise if Tomcat receives inaccurate scheme, host, or client IP metadata.

~~~text
Client --HTTPS--> Reverse proxy --internal HTTP/AJP or HTTPS--> Tomcat
                              |
                              +-- Forwarded / X-Forwarded-* metadata
~~~

Common risks:

- Login redirects generate `http://` URLs despite HTTPS client access, breaking secure-cookie flows or causing redirect loops.
- Cookie path/domain mismatches context paths, preventing browsers from sending `JSESSIONID`.
- Clients spoof `X-Forwarded-User` or `X-Forwarded-Proto` and the app trusts headers unprotected by the proxy.
- Direct backend access paths to Tomcat bypass WAF, SSO, or IP ACLs on the reverse proxy.
- Proxy URL protection policies diverge from Tomcat policies due to rewrites, encoded slashes, or normalization.

### RemoteIpValve and Forwarded headers

Tomcat's `RemoteIpValve` interprets client IP/protocol metadata from configured proxy headers. Trusting headers is safe only when:

1. The backend accepts connections solely from authorized proxies.
2. The proxy strips or overwrites client-supplied headers.
3. `internalProxies`/`trustedProxies` and header names match the real topology.
4. Direct access, IPv6, multi-hop chains, and duplicate headers have been tested.

Never treat `X-Forwarded-User` as an authenticated identity simply because it exists. It is client-forgeable data unless the entire path and header-injection mechanism are authenticated.

### TLS and transport-guarantee

When using container security with `<transport-guarantee>CONFIDENTIAL</transport-guarantee>`, ensure Tomcat sees accurate scheme/proxy metadata and the Connector specifies appropriate redirect settings. Test login via public hostnames, not solely `localhost:8080`.

With Spring Security, verify `requiresChannel`/HTTPS policies if enforced by the app, forwarded-header handling, and secure cookies. Never downgrade to HTTP after login just to work around a cookie bug; keep session cookies protected by HTTPS.

## 14. Versions and compatibility

Tomcat 9, 10.1, and 11 differ in Servlet API versions and namespaces. Spring Security must match Spring Framework, Java baseline, and the container.

| Runtime | Servlet API / namespace | Notes for Spring Security |
|---|---|---|
| Tomcat 9.0.x | Servlet 4.0, `javax.servlet` | Legacy app and Spring stack on `javax`; plan upgrades |
| Tomcat 10.1.x | Jakarta Servlet 6.0, `jakarta.servlet` | Use Jakarta-capable Spring/Spring Security; do not use `javax.servlet.Filter` |
| Tomcat 11.0.x | Jakarta Servlet 6.1, `jakarta.servlet` | Use Servlet 6.1-compatible dependencies, Java 17+, and Spring stack tested on Tomcat 11 |

Never drop both `javax.servlet-api` and `jakarta.servlet-api` into `WEB-INF/lib` to "fix" namespace errors. Tomcat provides the Servlet API; when building external WARs, Servlet API dependencies are normally marked `provided`.

Spring Security 6/7 centers on `SecurityFilterChain`, replacing `WebSecurityConfigurerAdapter` removed in newer releases. When reading older guides mentioning `antMatchers` or `authorizeRequests`, consult version-specific migration docs and APIs. Code samples compiling on Spring Security 5 will not necessarily work on Spring Security 7.

### What to verify during upgrades

- Upgrade Spring Framework and Spring Security together as a compatible dependency set.
- Confirm `DelegatingFilterProxy`/`FilterChainProxy` in the WAR uses the Jakarta namespace.
- Verify `web.xml`, annotations, and Servlet mappings adhere to the target version/spec.
- Check Realm libraries, JDBC drivers, LDAP, and taglib/JSP classloader compatibility.
- Verify authentication providers, password encoders, and credential stores comply with current policy.
- Test SSO/OIDC redirect URIs, callbacks, logouts, and cookies on public hostnames.
- Regression-test login, logout, session fixation, timeouts, and CSRF.
- Include negative tests for role mapping, method security, and unmapped URLs.

## 15. Migration strategy from Tomcat Realm to Spring Security

A legacy system using `web.xml` and a Realm should never strip all constraints at once and hope Spring Security protects every endpoint.

### Phase 1 — Inventory existing policies

Collect:

- List of `security-constraint` blocks by URL pattern and HTTP method.
- Authentication method in `login-config`.
- Realm scope (Engine, Host, or Context), Realm type, identity source, and roles.
- Places where code calls `getUserPrincipal()` or `isUserInRole()`.
- Saved requests, login/logout URLs, session timeouts, and cookie policies.
- Business permissions checked manually in Servlets, JSPs, or services.

Build a matrix of `URL × method × role × expected status`. Use it as the baseline ensuring the new setup **never widens access**.

### Phase 2 — Choose the target architecture

If moving control to Spring:

1. Establish a trusted identity source (database, LDAP, OIDC, JWT resource server).
2. Map legacy roles to Spring authorities, explicitly managing `ROLE_` prefixes.
3. Configure a catch-all `SecurityFilterChain`, URL rules, and method security.
4. Configure CSRF, sessions, logout, and entry points.
5. Run security tests before removing container constraints.
6. In a controlled release, remove **overlapping container `login-config`/constraints** and verify the target policy intercepts requests cleanly.

If retaining the Realm as authentication owner:

1. Keep active security constraints and Authenticator intact.
2. Add a controlled Spring pre-authentication bridge without enabling a second form login on the same route.
3. Map Tomcat identities/roles to Spring authorities.
4. Enforce Spring method security for business rules, failing closed on invalid identities.
5. Test session renewal, logout, and role changes so Spring never retains stale principals.

### Phase 3 — Stage and roll out node-by-node

- Build the WAR with verified dependencies and target container settings.
- Deploy to staging mirroring production proxy/Realm/IdP topology.
- Execute positive/negative tests and compare against the policy matrix.
- Inspect Tomcat and Spring logs to confirm which layer makes decisions.
- Drain requests at the load balancer, roll out node-by-node, and verify sessions.
- Keep configuration and artifact rollbacks ready if authentication flows fail.

Never leave two completely independent authentication systems running on the same URL for weeks as a "stable state." It invites role drift, broken login/logout, and painful incidents.

## 16. Testing both security layers properly

Unit tests or Spring `MockMvc` test Spring policies, **but cannot prove an external Tomcat `security-constraint`, Realm, or Authenticator works**. Add integration tests deploying the WAR onto the target Tomcat branch.

Minimum test matrix:

| Scenario | Expected outcome |
|---|---|
| Anonymous hits protected URL | 401 or login redirect per mechanism |
| Anonymous hits intentionally public URL | 200 or valid business status |
| Authenticated user lacks role | 403 |
| User holds required role | Allowed without being blocked by a second filter |
| Unauthorized `POST`/`PUT`/`DELETE` | Denied just like `GET`, no policy gaps |
| Browser `POST` missing CSRF token | 403 under session-based Spring |
| Browser `POST` with valid CSRF token | Processed when authorized |
| Logout then revisit protected URL | Requires re-login or token becomes invalid |
| Session expired | Does not retain invalid Spring `SecurityContext`/Realm `Principal` |
| Role revoked at source | Takes effect per designed refresh/re-auth policy |
| JWT API request with bad token | 401 without falling back to form login |
| Proxy sends spoofed header | Header is not trusted for authentication |
| Client bypasses proxy directly to backend | Blocked by network and backend policy |
| Encoded paths, slashes, suffixes, mixed case | No URL-matcher bypass |
| Error/async dispatch | No redirect loops or protected resource leaks |

### Testing with curl over the public hostname

Example when using Tomcat BASIC:

~~~bash
# Unauthenticated: expect 401 when /ops/status is protected.
curl -i https://example.com/ops/status

# Interactive check with a test user.
# -u operator prompts for password, keeping passwords out of commands.
curl -i -u operator https://example.com/ops/status
~~~

With Spring Security form login, anonymous responses typically redirect (`302`) to `/login`; with bearer-token APIs, they typically return `401`. Tests must state the expected mode rather than expecting `401` on every endpoint.

Automate:

- Role/authority authentication tests.
- Multi-tenant and per-resource permission tests.
- URL mapping, HTTP method, and error dispatch tests.
- Staging Realm/SSO/LDAP or IdP integration tests.
- Session fixation, login/logout, and CSRF token tests.
- Proxy trust boundary, forwarded header, and TLS tests.

### Common testing blind spots

`hasRole("ADMIN")` is not the same as checking permissions on each individual order record. An `ADMIN` user may enter an endpoint yet still be barred from viewing another tenant's data by business policy.

Beyond URL rules, enforce method/service security and verify object-level permissions before returning data. Never delegate authorization decisions solely to UI templates hiding or showing buttons.

## 17. Logging, auditing, and troubleshooting

In a two-layer security setup, logs must answer:

1. Did the request reach Tomcat, or stop at the reverse proxy?
2. Did a container constraint match the URL/method and block before filters?
3. Did Tomcat's Realm authenticate successfully and attach a `Principal`?
4. Which `SecurityFilterChain` did Spring Security `FilterChainProxy` select?
5. What `Authentication` and authorities did Spring hold, and where did it decide?
6. Was the 401/403 produced by Tomcat, Spring, CSRF, or the application?

Propagate a request/correlation ID from proxy through Tomcat access logs and app logs, without logging passwords, full session IDs, `Authorization` bearer tokens, private keys, or CSRF token values.

### Troubleshooting table

| Symptom | Possible cause | Resolution |
|---|---|---|
| Browser shows Basic prompt before Spring login | Container BASIC constraint active on same URL | Check `web.xml`/`login-config`; pick one auth owner |
| Spring sees anonymous despite Tomcat login | Missing pre-auth bridge or Spring context ignores `Principal` | Inspect `getUserPrincipal()` at Tomcat boundary and pre-auth filter/provider |
| Spring login succeeds yet Tomcat returns 401 | Container constraint blocks before Spring; mechanisms do not share login | Remove overlapping policy or build a bridge |
| Tomcat role `OPS` yet Spring `hasRole("OPS")` denies | Not mapped to `ROLE_OPS` | Check `GrantedAuthority` mapping |
| `request.isUserInRole()` returns unexpected result | Spring Servlet API wrapper reflects Spring authorities | Identify active layer and running wrapper |
| Endpoint unprotected by Spring | Unregistered filter, wrong dispatcher, unmatched chain | Check `DelegatingFilterProxy` registration and `securityMatcher` |
| 403 on browser `POST` | Missing/expired CSRF token or missing authority | Inspect CSRF/authorization logs before disabling protections |
| `302` loop between `/login` and original URL | Login page not `permitAll`, or container/Spring redirects collide | Inspect both policies and login/error matchers |
| Still logged in after logout | Cleared only Spring context or only Realm/SSO | Design logout across all stateful layers |
| Role changes take no effect | Realm/Spring caches principal, active session, or unexpired token | Verify refresh/revocation and TTL |
| JWT API receives HTML login page | Browser chain matched API request before bearer chain | Fix `@Order`/`securityMatcher` |
| Same URL returns different status in test vs. prod | Proxy rewrite, realm scope, Filter mapping, or session config differs | Test on external Tomcat via public hostname |
| Spring `@PreAuthorize` does not execute | Bean not Spring-managed or self-invocation | Check `@EnableMethodSecurity` and AOP proxy boundaries |
| Response leaks stack trace or server version | Error handler/Valve outputs verbose report | Configure error pages, `ErrorReportValve`, and internal logging |
| Header-based authentication spoofed | App trusts `X-Forwarded-User` from untrusted source | Block backend bypass, strip/set headers at proxy, authenticate origin |

### Logging levels

In test environments, Spring Security DEBUG logs reveal filter chains, matchers, and authorization decisions. Tomcat logs Realm/Authenticator/Catalina activity. Enable verbose logging in production only temporarily after assessing sensitive-data risks and log volume; never leave TRACE enabled across all live traffic.

To pinpoint failure locations, correlate access logs and app logs with the same correlation ID. If 401 appears only at the reverse proxy, the request may never have entered Tomcat. If Tomcat's access log shows 401 while `FilterChainProxy` logs nothing, suspect a container constraint/Authenticator ahead of the application.

## 18. Additional security baselines to maintain under any model

- **Topology-appropriate end-to-end HTTPS:** protect credentials, session cookies, and tokens; confirm the backend cannot be bypassed directly.
- **Least privilege:** grant only necessary roles/authorities; never reuse Tomcat Manager roles as business user roles.
- **Default-deny for sensitive areas:** cover all URLs/methods, fallback routes, APIs, WebSocket handshakes, and admin resources.
- **Password handling:** use modern password hashing and credential lifecycles aligned with your identity source; keep plaintext passwords out of repositories.
- **MFA/SSO:** when mandated, enforce at the chosen identity layer and test context propagation.
- **CSRF and CORS are distinct:** CORS does not replace CSRF; configure both per client type.
- **Session security:** rotate session IDs at login, handle timeouts/logout cleanly, use secure cookies, and keep session IDs out of URLs/logs.
- **Error hygiene:** never return stack traces, Realm internals, secrets, tokens, or SQL to clients.
- **Proxy defense in depth:** ACLs/WAFs help, yet do not replace authorization inside Tomcat/Spring.
- **Auditing:** log login successes/failures and permission changes with correlation IDs and minimal sensitive data.
- **Patch management:** keep Tomcat, Spring Security, LDAP/OIDC clients, and servlet libraries updated with regression testing.

If Tomcat uses a shared Engine/Host Realm, granting permissions for one application can affect sibling applications under that Realm. Evaluate Realm inheritance before adding users/roles, and isolate Contexts/Hosts/instances when security boundaries differ.

## 19. Selection and deployment checklist

- [ ] Selected one clear authentication owner per URL/client flow.
- [ ] Confirmed exact placement of Tomcat Realm at Engine, Host, or Context.
- [ ] Inventoried all `security-constraint`, `login-config`, and protected HTTP methods.
- [ ] If Spring Security-only, removed overlapping container login rules on the same routes.
- [ ] If using container pre-auth, Spring bridge trusts only container-authenticated `getUserPrincipal()`.
- [ ] Mapped `OPS`/`ADMIN` roles to Spring authorities explicitly without guessing prefixes.
- [ ] Registered `DelegatingFilterProxy`/`FilterChainProxy` **exactly once**.
- [ ] Every `SecurityFilterChain` has explicit matchers/priority plus a protective fallback chain.
- [ ] Verified method security applies to Spring-managed services.
- [ ] Defined login/logout, session fixation, `SecurityContext` persistence, and expiration.
- [ ] Tested CSRF for browser state-changing requests and API token requests.
- [ ] Configured reverse proxy header trust, network ACLs, and TLS accurately.
- [ ] Verified the semantics of `getUserPrincipal()`/`isUserInRole()` in each flow.
- [ ] Tested anonymous, insufficient-role, authorized, all HTTP methods, and URL patterns.
- [ ] Tested URL encoding, `ERROR`/`ASYNC` dispatches, 401/403, and login redirects.
- [ ] Confirmed Spring dependencies match Jakarta Servlet and your Tomcat branch.
- [ ] Verified logs/audits identify whether Tomcat or Spring issued a denial.
- [ ] Prepared runbooks for login failures, timeouts, stale roles, and SSO outages.
- [ ] Prepared rollback plans if migration alters policy or disrupts user sessions.

## Conclusion

Both Tomcat and Spring Security can secure Java web applications, operating at **two distinct points in the request pipeline**. Tomcat container-managed security uses Realms, Authenticators, `security-constraint`, and `login-config`; Spring Security uses a Servlet filter chain, `Authentication`/`SecurityContext`, request matchers, and method security. Overlapping configurations without a clear owner trigger double challenges, mismatched roles, and policy gaps.

The three clean choices are: **container-only** for traditional apps with simple policies; **Spring Security-only** for apps needing multiple login flows, APIs, and business permissions; or **container authentication + Spring pre-authentication** when reusing Realm/SSO identities. Hybrid setups are safe only when trusting the right `Principal`, mapping authorities explicitly, validating sessions/CSRF/logout, and testing both Tomcat and Spring policies. Proxy protection, TLS, cookies, safe logging, and data-layer authorization remain mandatory across every approach.

## References

- [Apache Tomcat 11 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/realm-howto.html)
- [Apache Tomcat 11 — The Realm Component](https://tomcat.apache.org/tomcat-11.0-doc/config/realm.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — The Context Container](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — Pre-Authentication Scenarios](https://docs.spring.io/spring-security/reference/servlet/authentication/preauth.html)
- [Spring Security — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — Servlet API Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/servlet-api.html)
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Jakarta Servlet 6.1 — Specification](https://jakarta.ee/specifications/servlet/6.1/)
