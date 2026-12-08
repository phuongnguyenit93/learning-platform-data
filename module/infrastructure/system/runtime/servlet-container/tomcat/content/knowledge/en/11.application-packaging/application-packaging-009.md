# Choosing a Context Path and the ROOT Application

When deploying a web application to Apache Tomcat, an important decision is the URL under which the application will be accessed. Tomcat calls the path prefix used to select a web application the **context path**. An application can be placed under a path such as `/shop`, or serve as the default application of a virtual host through the **ROOT context**.

Choosing the right context path affects public URLs, servlet mappings, redirects, session cookies, reverse proxies, and how Tomcat locates the application from a WAR or exploded directory. Tomcat typically derives the context path from the deployment filename, so you must understand the naming rules before placing a WAR into appBase.

## 1. What Are Context and Context Path?

### 1.1. A Context Represents a Web Application

In Catalina's architecture, each web application runs inside a Context. The Context manages the application's configuration and resources, such as:

- Web application class loader.
- Servlets, Filters, and Listeners.
- ServletContext.
- Session manager.
- JNDI resources and application-specific configurations.
- Document base containing the web application's contents.

Context is a Tomcat-side concept. A Java web application can be packaged as a WAR or deployed as an exploded directory.

### 1.2. Context Path Identifies the Application from the Request URI

Tomcat selects a Host based on the request's host information, then selects the matching Context based on the context path. Within a Host, Tomcat matches the longest prefix corresponding to the request URI.

For example, suppose there are three applications:

| Application | Context Path | Example URL |
|---|---|---|
| Storefront | `/shop` | `https://example.com/shop/products` |
| Administration | `/admin` | `https://example.com/admin/users` |
| Default site | Empty string | `https://example.com/` |

For the request `/shop/products/42`, Tomcat selects the `/shop` Context. The remaining path portion is handled inside the application according to servlet mappings, filter mappings, and web application rules.

If both `/shop` and `/shop/api` Contexts exist, a request to `/shop/api/orders` is routed to the `/shop/api` Context because it is a more specific prefix.

### 1.3. Context Path Differs from Servlet Mapping

The context path selects the web application. The servlet mapping selects the servlet inside the web application.

For example:

- Context path: `/shop`
- Servlet mapping: `/orders/*`
- Full URL: `/shop/orders/123`

If the application is the ROOT context, the context path is an empty string. The same servlet mapping `/orders/*` receives the URL `/orders/123`.

Do not confuse the context path with:

- The WAR filename.
- The servlet name.
- Welcome files such as index.html.
- The filesystem directory path containing source code.
- A URL prefix added externally by a reverse proxy.

### 1.4. What Does the ROOT Context Mean?

ROOT is the special name Tomcat uses for the default web application of a Host. The context path of this application is an empty string. The default context handles requests that do not match any other specific context path within the same Host.

For example:

~~~text
https://example.com/          -> ROOT context
https://example.com/shop      -> /shop context
https://example.com/admin     -> /admin context
~~~

In configuration and APIs, the context path of ROOT is the empty string `""`. In URLs, users still access it via `/` at the root of the website.

The ROOT context is only the default application of a particular Host. If Tomcat has multiple virtual hosts, each Host can have its own ROOT application.

## 2. How Tomcat Maps WAR Names to Context Paths

### 2.1. Basic Naming Rules

When a Host deploys applications from appBase via deployOnStartup or autoDeploy, Tomcat derives the context path from the WAR filename or directory name.

| Name in appBase | Context Path |
|---|---|
| `shop.war` | `/shop` |
| `shop/` | `/shop` |
| `admin.war` | `/admin` |
| `ROOT.war` | Empty string |
| `ROOT/` | Empty string |

The name `ROOT` must be uppercase. The WAR filename does not need to store the context path as a separate attribute.

Default appBase example:

~~~text
$CATALINA_BASE/
└── webapps/
    ├── ROOT.war
    ├── shop.war
    └── admin.war
~~~

Tomcat will deploy three applications corresponding to ROOT, `/shop`, and `/admin`, provided the Host configuration permits deploying those applications.

### 2.2. Multi-Level Context Paths

Tomcat uses the `#` character in filenames to represent `/` inside a context path.

| Filename or Directory Name | Context Path |
|---|---|
| `company#portal.war` | `/company/portal` |
| `api#v1.war` | `/api/v1` |
| `department#reports.war` | `/department/reports` |

For example:

~~~text
webapps/
├── company#portal.war
└── api#v1.war
~~~

Corresponding URLs:

~~~text
https://example.com/company/portal/
https://example.com/api/v1/
~~~

Do not create nested directories `company/portal` inside appBase to represent a multi-level context path. Per Tomcat's deployment naming rules, `/` inside a context path is encoded as `#` in the base filename.

### 2.3. The ROOT Filename Is a Special Case

If you want an application to receive requests at the root of a Host, use the exact name `ROOT.war` or directory `ROOT`.

For example:

~~~text
webapps/
├── ROOT.war
├── shop.war
└── docs.war
~~~

Result:

- `ROOT.war` handles `/`.
- `shop.war` handles `/shop`.
- `docs.war` handles `/docs`.

Names like `root.war`, `Root.war`, or `default.war` do not denote ROOT under the special naming rule. They will be derived into other context paths based on the filename.

### 2.4. Versioned Naming Rules

Tomcat supports parallel deployment by appending the `##` delimiter and a version identifier to the application name.

For example:

~~~text
webapps/
├── catalog##001.war
├── catalog##002.war
└── catalog##003.war
~~~

All three WARs share the same `/catalog` context path while having distinct context versions. Tomcat can keep multiple versions deployed simultaneously during transition periods, depending on sessions and Host configuration.

Additional examples:

| Filename | Context Path | Version |
|---|---|---|
| `catalog##001.war` | `/catalog` | `001` |
| `catalog##002.war` | `/catalog` | `002` |
| `ROOT##2026-11.war` | Empty string | `2026-11` |
| `api#v1##003.war` | `/api/v1` | `003` |

Versions are evaluated as character strings. If using numeric versions, zero-pad them so lexicographical string comparison matches the intended ordering. For example, `002` and `011` sort more predictably than `2` and `11` under string ordering.

Tomcat can route requests to the matching application version based on an existing session; requests without a matching session are handled by the latest version per parallel deployment rules. The Host attribute `undeployOldVersions` can be used to clean up older versions once they are no longer in use.

Parallel deployment is not a substitute for release and rollback procedures. Test session compatibility, cookies, database data, and coexistence between the two versions.

## 3. Deploying the ROOT Application

### 3.1. Using ROOT.war in appBase

The simplest approach is placing a WAR named ROOT.war in the Host's appBase.

For example:

~~~text
$CATALINA_BASE/webapps/ROOT.war
~~~

If the default Host has appBase `$CATALINA_BASE/webapps`, Tomcat can automatically deploy this WAR when deployOnStartup or autoDeploy is enabled.

URL:

~~~text
http://localhost:8080/
~~~

If the application has servlet mapping `/home`, the URL will be:

~~~text
http://localhost:8080/home
~~~

The context path of ROOT remains the empty string. `/home` is a path inside the application.

### 3.2. Using an Exploded ROOT Directory

You can deploy a directory directly:

~~~text
$CATALINA_BASE/webapps/ROOT/
├── index.html
├── assets/
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   └── lib/
└── META-INF/
~~~

This approach is often useful during development or when a deployment workflow manages exploded directories.

If the Host enables unpackWARs, Tomcat can unpack ROOT.war into the ROOT directory. Depending on configuration, the application can run directly from the WAR or from the unpacked directory.

Do not edit a directory unpacked by Tomcat while the application is running as a release method. Build a new artifact, deploy through an explicit process, and let Tomcat manage the document base.

### 3.3. Replacing the Default ROOT Application

A Tomcat installation may already include a sample ROOT application in webapps. When replacing it with your own ROOT.war, check:

- Whether an old `webapps/ROOT` directory exists.
- Whether an old `webapps/ROOT.war` exists.
- Whether a Context descriptor `conf/Catalina/localhost/ROOT.xml` exists.
- Whether the Host uses a different appBase.
- Whether another deployment already occupies the empty context path.

Do not overwrite or delete live data directly without confirming which application owns the Context. Back up and deploy according to the instance's operational procedure.

### 3.4. Each Virtual Host's ROOT Is Independent

A single Tomcat instance can configure multiple Hosts:

~~~xml
<Engine name="Catalina" defaultHost="www.example.com">

    <Host name="www.example.com"
          appBase="webapps/www"
          autoDeploy="true"
          deployOnStartup="true" />

    <Host name="api.example.com"
          appBase="webapps/api"
          autoDeploy="true"
          deployOnStartup="true" />

</Engine>
~~~

Each Host has its own appBase and set of Contexts. You can deploy:

~~~text
webapps/
├── www/
│   └── ROOT.war
└── api/
    └── ROOT.war
~~~

When a request arrives with Host header `www.example.com`, Tomcat selects the matching Host and uses that Host's ROOT. Requests to `api.example.com` can be served by the other ROOT.

If the request Host header matches no Host, Tomcat falls back to the Engine's configured defaultHost. Therefore, inspect defaultHost and DNS/Host headers if the wrong ROOT application appears.

## 4. appBase, docBase, and Deployment Locations

### 4.1. appBase Is Where the Host Looks for Applications

Each Host has an appBase attribute. The default value is typically `webapps`, resolved relative to CATALINA_BASE.

For example:

~~~xml
<Host name="www.example.com"
      appBase="webapps/www"
      autoDeploy="true"
      deployOnStartup="true"
      unpackWARs="true" />
~~~

In this example, Tomcat searches for WARs and application directories under:

~~~text
$CATALINA_BASE/webapps/www/
~~~

appBase is the Host's deployment directory. Do not put log files, backups, unrelated source code, or user-uploaded files into appBase.

### 4.2. docBase Is the Document Base of a Context

docBase points to the WAR or directory holding the actual web application. For applications deployed from appBase, Tomcat derives docBase from the WAR file or directory.

There is no need to manually add a Context just to point to a WAR already sitting in appBase and auto-discovered by Tomcat.

If declaring docBase inside a Context descriptor, understand location rules and avoid duplicate deployments. In particular, never set a Context's docBase equal to the Host's own appBase.

### 4.3. When You Need a Context Path Different from the Filename

Normally, name the WAR after the desired context path. When you need a context path unrelated to the WAR filename, Tomcat recommends placing the WAR or application directory outside appBase and using an external Context descriptor whose docBase points to that location.

For example:

~~~text
$CATALINA_BASE/
├── conf/
│   └── Catalina/
│       └── localhost/
│           └── storefront.xml
└── external-apps/
    └── release-2026/
        └── storefront.war
~~~

Contents of `storefront.xml`:

~~~xml
<Context docBase="/srv/tomcat/external-apps/release-2026/storefront.war">
</Context>
~~~

The descriptor filename `storefront.xml` determines the `/storefront` context path. docBase points to the actual WAR.

The path above is a Linux example. On Windows, use a valid absolute path for the environment and ensure the account running Tomcat has read permissions.

If an app resides in appBase with autoDeploy active, do not arbitrarily create a descriptor with a different name pointing to the same WAR. Doing so can cause double deployment or duplicate context path errors.

### 4.4. Do Not Overuse Context Elements in server.xml

You can declare Contexts directly in server.xml, but this is not recommended for standard application configuration. Doing so couples the application to Server startup configuration and generally requires restarting Tomcat for Context changes.

Easier-to-manage options include:

- A WAR or directory in appBase.
- A Context descriptor in `conf/[engine]/[host]/`.
- META-INF/context.xml inside the application if Host policy permits.

The Context path attribute should only be set when declaring a static Context inside server.xml. Even for static declarations, do not set path if docBase is inside appBase while the Host still has deployOnStartup or autoDeploy enabled, as this can cause double deployment. For external Context descriptors or META-INF/context.xml, Tomcat derives path from the deployment filename or descriptor filename.

## 5. Context Descriptors and Naming

### 5.1. External Context Descriptor Location

Common location:

~~~text
$CATALINA_BASE/conf/[engine-name]/[host-name]/[base-name].xml
~~~

With the default Engine Catalina and Host localhost:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/
~~~

For example:

| Descriptor | Context Path |
|---|---|
| `shop.xml` | `/shop` |
| `company#portal.xml` | `/company/portal` |
| `ROOT.xml` | Empty string |
| `shop##002.xml` | `/shop`, version `002` |
| `ROOT##002.xml` | Empty string, version `002` |

The descriptor filename determines context name/path and version under the same naming rules as WAR files.

### 5.2. META-INF/context.xml Inside a WAR

An application can contain a Tomcat-specific descriptor:

~~~text
META-INF/context.xml
~~~

For example:

~~~xml
<Context>
    <Manager pathname="" />
</Context>
~~~

This descriptor contains Tomcat-specific Context configuration, such as Manager, Resource, or relevant operational attributes. It is not the place to set the context path during automatic deployment; the context path is still derived from the WAR/directory name or external descriptor.

Do not embed passwords, tokens, or secrets directly inside the WAR if the artifact is shared across registries or build environments. Use secret management or external configuration with appropriate access controls.

### 5.3. deployXML and Security Policy

Host has the deployXML attribute to control whether Tomcat accepts Context XML descriptors deployed from appBase.

In environments where untrusted users can upload WARs to the server, consider disabling deployXML. This limits an application's ability to supply arbitrary Context descriptors, especially configs that could point to resources outside appBase.

Deployment policy must also account for write permissions on appBase, Manager admin privileges, and permissions to edit configurations under CATALINA_BASE/conf. Do not grant write permissions on Tomcat configuration directories to build accounts or application users.

## 6. autoDeploy, deployOnStartup, and unpackWARs

Three Host attributes govern how applications are deployed.

| Attribute | Role |
|---|---|
| deployOnStartup | Scans and deploys applications found in appBase when the Host starts |
| autoDeploy | Monitors appBase and deploys or updates applications on changes while Tomcat is running |
| unpackWARs | Unpacks WARs into directories upon deployment |

For example:

~~~xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="true"
      unpackWARs="true" />
~~~

With this configuration, Tomcat deploys applications found in appBase at startup, monitors changes in appBase, and unpacks WARs.

### 6.1. autoDeploy Can Trigger Unexpected Deployments

When autoDeploy is enabled, copying a WAR file into appBase can trigger deployment immediately. Partial file copies or non-atomic file replacements can cause Tomcat to read an incomplete artifact.

In production, you should:

- Upload the artifact to a staging directory outside appBase.
- Verify checksums and file permissions.
- Move the complete artifact into appBase via an atomic rename operation when supported by the filesystem.
- Monitor deploy logs and Context state.
- Avoid editing a live WAR or exploded directory serving requests.

If release processes demand strict control, consider disabling autoDeploy and performing scheduled deploys or deploying through secured management tools.

### 6.2. WAR vs. Exploded Directory

| Deployment Method | Characteristics |
|---|---|
| Direct WAR | Compact artifact, easy to checksum and distribute; Tomcat reads contents from the archive |
| Exploded directory | Files can be viewed and inspected directly; suits certain development workflows |
| WAR with unpackWARs=true | Tomcat creates an unpacked directory to run the application per configuration |

Do not edit Tomcat-managed exploded directories at runtime to release individual classes or JSPs. Partial updates can create a mixed state of old and new versions.

If an application runs directly from a WAR without unpacking, reload commands do not support updating WAR contents the same way as exploded apps; an undeploy/deploy or matching update workflow is required.

## 7. URLs, Redirects, and Links Inside Applications

### 7.1. Do Not Hardcode the Context Path

An application may be deployed at `/shop` in one environment and at ROOT in another. Hardcoding `/shop/orders` breaks links when moved to ROOT.

In a servlet:

~~~java
String contextPath = request.getContextPath();

String ordersUrl = contextPath + "/orders";
response.sendRedirect(response.encodeRedirectURL(ordersUrl));
~~~

`request.getContextPath()` returns the context path of the current application. For the ROOT context, the value is the empty string.

In JSP, use context-path-aware URL construction, such as JSTL c:url:

~~~jsp
<c:url var="ordersUrl" value="/orders" />
<a href="<c:url value='/orders' />">Orders</a>
~~~

JSTL generates URLs matching the current context. In framework-based applications, use the framework's URL builder or link helper to maintain context-path independence.

### 7.2. Redirects Must Preserve the Right Context

A redirect such as:

~~~java
response.sendRedirect("/login");
~~~

points to `/login` at the Host root, not necessarily to `/login` inside the current application.

If login belongs to the `/shop` application itself, construct the URL as:

~~~java
response.sendRedirect(
        response.encodeRedirectURL(
                request.getContextPath() + "/login"));
~~~

For redirects to another domain or absolute URLs, verify the scheme, host, and port Tomcat sees behind any reverse proxy to avoid generating broken URLs.

### 7.3. Welcome Files Do Not Define the ROOT Context

welcome-file configuration in web.xml determines which page is selected when a user accesses a directory or context root:

~~~xml
<welcome-file-list>
    <welcome-file>index.html</welcome-file>
    <welcome-file>index.jsp</welcome-file>
</welcome-file-list>
~~~

Welcome files only select the default resource inside a Context. They do not turn `/shop` into ROOT and do not change the context path.

## 8. Session Cookies and Context Path

### 8.1. Cookie Path Is Bound to the Application

The default Servlet session cookie is typically JSESSIONID. Cookies are sent according to cookie Path rules.

Tomcat by default uses the context path as the session cookie path if the application does not configure a custom cookie path. For the ROOT context, the context path is an empty string; inspect the actual Set-Cookie header emitted by your Tomcat version and application config rather than assuming the emitted path. For the `/shop` application, the default cookie path typically matches `/shop`.

When hosting multiple applications on one domain, verify:

- Session cookie name.
- Cookie Path.
- Cookie Domain.
- Secure and HttpOnly flags.
- SameSite behavior across login and navigation flows.
- SSO policy if applications share authentication.

Do not arbitrarily set cookie path `/` for every application. Widening the path can cause cookies to be sent to other Contexts and produce cookie name collisions.

### 8.2. ROOT Context and the JSESSIONID Cookie

If the ROOT application uses JSESSIONID with Path `/`, requests to `/shop` may also carry this cookie. The `/shop` application might issue another JSESSIONID cookie with Path `/shop`.

Browsers can store multiple cookies with the same name but different Paths. Servers and proxies must handle Cookie headers containing duplicate names correctly. Inconsistent cookie settings can lead to unstable sessions or hard-to-debug issues.

Tomcat provides Context attributes `sessionCookieName` and `sessionCookiePath` to override application cookie names and paths. Avoid configuring multiple applications on the same Host to all use `sessionCookiePath="/"` unless intentionally sharing sessions: Tomcat notes that Contexts sharing this path configuration may reuse session IDs once one app creates a session, even if the session is invalidated and recreated. That complicates session fixation protection.

In multi-application setups on a single host, inspect actual cookies with browser developer tools or curl instead of relying only on configuration files.

### 8.3. Context Path and Sessions During Parallel Deployment

Different versions sharing a context path may need to preserve sessions across transitions. Tomcat has mechanisms to select application versions based on session metadata and version IDs. Do not assume all versions share identical session state or compatible objects in the session.

If sessions store serialized Java objects, a newer version might fail to deserialize old objects when classes change. Design sessions to store stable data, use an appropriate shared session store, or plan to require re-authentication when necessary.

## 9. Context Path Behind a Reverse Proxy

### 9.1. Internal Context Path and Public Path May Differ

An architecture may publish an application at:

~~~text
https://example.com/portal/
~~~

while the proxy forwards requests to Tomcat with context path `/app`.

~~~text
Client
  https://example.com/portal/orders
        |
        v
Reverse proxy
  rewrite /portal -> /app
        |
        v
Tomcat
  Context path /app
  Servlet mapping /orders
~~~

In this example, Tomcat sees `/app/orders`, whereas the client sees `/portal/orders`.

If the proxy rewrites paths, you must handle the response direction as well:

- Redirect Location headers.
- Cookie Paths.
- Absolute URLs in HTML.
- OAuth callback URLs.
- Links in emails.
- WebSocket endpoints.
- API endpoints and CORS configuration.

Do not assume Tomcat automatically knows about a public prefix stripped by the proxy.

### 9.2. Proxy Headers Do Not Change Context Path Automatically

Headers like Host, X-Forwarded-Proto, or Forwarded can supply public host/scheme information when Tomcat is configured to process them via RemoteIpValve or a comparable mechanism.

They do not automatically alter the application's context path. If a proxy adds or strips prefixes, rewrite/forwarding rules must be configured consistently across both proxy and application.

Do not trust forwarded headers sent directly by clients. Accept such headers only from trusted proxies restricted via network controls and appropriate Valve settings.

### 9.3. Verifying Redirects and Cookies Behind a Proxy

After deploying a context path behind a proxy, verify:

1. Are public requests rewritten to the right Context?
2. Do redirects preserve the public path?
3. Do Cookie Paths match the public path?
4. Do absolute URLs use HTTPS and the public hostname?
5. Do static asset links leak internal context paths?
6. Do OAuth/SAML callbacks match registered URLs?
7. Do WebSockets or SSE work through the proxy?

Do not alter a WAR's context path merely to compensate for inconsistent rewrite rules. Define public paths and internal paths clearly at each layer.

## 10. Avoiding Context Path Collisions and Double Deployment

### 10.1. Each Host Must Have Unique Context Paths

Within the same Host, active Contexts must have unique context paths, except for parallel deployment versions distinguished by version identifiers per Tomcat rules.

If both `shop.war` and a `shop` directory exist, or another descriptor also defines `/shop`, check deployment order and artifact state to prevent duplicate or unexpected deployments.

### 10.2. Context Descriptor and WAR Must Match

When using external descriptors in conf/Catalina/localhost, the descriptor name determines the context path. If a WAR resides in appBase, the WAR filename must follow the matching mapping rules when Host autoDeploy/deployOnStartup is active.

When mapping a WAR to an arbitrary context path, place the WAR outside appBase and use a descriptor with docBase pointing to that WAR. Avoid letting the same docBase be discovered again by the Host under another name.

### 10.3. Context Path Already Exists Error

When deploying via Manager or other deploy mechanisms, Tomcat may reject deployment if the context path is already occupied.

Troubleshooting steps:

- Identify the target Host.
- List running applications and their context paths.
- Locate related WARs, exploded directories, and Context descriptors.
- Identify which artifact is the authoritative deployment source.
- Undeploy or clean up stale artifacts following an approved process.
- Redeploy and inspect logs.

Do not randomly delete XML files or directories inside appBase to resolve errors. Certain undeploy commands may delete the WAR, exploded directory, and corresponding Context descriptor together.

## 11. Process for Choosing a Context Path

You can select one using these steps:

1. **Determine the public URL.** Should the app run at the domain root or under a separate prefix?
2. **Identify the Host.** Does the app belong to localhost, a dedicated domain, or a virtual host?
3. **Choose the context path.** ROOT for the default app; a dedicated name like `/shop` or `/admin` for standalone apps.
4. **Name the WAR.** Use ROOT.war for root, or a WAR filename matching the context path.
5. **Choose appBase.** Ensure the WAR resides under the right Host's appBase if using auto-deployment.
6. **Choose Context descriptor.** Use only when Tomcat-specific settings or a docBase outside appBase is needed.
7. **Check for duplicates.** Confirm no other Context claims the same path.
8. **Check proxy behavior.** Align public prefixes, rewrites, redirects, and cookies.
9. **Check sessions.** Confirm cookie path and cookie name fit co-hosted applications.
10. **Deploy and observe.** Inspect logs, Context listings, and live URLs.

### 11.1. Example: Choosing ROOT

A main website needs direct access from the domain:

~~~text
https://example.com/
~~~

You can deploy:

~~~text
webapps/ROOT.war
~~~

Auxiliary marketing and API apps can be placed as:

~~~text
webapps/marketing.war
webapps/api.war
~~~

URLs:

~~~text
https://example.com/                 -> ROOT
https://example.com/marketing/       -> /marketing
https://example.com/api/             -> /api
~~~

### 11.2. Example: Separating Applications by Prefix

An internal system has the following applications:

- `/portal`: user interface.
- `/admin`: administration.
- `/api`: API.
- `/monitoring`: monitoring dashboard.

WARs in appBase:

~~~text
portal.war
admin.war
api.war
monitoring.war
~~~

ROOT is unnecessary if the domain root has no default application or is reserved for a separate landing page.

### 11.3. Example: Using Multiple Virtual Hosts

One instance serves two domains:

~~~text
www.example.com -> appBase webapps/www -> ROOT.war
api.example.com -> appBase webapps/api -> ROOT.war
~~~

Both share the name ROOT.war yet belong to two different Hosts, so each domain has its own default application.

## 12. Verifying Context Path After Deployment

### 12.1. Checking URLs with curl

After deployment, check status codes and redirects:

~~~bash
curl -i http://localhost:8080/
curl -i http://localhost:8080/shop/
curl -i http://localhost:8080/admin/
~~~

Test both with and without a trailing slash if the application performs canonical redirects.

If the application requires authentication, use a health/readiness endpoint containing no sensitive data to verify deployment.

### 12.2. Checking Application List in Tomcat Manager

If Manager is enabled and properly secured, the application list displays Context paths and running/stopped states.

Manager is a sensitive administrative tool. Never expose Manager to the public Internet without an explicit requirement and strong protections. Apply least privilege and restrict access over a management network.

### 12.3. Inspecting ServletContext

Inside a servlet or filter, you can log the context path:

~~~java
String contextPath = request.getServletContext().getContextPath();
String servletPath = request.getServletPath();
String requestUri = request.getRequestURI();

LOGGER.info(() -> "contextPath=" + contextPath
        + ", servletPath=" + servletPath
        + ", requestURI=" + requestUri);
~~~

For the ROOT context, contextPath is an empty string. requestURI holds the request path received by Tomcat after applicable connector/proxy processing.

Do not log query strings containing tokens or sensitive data.

### 12.4. Inspecting Descriptors and appBase

When a context does not appear:

- Confirm the Host's appBase.
- Check the WAR/directory filename.
- Check read permissions for the Tomcat service account.
- Check deployOnStartup and autoDeploy settings.
- Check Context descriptors in conf.
- Check for web.xml parse errors or listener/filter initialization failures.
- Check whether the context path is already occupied.
- Read catalina logs and application logs at deployment time.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Accessing `/` still shows Tomcat's default page | ROOT.war not deployed or old ROOT directory still exists | Check appBase and ROOT.xml |
| Accessing `/shop` returns 404 | WAR named differently or Context has not started | Check actual context path and deploy logs |
| WAR `company-portal.war` does not run at `/company/portal` | Filename does not use `#` per Tomcat rules | Rename to `company#portal.war` |
| Duplicate context path | Multiple artifacts or descriptors define the same path | Check WARs, directories, and XML descriptors |
| ROOT works on one domain but not another | ROOT belongs to a different Host or request hits defaultHost | Check Host header, Engine defaultHost, and appBase |
| Redirect drops public prefix | Proxy rewrites path while app builds URLs from internal context | Synchronize public prefix and redirects |
| Session cookie sent to other applications | Cookie Path too broad or cookie name shared | Inspect Set-Cookie headers and browser cookies |
| Context ignores META-INF/context.xml | deployXML or Host policy disallows packaged descriptor | Check Host config and deploy logs |
| Updated WAR but content stays unchanged | Tomcat still runs old artifact or deploy failed | Check timestamps, deployment logs, and redeploy |
| Reloading WAR directly does not update | Running directly from WAR, not exploded deployment | Perform undeploy/deploy or follow update procedure |

## 14. Production Checklist

Before releasing an application, verify:

1. Is the context path finalized to match the public URL?
2. Is ROOT genuinely needed for this Host?
3. Does the WAR follow naming rules, especially `ROOT` and `#`?
4. Is the application deployed into the right Host's appBase?
5. Are there old WARs, exploded directories, or Context descriptors occupying the same path?
6. Is docBase outside appBase used properly if applicable?
7. Have unnecessary Context definitions in server.xml been avoided?
8. Do autoDeploy, deployOnStartup, and unpackWARs fit the release workflow?
9. Does deployXML align with security policy?
10. Do redirects and links construct context paths dynamically?
11. Have session cookie Path, Secure, HttpOnly, and SameSite been verified?
12. Are public prefixes and internal context paths consistent through any reverse proxy?
13. Has each virtual host's ROOT been verified individually?
14. Are deploy logs, Context status, and health endpoints all working?
15. Is a rollback and previous-artifact recovery plan ready?

## 15. Conclusion

Context path is the prefix Tomcat uses to select a web application within a Host. The ROOT context has an empty string context path and serves requests at the Host's root. In automatic deployment, Tomcat derives the context path from the WAR, directory, or Context descriptor name; the name `ROOT` is reserved for the default application and `#` represents `/` in multi-level context paths.

Choose context paths based on public URLs, name WARs according to Tomcat rules, and manage appBase per Host. Use Context descriptors when Tomcat-specific config or a docBase outside appBase is required, while avoiding double deployment. After deployment, test redirects, session cookies, and proxy rewrites because these components can depend on the context path.

## References

- [Apache Tomcat 11 – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): naming rules, context path, context version, docBase, and Context descriptors.
- [Apache Tomcat 11 – Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html): appBase, deployOnStartup, Context descriptors, and WAR/directory deployment.
- [Apache Tomcat 11 – Virtual Hosting](https://tomcat.apache.org/tomcat-11.0-doc/virtual-hosting-howto.html): Hosts, appBase, and per-virtual-host ROOT contexts.
- [Apache Tomcat 11 – Manager App](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html): deploying, undeploying, and inspecting applications via Manager.
- [Apache Tomcat 11 – Application Developer's Guide: Deployment](https://tomcat.apache.org/tomcat-11.0-doc/appdev/deployment.html): document root and how context paths affect application URLs.
- [Jakarta Servlet 6.1 – Request Path Elements](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html): relationship between context path, servlet path, and path info.
