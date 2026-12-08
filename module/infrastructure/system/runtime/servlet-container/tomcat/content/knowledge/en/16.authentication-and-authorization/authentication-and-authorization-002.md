# Security Constraints in web.xml

A Java web application typically includes both public resources and URLs reserved for authenticated users or users with appropriate roles. If permission checks are placed only inside individual servlets, developers can easily miss an endpoint, an HTTP method, a JSP, or a newly added path. **Security constraint** in `WEB-INF/web.xml` allows declaring URL protection policies at the Servlet container layer: Tomcat evaluates the URL, HTTP method, authentication requirements, roles, and connection protection level before dispatching the request into the application.

Security constraint is a **declarative security** mechanism in Jakarta Servlet, not a proprietary Tomcat authorization library. Tomcat implements those rules and links them to the authentication mechanism specified by `login-config`, along with a Realm that supplies account/role information. Rules can apply to servlets, JSPs, static resources, or endpoints routed through a front servlet; what matters is that the URL pattern and method actually match the request.

This lesson belongs to the **Authentication and Authorization** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. Within the scope of operating Apache Tomcat as a Java servlet container, learners need to connect knowledge of Contexts, connectors, Servlet lifecycle, WARs, classloaders, and TLS with resource protection design, logging, deployment, and production troubleshooting.

Learning goals after this lesson: read and write well-structured `security-constraint` blocks; distinguish authentication requirements, role checks, and HTTPS requirements; avoid uncovered HTTP methods; understand the relationship with Tomcat Realms; and test access control systematically.

## 1. Where do security constraints sit in the architecture?

A URL such as `/inventory/admin/reports` may be processed through this chain:

~~~text
Client
  |
  | HTTP(S)
  v
Reverse proxy / Load balancer (if present)
  |
  v
Tomcat Connector
  |
  v
Engine -> Host -> Context /inventory
  |
  v
Context security constraints
  |-- Are URL pattern + HTTP method protected?
  |-- Does transport satisfy the requirement?
  |-- Is the user authenticated?
  |-- Does the Principal have the required role?
  |
  v
Filter chain -> Servlet / JSP / static resource
  |
  v
HTTP response
~~~

This diagram is conceptual: resource identification, authentication, HTTPS redirection, and container callbacks can differ in detail depending on authentication/connector types. The core point is that security constraints are enforced by the container, independent of whether each servlet manually calls a role-check function.

Components involved:

| Component | Responsibility |
|---|---|
| `WEB-INF/web.xml` | Declares URL patterns, HTTP methods, roles, transport guarantees, and `login-config` |
| Security constraint | Binds resources to an access policy |
| Tomcat Authenticator | Executes BASIC, FORM, CLIENT-CERT, or other supported authentication mechanisms |
| Realm | Verifies identity and maps the user to appropriate roles |
| Connector/TLS | Accepts HTTP or HTTPS; can redirect to a secure connector |
| Application/Filter | Executes business logic, fine-grained per-object permission checks, and additional protections |

A security constraint does not create user accounts, store passwords, or grant roles on its own. It defines the policy Tomcat uses when evaluating a request.

## 2. Structure of a security-constraint in web.xml

A `security-constraint` consists of these core elements:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Protected resources</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>

    <auth-constraint>
        <role-name>ADMIN</role-name>
    </auth-constraint>

    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>
~~~

| Element | Function | Required in every constraint? |
|---|---|---|
| `security-constraint` | Block attaching a policy to resources | Yes |
| `web-resource-collection` | Selects URLs and HTTP methods to apply to | At least one collection required |
| `web-resource-name` | Descriptive name for the resource collection | Required inside a collection |
| `url-pattern` | Path relative to the Context to protect | At least one pattern required in a collection |
| `http-method` / `http-method-omission` | Filters by HTTP method | No; omitting both applies to all methods |
| `auth-constraint` | Requires role-based access or blocks access entirely | No; omitting it means this constraint imposes no auth/role condition |
| `user-data-constraint` | Requires `NONE`, `INTEGRAL`, or `CONFIDENTIAL` transport | No; omitting it means this constraint imposes no transport guarantee |

A single `security-constraint` may contain multiple `web-resource-collection` blocks. However, when policies differ across URLs, splitting constraints into separate blocks makes them easier to understand and test.

### 2.1. Complete example: ADMIN-only access to /admin/*

For Tomcat 10.1 (Jakarta Servlet 6.0), a minimal `WEB-INF/web.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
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
            <role-name>ADMIN</role-name>
        </auth-constraint>

        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Inventory Admin</realm-name>
    </login-config>

    <security-role>
        <role-name>ADMIN</role-name>
    </security-role>
</web-app>
~~~

In this example, a request to `/inventory/admin/reports` is protected by Tomcat if the WAR has context path `/inventory`:

- Every HTTP method matching `/admin/*` is governed by the constraint because no `http-method` is declared.
- The user must be authenticated and hold the `ADMIN` role.
- The connection must satisfy the `CONFIDENTIAL` requirement.
- `BASIC` is the HTTP challenge/login mechanism.
- The `ADMIN` role must be assigned to the principal via a Realm or corresponding authentication mechanism.

**Note:** `realm-name` in `login-config` is the display realm name or authentication protection space in the HTTP mechanism; it **does not** directly specify the class name or configuration location of the Tomcat Realm. The actual Realm is configured at the Engine/Host/Context level according to the system architecture.

### 2.2. Scope of a web.xml

`WEB-INF/web.xml` lives inside a single web application. It does not automatically protect URLs belonging to other applications on the same Tomcat instance.

Example:

~~~text
Tomcat
├── Context /inventory
│   └── WEB-INF/web.xml  -> protects /admin/*
└── Context /portal
    └── WEB-INF/web.xml  -> independent policy
~~~

The URL pattern `/admin/*` in Inventory's `web.xml` corresponds to `/inventory/admin/*` over HTTP, not `/admin/*` at the server root and not `/portal/admin/*`. Do not prepend the `/inventory` context path to `url-pattern` unless it is genuinely part of the path inside the application.

## 3. web-resource-collection: which URLs are protected?

`web-resource-collection` describes the set of HTTP resources subject to a constraint. The container evaluates the URL pattern and HTTP method to determine whether a request falls into that set.

Familiar URL pattern forms:

| Pattern | Common meaning | Example |
|---|---|---|
| `/admin/*` | URL branch starting with `/admin` per path-prefix mapping rules | `/admin/reports`, `/admin/users` |
| `/reports/export` | An exact path | `/reports/export` |
| `*.jsp` | URLs with the `.jsp` extension per extension mapping rules | `/views/status.jsp` |
| `/*` | Broad scope across the application | `/`, `/api/orders`, `/admin` |

Patterns must follow Servlet URL mapping semantics, **not regular expressions**. A pattern like `/admin/**` or `/admin/[0-9]+` does not carry Ant-matcher or framework regex semantics automatically.

### 3.1. Context paths, path parameters, and URL normalization

Tomcat applies security constraints to URLs according to Servlet container mapping/normalization rules. A reverse proxy may process URLs differently from Tomcat, especially with encoded paths, path parameters, or unusual characters. If the proxy has its own URL-blocking rules while Tomcat interprets an equivalent path differently, a policy mismatch can arise.

For sensitive applications:

- Place constraints in Tomcat for internal resources rather than relying solely on proxy rules.
- Align how the proxy and Tomcat forward paths, path parameters, and encoding.
- Test ambiguous paths: slashes, dots, encoded segments, and `pathInfo`.
- Do not allow arbitrary upload or static file paths to escape the designed URL set.

### 3.2. URL patterns do not replace data-level authorization

A constraint `/api/orders/*` can require the `USER` role, but it does not verify whether user A is allowed to view user B's order. Object/tenant/resource-ID permissions still must be checked in the business layer or a trusted policy engine.

Declaring roles on URLs is one protective layer; it does not solve IDOR or multi-tenant authorization on its own.

## 4. Auth-constraint: three states not to confuse

A serious configuration mistake is treating an omitted `auth-constraint` and an empty `auth-constraint` as the same behavior.

| Configuration | Meaning |
|---|---|
| No `auth-constraint` | This constraint requires no authentication/role; it may only enforce transport |
| `auth-constraint` present with no `role-name` | No one is allowed to access the corresponding resources; access precluded |
| `auth-constraint` containing `role-name` | Only principals with a matching role (or per special role rules) may access |

### 4.1. No auth-constraint

Example requiring HTTPS only:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Public HTTPS</web-resource-name>
        <url-pattern>/public/*</url-pattern>
    </web-resource-collection>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>
~~~

This is **not** a login-requiring policy. The resource remains accessible without authentication as long as the transport requirement is satisfied.

### 4.2. Empty auth-constraint: blocks all access

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Internal only</web-resource-name>
        <url-pattern>/internal/*</url-pattern>
    </web-resource-collection>
    <auth-constraint />
</security-constraint>
~~~

Per the Servlet specification, an `auth-constraint` with no `role-name` means no user is permitted to access requests matching that constraint. The typical result is HTTP 403, even when the client has authenticated successfully and holds other roles.

This can be used to lock down a URL branch completely, but never use it when the intent is "any logged-in user may access."

### 4.3. Auth-constraint with role-name

~~~xml
<auth-constraint>
    <role-name>ADMIN</role-name>
    <role-name>SUPPORT</role-name>
</auth-constraint>
~~~

The principal only needs at least one of the allowed roles. An account without `ADMIN` or `SUPPORT` is denied even with a valid username/password.

### 4.4. Special meaning of * and **

The Servlet specification defines two special `role-name` values:

- **\***: represents the set of security roles declared in the application. It does not mean "anyone on the Internet," and under Tomcat's default spec-compliant configuration it does not simply mean any logged-in account.
- **\*\***: represents **any authenticated user**, regardless of role, per the Servlet specification rules.

Example requiring authentication only:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Authenticated API</web-resource-name>
        <url-pattern>/account/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>**</role-name>
    </auth-constraint>
</security-constraint>
~~~

Do not intentionally declare an application `security-role` named `**` if you want the special "any authenticated user" semantics; declaring an actual role with that name triggers distinct rules. When testing, distinguish anonymous, authenticated no-role, and authenticated with-role users.

Tomcat Realms provide extension attributes such as `allRolesMode` for interpreting the `*` wildcard, but changing that is a Tomcat-specific decision. To keep configurations portable across containers, adhere to the Servlet specification semantics.

## 5. HTTP methods: avoiding exposed unprotected paths

A `security-constraint` protects a **URL pattern + HTTP method** pair. If neither `http-method` nor `http-method-omission` is declared in `web-resource-collection`, the constraint applies to **all HTTP methods**, including extension methods the container may recognize.

This is usually the safest and clearest choice when an entire URL branch shares one policy:

~~~xml
<web-resource-collection>
    <web-resource-name>Private API</web-resource-name>
    <url-pattern>/api/private/*</url-pattern>
</web-resource-collection>
~~~

### 5.1. Listing only GET is a common mistake

Example:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Reports GET</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
        <http-method>GET</http-method>
    </web-resource-collection>
    <auth-constraint>
        <role-name>REPORTER</role-name>
    </auth-constraint>
</security-constraint>
~~~

This constraint **protects only GET** on the stated pattern. Without another constraint, `POST`, `PUT`, `DELETE`, `HEAD`, `OPTIONS`, or extension methods can become **uncovered HTTP methods**.

Do not assume "the servlet only implements `doGet`, so `HEAD` is surely protected too": evaluating security constraints by HTTP method is a separate step, while `HttpServlet` can support `HEAD` via its `doGet` handling mechanism. Leaving `HEAD` unprotected can produce unintended behavior.

### 5.2. What is http-method-omission?

`http-method-omission` means the constraint applies to all methods **except** the listed method.

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Block writes</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
        <http-method-omission>GET</http-method-omission>
    </web-resource-collection>
    <auth-constraint />
</security-constraint>
~~~

The example above blocks every method other than `GET`, yet **GET is not protected by this constraint**. If `GET` needs authentication, another constraint must apply to `GET`. Avoid mixing `http-method` and `http-method-omission` inside the same `web-resource-collection`; split collections/constraints according to the schema's semantics.

### 5.3. deny-uncovered-http-methods

The Servlet specification supports the `web-app`-level element:

~~~xml
<deny-uncovered-http-methods />
~~~

When this flag is set, methods not covered by combined constraints at an already constrained URL pattern are rejected by the container with HTTP 403.

**Important:** this flag does not turn every public URL of the application into an authenticated URL. It only rejects methods left uncovered in policies on constrained URL patterns. Do not treat it as a replacement for designing clear policies.

Desired policy example for `/reports/*`:

| Method | Expected policy |
|---|---|
| `GET` | `REPORTER` role |
| `HEAD` | `REPORTER` role or consistent dedicated policy |
| `POST` | Block if unsupported |
| `PUT` / `PATCH` / `DELETE` | Block if unsupported |
| `OPTIONS` | Evaluate CORS/preflight handling and explicit policy |
| Other methods | Block if not designed to be supported |

A simpler approach in many systems is to protect **every method** under `/reports/*` by role, then let the servlet/filter/router reject unsupported methods. If per-method policies are needed, declare every case completely and test with real methods.

### 5.4. What to test

- Does `GET` require login when no principal is present?
- Does `HEAD` follow the policy the application expects?
- Are `POST`/`PUT`/`PATCH`/`DELETE` blocked without the appropriate role?
- Is `OPTIONS` affecting CORS preflight?
- Do unsupported methods return 403/405/501 as expected depending on rules and handling layers?

Do not use 405 (Method Not Allowed) as proof that `security-constraint` worked. A 405 may simply mean the servlet/router has no handler for that method; if a handler is added later, the previously uncovered method could be exposed.

## 6. Multiple constraints on overlapping URLs: combining rules

A web application can define multiple overlapping `security-constraint` blocks. The Servlet specification defines rules for **combining constraints** for a URL pattern and HTTP method pair. Never assume the container simply picks the last block in `web.xml`.

Key points when multiple constraints apply to the same pattern/method:

- Permitted roles from `auth-constraint` blocks containing roles are typically **unioned**.
- If one constraint has no `auth-constraint`, the combination under specified conditions may allow **unauthenticated** access; do not assume adding roles in another block always narrows it.
- If an **empty** `auth-constraint` applies, it can impose deny-all semantics in the combination.
- The special role `**` can turn the role requirement into "any authenticated user."
- `user-data-constraint` is also combined according to Servlet specification rules, not always "strictest constraint wins."
- When multiple distinct URL patterns seem to match a request, URL pattern **best match** rules must be evaluated before applying that pattern's policy.

Example of two independent constraints on the same `/reports/*`:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Reports for auditors</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>AUDITOR</role-name>
    </auth-constraint>
</security-constraint>

<security-constraint>
    <web-resource-collection>
        <web-resource-name>Reports for admins</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>ADMIN</role-name>
    </auth-constraint>
</security-constraint>
~~~

With the same pattern and method applying, the allowed roles are `AUDITOR` **or** `ADMIN`, not requiring both simultaneously.

If a policy truly requires an AND condition across multiple permissions, ownership, tenants, or business state, implement it in the appropriate application authorization layer. `web.xml` expresses only the constraints supported by the Servlet specification.

Configurations with overlapping patterns must be tested for both "best match" and method-coverage cases. In production, reduce unnecessary overlap so operators can read the configuration and predict access easily.

## 7. User-data-constraint: protecting the transport

`user-data-constraint` does not decide who is allowed access. It describes the guarantee required for the **data transport channel**.

~~~xml
<user-data-constraint>
    <transport-guarantee>CONFIDENTIAL</transport-guarantee>
</user-data-constraint>
~~~

Three values:

| Value | Specification meaning | Operational meaning in Tomcat |
|---|---|---|
| `NONE` | No special transport guarantee required | Plain HTTP may be accepted |
| `INTEGRAL` | Requires data integrity in transit | Typically requires secure transport depending on deployment |
| `CONFIDENTIAL` | Requires confidentiality of contents in transit | Typically requires HTTPS/TLS |

`INTEGRAL` and `CONFIDENTIAL` do not replace user authentication or role checks. A public URL may also mandate HTTPS to protect cookies and data in transit.

### 7.1. Redirecting from HTTP to HTTPS

When Tomcat directly receives HTTP and HTTPS, two connectors can be configured according to actual topology:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    redirectPort="8443" />

<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig>
        <Certificate
            certificateFile="conf/server.crt"
            certificateKeyFile="conf/server.key"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

This example only shows where the relevant attributes live; certificates, private keys, TLS protocols, ciphers, and file permissions must be configured according to Tomcat's TLS documentation. Never store private keys in the repository.

When a request arrives at the HTTP Connector matching a `security-constraint` that requires secure transport, Tomcat can redirect to `redirectPort`. If the HTTPS port is down or DNS/proxy mapping is wrong, clients will fail to connect. Do not mistake `redirectPort` for "enabling HTTPS": it only specifies the target port for redirection when applicable.

### 7.2. TLS termination at a reverse proxy

A common topology:

~~~text
Browser -- HTTPS --> Reverse proxy -- internal HTTP --> Tomcat
~~~

In this model, Tomcat may see the upstream request as HTTP even though the browser connected over HTTPS to the proxy. If Tomcat still evaluates the request as insecure, a `CONFIDENTIAL` constraint can trigger a redirect loop or redirect to the wrong port/hostname.

Explicitly design how the original scheme/host is communicated from a **trusted proxy** to Tomcat. Mechanisms can involve connector proxy settings, `RemoteIpValve`, or separating connectors for secure vs. insecure traffic. Trust forwarded headers only from authorized proxy addresses; never let Internet clients forge `X-Forwarded-Proto` and trick Tomcat into treating a plain request as secure.

Additionally:

- The proxy–Tomcat channel must be network-restricted or protected with TLS/mTLS as required.
- The backend Connector should not be directly reachable from the Internet to bypass the proxy.
- Redirects must be tested using the public hostname, not just `localhost`.
- Session cookies must carry appropriate `Secure`/`HttpOnly` attributes and be handled consistently with TLS termination.
- Reverse proxy rules and Tomcat constraints must share the same URL/normalization behavior.

### 7.3. CONFIDENTIAL does not replace other controls

HTTPS protects data in transit, but it does not stop an authenticated user from accessing another user's data, does not prevent CSRF/XSS by itself, and does not replace secure session cookie configuration. Combine business authorization, validation, CSRF protection, session management, and logging.

## 8. login-config: how does Tomcat authenticate users?

`login-config` specifies the **authentication** mechanism for the application's container-managed security. Typical mechanisms:

| `auth-method` | Characteristics | Notes |
|---|---|---|
| `BASIC` | HTTP `Authorization` header and `WWW-Authenticate` challenge | Use only over HTTPS on untrusted networks; clients may send credentials on every request |
| `FORM` | HTML form with `j_security_check` action and session | Requires login/error page design, cookies, and CSRF protection for business actions |
| `CLIENT-CERT` | Authentication via client certificate over TLS | Requires client certificate validation and principal/role mapping |
| `DIGEST` | HTTP Digest authentication | Client support and security strength must be weighed; not preferred for new designs |

Tomcat may support other authentication methods via Valves/Authenticators/SSO or external frameworks. Those mechanisms do not mean `web.xml` handles OAuth2/OIDC bearer tokens natively; a separate integration solution is needed.

### 8.1. BASIC authentication

~~~xml
<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Inventory Protected Area</realm-name>
</login-config>
~~~

When accessing a protected URL without credentials, the container typically returns HTTP 401 with a `WWW-Authenticate` challenge. An authenticated user lacking the required role usually receives HTTP 403. Use HTTPS because BASIC encodes credentials for transport rather than encrypting secrets in place of TLS.

### 8.2. FORM authentication

In `web.xml`:

~~~xml
<login-config>
    <auth-method>FORM</auth-method>
    <form-login-config>
        <form-login-page>/login.jsp</form-login-page>
        <form-error-page>/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>
~~~

A minimal `login.jsp` placed at the **Context root**:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><title>Sign In</title></head>
<body>
  <form method="post" action="j_security_check">
    <label>Username
      <input type="text" name="j_username" autocomplete="username">
    </label>
    <label>Password
      <input type="password" name="j_password"
             autocomplete="current-password">
    </label>
    <button type="submit">Sign In</button>
  </form>
</body>
</html>
~~~

The form uses the field names `j_username` and `j_password` expected by the container. With `login.jsp` at the root, the relative action `j_security_check` resolves within the Context; if you relocate the page, construct the submit URL using the exact context path. This sample form illustrates only the login mechanism, not a complete production UI template.

**Avoid protecting the login page and error page with the same constraint requiring login**, which causes a loop. Both pages must be servable while the user is unauthenticated. Still, never allow the login page to log sensitive data or travel over plain HTTP.

With FORM auth, status codes and redirects vary by login step and session state compared to BASIC: do not apply a rule like "every unauthenticated request must return 401" to FORM. Verify the redirect to the login page, credential submission, return to the requested URL, and 403 status for unauthorized users.

## 9. security-role and Tomcat Realm

`security-role` declares the **logical roles of the application**:

~~~xml
<security-role>
    <description>Inventory Administrator</description>
    <role-name>ADMIN</role-name>
</security-role>

<security-role>
    <description>Report Viewer</description>
    <role-name>REPORTER</role-name>
</security-role>
~~~

It **does not** create `ADMIN` or `REPORTER` accounts. Tomcat needs a Realm or equivalent mechanism to authenticate identities and map roles.

### 9.1. What is a Realm?

A Realm in Tomcat is a component integrating with an identity/role source, such as a user database, JDBC/DataSource, LDAP/JNDI, or a custom mechanism. A Realm can be placed at Engine, Host, or Context scope depending on sharing and isolation requirements.

Structural example:

~~~xml
<Realm className="org.apache.catalina.realm.UserDatabaseRealm"
       resourceName="UserDatabase" />
~~~

This example only illustrates the Realm type; the `UserDatabase` Resource must exist and be configured properly in Tomcat if used. Production environments typically require an identity system with centrally managed password policies, rotation, authorization, and auditing.

Do not treat a `tomcat-users.xml` file containing sample accounts as a default production authentication backend. Never place real credentials into lessons, logs, source repositories, or command lines during testing.

### 9.2. Roles must match exactly

If `security-constraint` requires `ADMIN` while the Realm only grants `admin` or `MANAGER`, a user may authenticate successfully yet still be denied with 403. Role names must agree with the application contract, and principal-to-role mapping must be verified at runtime.

When debugging, check:

1. Does the request have an authenticated principal?
2. Which Realm/identity provider does the principal come from?
3. Which roles does the Realm assign to the principal?
4. Does `role-name` in `web.xml` match?
5. Is there a group-to-role mapping or `security-role-ref` altering the name?

### 9.3. security-role-ref and isUserInRole

In servlet code, you can check:

~~~java
Principal user = request.getUserPrincipal();
boolean allowed = request.isUserInRole("REPORT_VIEWER");
~~~

To map a servlet's `REPORT_VIEWER` role alias to the application role `REPORTER`, declare it inside the `servlet` element:

~~~xml
<servlet>
    <servlet-name>ReportServlet</servlet-name>
    <servlet-class>com.example.inventory.ReportServlet</servlet-class>
    <security-role-ref>
        <role-name>REPORT_VIEWER</role-name>
        <role-link>REPORTER</role-link>
    </security-role-ref>
</servlet>
~~~

A role reference links the role name called by servlet code to the deployed logical role. It does not automatically elevate an unprivileged user to `ADMIN`. For checks in the business layer or another framework, understand the context and role mapping applied by that framework.

## 10. Security constraints and @ServletSecurity

The Servlet API also supports declarative security via the `@ServletSecurity` annotation or programmatic `ServletRegistration.setServletSecurity`. These relate directly to `security-constraint` in `web.xml`.

Example:

~~~java
import jakarta.servlet.annotation.HttpConstraint;
import jakarta.servlet.annotation.ServletSecurity;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/reports/export")
@ServletSecurity(
    @HttpConstraint(rolesAllowed = {"REPORTER"})
)
public class ExportReportServlet extends HttpServlet {
    // Implement HTTP handlers.
}
~~~

Points to note:

- Annotations do not alter the semantics of URL patterns and HTTP methods.
- Constraints in the deployment descriptor take precedence for the exact patterns described according to Servlet specification rules; do not assume annotations always override `web.xml`.
- If security constraints exist in `web.xml`, annotations, and a framework, determine the effective policy rather than reading only one file.
- Annotations attach to specific servlet mappings; policies protecting additional paths must be declared completely.

In multi-framework environments, choose a clear owner for URL-level access policies. Do not maintain three overlapping, inconsistent rule sets and assume they will merge safely on their own.

## 11. Container-managed security vs. Spring Security/API gateways

Spring MVC, Jakarta Faces, or REST frameworks may add authentication/authorization layers in a Filter or dedicated security middleware. Their relationship with `web.xml` must be designed intentionally.

### 11.1. When to prefer security-constraint?

`security-constraint` fits when:

- The application uses container-managed BASIC/FORM/CLIENT-CERT.
- You want declarative URL/role policies in the Servlet deployment descriptor.
- Most endpoints need simple, uniform role rules.
- Legacy JSP/servlets rely on a Realm and `request.isUserInRole`.
- You want an added container layer blocking paths that should never be exposed.

### 11.2. When are application mechanisms needed?

Situations often requiring another or additional solution:

- OAuth2/OIDC, JWT bearer tokens, or API keys handled by a framework.
- Dynamic permissions per order, tenant, project, or data state.
- Attribute-based access control and domain policies.
- Multi-factor authentication, risk-based access, or session federation.
- APIs with custom authorization rules per business action.

**Do not assume** Tomcat's Realm automatically accepts a valid JWT just because Spring Security validated the bearer token. Container security and framework security can use two separate principal/role sources. If coordination is needed, design and test how identity is bridged between layers.

### 11.3. Defense in depth without conflicts

An architecture may look like:

~~~text
CDN / Reverse proxy: TLS, WAF, rate limit
        |
Tomcat: Container-managed constraints
        |
Application security filter: API authentication
        |
Business service: ownership/tenant/action checks
~~~

These layers should complement one another. If Tomcat demands BASIC while the application only issues JWTs, clients may be rejected by the container before reaching the JWT filter. If the proxy protects only `/admin` while Tomcat exposes an equivalent path via path normalization, policy can be bypassed.

Document the responsibility diagram and test end-to-end across the request path instead of assuming security layers are automatically compatible.

## 12. Common HTTP outcomes

When a request hits a constraint, primary cases include:

| Scenario | Typical outcome with BASIC | Explanation |
|---|---|---|
| URL has no auth-requiring constraint | Request may be handled as a public resource | Login is not required by default |
| URL requires role and client is unauthenticated | 401 and `WWW-Authenticate` | Container requests authentication |
| Invalid credentials | 401 or re-challenge | Principal could not be authenticated |
| Valid credentials, missing role | 403 | Authenticated but insufficient privileges |
| Empty `auth-constraint` | 403 | Access precluded |
| Sufficient role, valid transport | Request reaches servlet/JSP | Final outcome depends on business logic |
| HTTP when `CONFIDENTIAL` required | Redirect to HTTPS or reject if unable | Depends on connector/proxy/topology |
| URL/method does not match constraint | Not protected by that constraint | Another rule or app logic may apply |

With FORM authentication, the container typically redirects to the login page and preserves the original request per FORM rules. Do not expect every unauthenticated request to return 401 as in BASIC. With CLIENT-CERT, results also depend on the TLS handshake, chain validation, and certificate-to-principal mapping.

An HTTP 403 response does not uniquely identify a single failure source: it could come from an empty `auth-constraint`, missing principal role, `deny-uncovered-http-methods`, the application, the reverse proxy, or a WAF. Correlate the responding layer and logs.

## 13. Systematic testing of security-constraint

Do not test only a single successful login request. Cover requests **with no credentials**, **wrong credentials**, **authenticated user without the role**, **user with the role**, other HTTP methods, and HTTP/HTTPS connections.

### 13.1. Test matrix for /admin/*

Assuming `security-constraint` requires `ADMIN` and `CONFIDENTIAL`, and `login-config` is `BASIC`:

| Scenario | URL/method | Identity | Expected |
|---|---|---|---|
| Anonymous | HTTPS GET `/admin/reports` | Unauthenticated | 401 challenge |
| Wrong credentials | HTTPS GET `/admin/reports` | Invalid | 401 |
| Authenticated, missing role | HTTPS GET `/admin/reports` | `REPORTER` | 403 |
| Authorized | HTTPS GET `/admin/reports` | `ADMIN` | Passes container protection; response decided by app |
| Other method | HTTPS POST `/admin/reports` | Anonymous | Must still be bound by the constraint |
| Other method, authorized | HTTPS HEAD `/admin/reports` | `ADMIN` | Does not bypass policy; exact status depends on handler |
| Insufficient transport | HTTP GET `/admin/reports` | Any | Redirects to HTTPS or denied per config |
| Public | HTTPS GET `/public/info` | Anonymous | Not required to authenticate by `/admin/*` constraint |
| Completely blocked | HTTPS GET `/internal/keys` | `ADMIN` | 403 if `/internal/*` has an empty `auth-constraint` |

This matrix should be automated as integration tests against the actual WAR, Tomcat, and Realm in staging. Use test accounts/roles, never production credentials.

### 13.2. Testing with curl

Assuming Context `/inventory` and a direct HTTPS Connector on port 8443:

~~~bash
# Test anonymous: BASIC usually returns 401 + WWW-Authenticate.
curl -i https://localhost:8443/inventory/admin/reports

# Test with test account; curl prompts for password.
curl -i --user admin-test \
  https://localhost:8443/inventory/admin/reports

# Test HTTP -> HTTPS per connector configuration.
curl -i http://localhost:8080/inventory/admin/reports

# Test HTTP HEAD separately; do not use HEAD as a proxy for GET.
curl -I https://localhost:8443/inventory/admin/reports
~~~

With internal certificates, supply the appropriate CA trust to curl and clients. Never disable TLS verification as an operational norm just to make tests pass.

When testing behind a reverse proxy, use the public hostname and real port instead of `localhost`. Compare direct Tomcat responses in an admin network against proxied responses to spot discrepancies in redirects, `Host` header, scheme, and roles.

**Caution when testing state-changing methods:** use staging endpoints and data only. Never send `POST`/`DELETE` to production endpoints just to probe security constraints if it can mutate data.

### 13.3. Testing each HTTP method

For URLs whose constraint lists only `GET`, add tests for `HEAD`/`POST`/`OPTIONS`/`PUT` to uncover exposed methods. If `deny-uncovered-http-methods` is enabled, test at least one unlisted method and verify it is actually denied at that URL pattern.

With CORS, browsers may send an `OPTIONS` preflight before the real request. If a security constraint blocks `OPTIONS` and infrastructure lacks proper preflight handling, the browser may report a CORS error. Do not fix this by opening all of `/api/*` unconditionally; design explicit `OPTIONS` rules consistent with allowed `Origin`/methods/headers.

### 13.4. Testing URL variants

Also check:

- `/admin` and `/admin/` (per actual mapping).
- `/admin/users` and `/admin/users/123`.
- Context paths with proxy prefixes or rewrites.
- Encoded URLs, path parameters, duplicate slashes, and URL normalization.
- Forwarded/included JSPs and static resources under sensitive branches.
- Different servlet mappings handling the same endpoint group.

Do not rely on the assumption that an internal forward or business code invoking a resource internally will always re-trigger constraints like a fresh HTTP request from a client. Security controls must still be designed at the proper layer, particularly when a public endpoint can reach privileged logic.

## 14. Troubleshooting when configuration misses expectations

| Symptom | Possible cause | What to check |
|---|---|---|
| Accessing `/admin` requires no login | URL pattern mismatch, uncovered method, or policy not loaded | Check Context path, deployed `web.xml`, methods, and mappings |
| All accounts receive 403 | Empty `auth-constraint`, role mismatch, or Realm grants no roles | Inspect XML, `security-role`, and Realm mapping |
| Anonymous gets 401 as expected, but valid users also get 401 | Credential/provider/Realm authentication failure | Check `auth-method`, Realm, user store, and logs |
| User authenticates but receives 403 | Principal lacks declared role | Check actual roles, case sensitivity, group mapping |
| Redirect loop after enabling HTTPS | Tomcat does not see original request scheme via proxy | Check TLS termination, trusted proxy, `redirectPort` |
| Redirects to internal port or hostname | Connector/proxy config does not reflect public URL | Check host/scheme/port and response `Location` |
| FORM login loops or fails to return to URL | Login page constrained, session cookie not preserved | Check login path, session cookie, and redirects |
| BASIC works but framework JWT requests get 401 | Container demands BASIC before framework filter handles token | Determine which layer owns authentication |
| HEAD/POST accessible though GET is protected | `web-resource-collection` lists insufficient methods | Check `http-method`/`omission` and `deny-uncovered` |
| Rule exists for `/api/*` yet sub-endpoints leak | Different URL normalization/mapping, request hits another Context | Check Host/Context/URL best match and proxy rewrites |
| Adding one constraint alters a public URL's behavior | Constraint-combining rules or overlapping patterns | Inspect all constraints on the URL/method |
| CORS preflight fails | `OPTIONS` requires credentials or is denied by container | Design explicit CORS and security policies for preflight |
| `UserDatabaseRealm` works locally but not in production | Resource/Realm unconfigured or wrong roles granted | Check Engine/Host/Context scope and identity source |

### 14.1. Verifying the actual WAR and web.xml

In Tomcat, multiple instances may use different `CATALINA_BASE` directories. Confirm the `web.xml` file the application is actually running:

~~~text
$CATALINA_BASE/webapps/inventory/WEB-INF/web.xml
~~~

When deploying from a WAR, inspect the contents of the released artifact, not just the file in the source directory. An unpacked WAR may be stale or regenerated by Tomcat after redeployment.

During investigations, compare WAR checksums, deployment timestamps, Context logs, and which instance/pod is serving traffic. Do not clear `work`/`temp` or edit live files before collecting evidence.

### 14.2. Identifying which layer returns 401/403/redirect

Distinguish responses originating from:

- Reverse proxy or WAF.
- Tomcat Authenticator/Realm.
- Framework filter.
- Business servlet/controller.

Use access logs, application logs, correlation IDs, and proxy logs. Never log Authorization headers, passwords, session cookies, or tokens. A 403 from the proxy does not prove Tomcat role mapping is wrong; conversely, a 403 from Tomcat does not prove WAF rules triggered.

### 14.3. When Tomcat is running but the Context fails to start

Invalid `web.xml` XML, wrong deployment descriptor namespace/schema, filter/servlet/listener initialization errors, or an unavailable Realm can cause a Context failure. The Tomcat process and Connector may still be listening.

Look for the root exception in `localhost`/`catalina` logs and application logs. If `web.xml` fails to parse, fix the deployment descriptor structure and redeploy; do not rely solely on the instance-wide "Server startup" message.

## 15. Case study: protecting the Inventory reporting API

Hypothetical requirements:

- `/public/*` is accessible without login but must use HTTPS.
- `/reports/*` is restricted to `REPORTER` and `ADMIN`.
- `/admin/*` is restricted to `ADMIN`.
- `/internal/*` must not be accessible by any HTTP client.
- No uncovered methods on URLs with security constraints.

Reference `WEB-INF/web.xml` (namespace declaration abbreviated):

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">

    <!-- Public but must use TLS. -->
    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Public HTTPS</web-resource-name>
            <url-pattern>/public/*</url-pattern>
        </web-resource-collection>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <!-- Role REPORTER or ADMIN. -->
    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Reports</web-resource-name>
            <url-pattern>/reports/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>REPORTER</role-name>
            <role-name>ADMIN</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <!-- ADMIN only. -->
    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Administration</web-resource-name>
            <url-pattern>/admin/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>ADMIN</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <!-- No client allowed to access. -->
    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Internal blocked</web-resource-name>
            <url-pattern>/internal/*</url-pattern>
        </web-resource-collection>
        <auth-constraint />
    </security-constraint>

    <deny-uncovered-http-methods />

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Inventory</realm-name>
    </login-config>

    <security-role>
        <role-name>ADMIN</role-name>
    </security-role>
    <security-role>
        <role-name>REPORTER</role-name>
    </security-role>
</web-app>
~~~

Each collection omits methods so the policy applies to all methods on the corresponding pattern; `deny-uncovered-http-methods` is kept as a guardrail in case method-specific rules are added later. For resources under `/internal/*`, the container blocks access, though if the application exposes similar privileged functionality through another public endpoint, it must still be protected at the business layer.

Expected results when running with a properly configured Realm:

| Request | Anonymous | REPORTER | ADMIN |
|---|---|---|---|
| HTTPS `/public/info` | Reaches application | Reaches application | Reaches application |
| HTTPS `/reports/monthly` | Login required | Reaches application | Reaches application |
| HTTPS `/admin/config` | Login required | 403 | Reaches application |
| HTTPS `/internal/debug` | 403 | 403 | 403 |

"Reaches application" does not guarantee HTTP 200: the endpoint may return 404, 405, or a business error. It indicates only the authorization layer outcome.

This example also does not address per-tenant report visibility, export limits, CSRF on state-changing operations, rate limiting, or token/API authentication. Those requirements need separate design and testing.

## 16. Configuration mistakes to avoid

**Confusing empty auth-constraint with allowing everyone:** it is deny-all, not allow-all.

**Using wildcard * for anonymous:** `*` relates to declared roles, not "all Internet users."

**Protecting GET while omitting HEAD/POST/OPTIONS:** a constraint specifying `http-method` `GET` does not protect other methods.

**Setting only CONFIDENTIAL and assuming users are logged in:** transport guarantee does not authenticate users.

**Declaring security-role without configuring a Realm:** logical roles do not create accounts or assign memberships.

**Prepending the context path to url-pattern in web.xml:** causes rules not to match because URL patterns are defined relative to the Context.

**Relying on file or directory names instead of effective URLs:** reverse proxy rewrites, servlet mappings, or Context deployment can make actual paths differ from expectations.

**Forgetting combining rules:** overlapping constraints do not execute sequentially like `if` statements.

**Using only security constraints for object permissions:** a `USER` role does not specify which order, report, or tenant a user owns.

**Testing only with an ADMIN account:** high-privilege accounts can mask authorization bugs for `REPORTER` or anonymous users.

**Assuming login-config configures the Tomcat Realm:** the authentication mechanism and the user store/role mapping are two separate things.

**Trusting all forwarded headers:** clients can spoof scheme or IP information unless proxy trust is strictly configured.

## 17. Pre-production checklist

- [ ] Verify the exact WAR, `WEB-INF/web.xml`, Tomcat instance, `CATALINA_BASE`, and Context path.
- [ ] Verify every URL pattern under Servlet rules, not as regex.
- [ ] Protect every HTTP method; ensure no unintended uncovered methods exist.
- [ ] Consider `deny-uncovered-http-methods` as a guardrail.
- [ ] Properly distinguish missing `auth-constraint`, empty `auth-constraint`, and role-based `auth-constraint`.
- [ ] Use wildcards `*` and `**` with exact semantics and test with role-less users.
- [ ] Evaluate constraints with overlapping URLs/methods under combining rules.
- [ ] Declare roles explicitly and assign them via an appropriate Realm/identity provider.
- [ ] Match `login-config` to the client (`BASIC`, `FORM`, `CLIENT-CERT`, or supported mechanism).
- [ ] Ensure FORM login/error pages do not cause redirect loops.
- [ ] Ensure resources requiring `CONFIDENTIAL` genuinely use HTTPS/TLS.
- [ ] Test `redirectPort`, TLS termination, and proxy Host/scheme in the real topology.
- [ ] Ensure no direct backend access path bypasses proxy controls.
- [ ] Test anonymous, wrong credentials, valid credentials missing role, and valid role.
- [ ] Test `GET`, `HEAD`, `POST`, `OPTIONS`, supported app methods, and URL variants.
- [ ] Evaluate JSPs, static files, forward/include, and business controllers in the threat model.
- [ ] Keep ownership/tenant/object permission checks in business logic.
- [ ] Protect session cookies, CSRF, logging, rate limits, and secrets per policy.
- [ ] Maintain automated integration tests, canary/rollback, and proof that logs do not leak credentials.

## 18. Official references

- [Jakarta Servlet 6.0 Specification - Chapter 13 Security](https://jakarta.ee/specifications/servlet/6.0/jakarta-servlet-spec-6.0.html): roles, declarative security, combining constraints, transport, HTTP method coverage, and `deny-uncovered-http-methods`.
- [Jakarta Servlet 6.0 Specification (PDF)](https://jakarta.ee/specifications/servlet/6.0/jakarta-servlet-spec-6.0.pdf): foundational specification and constraint-combining examples.
- [Apache Tomcat 10.1 - Realm Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/realm-howto.html): container-managed authentication and user/role stores.
- [Apache Tomcat 10.1 - Realm Component](https://tomcat.apache.org/tomcat-10.1-doc/config/realm.html): Realm attributes and role mapping.
- [Apache Tomcat 10.1 - Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): securing applications, sessions, and proxy/Tomcat security.
- [Apache Tomcat 10.1 - HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): `redirectPort`, `scheme`, and `secure`.
- [Apache Tomcat 10.1 - SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): TLS connector and redirects for secure resources.

The configurations in this lesson use Tomcat 10.1 and Jakarta Servlet 6.0 as examples. For Tomcat 9, deployment descriptors use the corresponding Java EE/Servlet generation and namespaces; for Tomcat 11, check the exact Servlet specification and schema version. Never copy `web.xml` directly from one branch to another without checking compatibility.

**Conclusion:** Security constraints in `web.xml` are the declarative mechanism for protecting URLs and methods at the Servlet container layer. They combine `web-resource-collection`, `auth-constraint`, and `user-data-constraint` with `login-config` and a Realm to enforce policy. Secure design requires distinguishing anonymous, authenticated, and authorized states; avoiding uncovered methods; verifying transport behind reverse proxies; and adding data-level authorization in the business layer. A configuration is only proven correct after testing both cases that **must be allowed** and cases that **must be denied**.
