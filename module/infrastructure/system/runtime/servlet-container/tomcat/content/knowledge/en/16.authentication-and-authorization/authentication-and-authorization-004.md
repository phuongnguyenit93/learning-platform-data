# Roles, Principals, and Servlet-Level Permission Checks

A Java web application running on Apache Tomcat must distinguish two questions: **who is sending the request?** and **what actions is that requester permitted to perform?** The Servlet API represents the container-authenticated identity via `Principal`, and provides `isUserInRole()` to ask whether the current user belongs to a given role. Tomcat combines these APIs with a **Realm**, an authentication mechanism, `web.xml` configuration or annotations, and security constraints before dispatching the request to a Servlet.

This topic forms the foundation of web application security on Tomcat: from configuring URL access permissions, roles, and users, to checking permissions in business code, protecting sessions, diagnosing 401/403 errors, and testing before production deployment. Understand the boundary clearly: Tomcat provides authentication and authorization mechanisms per the Servlet specification, but it does not replace an entire identity management system or an application's fine-grained authorization policies.

Java examples in this lesson use the **`jakarta.servlet`** namespace appropriate for Tomcat 10.1 / Servlet 6.0. If your project deploys on Tomcat 9, use the **`javax.servlet`** namespace and compatible dependencies; never mix both namespaces in the same WAR.

## 1. How do authentication and authorization differ?

**Authentication** verifies the identity of a user or client. For example: checking a username and password through a Realm, validating a client certificate, or using an authentication system integrated by the application.

**Authorization** decides whether an authenticated identity is permitted to access a resource or perform an action. For example: users in the `REPORT_VIEWER` role may view reports, while only `REPORT_ADMIN` may manage reports.

The two steps typically execute in order:

```mermaid
flowchart TD
    REQUEST["HTTP request arrives at Tomcat"]
    RESOURCE["URL mapping and security constraint"]
    AUTHN{"Properly authenticated?"}
    CHALLENGE["Request authentication or deny"]
    AUTHZ{"Has required role?"}
    DENY["Deny access"]
    SERVLET["Invoke Servlet / Filter / application"]
    BUSINESS{"Permitted on specific data?"}
    OK["Execute action"]
    FORBIDDEN["Return 403 or appropriate permission error"]
    REQUEST --> RESOURCE --> AUTHN
    AUTHN -->|"No"| CHALLENGE
    AUTHN -->|"Yes"| AUTHZ
    AUTHZ -->|"No"| DENY
    AUTHZ -->|"Yes"| SERVLET --> BUSINESS
    BUSINESS -->|"Yes"| OK
    BUSINESS -->|"No"| FORBIDDEN
```

A **logged-in** user can still be denied for lacking the required role. Conversely, merely presenting a session cookie does not prove a request has been successfully authenticated.

## 2. Core concepts: principal, role, Realm, and HttpSession

| Concept | Meaning | Example |
|---|---|---|
| **Principal** | Identity attached to the request by the container after authentication | Username or account identity |
| **Role** | Permission group label that container mechanisms can check | `REPORT_VIEWER`, `REPORT_ADMIN` |
| **Realm** | Tomcat component that verifies credentials and determines the principal's roles | `UserDatabaseRealm`, `DataSourceRealm`, LDAP/JNDI Realm |
| **Security constraint** | Declarative rule restricting URLs and HTTP methods by role and transport requirements | Only admin accesses `/admin/*` |
| **HttpSession** | Server-side session state belonging to a web application | Shopping cart data or login state |
| **Business permission** | Permission for fine-grained actions/resources, usually decided by the application | Only the owner may view a given order |

In Java, a `Principal` is described by `java.security.Principal`, with `getName()`. When Tomcat authenticates a request via a container mechanism, the application can retrieve the principal with `request.getUserPrincipal()`.

**A role is not a Principal.** A Principal represents an identity; a role is a permission set applied to that identity. Likewise, `HttpSession` is not synonymous with `Principal`: a session can exist before the user logs in or after authentication state has changed.

### Is a role just a label or a permission?

A role like `REPORT_VIEWER` is typically configured to represent a group of permissions. The Servlet container can use roles to check URL access or answer `isUserInRole()`. However, a role does not carry detailed business permissions on its own. Rules such as "users may edit only their own department's reports" must be modeled separately.

## 3. Principal and role checking flow in Tomcat

When a request targets an endpoint protected by container-managed security, the flow can be visualized as:

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat Container
    participant R as Realm
    participant S as Servlet
    C->>T: GET /reports/private
    T->>T: Find security constraint
    T->>R: Verify identity / credentials
    R-->>T: Principal and roles
    T->>T: Check required role
    alt Role sufficient
        T->>S: Dispatch request
        S->>S: getUserPrincipal() / isUserInRole()
        S-->>C: 200 + authorized content
    else Insufficient role
        T-->>C: Deny, typically 403
    end
```

This is a generalized model—not every request hits the database on every call. Realms, authenticators, and applications may cache or persist authentication state; actual behavior depends on the Realm type and version/configuration.

If the container does not manage application authentication and a framework handles it directly, `getUserPrincipal()` and `isUserInRole()` may not share the framework's role semantics. Establish **which layer is the source of truth** for identity and permissions.

## 4. Where are Servlet API roles declared?

A role can be referenced across three configuration layers:

1. **Realm / identity source:** defines which roles a user holds.
2. **Deployment descriptor or annotations:** declares roles used by the application and constrains access.
3. **Servlet code:** queries current state via `isUserInRole()`.

Design example:

| Principal | Roles from Realm | View reports? | Administer? |
|---|---|---|---|
| `lan` | `REPORT_VIEWER` | Yes | No |
| `minh` | `REPORT_VIEWER, REPORT_ADMIN` | Yes | Yes |
| `guest` | Unauthenticated | No | No |
| `support` | `SUPPORT` | No, unless additionally granted | No |

Role names form part of the contract between the application and the Realm. Mismatched casing, typos, or mapping rules can leave an authenticated principal denied.

Name roles to express clear capabilities, such as `INVOICE_READ` or `INVOICE_APPROVE`, rather than using an overly broad `ADMIN` role for every feature.

## 5. Configuring web.xml: protecting URLs by role

Suppose an application serves report-reading endpoints at `/reports/*` and administrative endpoints at `/admin/*`. `WEB-INF/web.xml` configuration for Jakarta Servlet 6.0:

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
             https://jakarta.ee/xml/ns/jakartaee
             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <security-role>
        <role-name>REPORT_VIEWER</role-name>
    </security-role>

    <security-role>
        <role-name>REPORT_ADMIN</role-name>
    </security-role>

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Reports</web-resource-name>
            <url-pattern>/reports/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>REPORT_VIEWER</role-name>
            <role-name>REPORT_ADMIN</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Administration</web-resource-name>
            <url-pattern>/admin/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>REPORT_ADMIN</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Reports Application</realm-name>
    </login-config>

    <deny-uncovered-http-methods/>

</web-app>
```

In this example:

- `security-role` declares the role names in the application's contract.
- `security-constraint` binds permissions to URL patterns.
- `auth-constraint` restricts acceptable roles.
- `user-data-constraint` requires transport security.
- `login-config` selects container-managed `BASIC` authentication for illustration.
- `deny-uncovered-http-methods` explicitly enforces rejecting HTTP methods not covered by security constraints under Servlet specification rules.

**Never use HTTP Basic with sensitive credentials over unencrypted connections.** BASIC transmits credentials in a representational encoding, not encryption. In production, use HTTPS and prefer identity management mechanisms suited to system requirements.

This example describes URL-based policies. Other publicly configured APIs are not governed by these constraints; build an endpoint matrix for the entire application.

## 6. Security meaning of auth-constraint

Distinguish three frequently confused cases:

| Configuration | General meaning |
|---|---|
| `auth-constraint` with specific roles | Only principals holding a listed role may access |
| Empty `auth-constraint` | No roles allowed; intentionally denies access |
| No `auth-constraint` | This constraint imposes no role requirement; other constraints may still apply |

Thus, an empty `<auth-constraint/>` does not mean "allow all logged-in users." Its semantics are far more restrictive and can lock down an endpoint completely.

Be cautious with special role symbols (such as `*` or `**`) because they carry specific specification semantics. When learning or when clarity is paramount, list explicit roles and verify outcomes with a test matrix.

## 7. HTTP methods and unprotected gaps

A URL can serve multiple methods: `GET`, `POST`, `PUT`, `DELETE`, `PATCH`. When constraints filter by method or omission, verify exactly which methods are covered.

Desired policy example:

| Endpoint | GET | POST | DELETE |
|---|---|---|---|
| `/reports/*` | `REPORT_VIEWER` or `REPORT_ADMIN` | `REPORT_ADMIN` | Disallowed |
| `/admin/*` | `REPORT_ADMIN` | `REPORT_ADMIN` | `REPORT_ADMIN` |
| `/health` | Intentionally public | Unsupported | Unsupported |

Endpoints should explicitly restrict unsupported methods across Servlet handlers, framework routing, and security policies. If only `GET` is protected while `POST`/`DELETE` are omitted from security constraints, the application can accidentally expose administrative actions.

**Note:** Constraints by URL, method, and overlapping constraints follow specification-defined combining rules. Never conclude effective access by reading a single `security-constraint` in isolation. Test all real methods and URLs through the same reverse proxy and Tomcat setup used in production.

## 8. Using the @ServletSecurity annotation

Alongside `web.xml`, the Servlet specification provides annotations for declaring security constraints on container-managed Servlets.

Example protecting a Servlet by role:

```java
import jakarta.servlet.annotation.HttpConstraint;
import jakarta.servlet.annotation.ServletSecurity;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet("/reports/view")
@ServletSecurity(
    @HttpConstraint(
        rolesAllowed = {"REPORT_VIEWER", "REPORT_ADMIN"},
        transportGuarantee =
            ServletSecurity.TransportGuarantee.CONFIDENTIAL
    )
)
public class ReportViewServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("Report available");
    }
}
```

Example declaring per-method constraints:

```java
import jakarta.servlet.annotation.HttpConstraint;
import jakarta.servlet.annotation.HttpMethodConstraint;
import jakarta.servlet.annotation.ServletSecurity;

@ServletSecurity(
    value = @HttpConstraint(
        ServletSecurity.EmptyRoleSemantic.DENY
    ),
    httpMethodConstraints = {
        @HttpMethodConstraint(
            value = "GET",
            rolesAllowed = {"REPORT_VIEWER", "REPORT_ADMIN"}
        ),
        @HttpMethodConstraint(
            value = "POST",
            rolesAllowed = {"REPORT_ADMIN"}
        )
    }
)
```

The second snippet shows metadata attached to a Servlet, not a complete Java class. With the default constraint `DENY`, unlisted methods are rejected by this policy.

When combining annotations and deployment descriptors, check Servlet specification precedence/override rules and deployment behavior. Avoid conflicting rules across both places and assuming annotations always win.

## 9. @DeclareRoles and why declaring roles is not checking permissions

An application can declare roles using `@DeclareRoles`:

```java
import jakarta.annotation.security.DeclareRoles;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@DeclareRoles({"REPORT_VIEWER", "REPORT_ADMIN"})
@WebServlet("/reports")
public class ReportsServlet extends HttpServlet {
    // ...
}
```

Declaring roles informs the container which role names exist, but **does not automatically protect any endpoint**. URL/method protection requires security constraints or a corresponding authorization mechanism.

Similarly, a `@RolesAllowed` annotation on a Java method is not automatically enforced on a plain Servlet unless an integrated framework/runtime executes that annotation. For plain Servlets, use `@ServletSecurity`, `web.xml`, and explicit permission checks inside the Servlet as needed.

## 10. Reading the principal with getUserPrincipal() and getRemoteUser()

After the container authenticates a request, a Servlet can retrieve the principal:

```java
import java.security.Principal;

Principal principal = request.getUserPrincipal();

if (principal == null) {
    // Request does not yet have a container-authenticated identity.
} else {
    String identityName = principal.getName();
}
```

Related methods:

| API | Purpose |
|---|---|
| `request.getUserPrincipal()` | Returns the container-authenticated `Principal`, or null if none |
| `request.getRemoteUser()` | Returns the container-authenticated username, or null |
| `request.getAuthType()` | Returns the request's authentication type, or null if not container-authenticated |
| `request.isUserInRole(role)` | Checks whether the current user belongs to the specified role |

Example status-inspection endpoint (use only in test environments or restrict tightly in production):

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.security.Principal;

@WebServlet("/account/whoami")
public class WhoAmIServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        Principal principal = request.getUserPrincipal();
        response.setContentType("text/plain; charset=UTF-8");

        if (principal == null) {
            response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
            response.getWriter().println("Not authenticated");
            return;
        }

        response.getWriter().println(
            "User: " + principal.getName());

        response.getWriter().println(
            "Can view: " + request.isUserInRole("REPORT_VIEWER"));

        response.getWriter().println(
            "Can manage: " + request.isUserInRole("REPORT_ADMIN"));
    }
}
```

This snippet implements protection **inside the Servlet**; if the URL has no security constraint, it returns 401 on its own without automatically sending an HTTP authentication challenge. To have the container challenge via BASIC/FORM, configure the resource constraint and authenticator properly.

Do not expose principal names or role lists to unauthorized callers. Diagnostic endpoints should be protected or excluded from production builds.

## 11. What does isUserInRole() check?

`request.isUserInRole("REPORT_ADMIN")` asks the container whether the current principal holds the specified role according to the Servlet's configuration.

Branching logic example:

```java
if (!request.isUserInRole("REPORT_ADMIN")) {
    response.sendError(
        HttpServletResponse.SC_FORBIDDEN,
        "Insufficient role"
    );
    return;
}

// Execute administrative operation only after permission check.
updateReportConfiguration();
```

This is **programmatic authorization**. It fits when code needs to branch on roles, yet should not serve as the sole defense when a resource can be protected declaratively by URL/method.

Two critical points:

1. **No valid principal:** `isUserInRole` generally returns false; code must distinguish "unauthenticated" from "authenticated but lacking role."
2. **Role mapping:** the string passed in may be mapped via `security-role-ref` for that Servlet. Thus the name in code does not always match the literal role name stored by the Realm.

In systems integrated with a custom security framework, reading a cookie, JWT, or session attribute does not guarantee the container knows that role. Without a bridge, `isUserInRole` can return false even when the framework considers the user an admin.

## 12. security-role-ref: mapping role names inside a Servlet

A Servlet can use a local role name in code and map it to the application's deployment role via `security-role-ref`.

Suppose the Servlet calls:

```java
boolean canApprove = request.isUserInRole("approver");
```

In `web.xml`:

```xml
<servlet>
    <servlet-name>approvalServlet</servlet-name>
    <servlet-class>com.example.ApprovalServlet</servlet-class>

    <security-role-ref>
        <role-name>approver</role-name>
        <role-link>REPORT_ADMIN</role-link>
    </security-role-ref>
</servlet>

<security-role>
    <role-name>REPORT_ADMIN</role-name>
</security-role>
```

`role-name` is the name called in Servlet code; `role-link` points to the role declared in the deployment. This allows changing deployment role names without editing every role check in source code.

**The scope of `role-ref` is that specific Servlet**, not a global rename across the entire WAR. When debugging an unexpected `isUserInRole` result, check `servlet-name`, `role-ref`, and the actual roles in the Realm.

## 13. Realm: source of authentication data and role groups

In container-managed security, Tomcat's **Realm** verifies credentials and supplies the role information the container uses to decide access.

Realm implementations you may encounter:

| Realm type | Typical target |
|---|---|
| `UserDatabaseRealm` | Reads users/roles from a Tomcat-configured `UserDatabase` |
| `MemoryRealm` | User/role data from a configured XML source; suited to small examples |
| `JDBCRealm` or `DataSourceRealm` | Authenticates from a database; connection and pooling mechanisms differ |
| `JNDIRealm` | Integrates a user directory such as LDAP |
| `JAASRealm` | Integrates JAAS authentication mechanisms |
| `CombinedRealm` | Combines multiple Realms under container policy |
| `LockOutRealm` | Adds brute-force lockout protection to an inner Realm |

This list represents implementation types, not a guarantee that every Tomcat installation is pre-populated with users or connected to LDAP/a database. Check documentation for your exact Tomcat version and whether the Realm is attached at Engine, Host, or Context.

### Minimal user/role example for local development

In a test Tomcat setup using `UserDatabase`, illustrative data may look like:

```xml
<tomcat-users>
    <role rolename="REPORT_VIEWER"/>
    <role rolename="REPORT_ADMIN"/>

    <user username="demo-viewer"
          password="DEMO_PASSWORD_ONLY"
          roles="REPORT_VIEWER"/>

    <user username="demo-admin"
          password="DEMO_PASSWORD_ONLY"
          roles="REPORT_VIEWER,REPORT_ADMIN"/>
</tomcat-users>
```

This is **not a production configuration**. Demo passwords are not valid secrets; never store real plaintext passwords in a source repository. In production, use a credential storage/identity provider with hashing, rotation, lockout, auditing, and centralized authorization policies. User roles must come from a trusted identity system, never directly from a request parameter such as `role=ADMIN`.

Note that roles like `manager-gui` for Tomcat Manager are not equivalent to the application's business role `REPORT_ADMIN`.

## 14. BASIC, FORM, CLIENT-CERT, and authentication mechanisms

Tomcat can execute container-managed authentication according to the mechanism configured in `login-config` and corresponding container components.

| Mechanism | Description | Notes |
|---|---|---|
| `BASIC` | Client sends HTTP `Authorization` credentials | Require TLS for sensitive data |
| `FORM` | App supplies login/error pages per Servlet rules | Uses sessions and form login flow; protect against CSRF/session fixation |
| `CLIENT-CERT` | Uses client TLS certificate when fully configured | Requires PKI, truststore, and identity mapping |
| `DIGEST` | HTTP Digest when supported/configured by container | Limitations and compatibility issues; do not choose merely to avoid TLS |
| `SPNEGO` | Integrates Kerberos/SSO environments when configured | Depends on Realm and identity infrastructure |

A FORM login example in `web.xml`:

```xml
<login-config>
    <auth-method>FORM</auth-method>
    <form-login-config>
        <form-login-page>/login.jsp</form-login-page>
        <form-error-page>/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>
```

With container-managed FORM, the form must follow the Servlet container contract (typically submitting to `j_security_check` with `j_username` and `j_password` per container rules). Never assume an arbitrary form posting to `/login` will automatically authenticate against a Realm without implementing the corresponding flow.

Choosing BASIC or FORM does not replace authorization. After authentication, Tomcat still evaluates security constraints and roles.

## 15. Programmatic authentication: authenticate(), login(), and logout()

Beyond declarative configuration, `HttpServletRequest` offers methods supporting container-managed security:

- `request.authenticate(response)`: asks the container to authenticate the request per configured mechanism; may return true on success or issue a challenge and return false.
- `request.login(username, password)`: asks the container to log in with the given credentials via the Realm mechanism; may throw `ServletException` if authentication fails.
- `request.logout()`: asks the container to clear the request's authentication state per the container contract.

Conceptual example:

```java
if (!request.authenticate(response)) {
    // Container may have sent a challenge or handled the response.
    return;
}

Principal principal = request.getUserPrincipal();
if (principal == null) {
    response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
    return;
}

// Request now has a container-authenticated principal.
```

Example logout combined with session cleanup:

```java
try {
    request.logout();
} catch (ServletException ex) {
    throw new ServletException("Container logout failed", ex);
}

HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
```

These are **two related but distinct responsibilities**: `logout()` clears container-managed authentication state, while `invalidate()` destroys the server-side session. Depending on the authentication and SSO architecture, you may also need to revoke tokens, terminate an IdP session, or delete cookies. Never assume logging out within the application automatically revokes all sessions/tokens across every service.

Never use `request.login()` as a way to store passwords in `HttpSession`. Prefer an appropriate Identity Provider or authentication framework, and never log credentials.

## 16. Session fixation and rotating the ID after authentication

A session may already exist before a user logs in. Retaining the same session ID when upgrading authentication state exposes the application to **session fixation**.

The Servlet API provides:

```java
HttpSession session = request.getSession(true);

// Perform only after authentication succeeds.
String rotatedSessionId = request.changeSessionId();
```

`changeSessionId()` replaces the existing session's ID without forcing removal of all attributes. In some FORM/container authenticator configurations, the container already rotates the session ID after authentication; check actual behavior before adding manual calls.

Related safeguards:

- Use HTTPS and `Secure` and `HttpOnly` session cookies.
- Configure `SameSite` per application needs, without treating it as the sole CSRF defense.
- Never pass session IDs in URLs or logs without a compelling reason.
- Enforce idle timeouts and, where appropriate, application-managed absolute session lifetimes.
- Log out properly across both the authentication mechanism and session.

Use `getUserPrincipal()` and `isUserInRole()` based on the current container identity rather than trusting an unprotected `"isAdmin"` session attribute updated by application code.

## 17. URL-level authorization differs from data ownership

A security constraint `/orders/*` requiring the `ORDER_VIEWER` role only verifies that the user belongs to the group allowed to hit that endpoint family. It **does not automatically verify** whether the user may view order 123 belonging to someone else.

Example Servlet performing additional resource ownership checks:

```java
protected void doGet(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    Principal principal = request.getUserPrincipal();
    if (principal == null) {
        response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
        return;
    }

    if (!request.isUserInRole("ORDER_VIEWER")) {
        response.sendError(HttpServletResponse.SC_FORBIDDEN);
        return;
    }

    long orderId;
    try {
        orderId = Long.parseLong(request.getParameter("id"));
    } catch (NumberFormatException ex) {
        response.sendError(HttpServletResponse.SC_BAD_REQUEST);
        return;
    }

    // orderService must verify owner/tenant against the true identity.
    Order order = orderService.findVisibleOrder(
        principal.getName(), orderId);

    if (order == null) {
        response.sendError(HttpServletResponse.SC_NOT_FOUND);
        return;
    }

    // Render the order only after sufficient permissions and data scope checks.
    renderOrder(response, order);
}
```

`orderService`, `Order`, and `renderOrder` are illustrative business components, not built-in Tomcat APIs. In real deployments, ownership/tenant checks must reside in a trusted service/repository, potentially inside query predicates and transactions.

Whenever code accepts a client-supplied resource ID, prevent **IDOR/BOLA** (unauthorized object access). Returning 404 instead of 403 is sometimes chosen to avoid disclosing resource existence; apply it consistently per threat model, never as a substitute for actual permission verification.

## 18. Filters and security constraints: which to use?

A Servlet `Filter` is suited for several security tasks:

- Correlation IDs and audit metadata.
- Validating a token type via an appropriate framework.
- Applying header/cookie policies.
- Blocking access in application flows that do not use container-managed security.
- Enforcing additional domain-policy checks.

However, when using container-managed authentication, prefer **declarative security** for baseline URL/role requirements, and use code/Filters for complex business logic.

Example Filter checking the container principal, **without validating tokens itself**:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebFilter("/reports/exports/*")
public class ReportExportFilter implements Filter {

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain)
            throws IOException, ServletException {

        HttpServletRequest http =
                (HttpServletRequest) request;
        HttpServletResponse out =
                (HttpServletResponse) response;

        if (http.getUserPrincipal() == null) {
            out.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        if (!http.isUserInRole("REPORT_ADMIN")) {
            out.sendError(HttpServletResponse.SC_FORBIDDEN);
            return;
        }

        chain.doFilter(request, response);
    }
}
```

Verify URL mappings, dispatcher types, and all entry points leading to the same action. Never protect only the HTML UI while leaving a data-writing API public. If a Filter is skipped on a dispatch type or alternate URL, that protection can fail. Test security constraints and Filter mappings together.

## 19. Framework-managed identity: when getUserPrincipal() does not reflect application roles

Many applications use a security framework or gateway validating JWT/OIDC instead of Tomcat's Realm. In that case:

- The framework may manage identity and authorities in its own context.
- `request.getUserPrincipal()` may return `null` or a wrapped principal, depending on framework integration.
- `request.isUserInRole()` may or may not reflect roles bridged to the Servlet API.
- Roles inside a JWT claim do not automatically become Tomcat Realm roles.

Avoid writing two conflicting permission policies simultaneously—for instance, `web.xml` requiring `REPORT_ADMIN` via Realm while the framework only knows `roles=["reports:write"]`. Establish a clear mapping design, or pick one security layer as the authoritative source.

**In particular:** never trust client-controllable headers such as `X-User`, `X-Role`, or `X-Forwarded-User` as authentication proof. Accept identity information forwarded by a trusted gateway only over a protected channel, with spoofed headers stripped, connection authentication, and an explicit integration contract. `RemoteIpValve` handles proxy IP/protocol headers and does not turn arbitrary headers into a trusted principal.

## 20. Role state changing while a user is logged in

A common authorization bug: a user's role is revoked in the identity source, yet their active session retains old privileges for a window of time.

Possible causes include:

- The Authenticator or Realm caches principals/roles.
- The session retains old authentication state.
- The application security context was built from a token with unexpired claims.
- Role change events were not propagated across cluster nodes.
- Different APIs enforce different policies or cache check results.

Operational options:

1. Define the maximum acceptable window for stale privileges.
2. Design appropriate reauthentication, token refresh, or session invalidation strategies.
3. For sensitive operations, consider checking fresh permissions in the business service.
4. Record audit events on role changes and access denials.
5. Test role revocation while users hold multiple tabs, multiple sessions, and across multiple nodes.

Never assume `isUserInRole()` queries the database on every request. Role-refresh behavior depends on the Realm, caching, and chosen authentication architecture.

## 21. HTTP statuses: 401, 403, and FORM redirects

Common outcomes:

| Request state | Typical behavior |
|---|---|
| Unauthenticated, accessing resource requiring BASIC | 401 with appropriate authentication challenge |
| Unauthenticated, accessing resource using FORM | Redirect/forward to login page per FORM mechanism |
| Authenticated, lacking required role | Typically 403 Forbidden |
| Servlet manually checks `getUserPrincipal()==null` | May return 401 itself without issuing an HTTP auth challenge unless using container auth flow |
| Has URL role, lacks object permission | 403 or 404 per business policy |
| Backend/Realm failure | May produce 5xx/timeout errors; never default to granting access when verification fails |

Distinguishing **401 for unauthenticated** from **403 for insufficient permission** tells clients whether re-login is needed. Still, observed statuses can originate from the reverse proxy, application framework, or Tomcat, and differ by login mechanism.

On error, never return real role lists, user group metadata, or stack traces to the client. Internal logs may capture error codes and correlation IDs, but never raw passwords, session IDs, access tokens, or cookies.

## 22. Testing with curl and a role matrix

Suppose a web application is deployed at `/report-app` with BASIC authentication in an HTTPS-enabled staging environment only. You can test with curl:

```bash
# curl prompts for the test account's password.
curl -i --basic -u demo-viewer \
  https://staging.example.test/report-app/reports/list

# Admin account holds the required role.
curl -i --basic -u demo-admin \
  https://staging.example.test/report-app/admin/config
```

Never put passwords directly on command lines stored in shell history. In self-managed staging environments, HTTPS certificates should be valid; avoid flags that skip certificate checks as a habit.

Test matrix:

| Account | GET `/reports/list` | GET `/admin/config` | POST `/admin/config` |
|---|---|---|---|
| Unauthenticated | Requires authentication | Requires authentication | Requires authentication |
| `REPORT_VIEWER` only | Allowed | 403 | 403 |
| `REPORT_ADMIN` | Allowed | Allowed | Allowed |
| Unrelated role | 403 | 403 | 403 |

In the cells above, `BASIC` may yield 401/challenge; `FORM` may redirect to a login page. These are the **policy expectations** from the section 5 example, not measurements from a live server. Build automated tests covering exact URLs, subpaths, all methods, and missing-role cases.

Additional tests to include:

- Unauthenticated users cannot bypass protected endpoints.
- Users with valid roles access permitted functions.
- Multi-role users do not inadvertently lose granted capabilities.
- Role modifications or revocations affect sessions/tokens as designed.
- Security constraints remain enforced after redirects and behind reverse proxies.
- Unsupported methods do not become policy-bypass paths.
- Resources under `/WEB-INF` cannot be requested directly by clients.
- Both API and UI endpoints follow a consistent permission model.

## 23. Diagnosing role and principal configuration issues

| Symptom | Possible cause | What to check |
|---|---|---|
| `getUserPrincipal()` is always null | No container auth, URL unconstrained, or framework manages identity | `login-config`, Realm, URL, and security framework configuration |
| `isUserInRole()` is always false | Role missing in Realm, typo, or `role-ref` mapping | Print declared role names; inspect Principal/Realm |
| 401 despite valid credentials | Realm failed auth or user/password invalid under configured mechanism | Authenticator logs and Realm settings |
| 403 after successful login | User lacks role or overlapping security constraints | URL/method/role matrix and `web.xml` |
| A URL is left unprotected | Wrong `url-pattern`, constraint omits method, or unexpected mapping | Actual URL and method, Servlet mappings |
| Annotations have no effect | Descriptor override, metadata config, or Servlet not scanned for annotations | Deployment descriptor and startup logs |
| `role-ref` behaves differently across two Servlets | Mapping is scoped per Servlet | `servlet-name` and `security-role-ref` of each Servlet |
| `request.logout()` leaves SSO active | Session/token at IdP or gateway still valid | Multi-layer logout procedure |
| Permissions changed yet session keeps old roles | Cached principal/roles or unexpired JWT claims | Refresh/revocation policy |
| Role exists in token yet `isUserInRole()` is false | Framework/gateway has not bridged roles to Servlet API | Mapping and actual identity source |
| Failure occurs only after Tomcat 9→10 migration | `javax.servlet`/`jakarta.servlet` namespace mismatch | WAR dependencies, imports, and Tomcat version |

Useful observation points: Tomcat startup/authenticator logs, Realm config on the right Engine/Host/Context, access logs with correlation IDs, HTTP methods, URL mappings, and where policies are enforced. Never enable debug logs containing credentials in production.

## 24. Integrated hands-on exercise

A hands-on lab on a test Tomcat instance can include:

1. Prepare a WAR with `/reports/list`, `/admin/config`, and `/account/whoami`.
2. Declare `REPORT_VIEWER` and `REPORT_ADMIN` in `web.xml`.
3. Configure BASIC and a test Realm with two separate accounts.
4. Use `@ServletSecurity` or `web.xml` to restrict URL access and compare outcomes.
5. From `/account/whoami`, observe `getUserPrincipal()`, `getRemoteUser()`, `getAuthType()`, and `isUserInRole()`.
6. Add a `security-role-ref` mapping `approver` to `REPORT_ADMIN`.
7. Test anonymous, viewer, admin, unrelated role, and unexpected HTTP methods.
8. Create an endpoint with ownership checks to prove URL roles alone do not protect other users' data.
9. Test logout/relogin and session ID rotation to verify the identity lifecycle.
10. Clean up test configurations—never carry demo accounts or sensitive logging into production.

Expected outcome: learners not only observe 200/401/403 status codes, but can explain **who created the Principal, where roles came from, which policy denied the request, and what additional business checks must run**.

## 25. Production security checklist

- [ ] Clearly identify the identity source: container Realm, framework, IdP, or gateway.
- [ ] Do not mix two role models without a designed mapping/bridge.
- [ ] Declare security constraints for sensitive URLs and methods; apply default deny where appropriate.
- [ ] Use `getUserPrincipal()` to determine the container principal; never treat session existence as logged-in state.
- [ ] Use `isUserInRole()` for Servlet-scoped role checks with accurate role mappings.
- [ ] Check permissions for individual resources/tenants in business services.
- [ ] Never accept role/client parameters, arbitrary cookies, or self-supplied headers as authority sources.
- [ ] Apply least privilege and clear role naming.
- [ ] Enable HTTPS, `Secure`/`HttpOnly` cookies, and proper session fixation protections.
- [ ] Apply appropriate CSRF/XSS defenses, including for container-managed authenticated apps.
- [ ] Manage credentials via secure stores; never ship demo accounts to production.
- [ ] Maintain policies for role revocation and cache/session/token refresh.
- [ ] Distinguish 401, 403, and authentication-service errors; never fail-open.
- [ ] Thoroughly test URLs, HTTP methods, roles, anonymous access, and ownership.
- [ ] Prevent spoofing at reverse proxies/gateways; trust identity headers only from authenticated sources.
- [ ] Log audits with correlation IDs without exposing tokens, passwords, or session IDs.
- [ ] Check permissions on APIs, background jobs, and non-UI entry points too.
- [ ] Verify Tomcat/Servlet namespaces and Realm configuration on the exact deployment version.

**Principal answers "who is this request?"; role answers "which permission group does that identity belong to?"; security constraints and `isUserInRole()` help Tomcat and Servlets enforce policy at the web layer.** However, secure authorization also requires ownership/tenant checks, lifecycle control over sessions or tokens, and testing across every access path. When these layers align consistently, Java applications on Tomcat enforce least privilege and avoid hard-to-diagnose 401/403 issues in production.
