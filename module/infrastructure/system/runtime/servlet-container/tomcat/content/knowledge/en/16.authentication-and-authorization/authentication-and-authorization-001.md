# Container-Managed Security and Application-Managed Security

When a client accesses a Java web application running on **Apache Tomcat**, the system must answer two distinct questions: **who is sending the request?** and **is that requester permitted to perform a specific action?** The first question is *authentication*; the second is *authorization* (access control/permissions). Without separating these two steps, a system might authenticate a user properly yet still allow them to view another user's orders, or accidentally block an entire API after integrating a proxy.

Tomcat supports **container-managed security**: the Servlet container manages part of the login mechanism, establishes the `Principal`, maps roles, and enforces constraints declared in the deployment descriptor or annotations. Another option is **application-managed security**: the application or framework (for example, Spring Security) controls authentication, sessions/tokens, endpoint permissions, and permissions on individual business resources.

In the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module, under the **Authentication and Authorization** chapter, this lesson focuses on the boundary of responsibilities between Tomcat, the Java application, the reverse proxy, and the identity system; typical configuration mechanisms; common pitfalls; and how to choose a strategy that can be operated safely in production.

## 1. Four layers in a secured request

For a request to `GET /orders/42`, a complete design typically checks:

1. **Transport security:** do data and credentials travel properly over HTTPS?
2. **Authentication:** who is the user or service sending the request? What evidence is used—password, session, certificate, or token?
3. **Authorization:** does the authenticated principal have permission to access the endpoint and **order number 42**?
4. **Audit/observability:** does the system record decisions, errors, and the request ID without leaking credentials?

~~~mermaid
flowchart TD
    C[Client] --> TLS[HTTPS / trusted reverse proxy]
    TLS --> T[Tomcat Connector]
    T --> A{Authentication established?}
    A -->|No| CH[Login challenge / redirect / 401]
    A -->|Yes| E{Endpoint policy permits?}
    E -->|No| F[403 Forbidden]
    E -->|Yes| D{Resource/business rule permits?}
    D -->|No| F
    D -->|Yes| S[Servlet / service handles request]
    S --> R[Response with safe audit fields]
~~~

The model above is only a logical flow. When using Spring Security, authentication and policy checks usually reside in the application's filter chain; when using container-managed security, Tomcat's Authenticator/Realm and security constraints participate earlier. Both require permission checks at the business layer when an endpoint accesses specific data.

### 1.1. Authentication differs from authorization

| Concept | Question | Input data | Example |
|---|---|---|---|
| Authentication | Who is making the request? | Credential, session, token, certificate | The user is authenticated as `alice` |
| Authorization | What is allowed? | Principal, roles/scopes, resource, policy | `alice` is allowed to read orders belonging to her tenant |
| Accounting/audit | What action occurred? | Principal, endpoint, outcome, correlation ID | Record the order view action without logging the password |
| Transport protection | Is the channel protected? | TLS, certificate, proxy configuration | Cookies/sessions are not transmitted over an unencrypted connection |

A user with the `ADMIN` role is not automatically allowed to view another tenant's resources. Conversely, a system with a valid API key does not necessarily mean that API key is permitted to write data. **Being authenticated does not mean being authorized to access every resource.**

## 2. Two security management models

### 2.1. Container-managed security

The application declares the URLs to protect, which roles have access, and the login mechanism; Tomcat enforces the policy through the Servlet container.

Key components:

- `WEB-INF/web.xml`: `security-constraint`, `login-config`, `security-role`, optional `security-role-ref`.
- `@ServletSecurity`, `@HttpConstraint`, `@HttpMethodConstraint`: security annotations for servlets according to the appropriate Servlet/Jakarta Servlet version.
- Tomcat `Realm`: authenticates identity and retrieves roles from a user database, LDAP, JDBC, or another source.
- Authenticator: HTTP BASIC, FORM, CLIENT-CERT, or other supported mechanisms.
- Servlet API: `HttpServletRequest.getUserPrincipal()`, `getRemoteUser()`, `isUserInRole()`, `authenticate()`, `login()`, `logout()`.

Advantages: simple URL/role policies, direct integration with the Servlet API, and convenient for traditional WARs operated in a centralized Tomcat environment.

Limitations: permissions by object, tenant, owner, workflow, or dynamic policies often exceed the scope of declarative security constraints. Integrating OIDC/OAuth2, MFA, modern SSO, and token-based APIs is usually easier to organize in a dedicated framework or identity gateway.

### 2.2. Application-managed security

The application or framework authenticates requests and applies policies:

- Filters/interceptors handling session cookies, Bearer tokens, or API keys.
- Login/logout flows coordinated between the application and an identity provider.
- User store or token validation configured inside the application.
- Endpoint-level permissions and business-level checks.
- Policies based on tenant, resource ownership, scope, action, and context.

For example, Spring Security provides `SecurityFilterChain`, authentication providers, session policies, CSRF protections, method authorization, and OAuth2/OIDC resource server integration. These capabilities belong to the **framework and application configuration**, not to Tomcat itself.

Advantages: suitable for complex policies and modern IAM integration. In return, the development team must configure, test, and keep the security stack properly updated.

### 2.3. Comparison table

| Criterion | Container-managed | Application-managed |
|---|---|---|
| Component deciding URL access | Tomcat/Servlet security constraints | Filter chain, middleware, or framework |
| Identity/role source | Tomcat Realm | Authentication provider, IdP, user service |
| Login | BASIC, FORM, CLIENT-CERT, and container-supported mechanisms | Form, session, OAuth2/OIDC, JWT, API key, etc., depending on design |
| Primary configuration | `web.xml`/annotations, Realm, Context/Host/Engine | Application code and framework configuration |
| Per-object/tenant control | Still requires business logic | Typically integrated directly with the business layer |
| Portability | Declarative Servlet API is fairly portable; Tomcat-specific Realms are not | Depends on framework and libraries |
| Operations | Realm, TLS, Container logs + application | Security filter, IdP, tokens/JWK, application, and container |

**Do not assume combining both is automatically "more secure."** Two independent authentication layers can create two out-of-sync principals, repeated challenges, and inconsistent logout behavior. Establish **one authoritative authentication mechanism** per request type, then divide authorization responsibilities intentionally.

## 3. How does container-managed security work?

For a URL protected by a security constraint, the process typically includes:

1. The request arrives at the Tomcat Connector and is mapped to the web application.
2. The container determines which security constraints apply to the URL and HTTP method.
3. If an identity is required and the request is not yet authenticated, the Authenticator initiates the configured login/challenge mechanism.
4. The Realm verifies credentials and provides principal/role information according to its implementation.
5. Tomcat matches the roles in `auth-constraint` against the principal's roles.
6. When permitted, the request enters the Filter/Servlet; the application still checks data-specific permissions.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat Authenticator
    participant R as Realm
    participant S as Servlet
    C->>T: Request protected URL
    T->>T: Match security-constraint
    alt Not authenticated
        T-->>C: BASIC challenge / FORM login flow
        C->>T: Submit credentials
        T->>R: Authenticate and resolve roles
        R-->>T: Principal and roles / failure
    end
    T->>T: Check required role
    alt Role denied
        T-->>C: Access denied (typically 403)
    else Allowed
        T->>S: Request with security identity
        S->>S: Verify resource-specific permission
        S-->>C: Business response
    end
~~~

Note: the response for an unauthenticated user is not always HTTP 401. BASIC may return `401 WWW-Authenticate`; FORM usually redirects/forwards to a login page. With CLIENT-CERT, failures can occur at the TLS layer. Follow the flow of the actual mechanism instead of forcing every login failure into a single HTTP status.

## 4. Configuring security-constraint, security-role, and BASIC

Example of a WAR using Jakarta Servlet 6.0, protecting administrative URLs with the `ADMIN` role:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <security-role>
        <role-name>ADMIN</role-name>
    </security-role>

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Admin endpoints</web-resource-name>
            <url-pattern>/admin/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>ADMIN</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Orders Administration</realm-name>
    </login-config>
</web-app>
~~~

Explanation:

- `url-pattern` selects the web resources to protect, relative to the Context path (do not prepend `/orders` if the WAR is deployed at `/orders`).
- `auth-constraint` specifies the permitted role, here `ADMIN`.
- `security-role` declares the role used by the application; actual users/roles are supplied by the Realm.
- `user-data-constraint` requires an appropriate transport. `CONFIDENTIAL` demands a secure channel according to Servlet/container rules.
- `login-config` selects the HTTP authentication mechanism; BASIC sends a challenge via `WWW-Authenticate` when needed.

Verification command using curl in a TLS-enabled test environment:

~~~bash
curl -i https://app.example.test/orders/admin/status
~~~

With BASIC, a client that has not provided credentials may receive:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Orders Administration"
~~~

The client then retries with valid credentials:

~~~bash
curl --user admin https://app.example.test/orders/admin/status
~~~

`curl --user admin` can prompt for the password interactively; do not put passwords directly on the command line because they can leak via history/process listings. HTTP Basic only Base64-encodes credentials—it **does not encrypt secrets**; HTTPS is mandatory. For newer APIs, BASIC is usually not the preferred choice when OIDC/tokens or mTLS are appropriate.

### 4.1. Constraining by HTTP method

A `web-resource-collection` can restrict not only by URL but also by HTTP method or method omission. For example, an endpoint allowing public reads while requiring a role for writes needs a clearly differentiated policy.

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Write reports</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
        <http-method>POST</http-method>
        <http-method>PUT</http-method>
        <http-method>DELETE</http-method>
    </web-resource-collection>
    <auth-constraint>
        <role-name>EDITOR</role-name>
    </auth-constraint>
</security-constraint>
~~~

This **only** protects the listed methods. GET/HEAD/OPTIONS/PATCH and other methods may not be subject to the same constraint unless additional constraints exist. Use method restrictions only when you have defined a complete policy for every supported method; if default-deny is needed, protect the entire pattern and open permissions only as designed.

Rules can be combined according to the Servlet specification when multiple constraints apply. Do not rely on "first declared rule wins" like a simple firewall; test the actual URL-method matrix on the target Tomcat instance.

### 4.2. Empty auth-constraint vs. omitted auth-constraint

Distinguish between:

~~~xml
<!-- Has auth-constraint with no roles declared:
     denies access according to Servlet rules. -->
<auth-constraint />
~~~

and a `security-constraint` **without** an `auth-constraint`: that configuration does not itself require the user to belong to a role. The latter may still require transport protection (HTTPS) but does not mean the endpoint is protected by authentication.

Do not use a configuration missing `auth-constraint` and assume every route now requires login. For an "any authenticated user" policy, use the representation supported by the Servlet specification/container version (such as the special role where appropriate), and check the case where a role is explicitly declared with that special name.

### 4.3. Role naming and Principal

Role names such as `ADMIN`, `EDITOR`, and `SUPPORT` are simply names agreed upon by the application and the Realm. Tomcat does not automatically treat the `ADMIN` role as granting all business permissions. An account must be authenticated and have the exact role string returned by the Realm.

Roles should have clear scope and meaning: `REPORT_READER` differs from `BILLING_APPROVER`. Avoid creating a single "superuser" role and reusing it across every integration when permissions can be separated.

## 5. Tomcat Realm: source of identities and roles

A **Realm** is the Tomcat component used to support authentication and role lookup. A Realm can be attached at the Engine, Host, or Context level depending on configuration and whether identities are shared across applications.

~~~mermaid
flowchart LR
    C[Client credentials] --> AU[Tomcat Authenticator]
    AU --> RE[Realm]
    RE --> DB[(Identity store)]
    DB --> RE
    RE --> P[Principal and role information]
    P --> SC[Security constraint evaluation]
    SC --> SV[Servlet request]
~~~

Some typical implementations:

| Realm | Data and purpose | Considerations |
|---|---|---|
| `UserDatabaseRealm` / `MemoryRealm` | User/role list in Tomcat's user database | Convenient for demos and small admin setups; not a modern large-scale IAM |
| `DataSourceRealm` | Reads users/roles from a database via DataSource | Requires proper SQL schema, pooling, least-privilege DB permissions, and credential hashing |
| `JDBCRealm` | Legacy JDBC mechanism | Consider DataSource/pooling and Tomcat branch recommendations |
| `JNDIRealm` | Identity/roles via a directory service such as LDAP | Protect LDAP with TLS, verify group mapping, timeouts, and availability |
| `JAASRealm` | JAAS integration | Requires understanding JAAS LoginModule, lifecycle, and security context |
| `CombinedRealm` | Combines multiple Realms | Requires designing precedence, failure semantics, and operating multiple backends |
| `LockOutRealm` | Wraps a Realm to limit brute-force attempts at the container level | Does not replace rate limiting and credential-stuffing protection at the gateway/IdP |

Exact implementation names and attributes depend on the Tomcat version. Check the corresponding Realm documentation before deploying.

### 5.1. Example using a user database for a lab

Tomcat can manage users and roles in `conf/tomcat-users.xml`. Example **for an isolated test environment only**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<tomcat-users>
    <role rolename="ADMIN" />
    <user username="demo-admin"
          password="lab-only-change-me"
          roles="ADMIN" />
</tomcat-users>
~~~

This file only illustrates the relationship between user and role, not a guide to storing plaintext passwords in production. With `UserDatabaseRealm`, ensure the Realm and UserDatabase resource are configured appropriately in Tomcat. Use a centrally managed identity store, password hashing compatible with the Realm/credential handler, TLS, file permissions, and account lockout aligned with organizational policy.

Accounts protecting **Tomcat Manager/Host Manager** have separate administrative roles (for example, `manager-gui`, `manager-script`); do not mix container operational permissions with the application's business `ADMIN` role. Never allow demo accounts to reach production.

### 5.2. A Realm does not automatically provide per-object permission checks

A Realm can determine that Alice holds the `REPORT_READER` role. However, it usually does not know which tenant order number 42 belongs to, or whether that report is locked by a workflow. Even when a URL is permitted by the container, the service must check ownership/tenant relationships or the corresponding policy on the data.

### 5.3. At which level should a Realm be placed?

- **Context-level:** each WAR can have its own policy or user store; reduces blast radius when multiple distinct applications exist.
- **Host-level:** multiple Contexts under one Host can share a common identity configuration when appropriate.
- **Engine-level:** wider scope of impact; requires strict change management.

Placing a Realm at a higher level does not mean webapps automatically share sessions/logins. Sessions are typically bound per Context, and SSO across applications requires an explicit mechanism, such as an IdP or specifically configured SSO support.

## 6. Servlet container FORM authentication

For browser-based applications, container-managed `FORM` authentication lets Tomcat handle a login flow using an HTML form, a Realm, and a session.

### 6.1. Declaring login-config

In `WEB-INF/web.xml`:

~~~xml
<security-role>
    <role-name>REPORT_READER</role-name>
</security-role>

<security-constraint>
    <web-resource-collection>
        <web-resource-name>Reports area</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>REPORT_READER</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<login-config>
    <auth-method>FORM</auth-method>
    <form-login-config>
        <form-login-page>/login.jsp</form-login-page>
        <form-error-page>/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>
~~~

The login page and error page must be servable by the container to unauthenticated users and must not sit inside a protected path that causes a redirect/challenge loop. In real designs, place them in a separate location and test flows starting without a session, with an expired session, and with failed logins.

### 6.2. Form with special parameter names

Example `login.jsp`:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" %>
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><title>Sign In</title></head>
<body>
    <form method="post"
          action="${pageContext.request.contextPath}/j_security_check">
        <label for="username">Username</label>
        <input id="username" name="j_username"
               type="text" autocomplete="username" required>
        <label for="password">Password</label>
        <input id="password" name="j_password"
               type="password" autocomplete="current-password" required>
        <button type="submit">Sign In</button>
    </form>
</body>
</html>
~~~

In container-managed FORM authentication, `j_security_check` and the parameter names `j_username`/`j_password` form the contract with the Authenticator. **You do not write your own Servlet to handle `j_security_check`** when using the standard FORM mechanism. Password verification belongs to the Realm.

The code above illustrates only the minimal FORM part; a production page needs CSP, clickjacking protection, error messages that do not reveal account existence, rate limiting, and policies protecting the login flow. With HTML/JSP, always contextually escape dynamic data and avoid writing passwords to logs.

### 6.3. Saved requests and sessions

Container FORM authentication can save the original request details, send the user to the login page, and then resume access to the protected resource after successful authentication. Because this process can depend on the session and request body, test:

- Users opening protected pages in multiple tabs.
- Session expiration while the login form is open.
- Original requests that are POSTs with large bodies or streaming payloads.
- A load balancer routing requests to a different node.
- Redirecting back to the correct HTTPS URL behind a reverse proxy.

Do not assume FORM authentication suits every REST API. For an API client expecting JSON, an HTML login page or `302` redirect is usually not an appropriate contract; choose a dedicated API mechanism instead.

## 7. BASIC, DIGEST, and CLIENT-CERT

### 7.1. HTTP BASIC

With BASIC, the client sends credentials in `Authorization: Basic ...` and the container validates them through the Realm. The header uses Base64, so username/password can easily be recovered without TLS.

Use BASIC for internal administrative endpoints or tooling only when there is a clear reason, TLS is mandatory, credentials are protected, and rate limiting is in place. Do not store passwords in URLs, logs, traces, or command lines.

### 7.2. HTTP DIGEST

DIGEST is a historical HTTP authentication mechanism using a challenge/response model to avoid sending the password directly like BASIC. However, traditional DIGEST algorithms and configurations have compatibility and security limitations; DIGEST should not be treated as a substitute for HTTPS. Check Tomcat/JDK and supported hash mechanisms before using it. For new applications, prefer TLS combined with modern IAM mechanisms instead of building login around DIGEST.

### 7.3. CLIENT-CERT

CLIENT-CERT relies on a client certificate in TLS to establish identity. Tomcat must have a TLS Connector configured to verify client certificates, an appropriate CA/truststore, and a Realm capable of mapping the certificate to a principal/role.

~~~mermaid
flowchart LR
    C[Client with certificate] --> TLS[TLS handshake]
    TLS --> V[Trust validation]
    V --> M[Map certificate to identity]
    M --> R[Realm roles]
    R --> S[Protected Servlet]
~~~

Necessary elements:

- Verify the chain and trust anchor; maintain a revocation/rotation plan.
- Distinguish client certificates from server certificates.
- Rules for mapping certificate subject/SAN to a user or service identity.
- Check expiration, revocation policy, and grant appropriately scoped permissions.
- If TLS terminates at a reverse proxy, do not treat a client-supplied header containing a certificate name as proof of mTLS.

When a proxy verifies mTLS and forwards the identity to the backend, a trust boundary must be established: the backend accepts traffic only from the trusted proxy, the proxy strips client-supplied identity headers, and the application validates the data source rather than trusting any arbitrary `X-Client-Cert` or `X-User`.

## 8. Servlet APIs that inform the application of user and role

Once the container authenticates a request, `HttpServletRequest` provides typical methods:

| Method | Meaning |
|---|---|
| `getUserPrincipal()` | Principal of the user currently authenticated by the container, or null if unauthenticated |
| `getRemoteUser()` | Name of the user authenticated by the container, or null |
| `getAuthType()` | Authentication mechanism recorded by the container |
| `isUserInRole(String role)` | Checks whether the user belongs to a logical role referenced by the application |
| `authenticate(HttpServletResponse)` | Requests the container to authenticate the request using the current mechanism |
| `login(username, password)` | Programmatically asks the container to log in using a supported mechanism |
| `logout()` | Notifies the container to clear the request's authentication context per the Servlet contract |

### 8.1. Example of reading identity after container authentication

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.security.Principal;

@WebServlet("/me")
public class MeServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        Principal principal = request.getUserPrincipal();
        if (principal == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("Authenticated");
        response.getWriter().println(
                "May read reports: " +
                request.isUserInRole("REPORT_READER"));
    }
}
~~~

This is an example of reading a role for learning purposes. Production applications **should not** return full identity/role details, stack traces, or sensitive security metadata to users just for debugging. To block an endpoint when a role is missing, use declarative constraints or an explicit authorization check.

### 8.2. security-role-ref and logical roles

A Servlet can use `security-role-ref` to map a role referenced in code to an actual application role:

~~~xml
<servlet>
    <servlet-name>reportServlet</servlet-name>
    <servlet-class>com.example.ReportServlet</servlet-class>
    <security-role-ref>
        <role-name>reader</role-name>
        <role-link>REPORT_READER</role-link>
    </security-role-ref>
</servlet>
~~~

Inside this Servlet, `request.isUserInRole("reader")` is mapped to the `REPORT_READER` role per the descriptor. This supports reusing a Servlet with different logical role names, though the mapping and actual role declarations must be verified.

### 8.3. authenticate(), login(), and logout()

`request.authenticate(response)` asks the container to perform authentication if needed; it may trigger a challenge or login flow. Do not call it on an already committed response and expect the browser to be redirected normally to a login form.

`request.login(username, password)` is not a universal login API for JWT/OIDC. It interacts with container authentication/Realm according to the Servlet contract and can fail when the current mechanism does not support it or the request is in an invalid state.

`request.logout()` handles container authentication; **it does not necessarily clear every application session, token, or cookie**. When designing session-based logout, decide how to invalidate the session, delete application-managed cookies, revoke refresh tokens if any, and synchronize behavior with the identity provider. Do not simply call `logout()` and assume all external tokens are revoked.

## 9. Using annotations instead of XML

The Servlet specification provides annotations describing constraints on a Servlet:

~~~java
import jakarta.servlet.annotation.HttpConstraint;
import jakarta.servlet.annotation.HttpMethodConstraint;
import jakarta.servlet.annotation.ServletSecurity;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/reports/*")
@ServletSecurity(
    value = @HttpConstraint(
        rolesAllowed = {"REPORT_READER"}),
    httpMethodConstraints = {
        @HttpMethodConstraint(
            value = "POST",
            rolesAllowed = {"REPORT_EDITOR"})
    }
)
public class ReportServlet extends HttpServlet {
    // doGet, doPost...
}
~~~

Meaning: the default constraint applies the `REPORT_READER` role; POST has the `REPORT_EDITOR` role policy per the annotation. Read how default and method-specific constraints are combined in the Servlet specification. If HTTPS is required, use `transportGuarantee` in the annotation or declare the corresponding `user-data-constraint`.

**Note:** This `@ServletSecurity` annotation differs from `@RolesAllowed` in other method-authorization systems. Plain Tomcat does not automatically enforce arbitrary Spring, CDI, EJB, or JAX-RS security annotations on arbitrary service methods just because the annotation library is on the classpath.

### 9.1. Annotations do not protect every Filter and business resource

Annotations attach to a Servlet registration and URL mapping according to their rules. If a Filter handles the request before the Servlet, or the application dispatches/forwards to another resource, verify that policy is applied at the proper entry point.

The deployment descriptor can override or interact with annotations according to Servlet rules. Avoid declaring two conflicting sets of policies in XML and annotations and guessing the outcome; maintain a security matrix test suite using real HTTP requests.

## 10. Application-managed security: separating the layers

A common architecture using a security framework:

~~~mermaid
flowchart TD
    REQ[HTTP Request] --> FLT[Security filter chain]
    FLT --> IDENT[Authentication provider / token validation]
    IDENT --> ENDPOINT[Endpoint policy]
    ENDPOINT --> CTRL[Controller / Servlet]
    CTRL --> SVC[Business authorization]
    SVC --> DB[(Database)]
    SVC --> AUD[Audit decision]
~~~

Filter-chain policies typically answer "is this request authenticated?" and "which role/scope is allowed to call this route?". The service layer confirms "is this principal allowed to modify this specific record?".

Business logic example:

~~~java
public final class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public Order getForTenant(long orderId, String tenantId) {
        Order order = repository.findByIdAndTenantId(orderId, tenantId)
                .orElseThrow(() ->
                        new ResourceNotFoundException("Order not found"));
        return order;
    }
}
~~~

This snippet illustrates the logic; it is not a complete compilable class without `OrderRepository`/`Order`/the exception. The key part is querying/enforcing the tenant constraint at the data layer rather than relying solely on the `USER` role to grant access to all orders.

If a tenant ID can arrive from a client-supplied header, verify that the tenant genuinely belongs to the authenticated principal. Never treat `X-Tenant-Id` as a trusted source without accompanying binding or authentication/authorization checks.

### 10.1. Framework Principal may differ from container Principal

When an application uses Spring Security or a custom filter, identity may be stored in the framework's security context. `request.getUserPrincipal()` may or may not be wrapped/integrated by the framework depending on configuration. Do not infer that Tomcat's Realm verified a token simply because a Controller sees a framework Authentication object.

Conversely, container-managed BASIC/FORM does not automatically populate Spring Security's `SecurityContextHolder` under every configuration. If both must be integrated, designate one primary principal source, define how context is bridged, and test login, logout, error, async, and forward flows.

### 10.2. Do not write a crypto/security framework from scratch unnecessarily

An application can use a Filter to protect routes, but building password hashing, token signing, session fixation protection, CSRF, cookie policies, and key rotation from scratch is risky. Use well-maintained libraries/frameworks and an appropriate IdP with tested security configurations.

A custom Filter that reads `Authorization` and compares a token string against a value in a configuration file is not a production-ready design. You need secret management, expiration, rotation, revocation or scope policies, safe logging, and brute-force/replay controls.

## 11. Spring Security example protecting URLs and roles

Example for a Spring Boot application compatible with modern Spring Security:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class WebSecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**", "/login").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .requestMatchers("/reports/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(form -> form.permitAll())
            .logout(logout -> logout.permitAll());

        return http.build();
    }
}
~~~

This configuration only illustrates **URL rules**; it does not include a user store, password encoder, session management, or production login page. Appropriate Spring Security dependencies and authentication providers are required. Lambda syntax and method signatures must be checked against the actual Spring Security version.

`hasRole("ADMIN")` in Spring Security, by common convention, requires the `ROLE_ADMIN` authority; this is **not automatically equivalent** to the Tomcat Realm role name `ADMIN`. `hasAuthority("ADMIN")` checks the exact authority string when the policy intentionally uses that name. Standardize the mapping across IdP groups, container roles, and framework authorities.

Key takeaways from the example:

- Public routes are opened intentionally; all other routes default to `denyAll()` unless explicitly permitted.
- `/admin/**` requires the corresponding role.
- `/reports/**` requires an authenticated user, yet the service must still verify permissions on the specific report.
- Login/logout are handled by the framework; do not simultaneously declare a separate container FORM login for the same flow without an integration design.

### 11.1. A Spring Security filter does not replace container TLS

The framework can require HTTPS requests via its configuration, but the TLS handshake, certificate chain, reverse proxy, and trust boundary remain operated by Tomcat/infrastructure. Understand both the application side and the Connector/proxy side.

### 11.2. Do not disable CSRF just because an example uses REST

Applications using browser session cookies typically need CSRF protection for state-changing operations. Consider disabling CSRF on stateless APIs only when authentication genuinely does not rely on credentials automatically attached by the browser and after analyzing CSRF risks across all endpoints. For applications serving both browsers and machine-to-machine clients, separate security filter chains/policies per flow if supported by the framework.

## 12. Session-based authentication and its risks

With FORM login or a session-based framework, the server associates the current request with a session. Browsers typically carry the session identifier via the `JSESSIONID` cookie or another framework-provided cookie.

### 12.1. A cookie is not the identity itself

A session cookie is usually just a key referencing server-side session state. It remains a **bearer secret**: anyone holding a valid key can hijack the session if no additional controls exist. Therefore:

- Enable `Secure` when serving strictly over HTTPS.
- Enable `HttpOnly` to reduce JavaScript access to the cookie (does not replace XSS prevention).
- Choose `SameSite` appropriately for login flows, CSRF, and cross-site use cases.
- Scope `Path`/`Domain` tightly, avoiding overly broad sharing.
- Rotate/change the session ID after authentication or privilege changes.
- Configure session timeout and invalidation aligned with risk level.
- Never log cookies or session identifiers.

Tomcat and frameworks support various cookie attributes and session ID rotation mechanisms, though configuration details vary by version. Check `CookieProcessor`, session configuration, and your security framework before copying any snippet.

### 12.2. Session fixation

Session fixation occurs when an attacker tricks a victim into using a session ID known to the attacker, and the application retains that same ID after login. A standard mitigation is **changing the session ID after successful authentication**, for example via `HttpServletRequest.changeSessionId()` in an application-managed flow when a valid session exists.

Do not call `changeSessionId()` repeatedly on every request: doing so adds overhead and disrupts concurrent requests. Container-managed authenticators and frameworks often include their own session fixation protections; verify the actual configuration instead of layering redundant calls.

### 12.3. Logout and session invalidation

A session-based logout flow may include:

1. Invoking the logout mechanism of the appropriate authentication layer.
2. Invalidating the `HttpSession` if appropriate and clearing the security context.
3. Deleting application cookies using matching Path/Domain/SameSite when needed.
4. Revoking or marking refresh tokens expired if applicable.
5. Redirecting to an appropriate page without exposing internal data.

`session.invalidate()` only affects the session in that Context; it does not automatically log the user out of a central IdP or revoke access tokens issued outside the application.

### 12.4. Multi-node Tomcat

With multiple nodes behind a load balancer, session-based authentication requires a plan for sticky sessions, replication, or an external session store. If a login request lands on node A and the next request hits node B without the corresponding state, the user may be prompted to log in again.

Do not confuse session synchronization with Realm user/role synchronization: they are two distinct concerns. Centralizing identity does not automatically synchronize sessions across WARs.

## 13. Token-based authentication: JWTs, opaque tokens, and OAuth2/OIDC

API applications commonly use `Authorization: Bearer <token>`. A token may be a self-contained JWT with claims or an opaque token requiring introspection. These tokens **are not automatically verified by the default Tomcat Realm merely because an Authorization header is present**. Verification belongs to the application/framework, gateway, or a dedicated integration component.

### 13.1. Validating JWTs properly

If the framework acts as a resource server, configure appropriate checks:

- Signature using an allowed algorithm; do not unconditionally trust the algorithm header from the token.
- Keys/JWKs fetched from a trusted issuer with a rotation plan.
- `iss` (issuer) and `aud` (audience) matching the target service.
- `exp`, `nbf`, time, and appropriate clock skew.
- Verified scopes/roles from claims with a clear mapping policy.
- Token type limits, token lifetime limits, and `jti`/replay policies where required by business logic.
- Never expose tokens in logs, URLs, or error messages.

Do not decode a JWT Base64 payload and treat its claims as true. **Decoding is not verifying.** Also do not accept a JWT issued by an IdP for a different service solely because the signature is valid; verify audience and issuer.

### 13.2. Opaque tokens

With opaque tokens, the application typically calls an introspection endpoint or verification mechanism at the authorization server. Design timeouts, controlled short-lived caching, revocation handling, and fallback behavior when the IdP is unavailable. If a token cannot be verified, **fail closed** for protected endpoints rather than degrading into anonymous success.

### 13.3. OAuth2 and OIDC are not synonymous

OAuth2 is primarily an authorization delegation framework; OpenID Connect adds an identity layer and the ID token. An ID token used to confirm client login **is not by default** a valid access token for calling every API. A resource server must receive the token intended for it and validate it according to its IdP contract.

Avoid writing OAuth2/OIDC flows by hand; use libraries supporting PKCE, state/nonce, redirect URI validation, discovery, JWK rotation, and proper logout/session policies. For web applications, cookies/sessions in a BFF may be preferable to holding long-lived tokens in the browser.

## 14. URL-level authorization does not replace object-level authorization

Suppose `GET /orders/42` requires the `ORDER_READER` role. The container or framework can establish that the user holds that role, but it still has not answered **which user or tenant owns order 42**.

This gap commonly leads to *Broken Object Level Authorization* (BOLA/IDOR). User A changes the ID from 42 to 43 and inadvertently reads user B's order if the application only checks roles at the URL level.

~~~mermaid
flowchart TD
    A[Authenticated principal] --> B{Has ORDER_READER role?}
    B -->|No| D[Deny]
    B -->|Yes| C{Order belongs to authorized tenant/owner?}
    C -->|No| D
    C -->|Yes| E[Read order and return permitted fields]
~~~

Policies typically must account for:

- **Subject:** principal, tenant, groups, account status, delegation.
- **Action:** read, create, update, delete, approve, export.
- **Resource:** object type, owner, tenant, classification, status.
- **Environment:** time, access channel, network trust, MFA assurance if required.

Do not rely solely on roles to determine row-level data permissions. For write operations, embed owner/tenant conditions into the query or transaction when race protection is needed:

~~~sql
UPDATE orders
SET note = ?
WHERE id = ?
  AND tenant_id = ?
  AND status = 'DRAFT';
~~~

Check the updated row count. If it is 0, the resource may not exist, may not belong to the tenant, or may no longer be in a valid state; choose the response according to your security policy and UX. For critical operations, use transactions, locking, or optimistic versioning to protect permissions and data against concurrent updates.

### 14.1. 404 or 403 when an object does not belong to the user?

`403 Forbidden` indicates the principal is not permitted; `404 Not Found` may be used to avoid leaking object existence in multi-tenant APIs. The choice depends on the API contract and threat model. Regardless of the status returned, the backend must **never return another party's data** and must not allow response times or error bodies to leak excessive information.

### 14.2. Authorization in the service layer

Place critical policies in the service/use-case layer, not only in the Controller. If the same business operation is invoked via HTTP, scheduled jobs, messaging, or internal APIs, a rule living only in a web filter can be bypassed. Design a policy service or use-case boundary that explicitly takes an authenticated principal as input.

## 15. HTTPS, reverse proxies, and the security transport boundary

In production, requests may traverse:

~~~text
Browser --HTTPS--> Load balancer / reverse proxy --HTTP or HTTPS--> Tomcat
~~~

In a TLS termination model at the proxy, Tomcat may receive HTTP from the proxy even though the browser used HTTPS. If `CONFIDENTIAL` is configured but Tomcat does not recognize that the external request was HTTPS, it may redirect unnecessarily, enter a loop, or generate URLs with the wrong scheme.

### 15.1. Trusting forwarded headers

Headers like `X-Forwarded-For`, `X-Forwarded-Proto`, or the standard `Forwarded` header are **data sent by another hop**. They are trustworthy only when:

1. The Tomcat backend does not allow public clients to connect directly bypassing the proxy.
2. The proxy strips or overwrites forwarded headers sent by untrusted clients.
3. Tomcat trusts only managed proxy/IP addresses for applying those headers.
4. The network layer between proxy and backend is protected appropriately for the threat model.

Tomcat provides `RemoteIpValve` to interpret certain headers from trusted proxies. Illustrative example:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       protocolHeaderHttpsValue="https"
       internalProxies="10\.0\.0\.15" />
~~~

The proxy address is an example; replace it with the actual IP set and verify the regex is accurate. Do not copy an overly broad regex and end up trusting any user-forged `X-Forwarded-Proto: https`. Connector settings like `proxyName`, `proxyPort`, `scheme`, and `secure` serve other purposes; choose the right mechanism for your topology rather than enabling everything.

### 15.2. HSTS, certificates, and truststores

- For public HTTPS, manage certificates and private keys securely; automate renewal and monitor expiration dates.
- Consider HTTP Strict Transport Security (HSTS) only after **every related domain/subdomain** genuinely supports HTTPS; misconfiguration can lock users into broken endpoints.
- For mTLS, manage truststores and certificate mappings, checking revocation/rotation.
- Verify post-login links and redirects always use valid schemes and hosts.
- Do not log full Authorization headers, cookies, session IDs, or client certificates.

`transport-guarantee=CONFIDENTIAL` can help enforce secure connections at the Servlet container level, but it does not automatically configure a TLS Connector, valid certificates, and trust boundaries across hops. Container security must go hand in hand with TLS operations.

## 16. CSRF, XSS, CORS, and related protections

### 16.1. CSRF with cookie-based authentication

If the browser automatically sends a session cookie with requests, another site might trick the browser into issuing state-changing requests. Typical mitigations include:

- CSRF tokens bound to the session/request and verified by the server.
- Appropriate `SameSite` cookie attributes, not used as the sole defense in all flows.
- Checking `Origin`/`Referer` where appropriate.
- Never using GET for state-changing operations.
- Restricting content types and CORS according to the use case.

Do not assume container-managed FORM authentication provides complete CSRF protection for **all business operations**. If the application has forms updating data, verify the framework's CSRF mechanism or design appropriate defenses.

### 16.2. XSS can break session security

`HttpOnly` prevents JavaScript from reading cookies in many browsers, yet an XSS vulnerability can still perform actions using the active session or read data rendered on the same origin. Apply contextual output encoding, prevent HTML/JS injection, enforce an appropriate CSP, and limit sensitive data in the DOM.

### 16.3. CORS is not an authentication mechanism

CORS is a browser policy for cross-origin requests. Configuring `Access-Control-Allow-Origin` does not prove a user is logged in or authorized to access an object. Non-browser HTTP clients can call APIs without being constrained by CORS.

Never return `Access-Control-Allow-Origin: *` alongside credentials for cookie-authenticated APIs, and do not treat a CORS allowlist as a substitute for session/token validation. When a proxy or Filter handles OPTIONS preflight requests, ensure route policies do not inadvertently let OPTIONS determine permissions for other methods.

### 16.4. Security headers and error details

Headers such as `Content-Security-Policy`, `X-Content-Type-Options`, `Referrer-Policy`, `Strict-Transport-Security`, and `Cache-Control` for sensitive responses play a supporting role. Specific values must fit the application and proxy; do not apply overly broad CSP policies or block legitimate resources without testing.

Avoid returning stack traces, database table names, `CATALINA_BASE` paths, Realm configurations, or internal role lists in error responses. Client-facing errors should be concise; internal logs should carry a request ID for operational investigation.

## 17. Filter mapping, async dispatch, and unexpected paths

For application-managed security via `Filter`, policies must cover the appropriate dispatch types: `REQUEST`, `FORWARD`, `INCLUDE`, `ASYNC`, and `ERROR` where relevant. Example:

~~~xml
<filter-mapping>
    <filter-name>securityFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ASYNC</dispatcher>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
~~~

This is an illustrative excerpt assuming the Filter is declared elsewhere with appropriate `async-supported`. Do not copy dispatcher types blindly: a Filter may need to run on REQUEST while re-running on ASYNC/ERROR could cause double-authentication or state errors. Conversely, if an application only protects the initial request and dispatches internally to an unprotected endpoint, unexpected entry paths can appear.

Safety rules:

- Map out every route, dispatch, and Filter registration (including annotations/dynamic registrations).
- Test how `FORWARD`/`INCLUDE` are handled for JSPs under `WEB-INF`.
- With async processing, do not assume `ThreadLocal` security contexts propagate automatically to new threads.
- Use framework-supported context propagation helpers and clean up in `finally`.
- Place business authorization in services so it does not rely solely on HTTP entry paths.

Servlet security constraints apply according to container rules for URLs/methods, but supporting code and background tasks are not automatically protected just because an endpoint Servlet has an annotation.

## 18. Responses when unauthenticated vs. denied

| Scenario | Typically appropriate HTTP response | Notes |
|---|---|---|
| API missing access token or invalid token | `401 Unauthorized` | May include `WWW-Authenticate` per the auth scheme standard |
| Authenticated user lacks permission | `403 Forbidden` | Do not disclose overly detailed internal policies |
| Resource does not belong to tenant, hiding existence | `404 Not Found` may be appropriate | Still requires genuine permission checks in DB/service |
| Container FORM requires login | Redirect/forward to login page | Do not force this HTML flow into JSON 401 |
| HTTP BASIC missing credentials | `401` and challenge | Protect transport with HTTPS |
| Invalid mTLS certificate | Handshake failure or response at TLS/proxy layer | May have no application HTTP response |
| Locked user or temporary IdP outage | Depends on architecture; auth/service unavailable error | Never fail-open for protected endpoints |

Do not confuse authentication errors with CORS errors (browsers may report network/CORS errors even when the backend returns 401 or 403). Inspect response headers, proxy logs, and backend logs together. Do not automatically retry password logins in a loop when an account is locked.

## 19. Choosing an appropriate strategy

| Use case | Usually reasonable choice | Reason |
|---|---|---|
| Internal WAR on centralized Tomcat, simple roles | Container-managed Realm + constraints | Easy Servlet API integration and centralized operations |
| Web UI with IdP/OIDC and MFA | Application-managed framework or identity gateway | Supports modern login flows and session policies |
| REST API for mobile/microservices using access tokens | Resource-server framework/token validation | Avoids HTML FORM and supports scopes/audiences |
| Service-to-service requiring mTLS | Infrastructure mTLS + application identity/policy | Authenticates workloads and controls per-API permissions |
| Multi-tenant with per-object permissions | Business authorization layer regardless of auth mechanism | URL roles cannot establish ownership |
| Legacy app using Tomcat FORM/BASIC | May keep temporarily with an upgrade roadmap | Avoids rewriting IAM in a single uncontrolled deploy |

Selection criteria:

1. Who owns identities and permissions: Tomcat admins, the IAM team, or the development team?
2. Are OAuth2/OIDC, SSO, MFA, or certificate-based identities required?
3. Do API clients and browsers share the same origin?
4. Are per-resource/tenant permissions or frequent permission changes required?
5. Are there multiple Tomcat nodes, multiple WARs, or multiple services?
6. Who manages auditing, logout, account lockout, key rotation, and incident response?

Do not switch to application-managed security just because it is "newer" if a simple Tomcat Realm model fully satisfies policy. Conversely, do not force JWT/OIDC into a custom Realm merely to keep all configuration in `server.xml` when a dedicated security framework is clearer.

## 20. Matrix testing of security policies

Configuration files alone do not prove an endpoint is secure. Test **principal × URL × method × resource owner × session/token state**.

Example policy:

| Request | Anonymous | REPORT_READER | REPORT_EDITOR | ADMIN |
|---|---|---|---|---|
| GET `/public/info` | Allow | Allow | Allow | Allow |
| GET `/reports/summary` | Deny | Allow | Allow if granted read permission | Per policy |
| POST `/reports/summary` | Deny | Deny | Allow | Per policy |
| GET `/admin/audit` | Deny | Deny | Deny | Allow |
| GET `/orders/42` same tenant | Deny | Per order permission | Per order permission | Per object permission |
| GET `/orders/42` different tenant | Deny | Deny | Deny by default | Allow only if multi-tenant policy permits |

Values in the table are illustrative only. Do not assume `ADMIN` is automatically allowed on every request; role inheritance and superuser policies must be defined explicitly. For each row, verify status codes, non-leaking response bodies, and proper decision logs.

### 20.1. Less-tested cases that frequently break

- Sending no cookie/token.
- Sending expired tokens, wrong issuer, wrong audience, or invalid signature.
- Locked accounts with an active old session.
- User having a role revoked between two requests.
- Requests using HEAD, OPTIONS, PATCH, or unusual methods alongside GET/POST.
- URLs with unusual encoding, dots, extra slashes, or proxy rewrites.
- Endpoints not mapped to a Servlet yet still serving static resources.
- Forwarding to JSPs inside `WEB-INF` or dispatching via ERROR/ASYNC.
- Logging in and rotating sessions; logging out and retrying old cookies/tokens.
- Two tenants with adjacent predictable object IDs.
- Proxy disconnect or IdP unavailability mid-request.

### 20.2. deny-uncovered-http-methods

Where supported by the Servlet specification, a deployment descriptor can declare:

~~~xml
<deny-uncovered-http-methods />
~~~

Its purpose is to reject HTTP methods not covered by matching constraints on the relevant URL, preventing other methods from becoming unprotected entry points when only GET/POST are listed. It **does not replace** explicit policy design for all URLs or method-matrix testing.

Before enabling it, test OPTIONS/preflight, HEAD, and all methods genuinely needed by the API to avoid unintended integration failures. Do not rely solely on an application filter when the container/proxy might interpret URLs/methods differently.

### 20.3. Testing BASIC over HTTPS

With an app at `/orders` and endpoint `/admin/status`:

~~~bash
# Unauthenticated: inspect challenge/status.
curl -i https://app.example.test/orders/admin/status

# Sign in with BASIC: curl prompts for password interactively.
curl -i --user demo-admin https://app.example.test/orders/admin/status
~~~

Do not place passwords/tokens in commands recorded in shell history or CI logs. Outcomes depend on the configured Realm and roles, so maintain at least two test users: one with the role and one without. Never use Tomcat Manager operational accounts to test business permissions.

### 20.4. Testing directly against the backend and through the proxy

If a URL is protected behind a reverse proxy, check all of the following:

1. Does the public HTTPS URL return the expected status/redirects?
2. Is the backend reachable publicly bypassing the proxy?
3. Does the proxy strip client-supplied identity headers?
4. Does the backend see the correct scheme/host after enabling `RemoteIpValve` or equivalent?
5. Do the login page, OIDC callbacks, and cookie domain/path work on the public domain?

If the backend receives HTTP from the proxy while the application trusts any `X-Forwarded-Proto` and `X-User`, a client with direct backend access can bypass the trust boundary. Secure the network and handle headers consistently.

## 21. Logging, monitoring, and security auditing

A production system needs visibility into authentication failures, authorization denials, and identity backend errors without leaking credentials.

### 21.1. Fields to log

- Timestamp and request/correlation ID.
- Context path, normalized endpoint pattern, HTTP method.
- Outcome: `AUTH_SUCCESS`, `AUTH_FAILURE`, `ACCESS_DENIED`, `TOKEN_INVALID`, `SESSION_EXPIRED`.
- Normalized or pseudonymized identity key in accordance with data protection policies.
- Authentication source (Tomcat Realm, IdP, framework), without secrets.
- Relevant policy/role/scope at the level needed for auditing.
- Reason as an **internal error code**, without exposing verification data to the client.
- Latency of Realm, LDAP/DB, JWK retrieval, or introspection.

Illustrative structured log example:

~~~text
timestamp=2026-11-28T10:00:00Z
request_id=8f23d2c1
context=/orders
route=/admin/status
method=GET
principal=account:internal-471
decision=ACCESS_DENIED
reason=ROLE_MISSING
auth_source=tomcat-realm
~~~

Never log: passwords, Authorization headers, Bearer tokens, `JSESSIONID`, refresh tokens, private keys, full client certificates, or complete login request bodies.

### 21.2. Metrics to monitor

| Metric | Operational meaning |
|---|---|
| Login success/failure rate | Detects configuration errors and brute-force/credential stuffing |
| 401/403 per endpoint, not just totals | Distinguishes expected blocks from regressions |
| Realm/IdP latency and availability | Detects bottlenecks when auth depends on LDAP/DB/network |
| Session count/expiry and logout rate | Detects session anomalies |
| Token validation failures by reason | Wrong audience, key rotation, expiration, signature |
| 302 redirect loops and 400/500 on callbacks | Scheme, cookie, or login flow errors |
| Tomcat connector active threads/requests | Correlates security incidents with container capacity |
| Rate-limit denials | Detects abuse or overly strict thresholds |

Alerts based solely on 401 rates can false-alarm because legitimate clients may probe endpoints before logging in. Use baselines, critical endpoints, and sudden spikes to triage.

### 21.3. Auditing after role changes

When revoking admin privileges or locking an account, verify enforcement across:

- Tomcat's Realm cache or user database.
- Security contexts and active authenticated sessions.
- Valid JWTs (which may remain valid until expiration).
- Permission caches in application services.
- External permissions such as database grants or object storage.

A change in a role database does not guarantee all active sessions/tokens are immediately terminated. For sensitive systems, design revocation mechanisms, session invalidation, short token TTLs, or dynamic policy lookups.

## 22. Troubleshooting by symptom

| Symptom | Common possibilities | Key checks |
|---|---|---|
| BASIC always returns 401 | User missing, wrong password/credential handler, Realm unused | Realm scope, identity store, user status, challenge header |
| Logged in successfully but still 403 | Role name in constraint mismatches Realm or bad role mapping | `security-role`, `isUserInRole()`, Realm role lookup |
| FORM login loops endlessly | Login page protected, session cookie lost, wrong proxy scheme | URL mapping, Cookie Path/Secure, redirects, `RemoteIpValve` |
| One node logs in, another loses session | Missing sticky/replicated sessions, mismatched config | Load balancer, session store, node version |
| Browser logs in but API client gets HTML | API uses FORM redirect instead of token/401 contract | Login-config, filter chain, Accept/response |
| Token signature valid yet API returns 401 | Wrong issuer, audience, expiration, key/clock skew | Token validation config, JWK cache, and IdP |
| User sees another tenant's objects | URL role checked only, missing object-level authorization | Tenant ownership in query/service |
| All requests behind proxy redirect to HTTPS | Backend unaware TLS was terminated upstream | Trusted proxy headers, Connector scheme/secure |
| CLIENT-CERT cannot log in | TLS client auth unconfigured, untrusted cert, or mapping failure | Handshake, truststore, Realm certificate mapping |
| CORS error in browser while curl gets 401/403 | Preflight/header policy differs from auth flow | OPTIONS, Origin, response headers, proxy |
| Still able to call API after logout | Token still valid or session not fully destroyed | Cookies, session store, IdP logout, refresh token |
| CSRF 403 only on POST | Missing CSRF token or incompatible cookie/Origin | CSRF filter, SameSite, session state |
| Latency spike after enabling Realm | Slow Realm/LDAP/DB lookup or exhausted pool | Thread dump, Realm timeout, connection pool |
| Spring `hasRole("ADMIN")` always denies | Authority is `ADMIN` instead of `ROLE_ADMIN` | Authority mapping, principal claims |

### 22.1. Investigation runbook

1. **Classify the failure layer:** TLS handshake, authentication, endpoint authorization, business authorization, or application exception.
2. **Capture minimal request details:** timestamp, request ID, method, path, status, request origin, node; redact credentials.
3. **Verify auth layer:** is the app using Tomcat Realm, Spring Security, gateway identity, or an intentional combination?
4. **Inspect effective policy:** `web.xml`, Servlet annotations, filter chain, URL mappings, `security-role`, and dispatcher types.
5. **Inspect identity/role mapping:** is the principal authenticated, are role strings/authorities exact, is the session/token still valid?
6. **Check proxy/TLS:** trusted forwarded headers, callback URLs, Secure/SameSite cookies, TLS client certs.
7. **Check object permissions:** tenant, owner, row-level rules, workflow status, and service permissions.
8. **Compare across nodes:** Tomcat version, Realm config, WAR checksum, secret/session stores, identity provider availability.
9. **Fix in test environment:** add a regression test for the failure case, deploy via proper process.
10. **Monitor after change:** 401/403 rates, login success, latency, rate limits, and audit events.

Do not open production access by commenting out all filters or setting `anyRequest().permitAll()` just to diagnose a cause. If debugging is needed, use bounded telemetry or a staging environment with synthetic data while keeping denial policies intact.

## 23. Hands-on exercises

### Exercise 1: Container-managed BASIC

Create a simple WAR with `/admin/status` and `/public/info`. Configure `web.xml` to protect `/admin/*` with the `ADMIN` role, declare BASIC, and test the Realm with synthetic users.

Verify four cases: anonymous, user with right password but missing role, user with role, and account with wrong password. Distinguish between HTTP 401 and 403; ensure no test credentials leak into production source code.

### Exercise 2: FORM login

Create login/form-error pages and a `/reports/*` route. Observe the saved request, session cookie, and post-login redirect. Try an expired session or a different browser tab. Explain why FORM is not a good default choice for JSON-returning REST APIs.

### Exercise 3: Comparing principals between container and framework

In staging, configure one application using Realm/Servlet constraints and another using Spring Security. Read Principal/roles through each respective API, compare `isUserInRole` with Spring authority mapping, and record where they diverge.

### Exercise 4: Preventing object-level authorization bypass

Create two tenants A and B, each with its own orders. Grant both users the `ORDER_READER` role; then attempt to access the other tenant's order. Requirement: the API must not return unauthorized data even if the caller alters the ID; enforce the logic in the repository/service.

### Exercise 5: TLS termination via proxy

Simulate HTTPS from client to proxy and HTTP from proxy to Tomcat in a lab environment. Inspect `request.isSecure()`, login redirects, Secure cookies, and `CONFIDENTIAL` constraints. Add trusted proxy configuration and verify redirects do not loop. Ensure direct clients cannot spoof forwarded headers at the backend.

### Exercise 6: Multi-node login and logout

Deploy two Tomcat nodes or two application instances behind a test load balancer. Observe login across A/B, session ID rotation, role revocation, and logout. Document the sticky/replication/session-store mechanism and how long permission changes take to apply on each node.

## 24. Production deployment checklist

- Identify **who owns authentication** for each request group: Tomcat Realm, framework, or gateway.
- Do not declare overlapping login mechanisms on the same URL without an integration design.
- Thoroughly test security constraints, roles, HTTP methods, and URL patterns.
- For Realms, store hashed credentials securely and protect the identity backend.
- Do not use Tomcat Manager users/roles as business roles.
- Enforce HTTPS, manage certificates/trust, and secure the proxy boundary.
- Do not trust forwarded identity/protocol headers from unauthenticated clients.
- Use `Secure`, `HttpOnly`, `SameSite`, and session lifecycles fitting the login flow.
- Rotate session IDs after login/privilege elevation, manage timeouts, and log out at the proper layers.
- Protect against CSRF when browsers use cookies; prevent XSS and configure CORS separately.
- Validate scope/audience/issuer/signature/lifetime on every token.
- Enforce owner/tenant and action policies in the service/database, not just URL roles.
- Deny access when the IdP/token validator cannot verify according to policy.
- Limit detail in HTTP errors; never log passwords/tokens/session IDs.
- Implement rate limiting, brute-force protection, 401/403 monitoring, and auditing.
- Test uncommon methods, dispatches, async contexts, and state after redeploys.
- Maintain regression tests for endpoint and per-object business permissions.
- Verify consistent WARs, Realms, secrets, and session/token configurations across nodes.
- Maintain an incident response plan for leaked cookies, tokens, passwords, or private keys.

## 25. Key takeaways

**Container-managed security** relies on Servlet security constraints, `login-config`, Tomcat's Authenticator, and a Realm to authenticate users and check roles against URLs/methods. Applications can query results via `getUserPrincipal()` and `isUserInRole()`, though role checks alone are insufficient to protect business data.

**Application-managed security** uses Filters/frameworks and identity providers to handle sessions, tokens, OIDC/OAuth2, and complex policies. Distinguish framework principals from container principals, avoid competing login/logout flows, and ensure every endpoint has a clear policy owner.

Whichever model you choose, the core rules remain unchanged: **TLS and trusted proxies**, **credential/session/token protection**, **deny by default**, **object/tenant authorization at the business layer**, **secret-free logging**, and **testing denied cases too**. A secure system not only lets valid users log in, but consistently blocks authenticated users whenever they attempt unauthorized access.

## References to check by version

- Apache Tomcat – **Realm Configuration HOW-TO**: user/role sources, Realm implementations, and credential handlers.
- Apache Tomcat – **Security Considerations**: securing Tomcat, Manager, default configurations, and operations.
- Apache Tomcat – **Authenticator Valve** and **Remote IP Valve**: parameters related to login and reverse proxies.
- Jakarta Servlet Specification – **Security**, deployment descriptor, `@ServletSecurity`, `HttpServletRequest`, and session management.
- Spring Security Reference – **Servlet Authentication**, Authorization, CSRF, OAuth2 Resource Server, and Session Management, if choosing the framework.

The classes/imports and XML in this lesson use the Jakarta Servlet generation for illustration. For Tomcat 9/Servlet 4 and applications using `javax.servlet.*`, adjust APIs/descriptors to match the runtime. In real deployments, verify compatibility across JDK, Tomcat, framework, Authenticator/Realm, and dependency versions; never apply a default or detailed configuration from another Tomcat branch without checking.
