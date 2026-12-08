# Restricting HTTP Methods and Unwanted Resource Access

**Hardening Apache Tomcat** is not just updating versions or enabling HTTPS. A web application must also control **which HTTP methods are allowed to reach each endpoint** and **which files, directories, and Contexts must never be publicly accessible**. Securing a path for GET while forgetting POST, PUT, or DELETE can leave authorization gaps. Accidentally packaging backups, configs, or sensitive resources inside public web roots lets users download them directly over HTTP even when directory listing is disabled.

This lesson belongs to the **Server Hardening** chapter of the Tomcat architecture and operations learning path. Its goal is to design per-endpoint HTTP method allowlists, use Servlet `security-constraint` properly, understand `DefaultServlet` limitations, protect `WEB-INF`/`META-INF` and unintended resources, coordinate with reverse proxies, and verify everything in a production-like environment.

## 1. Layered protection of a Tomcat request

A request typically traverses multiple layers:

~~~mermaid
flowchart TD
    Client["Client / Browser / API consumer"]
    Proxy["Reverse proxy / WAF / Load balancer"]
    Connector["Tomcat HTTP Connector"]
    Host["Engine, Host, Context routing"]
    Security["Servlet security constraints / Authenticator"]
    Filter["Application Filter / Router"]
    Servlet["Servlet / Controller / DefaultServlet"]
    Data["Business logic, files, database"]

    Client --> Proxy
    Proxy --> Connector
    Connector --> Host
    Host --> Security
    Security --> Filter
    Filter --> Servlet
    Servlet --> Data
~~~

| Layer | Example measures | Limitations |
|---|---|---|
| Proxy/WAF | Restrict methods or URLs on the Internet path | Can be bypassed if Tomcat backend is directly reachable |
| Connector | Parses requests; TRACE configuration | Unaware of each Servlet's method contract |
| Container security | Protects URLs/methods by role and authentication | Does not check ownership of individual business objects |
| Filter/Router | Verb allowlist, route validation, CORS | Applies only to configured URLs/dispatchers |
| DefaultServlet | Serves static files, `readonly`, and directory listings | Cannot tell if an arbitrary file in document root is sensitive |
| Filesystem/Build | File permissions, exclude secrets from packages | Does not replace HTTP authorization controls |

The design principle is **defense in depth**: block externally when appropriate, yet keep policies inside Tomcat and the application; never rely on a simple URL filter alone to replace business authorization.

## 2. HTTP methods and the attack surface

| Method | Standard HTTP semantics | Points to note |
|---|---|---|
| GET | Read a representation of a resource | Should not cause unintended state changes; must not leak data |
| HEAD | Receive metadata matching GET without a body | Can still disclose resource existence and headers |
| POST | Submit data to process or create a resource | Requires authentication, CSRF, and input validation |
| PUT | Replace/create a resource per API contract | Can overwrite data without authorization |
| PATCH | Partially update a resource | Must validate fields, roles, and ownership |
| DELETE | Remove a resource | Risk of unauthorized deletion |
| OPTIONS | Discover methods; used in CORS preflight | Does not authorize the actual request |
| TRACE | Diagnostic request echo | Should be disabled unless specifically required |
| CONNECT | Establish a tunnel via a proxy per HTTP semantics | Not a normal origin Servlet operation |

No single allowed-method list fits every web application. For example, a REST API may need PATCH or DELETE, whereas a reporting service needs only GET and HEAD. **Proper hardening follows each route and business contract, rather than blocking PUT/DELETE with a blanket rule across all systems**.

### 2.1. Methods and authorization are two distinct questions

Example:

~~~text
GET    /api/orders/123    -> valid method; requires reader role and permission for order 123
PATCH  /api/orders/123    -> valid method; requires editor role and permission to edit order 123
DELETE /api/orders/123    -> not designed; must be rejected
TRACE  /api/orders/123    -> unsupported
~~~

Being logged in does not mean a user may invoke every method. Conversely, an API supporting a method does not mean every user is authorized to call it.

### 2.2. GET and HEAD

HEAD normally mirrors GET semantics without sending a response body. In the Servlet API, `HttpServlet` handles HEAD per its contract and may delegate to `doGet` depending on implementation.

For private resources, protect **both GET and HEAD**, because HEAD can disclose information through status codes, `Content-Length`, or headers. Never use GET/HEAD to execute deletions or data updates without an explicitly controlled design.

### 2.3. OPTIONS and CORS

Browsers may send OPTIONS as a **CORS preflight** with `Origin` and `Access-Control-Request-Method` headers. This is a cross-origin policy negotiation, not an authorized business request.

A response such as:

~~~http
Access-Control-Allow-Methods: GET, POST, DELETE
~~~

is not a method firewall, nor does it replace authentication or role checks. Non-browser clients can still send DELETE directly; the server must decide for itself whether to process DELETE.

## 3. Creating a method × URL × role matrix

Before editing the Connector or `web.xml`, build an endpoint table:

| URL | Supported methods | Authentication | Authorization checks |
|---|---|---|---|
| `/public/help` | GET, HEAD | Public | No confidential data |
| `/api/orders` | GET, HEAD, POST | Yes | reader/creator |
| `/api/orders/*` | GET, HEAD, PATCH | Yes | Role and per-order permission |
| `/admin/*` | Explicitly defined methods | Yes | admin and additional requirements |
| `/health/live` | GET | Depends on deployment network | Discloses no internal details |
| Unlisted URLs | Must not be assumed allowed | Deny-by-default where appropriate | Never fall into unintended handlers |

Document clearly:

1. Each endpoint's method contract.
2. External paths and Tomcat Context paths.
3. Whether the endpoint expects CORS preflight.
4. Which URLs are served by `DefaultServlet`.
5. Whether forward/async dispatches can reach the endpoint.
6. Whether method override via form fields or headers exists.
7. Expected response status for unsupported methods.
8. Which Authenticator/Filter/framework runs before the handler.

For methods unsupported by a resource, **405 Method Not Allowed** with an **`Allow`** header is generally appropriate. However, an unauthenticated or unauthorized request may receive 401/403 depending on security policy ordering; do not force every rejected request to return 405.

## 4. Disabling HTTP TRACE at the Connector

The Tomcat HTTP Connector has an **`allowTrace`** attribute. In typical configurations it defaults to `false`; keep TRACE disabled unless there is a separately managed requirement.

Example `server.xml`:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    allowTrace="false"
    connectionTimeout="20000" />
~~~

TRACE has diagnostic request-echo semantics. When unneeded, enabling TRACE increases the attack surface, particularly in systems with proxies or mechanisms that could reflect sensitive information.

Controlled verification:

~~~bash
curl --include --request TRACE https://app.example.com/
~~~

Expected result: the system **does not serve a TRACE response echoing the request out of policy**. The specific status code may come from the Connector, proxy, or WAF.

Disabling TRACE in Tomcat alone is insufficient if an upstream proxy or another application on the same host still allows TRACE. Check public endpoints, individual nodes, and any directly reachable backend paths.

### 4.1. Disabling TRACE does not block PUT, PATCH, or DELETE

**`allowTrace=false` is not an allowlist for all HTTP methods.** If a Servlet is written to handle DELETE, Tomcat can still dispatch DELETE requests to the application.

To restrict methods per API, use routing, Servlets/Filters, security constraints, and proxy rules according to each layer's responsibility.

### 4.2. CONNECT is not a feature to enable for Servlets

Tomcat is normally an origin server/servlet container, not an HTTP forward proxy for establishing arbitrary `CONNECT` tunnels. Never open an endpoint forwarding to internal systems simply because clients can send the `CONNECT` method.

If a gateway supports tunneling or WebSockets, evaluate proxy settings and authentication steps against actual requirements.

## 5. Protecting URLs with security-constraint

The Servlet specification supports declaring **`security-constraint`** in `WEB-INF/web.xml` to require authentication, roles, and transport guarantees.

Example for Tomcat 10.1 / Jakarta Servlet 6.0:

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
            <web-resource-name>Private Orders</web-resource-name>
            <url-pattern>/api/orders/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>orders-user</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Orders API</realm-name>
    </login-config>

    <security-role>
        <role-name>orders-user</role-name>
    </security-role>
</web-app>
~~~

**Omitting `http-method`** inside `web-resource-collection` means the constraint applies to **all methods** matching that URL pattern.

This is usually the clearest way to protect every access path to `/api/orders/*`, even if the application later introduces a new HTTP verb.

### 5.1. Security constraints do not govern business methods

The constraint above requires the `orders-user` role, but does not state that the endpoint supports only GET and POST. If the endpoint implements DELETE, code must still check order-deletion permission; if DELETE is unsupported, the router must reject it.

Two responsibilities:

- **Container authorization:** which users may pass the protected path.
- **Method policy:** which verbs the endpoint processes and exact permissions for each action.

Relying solely on a broad role constraint will not replace per-object or per-tenant permissions.

### 5.2. Be careful when listing only specific methods

Example:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Admin GET</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
        <http-method>GET</http-method>
    </web-resource-collection>
    <auth-constraint>
        <role-name>admin</role-name>
    </auth-constraint>
</security-constraint>
~~~

This constraint protects only GET under the declared rule. Never misread it as "**only GET is allowed**." If a Servlet handles POST or DELETE without another constraint, those methods risk **remaining unprotected** contrary to intent.

HEAD, OPTIONS, PATCH, and uncommon methods must also be included in the test matrix.

## 6. Uncovered HTTP methods and deny-uncovered-http-methods

**Uncovered HTTP methods** are methods left outside intended protection due to how security constraints are declared for a URL.

Servlet 3.1+ provides the element:

~~~xml
<deny-uncovered-http-methods />
~~~

It instructs the container to reject HTTP methods deemed **uncovered across the security constraints**, reducing the risk of constraining only a subset of methods.

Illustrative example:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">

    <deny-uncovered-http-methods />

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Admin GET</web-resource-name>
            <url-pattern>/admin/*</url-pattern>
            <http-method>GET</http-method>
        </web-resource-collection>
        <auth-constraint>
            <role-name>admin</role-name>
        </auth-constraint>
    </security-constraint>
</web-app>
~~~

The snippet above only demonstrates the mechanism and omits the application's actual `login-config`/Realm. Production use requires a complete descriptor with matching namespace/schema.

**Important limitation:** `deny-uncovered-http-methods` **is not a global firewall blocking every HTTP method outside an allowlist on every URL**. It handles uncovered methods within the framework of Servlet security constraints per the Servlet specification.

If `/public/help` has no `security-constraint` at all, do not rely on this element alone to block PUT or DELETE on `/public/help`.

### 6.1. Tomcat Context option

Tomcat also provides **`denyUncoveredHttpMethods`** on Context, for example:

~~~xml
<Context denyUncoveredHttpMethods="true" />
~~~

Verify against your Tomcat version and Servlet specification, as its effect also interacts with deployment metadata. Do not treat this option as a replacement for API handler allowlists or testing workflows.

### 6.2. Reducing configuration errors

If the requirement is "**every method on `/admin/*` requires the admin role**," the simplest approach is usually protecting the URL pattern with a constraint **that omits `http-method`**. Then use a router/Filter to reject methods without business handlers.

This is easier to audit than overlapping constraints and prevents gaps when new methods appear.

## 7. http-method-omission and deny-all

Servlet security constraints support **`http-method-omission`**: a constraint applying to methods **not** in the excluded list.

For example, to **forbid methods other than GET/HEAD** on `/reports/*`:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Deny non-read methods</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
        <http-method-omission>GET</http-method-omission>
        <http-method-omission>HEAD</http-method-omission>
    </web-resource-collection>
    <auth-constraint />
</security-constraint>
~~~

**An empty `auth-constraint` means deny-all** for the resources/methods to which the constraint applies; it is **different** from omitting `auth-constraint` altogether.

If GET/HEAD also require authentication and a role, add a constraint:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Read reports</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
        <http-method>GET</http-method>
        <http-method>HEAD</http-method>
    </web-resource-collection>
    <auth-constraint>
        <role-name>report-reader</role-name>
    </auth-constraint>
</security-constraint>
~~~

Check the Servlet combination rules when multiple constraints apply. Never assume "the last constraint overrides the previous one."

### 7.1. 403 and 405 are different

A method rejected via **security deny-all** may receive **403 Forbidden**, whereas an API method allowlist uses **405 Method Not Allowed** with an **`Allow` header**.

These are two distinct decisions: forbidden by security policy vs. method unsupported by resource contract. If the API contract expects 405, the router/Servlet should implement it explicitly.

## 8. Using a Filter to control methods per endpoint

A Filter is useful when an application needs uniform 405 responses.

Example Jakarta Servlet API on Tomcat 10.1 and Java 11+:

~~~java
package com.example.orders.security;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.DispatcherType;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.Set;

@WebFilter(
    urlPatterns = "/api/orders/*",
    dispatcherTypes = {
        DispatcherType.REQUEST,
        DispatcherType.FORWARD,
        DispatcherType.ASYNC
    }
)
public class OrderMethodFilter implements Filter {

    private static final Set<String> ALLOWED =
            Set.of("GET", "HEAD", "POST");

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        HttpServletRequest http =
                (HttpServletRequest) request;
        HttpServletResponse out =
                (HttpServletResponse) response;

        if (!ALLOWED.contains(http.getMethod())) {
            out.setHeader("Allow", "GET, HEAD, POST");
            out.sendError(
                HttpServletResponse.SC_METHOD_NOT_ALLOWED
            );
            return;
        }

        chain.doFilter(request, response);
    }
}
~~~

**Conditions for correct use:**

- Apply only to `/api/orders/*`, not every Tomcat Context.
- The allowlist must match the actual API. If the API supports PATCH, include PATCH in the list and enforce matching permissions.
- Advertise HEAD only when the endpoint genuinely honors HEAD per contract.
- The Filter performs neither authentication nor authorization in this example; implement those layers separately.
- Dispatcher types must fit the architecture: `REQUEST`, `FORWARD`, `ASYNC` are illustrative and may need adjustment for actual flows.
- Filter instances are reused across requests. Never store per-request data in mutable fields.
- Tomcat 9 requires the corresponding **`javax.servlet`** namespace rather than using the Jakarta example directly.

### 8.1. Why a method allowlist cannot replace role checks

Suppose `GET /api/orders/123` is allowed. That only states GET is a valid method; you must still check which user is permitted to view order 123. In multi-tenant systems, having the `reader` role does not grant access to another tenant's order.

An endpoint should sequentially satisfy method policy, authentication, permission, and object ownership.

### 8.2. CORS OPTIONS

If a browser frontend sends CORS preflight requests, the application or proxy may need to handle OPTIONS per dedicated policy.

Do not open OPTIONS unconditionally and assume subsequent requests are authorized. CORS preflight checks cross-origin policy only; business requests still pass through authentication, method allowlists, and authorization.

## 9. Servlet routing and method override

Standard Servlets implement methods such as `doGet`, `doPost`, `doPut`, `doDelete`, `doHead`, and `doOptions` depending on request type. A Servlet designed solely for GET might look like:

~~~java
public class ReportServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        response.setContentType("application/json");
        response.getWriter().write("{\"status\":\"ok\"}");
    }
}
~~~

Methods not supported by the Servlet are handled per `HttpServlet` and framework behavior. Still test actual responses, because a Filter, router, or another Servlet could intercept the method earlier.

### 9.1. Do not treat omitting doDelete as a system-wide policy

If a framework automatically maps DELETE or a new route appears after an upgrade, not overriding `doDelete` in `ReportServlet` does not protect the entire application.

Maintain the method matrix and test against public URLs.

### 9.2. Method override via form or header

Some frameworks convert POST into PUT/PATCH/DELETE based on a form field or header during middleware processing.

When using this mechanism:

- Decide explicitly whether override should be enabled.
- Prevent clients from bypassing authorization via an unchecked header.
- Evaluate processing order across proxy, Filter, router, and framework.
- Check the method **after framework interpretation** when business logic requires it.
- Never assume the method received at the Connector always equals the method seen by the controller.

If the application does not need method override, leave it disabled rather than turning it on simply because the framework supports it.

## 10. DefaultServlet: restricting writes and directory listings

**`DefaultServlet`** is the Tomcat component serving static resources when no other Servlet mapping matches.

Two important configuration parameters:

| Parameter | Generally safe value | Meaning |
|---|---|---|
| `readonly` | `true` | Prevents `DefaultServlet` from writing/deleting resources via HTTP |
| `listings` | `false` | Disables generating directory listing pages |

Standard Tomcat defaults also lean toward `readonly=true` and `listings=false`, yet verify the instance's effective configuration.

### 10.1. Never set readonly=false just to upload files

Allowing `DefaultServlet` to write resources over HTTP creates a severe risk surface, especially when filesystem permissions and route mappings are loose.

If the application needs uploads, build a dedicated endpoint with:

- Authentication and authorization.
- Size caps, MIME checks, and actual content inspection.
- Server-controlled filenames rather than raw client paths.
- Storage outside webroot or executable areas.
- Content scanning per policy when needed.
- Minimal filesystem permissions.
- Blocking uploads of JSP/JAR/bytecode into deployment directories.

### 10.2. Disabling directory listing does not protect known filenames

Suppose a public resource area contains:

~~~text
/backup/
    customers.sql
    config-old.properties
~~~

If `listings=false`, `GET /backup/` may not list files. Yet `GET /backup/customers.sql` **can still download the file** if it sits in a public area unprotected by constraints.

Therefore, **keeping sensitive files out of the document root** is the primary defense; `listings=false` is only an extra layer.

### 10.3. Sample DefaultServlet definition

Illustrative definition:

~~~xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>
        org.apache.catalina.servlets.DefaultServlet
    </servlet-class>
    <init-param>
        <param-name>readonly</param-name>
        <param-value>true</param-value>
    </init-param>
    <init-param>
        <param-name>listings</param-name>
        <param-value>false</param-value>
    </init-param>
</servlet>
~~~

This illustrates the parameters and does not need to be copied verbatim into every `web.xml`. Tomcat already defines the default Servlet in global defaults; check how deployment descriptors merge with default configs to avoid duplicate definitions or unintended mapping changes.

## 11. WEB-INF and META-INF are not public webroot

Per the Servlet specification, contents under **`WEB-INF`** and **`META-INF`** of a web application are not served directly by the container over HTTP URLs like public static files.

~~~text
orders.war
├── index.html                  # Public if routing allows
├── assets/app.js               # Public if routing allows
├── WEB-INF/web.xml             # Not directly public
├── WEB-INF/classes/...         # Application classes
├── WEB-INF/lib/...             # Dependency JARs
└── META-INF/context.xml        # Application metadata
~~~

JSPs under `WEB-INF/views` can still be forwarded internally by a Servlet, yet clients cannot GET directly from URLs targeting `WEB-INF`.

### 11.1. Secrets placed at WAR root can be exposed

Example mispackaging:

~~~text
orders.war
├── index.html
├── .env
├── secrets.json
├── config-prod.yml
├── backup.sql
├── source.zip
├── old-app.jar
└── assets/
~~~

Tomcat does not automatically treat every file named `.env`, `.sql`, or `.bak` as secret. Such files can be served by `DefaultServlet` if placed inside the public resource tree.

Do not rely solely on extension-blocking rules to patch this mistake. **Remove sensitive files from the WAR/document root.**

### 11.2. Placing resources in the right locations

- Servlet classes: `WEB-INF/classes`.
- App-specific libraries: `WEB-INF/lib`.
- JSPs not meant for direct client requests: `WEB-INF/views`.
- Secrets and environment configs: secret management or a strictly permissioned directory outside public webroot.
- Uploads: dedicated file store served via authenticated/authorized download endpoints.
- Backups and database dumps: outside `appBase`/document root.

There is no normal operational reason to place private keys, password files, database dumps, or internal logs inside an HTTP-served application directory.

### 11.3. File extensions do not carry security policy

Tomcat does not inherently block `.properties`, `.yaml`, `.bak`, `.old`, `.zip`, `.log`, `.sql`, or dot-prefixed filenames.

The reliable control is building artifacts from an allowlist of public content, separating configs and secrets from HTTP-served paths, and tightening filesystem permissions.

## 12. URL normalization and directory traversal

Some requests probe unusual path forms:

~~~text
/assets/../WEB-INF/web.xml
/assets/%2e%2e/WEB-INF/web.xml
/assets/%2F..%2Fsecret.txt
//admin/report
/admin;parameter/report
~~~

These are strings for **defensive testing in authorized environments**, not guaranteed bypasses against Tomcat.

Decode, normalize, reject, and routing behavior depends on Tomcat version, proxy, and application framework.

### 12.1. Risk when proxy and Tomcat interpret URLs differently

A proxy may enforce rules before decoding paths; Tomcat or a router may decode/normalize differently. Consequently, one request might clear a proxy rule yet be interpreted by the app as a protected path.

Required controls:

1. Identify normalization steps at each layer.
2. Never repeatedly URL-decode paths in application code.
3. Verify encoded slashes, dot segments, and path parameters by version.
4. Apply policies on reliably normalized routes/resources.
5. Add tests covering path variants authorized for evaluation.

### 12.2. encodedSolidusHandling

Some Tomcat versions provide **`encodedSolidusHandling`** to govern how percent-encoded slashes in URLs are handled.

Do not alter this setting casually to fix a single route without understanding security implications. Policy must stay aligned with proxy, Servlet mappings, and application path handling.

Verify defaults and supported values against documentation for your exact running Tomcat version.

### 12.3. Symlinks and external resources

If an application permits symbolic links from a public directory into configuration/backup directories, sensitive files can be exposed when resource mappings are misconfigured.

Do not broadly enable symlink following without clear ownership; avoid placing symlinks pointing to secrets inside webroot, and keep filesystem write permissions minimal.

### 12.4. Download endpoints must also block traversal

Example:

~~~text
GET /api/files?name=invoice.pdf
~~~

Never concatenate `name` directly into an on-disk path without checks. Map logical IDs to files under a fixed storage root, validate canonical paths, and verify object/tenant permissions before returning data.

## 13. Removing unnecessary default Contexts and resources

Some Tomcat distributions include apps such as:

- `manager`
- `host-manager`
- `docs`
- `examples`
- Default `ROOT`

If unused, exclude them from deployment packages through a controlled process. If management apps are required, restrict access via:

- Authentication with proper Tomcat Manager/Host Manager roles.
- HTTPS.
- Access limited to authorized management networks/VPNs/hosts.
- No default passwords or uncontrolled shared accounts.
- Auditing deploy/undeploy actions.
- Never leaving Manager APIs public merely because the HTML UI was blocked.

Never block `/manager` at the public proxy while leaving the Tomcat backend port directly reachable externally.

### 13.1. Error pages and server details

Error pages must avoid disclosing stack traces, filesystem paths, internal configs, or unnecessary environment details.

Detailed logs belong in internal logging systems; public responses need only controlled error messages and a correlation ID if needed for investigation.

## 14. Reverse proxy/WAF: an added layer, not a Tomcat replacement

A logical policy at the proxy might be:

~~~text
/api/reports/*    GET, HEAD
/api/orders/*     GET, HEAD, POST, PATCH
/admin/*          per administrative function contract
/static/*         GET, HEAD
~~~

This is a policy model, **not syntax for a specific proxy**.

When applying:

1. Ensure both public proxy and backend enforce rejection of unauthorized requests.
2. Do not inadvertently block OPTIONS if browsers require CORS preflight.
3. Keep roles/authorization inside the application.
4. Verify path rewrites and URL normalization remain consistent.
5. Never trust `X-Forwarded-*` headers from untrusted clients.
6. Protect the Tomcat backend from direct access.
7. Measure rule impact before/after release and prepare rollback.

### 14.1. Do not use CORS as a method firewall

Browsers enforce CORS, yet `curl` or direct API clients are not constrained by CORS in the same way.

**`Access-Control-Allow-Methods`** does not stop an arbitrary HTTP request from reaching the server. Only server-side policy determines whether a method is processed.

### 14.2. Checking multiple paths to the same backend

If you have public domains, internal domains, load balancers, NodePorts, or direct Tomcat ports, a rule on the public proxy may not apply to other paths.

The test matrix should include primary routes and authorized testable backend paths across every relevant method.

## 15. Testing methods with curl

In a test environment under your management:

~~~bash
BASE="https://app.example.com/orders"

curl --include "$BASE/api/reports/123"
curl --head "$BASE/api/reports/123"
curl --include --request POST "$BASE/api/reports/123"
curl --include --request PUT "$BASE/api/reports/123"
curl --include --request PATCH "$BASE/api/reports/123"
curl --include --request DELETE "$BASE/api/reports/123"
curl --include --request OPTIONS "$BASE/api/reports/123"
curl --include --request TRACE "$BASE/api/reports/123"
~~~

**Never send PUT, PATCH, or DELETE to production with real data when requests can cause side effects.** Use fixtures and test accounts in staging.

### 15.1. Interpreting results

| Status | Typical interpretation |
|---|---|
| 200 / 204 | Success or no body |
| 301 / 302 / 307 / 308 | Redirect; check target and post-redirect request |
| 401 | Missing or invalid authentication |
| 403 | Denied by permissions/policy |
| 404 | Resource not found or hidden |
| 405 | Method not supported; inspect `Allow` header |
| 415 | Unsupported media type; does not prove method is blocked |
| 500 | Server error; not evidence that method policy works |

Do not treat every non-200 response as passing. For example, POST returning 500 due to a `NullPointerException` is an application bug, not a controlled rejection.

### 15.2. The Allow header on 405

Example:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
~~~

The `Allow` header should accurately reflect methods supported by the current resource rather than advertising methods that do not actually work.

### 15.3. OPTIONS and automatic method advertisement

Some Servlets/frameworks return `Allow` on OPTIONS based on implemented methods. Still test real requests and role-based authorization. An `Allow` header does not replace functional testing.

## 16. Testing against unintended resource exposure

Typical URLs to test on systems you manage:

~~~text
/WEB-INF/web.xml
/META-INF/context.xml
/WEB-INF/classes/com/example/Order.class
/WEB-INF/lib/orders-core.jar
/.env
/.git/config
/config-prod.yml
/backup.sql
/data.sql
/source.zip
/app.jar.old
/examples/
/docs/
/manager/html
/host-manager/html
~~~

Expected: sensitive files or Contexts **are not served publicly**. Responses may be 403 or 404 depending on deployment/policy.

Notes:

- `WEB-INF`/`META-INF` are protected by the Servlet container against direct HTTP path access.
- `.env` or `backup.sql` are **not implicitly blocked** by filename.
- A 404 may simply mean the file does not exist yet; it does not prove the route stays safe if a file appears.
- Manager/Host Manager are separate apps if deployed; must be controlled or removed.
- Test Context paths, hostname aliases, rewrite rules, and direct backend access.

### 16.1. Inspecting WAR contents

~~~bash
jar tf orders.war
~~~

In CI, inspect file listings to catch:

- Misplaced secrets, backups, dumps, logs, or source archives.
- Unnecessary temporary build artifacts or libraries.
- JSPs, JARs, or executable code uploaded into deploy areas.
- Sensitive environment config files packaged by mistake.

Inspecting filenames and paths alone catches many incidents; never dump secret contents into logs.

## 17. Object-level authorization beyond methods and roles

An API may support only GET yet still have a data exposure vulnerability:

~~~text
GET /api/reports/123
    -> GET method is supported
    -> User has report-reader role
    -> Yet report 123 belongs to another tenant
    -> Must be denied per business policy
~~~

Systems must verify:

1. Is the method valid for the endpoint?
2. Is the user authenticated?
3. Are the role/permissions appropriate?
4. Does the user own or have access to **the specific resource**?
5. Do the filename and normalized path remain inside the permitted scope?

Do not rely on URL patterns or coarse roles to decide access across every record, file, and tenant.

### 17.1. CSRF for state-changing methods

For applications using cookies/sessions, POST/PUT/PATCH/DELETE or state-changing actions require CSRF defense evaluation.

Blocking unneeded methods is essential, yet does not replace CSRF protection for permitted methods.

### 17.2. Never put delete actions on GET

If `GET /delete?id=123` deletes an order, configuring the proxy to allow only GET does not make the system safer. Fix the API design and authorization rules, not just the Connector.

## 18. Post-hardening monitoring

Recommended metrics and logs:

- Request counts by method and route.
- Rates of 401/403/404/405.
- Rejected TRACE/CONNECT/unusual verbs.
- Requests to suspicious URLs such as `/.git`, `/WEB-INF`, or backups.
- Failed CORS preflights.
- Response discrepancies between proxy and backend.
- 5xx rate after method-policy changes.
- Legitimate client traffic affected.

Example log with sensitive data omitted:

~~~text
time=...
requestId=...
method=DELETE
path=/api/reports/123
status=405
policy=report-method-allowlist
~~~

Never log `Authorization` headers, tokens, passwords, session cookies, or sensitive raw request bodies merely to diagnose methods.

### 18.1. When 405 spikes unexpectedly

1. Identify affected endpoints and clients.
2. Check whether the API contract changed recently.
3. Check whether CORS preflight OPTIONS is being blocked.
4. Check for rule drift among proxy, Tomcat, and router.
5. Check method overrides or new routes.
6. Update allowlists to match real functionality rather than opening all methods indiscriminately.
7. Run regression tests before redeploying.

## 19. Hands-on exercise: hardening the Orders application

Suppose the application exposes:

~~~text
/public/help            GET, HEAD
/api/orders             GET, HEAD, POST
/api/orders/{id}        GET, HEAD, PATCH
/admin/*                per specific admin function
/static/*               GET, HEAD
~~~

Requirements:

- TRACE disabled at Connector and proxy.
- Private endpoints enforce authentication/authorization.
- DELETE on Orders rejected unless supported by business logic.
- `DefaultServlet` `readonly` enabled and `listings` disabled.
- No `.env`, backups, or secrets in the public WAR.
- Manager/Host Manager not unintentionally public.
- OPTIONS handled solely per real CORS needs.
- Path variants cannot bypass security policies.

### 19.1. Implementation workflow

1. Build the method × URL × role matrix.
2. Keep `allowTrace=false`.
3. Use a `security-constraint` without listing methods when protecting every method on a URL.
4. Use `deny-uncovered` appropriately if method-specific constraints exist.
5. Place allowlists in the router or Filter.
6. Verify `DefaultServlet` `readonly`/`listings`.
7. Inspect WAR contents and filesystem permissions.
8. Deploy to test Tomcat.
9. Send every method with every role.
10. Test URL variants, static resources, and direct backend access.
11. Record status/header/body outcomes and verify zero side effects.
12. Prepare rollback in case policy changes break functionality.

### 19.2. Pass criteria

- Valid GET/HEAD follow the API contract.
- POST/PATCH requests require proper role and ownership.
- Unsupported DELETE is cleanly rejected.
- TRACE does not echo requests.
- `WEB-INF`/`META-INF` cannot be downloaded directly.
- Config/backup files do not exist in public webroot.
- Valid CORS preflight continues working.
- Users from other tenants cannot read/modify unauthorized data.
- Manager/Host Manager are not public without an administrative requirement.

## 20. Production checklist

- [ ] HTTP method allowlists are documented per endpoint.
- [ ] TRACE is disabled on the Connector and intermediate layers not needing TRACE.
- [ ] Reverse proxy/WAF has matching rules without replacing application policies.
- [ ] Tomcat backend cannot be reached directly from untrusted networks.
- [ ] Security constraints cover all sensitive URLs/methods.
- [ ] No unintended uncovered HTTP methods remain.
- [ ] `http-method-omission` and empty `auth-constraint` are properly understood.
- [ ] CORS is not confused with a method firewall or authorization.
- [ ] Unsupported methods follow the API contract and include `Allow` when returning 405.
- [ ] `DefaultServlet` has `readonly=true`, `listings=false`.
- [ ] No secrets, backups, dumps, or source archives exist in public `docBase`.
- [ ] `WEB-INF`/`META-INF` are not exposed over direct HTTP paths.
- [ ] Uncontrolled symlink access is not enabled.
- [ ] URL normalization/decoding is consistent across proxy, Tomcat, and application.
- [ ] Manager, Host Manager, docs, and examples have been inventoried.
- [ ] GET/HEAD do not cause state changes violating semantics.
- [ ] State-changing methods have appropriate CSRF/authentication/authorization.
- [ ] Object/tenant-level authorization checks are enforced.
- [ ] Logging/monitoring do not leak credentials or sensitive data.
- [ ] Test matrix covers method × path × role × proxy route.
- [ ] Rollback plan exists if method policies affect valid clients.

## 21. Summary

**Restricting HTTP methods and preventing unwanted resource access** are complementary hardening tasks. Method policies stop unsupported operations; resource controls prevent internal files, configs, backups, and management apps from leaking over HTTP.

Six core principles:

1. **Protecting a URL does not equal restricting methods.** Servlet security constraints enforce authentication/roles; endpoints still need method allowlists.
2. **A constraint omitting `http-method` protects all methods on that URL.** Protecting only GET can expose other methods without supplementary policies.
3. **`deny-uncovered-http-methods` is not a general method firewall.** Understand the scope of security constraints and verify with real tests.
4. **Keep TRACE off, `DefaultServlet` `readonly=true`, and `listings=false`.** Never use the static servlet as an ad-hoc upload endpoint.
5. **`WEB-INF`/`META-INF` are protected, yet sensitive files in public webroot can still be downloaded.** Fix artifacts, storage locations, and file permissions.
6. **A proxy is only one defensive layer.** Tomcat/backend, routing, normalization, and business authorization must stay consistent.

A well-hardened production Tomcat server must **reject unwanted methods, protect sensitive resources, avoid unintended data exposure, and still serve all legitimate requests**. That result must be proven through testing, clear configuration, and post-release monitoring.
