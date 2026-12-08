# Application-Configured Authentication Methods

In Apache Tomcat, **authentication** answers the question *who is sending the request?*, while **authorization** answers *what is that identity allowed to do?*. For Servlet applications, a standard way to request container authentication is declaring **security-constraint** and **login-config** in **WEB-INF/web.xml**, while configuring a **Realm** so Tomcat can verify credentials and look up roles.

Tomcat supports Servlet specification authentication methods such as **BASIC**, **FORM**, **DIGEST**, and **CLIENT-CERT**. Other mechanisms, such as **SPNEGO/Kerberos**, are specialized integrations requiring additional configuration. Selecting a method depends on client types, credential transport, user experience needs, and TLS, proxy, and SSO infrastructure.

This lesson is part of the **Authentication and Authorization** chapter of the Tomcat operations module. Its goals are reading URL protection configurations, comparing authentication methods, understanding processing flows, grasping how `login-config`, Realms, and roles connect, and building a deployment and production troubleshooting checklist.

## 1. Distinguishing authentication, authorization, and session management

These three concerns are related but distinct:

| Concept | Question | Typical mechanism |
|---|---|---|
| Authentication | Which user does this request belong to? | BASIC, FORM, DIGEST, CLIENT-CERT |
| Authorization | Is the user permitted to access this URL or operation? | `security-constraint`, `security-role`, `isUserInRole` |
| Session management | After login, how are subsequent requests linked? | `HttpSession`, `JSESSIONID`, session timeout |
| Transport security | Is data protected on the wire? | HTTPS/TLS, proxy, and `user-data-constraint` |

A request may be authenticated successfully yet denied for lacking the required role: typically HTTP **403 Forbidden**. An unauthenticated request requiring authentication is routed through the challenge/login flow of the active method.

Example:

~~~text
GET /orders/admin/report

A: not logged in
   -> requires authentication

B: logged in with role customer
   -> authenticated, but lacks role admin

C: logged in with role admin
   -> permitted by container, then handled by application business logic
~~~

Successful login alone should never be treated as permission to call every API. Business protection must still enforce specific permissions.

## 2. How does Tomcat process a protected request?

A simplified flow:

~~~mermaid
flowchart TD
    R["HTTP request to URL"]
    C{"Do URL and HTTP method have a security-constraint?"}
    T{"Is CONFIDENTIAL required?"}
    TLS["Ensure HTTPS connection or handle appropriate redirect"]
    A{"Authenticated?"}
    Login["Execute BASIC / FORM / DIGEST / CLIENT-CERT"]
    Role{"Identity has required role?"}
    Deny["403 Forbidden"]
    Servlet["Servlet / Filter / Controller handles request"]
    Public["Continue per other rules"]

    R --> C
    C -->|"No"| Public
    C -->|"Yes"| T
    T -->|"Yes"| TLS
    T -->|"No"| A
    TLS --> A
    A -->|"No"| Login
    Login --> A
    A -->|"Yes"| Role
    Role -->|"No"| Deny
    Role -->|"Yes"| Servlet
~~~

Conceptual diagram; actual responses may be 401, 302, 403, or TLS errors depending on the mechanism. Constraints can combine or overlap; evaluation order follows the Servlet specification.

In Tomcat, Authenticator Valves and Realms participate in authentication; the container enforces constraints before forwarding requests to application code.

Key point: **`login-config` determines how authentication happens, whereas `security-constraint` determines which URLs are protected and which roles may access them**. Declaring `login-config` alone without corresponding constraints does not lock down the application automatically.

## 3. Three key configuration blocks in web.xml

Example for Jakarta Servlet 6.0 on Tomcat 10.1:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           https://jakarta.ee/xml/ns/jakartaee
           https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Admin area</web-resource-name>
            <url-pattern>/admin/*</url-pattern>
        </web-resource-collection>

        <auth-constraint>
            <role-name>admin</role-name>
        </auth-constraint>

        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Orders Administration</realm-name>
    </login-config>

    <security-role>
        <role-name>admin</role-name>
    </security-role>
</web-app>
~~~

Components:

- **web-resource-collection:** URL patterns and, if declared, HTTP methods to protect.
- **auth-constraint:** permitted roles. An empty role list must be reviewed carefully because its semantics differ from omitting `auth-constraint`.
- **user-data-constraint:** constraint requiring transport-level protection.
- **login-config:** selects the authentication mechanism.
- **security-role:** declares roles used by the application.

### 3.1. URL patterns and HTTP methods

Example:

~~~xml
<web-resource-collection>
    <web-resource-name>Billing API</web-resource-name>
    <url-pattern>/api/billing/*</url-pattern>
    <http-method>GET</http-method>
    <http-method>POST</http-method>
</web-resource-collection>
~~~

This constraint lists `GET`/`POST`; if the endpoint also handles `PUT`, `DELETE`, `PATCH`, or other methods, verify whether they are covered by another constraint.

A common mistake is protecting only `GET`/`POST`, leaving other HTTP methods unconstrained. If the goal is protecting every method, it is usually safer to **omit `http-method`**, so the collection applies to all methods.

Tomcat can also detect certain uncovered HTTP methods during deployment depending on settings such as **denyUncoveredHttpMethods**, though warnings should not replace sound design.

### 3.2. Role-name and auth-constraint

~~~xml
<auth-constraint>
    <role-name>admin</role-name>
    <role-name>operator</role-name>
</auth-constraint>
~~~

Users holding at least one allowed role satisfy the role constraint.

Distinguish:

- **`auth-constraint` with `role-name`:** requires one of the declared roles.
- **`auth-constraint` without `role-name`:** denies access to the matching resources.
- **No `auth-constraint`:** imposes no role requirement via that mechanism; declare explicitly if protection is needed.

Use specific `role-name` values and keep casing consistent with the Realm. Avoid broad roles used merely for quick testing and forgotten before production.

### 3.3. CONFIDENTIAL does not replace authorization

~~~xml
<user-data-constraint>
    <transport-guarantee>CONFIDENTIAL</transport-guarantee>
</user-data-constraint>
~~~

This constraint requires transport security, typically HTTPS. It does not establish identity or grant roles.

When Tomcat sits behind a reverse proxy/TLS terminator, Connector settings, `scheme`/`secure`, `redirectPort`, and proxy forwarding must reflect the actual flow. If Tomcat receives backend HTTP without knowing the proxy terminated TLS, redirect loops or incorrect transport-guarantee handling can occur.

## 4. BASIC authentication

**HTTP BASIC** is a simple mechanism: the client sends username/password in the **Authorization** header using the Basic scheme, either after a server challenge or preemptively.

Configuration example:

~~~xml
<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Orders Protected Area</realm-name>
</login-config>
~~~

Flow:

~~~mermaid
sequenceDiagram
    participant U as Browser / API client
    participant T as Tomcat
    participant Realm as Configured Realm
    participant App as Protected servlet

    U->>T: GET /admin/report
    T-->>U: 401 + WWW-Authenticate: Basic realm=...
    U->>T: GET + Authorization: Basic ...
    T->>Realm: Verify username / password
    Realm-->>T: Principal + roles or failure
    T->>T: Check admin role
    T->>App: Forward request if permitted
    App-->>U: 200 OK
~~~

**Do not confuse Base64 with encryption.** Basic headers contain easily decoded credentials; HTTPS is mandatory. Never log `Authorization` header values in access logs, analytics, traces, or application logs.

### 4.1. Strengths and limitations

Advantages:

- Simple and natively supported by many HTTP clients.
- Easy to use for internal APIs already protected by TLS.
- Requires no dedicated login page.

Limitations:

- Browsers display a browser-managed authentication dialog.
- Pure Basic has no convenient standard logout like session-based form login; clients may keep caching and sending credentials.
- Clients typically re-send credentials on every required request.
- If the header leaks, username/password can be reused.

BASIC suits controlled APIs/clients, whereas web applications needing a custom login experience usually benefit from FORM or a dedicated identity provider mechanism.

### 4.2. Testing example with curl

~~~bash
curl --fail-with-body --user demo:example-password \
     https://example.com/orders/admin/report
~~~

Use test accounts in authorized environments only. Note that command-line credentials can appear in shell history or process listings; use safer secret handling when testing production.

## 5. FORM authentication

**FORM authentication** uses a login page supplied by the application. The container still performs verification per the Servlet contract, while the application designs the login UI and error page.

Configuration:

~~~xml
<login-config>
    <auth-method>FORM</auth-method>
    <form-login-config>
        <form-login-page>/WEB-INF/views/login.jsp</form-login-page>
        <form-error-page>/WEB-INF/views/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>
~~~

In Tomcat, the login page and error page must exist and be reachable via container forward. Avoid accidentally applying a `security-constraint` that prevents rendering the login page or causes a loop.

### 5.1. Special fields and endpoint

Servlet FORM login uses:

- **j_username**: username.
- **j_password**: password.
- **j_security_check**: container's form authentication processing endpoint.

Example JSP login page:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<c:url value="/j_security_check" var="loginAction" />

<form method="post" action="${loginAction}">
    <label for="username">Username</label>
    <input id="username" name="j_username"
           autocomplete="username" required>

    <label for="password">Password</label>
    <input id="password" name="j_password"
           type="password" autocomplete="current-password" required>

    <button type="submit">Sign in</button>
</form>
~~~

**j_security_check** is not an arbitrary custom Servlet you write. The container intercepts FORM login requests automatically. Construct the path relative to the application's Context root; do not point the form at a custom login endpoint under a different name and expect container FORM handling to run automatically.

The example uses Jakarta Tags compatible with Jakarta environments. If a project does not use JSTL/Tags, construct the form action with the proper Context path via another view mechanism; remember to include the tag library dependency if using JSTL.

### 5.2. FORM URL protection flow

~~~mermaid
sequenceDiagram
    participant Browser
    participant Tomcat
    participant Realm
    participant App

    Browser->>Tomcat: GET /admin/dashboard
    Tomcat->>Tomcat: Save protected request
    Tomcat-->>Browser: Render login form
    Browser->>Tomcat: POST j_security_check (j_username, j_password)
    Tomcat->>Realm: Verify credentials
    Realm-->>Tomcat: Principal and roles
    Tomcat->>Tomcat: Establish authentication state
    Tomcat-->>Browser: Resume saved request
    Browser->>Tomcat: Continue GET /admin/dashboard
    Tomcat->>Tomcat: Check role
    Tomcat->>App: Allow request
    App-->>Browser: Dashboard content
~~~

This depicts the typical flow when a client requests a protected URL first. Exact behavior, request saving, and redirect/forward mechanics vary by session state and container settings.

### 5.3. Common FORM mistakes

- Form submits wrong field names, such as `username` instead of `j_username`.
- Wrong `action` or missing context path.
- Login page missing from WAR or causing a redirect loop.
- Error page pointing to an invalid path.
- Session lost between displaying the form and submitting credentials.
- Reverse proxy rewriting scheme/path so the session cookie is not sent back.
- Realm cannot find user or user lacks required role.
- Application/framework CSRF protection incompatible or omitted.

FORM authentication verifies credentials via the container, **but does not automatically provide complete CSRF protection, logout management, rate limiting, or MFA** for every application. Those controls must be added via proper design and infrastructure.

## 6. DIGEST authentication

**HTTP DIGEST** avoids sending plaintext-equivalent passwords in headers like Basic by using a hash-based challenge/response protocol. Configuration looks like:

~~~xml
<login-config>
    <auth-method>DIGEST</auth-method>
    <realm-name>Orders Digest Area</realm-name>
</login-config>
~~~

Conceptual flow:

1. Client requests protected URL.
2. Server responds 401 with `WWW-Authenticate: Digest`, realm, nonce, and parameters.
3. Client computes a response using a supported algorithm and sends `Authorization: Digest`.
4. Tomcat/Realm verifies the response and role.
5. If valid, request processing continues.

DIGEST carries distinct requirements and limitations:

- Clients must support the scheme and algorithm used by the container.
- The Realm and credential storage must be compatible with digest verification.
- Changing the realm name can invalidate precomputed digest values.
- Digest does not replace HTTPS: TLS still protects transport, cookies, responses, request bodies, and more.
- Legacy DIGEST implementations/algorithms may fail modern security standards.

For new systems, prefer HTTPS paired with a modern organization-supported authentication mechanism rather than choosing DIGEST merely to avoid Basic. If maintaining a legacy DIGEST system, verify the exact Tomcat version, clients, and how the Realm stores credentials.

### 6.1. DIGEST is not "hashing passwords in a form"

DIGEST is an HTTP authentication protocol with nonces/challenges. It differs from an application accepting a password from a FORM and hashing it for database storage.

Storing passwords with salts, work factors, and suitable algorithms is a credential-storage problem; do not conflate it with `auth-method` `DIGEST`.

## 7. CLIENT-CERT authentication and mTLS

**CLIENT-CERT** relies on a client digital certificate verified during the TLS handshake. The common deployment pattern is **mutual TLS (mTLS)**: the server presents its certificate to the client, and the client also presents a certificate trusted by the server.

`web.xml`:

~~~xml
<login-config>
    <auth-method>CLIENT-CERT</auth-method>
</login-config>
~~~

However, declaring `CLIENT-CERT` in `web.xml` **is not enough**. The Connector/TLS endpoint must be configured to request and verify client certificates; the Realm or Principal mapper must translate the certificate identity into appropriate roles.

### 7.1. TLS model example

~~~mermaid
flowchart LR
    Client["Client with certificate"]
    TLS["Tomcat TLS endpoint"]
    Cert["Verify chain / trust anchors"]
    Principal["Map certificate to Principal"]
    Roles["Realm and role mapping"]
    App["Protected Servlet"]

    Client --> TLS
    TLS --> Cert
    Cert --> Principal
    Principal --> Roles
    Roles --> App
~~~

Conceptual example for an HTTPS Connector on modern Tomcat:

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig certificateVerification="required"
                   truststoreFile="conf/client-truststore.p12"
                   truststorePassword="replace-with-secret">
        <Certificate certificateKeystoreFile="conf/server-keystore.p12"
                     certificateKeystorePassword="replace-with-secret"
                     type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

TLS attribute names, store formats/providers, and configuration vary across Tomcat/JSSE/OpenSSL versions. This example teaches structure; in production, load secrets from a secret manager or secure store—never place real passwords in source code or public artifacts.

**Scope note:** setting `certificateVerification="required"` on a Connector's `SSLHostConfig` can require a client certificate for all TLS connections using that configuration, not only URLs marked `CLIENT-CERT`. If only part of an application needs mTLS, design separate TLS endpoints/virtual hosts/proxies and routing and test thoroughly; never assume `security-constraint` in `web.xml` narrows certificate checks at the TLS layer.

### 7.2. Distinguish trusted certificates from granted roles

A certificate signed by a trusted CA does not automatically mean the user holds admin privileges. Certificate verification proves the client possesses the private key and presents a trusted chain; the application must still map that identity to a Principal and roles.

Avoid using an overly broad truststore that grants admin access to every valid certificate. Define rules matching subject/SAN fields and grant roles per client group.

### 7.3. When TLS terminates at a reverse proxy

If a reverse proxy receives and verifies the client certificate, the Tomcat backend does not directly observe the client's TLS handshake. In that case, do not assume declaring `CLIENT-CERT` on Tomcat will automatically inspect the real certificate.

Some deployments forward certificate metadata via headers or controlled integration mechanisms; this is safe only when:

- The backend accepts requests exclusively from the trusted proxy.
- The proxy strips headers sent by external clients.
- The proxy-to-Tomcat channel is protected.
- Tomcat/the framework is configured with proper trust and identity mapping.

Never treat a self-supplied header like `X-Client-Cert` as identity proof if clients can reach Tomcat directly.

## 8. Comparison of methods

| Method | Credentials provided by user | Experience / client | Key considerations |
|---|---|---|---|
| `BASIC` | Username/password via HTTP `Authorization` | API clients, browser prompt | Must use TLS; awkward browser logout |
| `FORM` | Username/password via app-provided form | Web browsers, custom UI | Sessions/cookies, CSRF, login page, logout |
| `DIGEST` | Digest-based HTTP challenge/response | Digest-capable clients | Algorithm/Realm compatibility; does not replace TLS |
| `CLIENT-CERT` | TLS certificate and private key | Enterprise clients, service-to-service | PKI, TLS endpoint, cert-to-role mapping |

Selection should weigh identity management infrastructure, passwords, PKI, SSO, logging, auditing, and revocation plans.

### 8.1. Selection examples by requirement

- **Intranet app with a custom login page:** `FORM` can be a classic container-managed option when combined with HTTPS and session protections.
- **Simple API for credential-managed clients:** `BASIC` over HTTPS can fit within a narrow scope.
- **Machine-to-machine integration with PKI:** `CLIENT-CERT`/mTLS can be effective when certificate lifecycles and mappings are well defined.
- **Legacy system requiring HTTP DIGEST:** use only for verified compatibility requirements, never assuming it beats modern TLS models.

## 9. Realm: where Tomcat verifies identities and roles

**`login-config` does not store account lists or directly specify where passwords live.** Tomcat uses the Realm configured on the Engine, Host, or Context to verify credentials and look up roles.

Common Realm types by environment:

| Realm | Identity source | Notes |
|---|---|---|
| `UserDatabaseRealm` | Tomcat-managed user database | Good for examples and small setups; protect data source |
| `JDBCRealm` / `DataSourceRealm` | Database via JDBC/DataSource | Requires connection pool, schema, and credential storage design |
| `JNDIRealm` | LDAP/compatible directory | Fits directory-backed environments |
| `JAASRealm` | Configured JAAS login module | Can integrate existing authentication mechanisms |
| `CombinedRealm` / `LockOutRealm` | Combines or wraps Realms | Organizes lookup order and temporary lockout policies |

Exact features and attributes of each Realm depend on Tomcat version; never copy configurations across versions without verification.

### 9.1. UserDatabaseRealm example

Abbreviated Tomcat configuration example:

~~~xml
<Realm className="org.apache.catalina.realm.UserDatabaseRealm"
       resourceName="UserDatabase" />
~~~

`UserDatabase` is a JNDI resource provided by Tomcat configuration. With `UserDatabaseRealm`, user roles come from `UserDatabase`, not automatically from `security-role` in `web.xml`.

Illustrative user data:

~~~xml
<tomcat-users>
    <role rolename="admin" />
    <role rolename="staff" />
    <user username="sample" password="not-for-production"
          roles="staff" />
</tomcat-users>
~~~

This snippet only illustrates user-role relationships. Never store real plaintext passwords in production files; use a credential handler/hashing and an appropriate identity backend.

### 9.2. realm-name in BASIC/DIGEST is not the Realm class

~~~xml
<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Orders Administration</realm-name>
</login-config>
~~~

**`realm-name`** in `web.xml` is typically the protection space name used in the HTTP protocol/challenge. It is **not** where you specify the Tomcat Realm `className`.

To change the user/role source, configure the proper Tomcat Realm at Engine/Host/Context scope. Never put passwords or DB connection strings into `realm-name`.

### 9.3. Credential storage and password policies

For username/password authentication:

- Avoid plaintext storage whenever possible.
- Pick a proper password storage algorithm with salt and work factor where supported.
- Avoid logging passwords, Authorization headers, tokens, or secrets.
- Implement bulk-login throttling/lockout policies and monitoring.
- Grant DB/LDAP service accounts least privilege.
- Ensure DIGEST mode, if used, is compatible with how the Realm verifies credentials.

Do not pick a hash algorithm just because an online code snippet used it; follow your security policy and target Tomcat Realm/CredentialHandler documentation.

## 10. Roles and declarative URL protection

Example protecting three areas:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Admin pages</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>admin</role-name>
    </auth-constraint>
</security-constraint>

<security-constraint>
    <web-resource-collection>
        <web-resource-name>Staff pages</web-resource-name>
        <url-pattern>/staff/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>staff</role-name>
        <role-name>admin</role-name>
    </auth-constraint>
</security-constraint>

<security-role>
    <role-name>admin</role-name>
</security-role>
<security-role>
    <role-name>staff</role-name>
</security-role>
~~~

Expected matrix:

| User roles | `/admin/*` | `/staff/*` |
|---|---|---|
| `admin` | Allowed | Allowed |
| `staff` | Denied | Allowed |
| `customer` | Denied | Denied |
| Unauthenticated | Authentication required | Authentication required |

This reflects the stated configuration paired with a matching Realm. When multiple `security-constraint` blocks match a URL, analyze combining rules per the Servlet specification rather than assuming "the last declaration overrides earlier ones."

### 10.1. Authorization in code

The Servlet API provides methods such as:

~~~java
Principal principal = request.getUserPrincipal();
String authType = request.getAuthType();

boolean isAdmin = request.isUserInRole("admin");

if (!isAdmin) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}
~~~

**`getUserPrincipal`** returns the container-authenticated principal, **`getAuthType`** returns the container authentication type, and **`isUserInRole`** checks roles per configuration.

In application frameworks, role mapping may involve annotations such as **`@ServletSecurity`** or framework APIs. Avoid maintaining two conflicting sets of URL protection rules between the container and application layers.

### 10.2. Public resources vs. protected resources

A public endpoint requiring no authentication may still need:

- HTTPS.
- Rate limiting.
- Input validation.
- Properly configured CORS.
- Protection against personal data exposure.
- CSRF controls if cookie-authenticated state-changing operations exist.

Protecting one directory in `web.xml` does not make all other paths safe by default.

## 11. Programmatic authentication APIs

Beyond `web.xml`, the Servlet API offers methods for applications to interact with authentication:

~~~java
request.login(username, password);
request.logout();

Principal principal = request.getUserPrincipal();
boolean permitted = request.isUserInRole("staff");
~~~

**`request.login`** and **`request.logout`** interact with the container mechanism per the Servlet API. They do not turn a custom login system into container authentication if the application bypasses the underlying contracts and state.

Key considerations:

- `request.login` may throw `ServletException` when authentication fails or request state does not allow it.
- `request.logout` clears container-level authentication state, but does not necessarily end all SSO sessions or clear identity provider cookies.
- For form authentication, account for session fixation and changing the session ID after authentication.
- Never store passwords in the session or logs just to re-authenticate on later requests.

### 11.1. Changing the session ID after login

The Servlet API includes:

~~~java
request.changeSessionId();
~~~

This method helps rotate the session identifier to reduce session fixation risk in suitable login flows.

Tomcat container-managed FORM authentication typically includes session fixation protection depending on configuration and version; avoid calling `changeSessionId` repeatedly without control. When building custom logins, define exactly when the session ID rotates and verify related sessions.

### 11.2. Logout and session invalidation

If the application manages its own session, logout may require both:

~~~java
request.logout();

HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

This snippet illustrates the idea; real applications must account for session ownership and SSO components. Avoid blindly wiping shared state belonging to other systems sharing a login mechanism.

## 12. SPNEGO and enterprise authentication integration

Tomcat can integrate **SPNEGO/Kerberos** authentication in compatible setups. This mechanism differs from the four basic methods commonly seen in Servlet `web.xml`.

An intranet app might use:

~~~xml
<login-config>
    <auth-method>SPNEGO</auth-method>
</login-config>
~~~

However, making it work requires many additional pieces:

- Kerberos realm and SPN.
- Keytab and JAAS/Kerberos configuration.
- Browsers/clients configured to support Negotiate.
- A suitable Tomcat Realm to map identities/roles.
- Synchronized clocks and proper DNS.
- Verified TLS, proxies, and paths.

**SPNEGO does not work from a single `auth-method` line alone.** Consult Tomcat documentation for your exact version and your organization's Kerberos policy. Many modern systems also use OpenID Connect or SAML via an identity provider, which are not equivalent to simple Servlet `auth-method` values.

When integrating OAuth2/OIDC, bearer tokens, or JWTs, you typically need a security framework, Filter, or gateway to verify tokens. Never assume `web.xml` has a standard `auth-method` called `JWT` or `OIDC` that makes Tomcat validate tokens automatically.

## 13. HTTPS, session cookies, and additional protective layers

### 13.1. Always protect credentials in transit

For `BASIC`, `FORM`, and `DIGEST`, use HTTPS. For `CLIENT-CERT`, TLS is the foundation of the mechanism.

Illustrative session cookie configuration in `web.xml`:

~~~xml
<session-config>
    <session-timeout>20</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

- **HttpOnly:** reduces direct JavaScript access to cookies.
- **Secure:** instructs browsers to send the cookie only over secure channels.
- **Session timeout:** bounds idle session lifetime per policy.

You may also need `SameSite`, cookie name/path settings, and related flags depending on Tomcat version and SSO flows. Never disable `Secure` merely because the app sits behind a reverse proxy without properly configuring HTTPS and forwarded headers.

### 13.2. Reverse proxies and transport guarantees

When HTTPS terminates at a proxy:

~~~mermaid
flowchart LR
    Browser["Browser HTTPS"]
    Proxy["Trusted reverse proxy / TLS terminator"]
    Tomcat["Tomcat backend"]
    Realm["Authentication Realm"]

    Browser --> Proxy
    Proxy --> Tomcat
    Tomcat --> Realm
~~~

Tomcat needs to recognize the original scheme, secure state, and client IP from a trusted proxy. Settings may involve `proxyName`/`proxyPort`, `RemoteIpValve`, and forwarded headers.

**Never trust arbitrary `X-Forwarded-*` headers from Internet clients.** Only trusted proxies should set these values; restrict direct network access to the Tomcat backend.

### 13.3. CSRF, brute force, and auditing

Container authentication does not solve every security threat automatically:

- FORM login needs brute-force protection and CSRF defenses suited to the architecture.
- State-changing operations authorized by session cookies require CSRF protection.
- Authentication failures should be logged without passwords/tokens.
- Audit events should record user, URL, or action with minimal necessary data.
- Admin accounts require MFA or stronger controls if mandated by organizational policy.
- Admin apps like Tomcat Manager need network isolation and dedicated roles.

## 14. Deploying configurations on Tomcat 9 vs. Tomcat 10.1+

Auth-methods such as `BASIC`, `FORM`, `DIGEST`, and `CLIENT-CERT` share similar concepts, but code namespaces and descriptors change with the Servlet specification.

| Item | Tomcat 9 | Tomcat 10.1+ |
|---|---|---|
| Servlet Java API | `javax.servlet.*` | `jakarta.servlet.*` |
| `web.xml` schema | Java EE / Servlet 4.0 | Jakarta EE / Servlet 6.0 or corresponding version |
| Common auth methods | BASIC, FORM, DIGEST, CLIENT-CERT | BASIC, FORM, DIGEST, CLIENT-CERT |
| `HttpServletRequest` | `javax.servlet.http.HttpServletRequest` | `jakarta.servlet.http.HttpServletRequest` |
| JSP/JSTL | `javax` generation | Compatible Jakarta generation |

Descriptor example for Tomcat 9 using the corresponding Java EE namespace:

~~~xml
<web-app xmlns="http://xmlns.jcp.org/xml/ns/javaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           http://xmlns.jcp.org/xml/ns/javaee
           http://xmlns.jcp.org/xml/ns/javaee/web-app_4_0.xsd"
         version="4.0">
    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Legacy Orders</realm-name>
    </login-config>
</web-app>
~~~

Verify compatibility across the entire WAR (Servlets, Filters, Listeners, Realm integration, JSPs, taglibs). An application built on legacy `javax.servlet` cannot be converted to Jakarta simply by editing the XML schema header.

## 15. Common errors by symptom

| Symptom | Common cause | What to check |
|---|---|---|
| Sensitive URL accessible without login | Missing `security-constraint` or uncovered HTTP method | URL pattern, `http-method`, `denyUncoveredHttpMethods` |
| BASIC always returns 401 | Wrong credentials or Realm cannot find user | Realm, account, credential handler, logs |
| Login succeeds yet returns 403 | Role mismatch | `web.xml` `role-name`, Realm roles, `isUserInRole` |
| FORM login repeats in a loop | Session/cookie lost or wrong login page | `JSESSIONID`, `Secure`, `SameSite`, proxy scheme |
| FORM ignores credentials | Wrong `j_username`/`j_password`/action | HTML form, `j_security_check`, and context path |
| Only some HTTP methods protected | Constraint omits methods | HTTP method coverage |
| HTTPS redirect loop | Proxy/Connector disagree on secure scheme | `RemoteIpValve`, proxy settings, `redirectPort` |
| CLIENT-CERT handshake fails | Invalid client cert/truststore/CA | TLS endpoint, chain, truststore, and logs |
| CLIENT-CERT valid yet returns 403 | Cert mapped to Principal lacks role | Realm, username extraction, role mapping |
| DIGEST fails to work | Client/algorithm/credential storage mismatch | Digest configuration, realm, nonce |
| Browser still sends BASIC after logout | Browser caches credentials | Accept BASIC limitation or switch mechanism |
| SPNEGO challenge fails | Wrong Kerberos/SPN/JAAS/DNS/clock | Kerberos config, keytab, browser |
| Auth works yet API leaks data | Business code lacks authorization | Ownership checks and per-object tests |
| `ClassNotFound` after Tomcat upgrade | `javax`/`jakarta` incompatibility | Servlet namespace and dependencies |

### 15.1. Diagnosing 401 and 403

- **401 Unauthorized:** the client has not supplied or proven identity per the authentication mechanism.
- **403 Forbidden:** the request was denied access, usually due to role, security constraint, or other security policy.

Never assume every 403 comes from the Realm; a Filter, framework, container, proxy, or the application itself may emit 403. Identify the responding layer using logs and controlled testing.

### 15.2. Inspecting the actual deployed configuration

Across multiple environments, verify:

1. The actual `WEB-INF/web.xml` inside the final WAR.
2. Whether annotations or web fragments contribute security metadata.
3. Whether the Realm is configured at the right Engine/Host/Context.
4. Whether roles in the user store/LDAP/DB match exact names.
5. Whether the container runs a compatible Java/Servlet API.
6. Whether requests pass through another reverse proxy/gateway.
7. Whether sessions and cookies are sent back over HTTPS.

Do not edit source `web.xml` and assume Tomcat reloaded security configuration automatically; redeploy and inspect the actual artifact per procedure.

## 16. Matrix-based security testing

Assume an application has:

- **/public/**: public.
- **/staff/**: `staff` or `admin`.
- **/admin/**: `admin` only.

Test matrix:

| Request | Anonymous | `staff` | `admin` |
|---|---|---|---|
| GET `/public/help` | Allowed | Allowed | Allowed |
| GET `/staff/orders` | Challenge/login | Allowed | Allowed |
| POST `/staff/orders` | Challenge/login | Allowed if designed | Allowed |
| GET `/admin/report` | Challenge/login | 403 | Allowed |
| DELETE `/admin/user/10` | Challenge/login | 403 | Must check business permission |

Beyond role checks, test:

- Account with a valid role attempting to access another user's data.
- Less common HTTP methods such as `PUT`, `PATCH`, `DELETE`, `OPTIONS`.
- Encoded URLs or context path variants.
- Failed form logins and repeated bad attempts.
- Session timeouts, logout, and session ID rotation.
- `Secure`/`HttpOnly`/`SameSite` cookies.
- 401/403 handling behind reverse proxies.
- Expired or revoked certificates per PKI policy.
- Audit logs recording events without leaking credentials.

In particular, **role-based access control does not replace business object ownership checks**. A staff member with the `staff` role may open `/staff/orders` without necessarily being permitted to view or edit every order.

## 17. Practical scenario: Orders application

Suppose you need to deploy:

- UI `/public/*` for everyone.
- UI `/staff/*` for `staff`/`admin` only.
- UI `/admin/*` for `admin` only.
- Application FORM login page.
- Mandatory HTTPS on protected URLs.

### 17.1. Path protection configuration

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Staff area</web-resource-name>
        <url-pattern>/staff/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>staff</role-name>
        <role-name>admin</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<security-constraint>
    <web-resource-collection>
        <web-resource-name>Admin area</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>admin</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<login-config>
    <auth-method>FORM</auth-method>
    <form-login-config>
        <form-login-page>/WEB-INF/views/login.jsp</form-login-page>
        <form-error-page>/WEB-INF/views/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>

<security-role><role-name>staff</role-name></security-role>
<security-role><role-name>admin</role-name></security-role>
~~~

### 17.2. Verifying Realm and roles

In the test environment, maintain at least:

- User A with role `staff`.
- User B with role `admin`.
- User C with neither role.

Verify the Realm supplies the expected Principal/roles and Tomcat returns outcomes matching the matrix.

### 17.3. Completion criteria

- Anonymous access to `/staff` and `/admin` goes through login.
- `staff` accesses `/staff` successfully yet receives 403 at `/admin`.
- `admin` accesses both successfully.
- HTTPS, session cookies, and logout are tested.
- State-modifying HTTP methods are not left uncovered.
- Sensitive operations verify permissions in services/controllers, not solely by URL.
- No passwords or `Authorization` headers appear in logs.
- A configuration rollback path exists if deployment causes login failures or redirect loops.

## 18. Production checklist

Before enabling URL protection:

- [ ] Choose an `auth-method` suited to client types and identity architecture.
- [ ] `web.xml` defines `security-constraint` for all sensitive URLs.
- [ ] No HTTP methods that can create or modify data are left uncovered.
- [ ] Role names align between `web.xml` and the Realm.
- [ ] The Realm points to the proper user store with a secure credential policy.
- [ ] No real passwords exist in source or logs.
- [ ] `BASIC`/`FORM`/`DIGEST` run over HTTPS.
- [ ] If using `CLIENT-CERT`, TLS truststore and cert-to-role mappings are verified.
- [ ] If behind a proxy, forwarded headers and backend access are locked down.
- [ ] FORM action uses `j_security_check` and exact fields `j_username`/`j_password`.
- [ ] Session fixation, `Secure`/`HttpOnly` cookies, and logout are tested.
- [ ] CSRF, brute-force/rate limiting, and auditing are designed.
- [ ] Role-based constraints pair with business ownership checks.
- [ ] WAR matches Tomcat's `javax` or `jakarta` namespace.
- [ ] Tests cover anonymous, under-privileged, and properly authorized roles.
- [ ] Deploy/rollback procedures and 401/403 monitoring are in place.

## 19. Conclusion

**Application-configured authentication methods** in Tomcat establish a clear chain of responsibility: **`web.xml` defines protected resources and login methods; the Realm verifies identity and supplies roles; Tomcat enforces security constraints; and the application enforces specific business permissions**.

Four core methods to remember:

1. **BASIC:** simple and common for HTTP clients, yet requires HTTPS and careful credential handling.
2. **FORM:** fits web applications with custom login UIs; requires accurate handling of `j_security_check`, cookies, sessions, and CSRF.
3. **DIGEST:** relies on HTTP challenge/response, demanding compatible clients and credential stores; does not replace TLS.
4. **CLIENT-CERT:** ties authentication to TLS certificates and PKI; requires configuring the Connector, truststore, and role mapping.

Whichever mechanism you choose, **authentication is not authorization**, and **URL authorization does not replace data-level permission checks**. Production readiness requires matrix testing across every role, URL, HTTP method, proxy hop, and session state to confirm the system protects the intended resources.
