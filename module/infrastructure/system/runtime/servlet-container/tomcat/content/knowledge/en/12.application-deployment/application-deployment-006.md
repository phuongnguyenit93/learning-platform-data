# Context Path, WAR Filename, and Versioning Rules

## 1. Lesson objectives

After this lesson, learners can:

- Explain how a Context represents a web application inside a Tomcat virtual Host.
- Determine the context path from an automatically deployed WAR or directory name.
- Name WAR files for the root context, standard contexts, and multi-level contexts.
- Distinguish context path, context name, context version, and Maven artifact name.
- Understand Tomcat's `##version` rule and parallel deployment mechanism.
- Explain how Tomcat selects an application version based on the current session.
- Configure Context descriptors and `docBase` in the proper locations, avoiding duplicate deployments.
- Design predictable artifact and version naming conventions supporting rollback and upgrades.
- Troubleshoot applications running at wrong URLs, duplicate context paths, wrong WAR names, or wrong version selection.

## 2. What are Context and context path?

In Tomcat, a Context represents a web application running inside a virtual Host. Each Context has its own document root, classloader, session manager, configuration, and set of Servlet mappings.

The context path is the leading portion of the request URI used to select the web application. For example, if an application is mounted at context path `/shop`, the request:

~~~http
GET /shop/orders/123 HTTP/1.1
Host: example.com
~~~

is dispatched by Catalina to the `/shop` Context. Afterward, Servlet mapping rules inside the Context select the Servlet handling `/orders/123`.

A Host can contain multiple Contexts:

~~~text
Engine
└── Host: example.com
    ├── Context: /                 (root application)
    ├── Context: /shop
    ├── Context: /admin
    └── Context: /api
~~~

Tomcat selects a Context by finding the longest matching context path for the request URI. Thus, if `/shop` and `/shop/admin` both exist, a request for `/shop/admin/users` goes to Context `/shop/admin`.

Context paths are scoped per Host. Two different virtual Hosts can both have Context `/shop`, because the hostname differentiates them. Within the same Host, normal Contexts need unique context names; cases sharing the same context path with different context versions are handled via parallel deployment.

### 2.1. Root context

The root context is the default application of a Host. Its context path is an empty string, not the `/` character.

| Property | Value for root context |
|---|---|
| Context path | Empty string `""` |
| Root URL | `/` |
| Auto-deployed app name | `ROOT` |
| WAR name | `ROOT.war` |
| `request.getContextPath()` | `""` |

For example, when an application is deployed from `ROOT.war`, the URL `https://example.com/` routes to that application. If `shop.war` is deployed, its corresponding URL is `https://example.com/shop/`.

Do not name the file `root.war` if you want the root context. Tomcat conventions require uppercase `ROOT`.

## 3. WAR filename determines context path during auto-deployment

When a Host runs `deployOnStartup` or `autoDeploy`, Tomcat derives the context path and context version from the WAR filename, application directory name, or Context descriptor filename.

For a WAR without a context version:

- Strip the `.war` extension to get the base filename.
- If the name is `ROOT`, the context path is an empty string.
- For ordinary names, the context path is that name with a leading `/`.
- A `#` in the base filename represents a `/` in the context path.

Example:

| Filename in appBase | Context path | Context version |
|---|---|---|
| `ROOT.war` | `""` (root) | None |
| `shop.war` | `/shop` | None |
| `admin.war` | `/admin` | None |
| `foo#bar.war` | `/foo/bar` | None |
| `company#portal.war` | `/company/portal` | None |

Unpacked application directory names follow the same rules:

~~~text
webapps/
├── ROOT/
├── shop/
├── admin/
└── company#portal/
~~~

Tomcat can deploy these directories as the corresponding web applications. When both a WAR and an unpacked directory of the same name exist, startup may use modification times to decide whether to re-unpack from the WAR; therefore, manage artifacts and deployment directories through a consistent workflow.

### 3.1. The `#` character in filenames

`#` has special meaning in Tomcat base filenames: it represents `/` in the context path.

~~~text
WAR name:      sales#report.war
Context path:  /sales/report
URL:           https://example.com/sales/report/
~~~

This is a filesystem naming rule, not how URLs are written. In URLs, `#` normally starts a browser fragment; do not replace `/` with `#` when users access the application.

### 3.2. Maven-versioned WAR names are not automatically parallel deployments

A common naming mistake is using a versioned artifact filename like:

~~~text
shop-1.2.3.war
~~~

When Tomcat auto-deploys this file in `appBase`, the context path becomes:

~~~text
/shop-1.2.3
~~~

Tomcat does not automatically treat the hyphen and `1.2.3` as an application version. To deploy multiple versions at the same `/shop` context path, Tomcat's dedicated convention is:

~~~text
shop##1.2.3.war
~~~

Then:

- The context path is `/shop`.
- The context version is the string `1.2.3`.
- The internal context name is `/shop##1.2.3`.

Distinguish between the artifact name used in Maven/repositories and the deployment name Tomcat uses to determine the context.

## 4. Context descriptor naming rules

Tomcat can also create a Context from an XML configuration file. Descriptor filenames follow rules similar to WAR filenames:

| Context descriptor | Context path |
|---|---|
| `ROOT.xml` | `""` (root) |
| `shop.xml` | `/shop` |
| `foo#bar.xml` | `/foo/bar` |
| `shop##1.2.3.xml` | `/shop`, version `1.2.3` |
| `foo#bar##1.2.3.xml` | `/foo/bar`, version `1.2.3` |
| `ROOT##1.2.3.xml` | `""` (root), version `1.2.3` |

The standard location for standalone Context descriptors is:

~~~text
$CATALINA_BASE/conf/[engine-name]/[host-name]/
~~~

Example with Engine `Catalina` and Host `localhost`:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/shop.xml
~~~

File contents can declare `docBase` and Context settings:

~~~xml
<Context
    docBase="/srv/tomcat-apps/shop.war"
    reloadable="false">
    <!-- Resource, Valve, or application-specific configuration -->
</Context>
~~~

In this example, the name `shop.xml` determines context path `/shop`; `docBase` specifies the deployed WAR location. The `docBase` path can be absolute or relative to the Host's `appBase`.

### 4.1. META-INF/context.xml does not decide context path in auto-deployment

A WAR can contain:

~~~text
META-INF/context.xml
~~~

This file packages Tomcat-specific configuration for the application, such as a `Resource` or `Valve`. When a Host auto-deploys a WAR from `appBase` via `autoDeploy` or `deployOnStartup`, the context path is derived from the WAR filename. Do not rely on a `path` attribute inside `META-INF/context.xml` to change the URL name.

For instance, a WAR named `shop.war` is still auto-deployed to `/shop`, even if `META-INF/context.xml` declares a different `path` value. Therefore, do not set the `path` attribute in an embedded Context descriptor to try to override the context path of an auto-deployed WAR.

### 4.2. Avoiding duplicate deployment when using docBase

If an external Context descriptor points to a WAR or directory located inside `appBase` while the Host has `autoDeploy` or `deployOnStartup` enabled, Tomcat may also detect that artifact as a standalone application and create a duplicate deployment.

When the context path must differ from the WAR filename, Tomcat documentation notes two configuration approaches:

1. Disable `autoDeploy` and `deployOnStartup`, then declare the Context explicitly in `server.xml`.
2. Place the WAR/directory outside `appBase` and use an external Context descriptor whose `docBase` points to that artifact.

In normal operations, prefer matching the WAR name to the context path so auto-deployment remains predictable. Avoid declaring `<Context>` directly in `server.xml` without a special reason; Context changes then become tightly coupled to the main server config and may require restarting Tomcat.

## 5. Context path and Servlet properties

Inside a Servlet, you can retrieve the request's context path using:

~~~java
String contextPath = request.getContextPath();
~~~

Sample values:

| Requested URL | `request.getContextPath()` |
|---|---|
| `/shop/orders/123` | `/shop` |
| `/admin/users` | `/admin` |
| `/orders/123` in root application | `""` |

Related APIs:

~~~java
String contextPath = request.getContextPath();
String requestUri = request.getRequestURI();
String servletPath = request.getServletPath();
String pathInfo = request.getPathInfo();
~~~

- `getContextPath()` returns the web application's context path, excluding the servlet path.
- `getRequestURI()` returns the request URI.
- `getServletPath()` returns the path portion mapped to the Servlet.
- `getPathInfo()` returns the extra path portion if the mapping and request include one.

Do not hardcode `/shop` into URLs inside JSPs or Java code. Read the context path from the request or `ServletContext` so the application can be deployed at the root context or under another path.

Example building a URL in JSP:

~~~jsp
<a href="${pageContext.request.contextPath}/orders">Orders</a>
~~~

Example building a URL in a Servlet:

~~~java
String ordersUrl = request.getContextPath() + "/orders";
response.sendRedirect(response.encodeRedirectURL(ordersUrl));
~~~

`encodeRedirectURL()` lets the container apply session URL rewriting if needed, such as when the client does not support cookies and the application uses URL rewriting.

## 6. Context version and parallel deployment

Tomcat supports deploying multiple versions of the same web application at the same context path. This feature is called parallel deployment.

For example, in `appBase`:

~~~text
webapps/
├── shop##001.war
├── shop##002.war
└── shop##003.war
~~~

All three artifacts share context path `/shop`, but have context versions `001`, `002`, and `003` respectively.

This rule also applies to multi-level contexts and the root context:

| WAR name | Context path | Context version |
|---|---|---|
| `foo#bar##42.war` | `/foo/bar` | `42` |
| `ROOT##42.war` | `""` (root) | `42` |

Tomcat can run multiple versions simultaneously. This supports releasing a new version while active sessions on older versions continue to be served.

### 6.1. How Tomcat selects a version for a request

Rules for selecting a Context version based on session:

1. If the request has no session information, Tomcat picks the latest version.
2. If the request has session information, Tomcat checks each version's Session Manager to find the matching session.
3. If the session is found in an older version, the request is routed to that version.
4. If session information is present but no version holds that session, the request is routed to the latest version.

~~~mermaid
flowchart TD
    A[Request to /shop] --> B{Has session ID?}
    B -->|No| C[Select latest context version]
    B -->|Yes| D[Search session across versions]
    D --> E{Matching session found?}
    E -->|Yes| F[Select version owning session]
    E -->|No| C
    C --> G[Process request]
    F --> G
~~~

Example:

- A new user visiting `/shop` after `shop##003.war` is deployed enters version `003`.
- A user with an existing session in version `002` continues being served by version `002`.
- Once the old session expires or can no longer be found, the next request goes to the latest version.

This reduces disruption for users with active sessions. It does not automatically migrate session state or in-flight work from old code to new code. Applications must still ensure compatible sessions, reasonable timeouts, and durable data handling in databases/queues.

### 6.2. Context version naming rules

The version portion after `##` is treated by Tomcat as a String. Tomcat uses string comparison to determine version order; it does not parse semantic versions or integers like Maven does.

Example of string ordering:

~~~text
shop.war          -> empty version
shop##11.war      -> version "11"
shop##2.war       -> version "2"
~~~

In lexicographical comparison, the empty version precedes `"11"`, and `"11"` precedes `"2"`. Therefore, if using purely numeric versions, zero-pad them at the front:

~~~text
shop##0002.war
shop##0011.war
shop##0012.war
~~~

If using timestamps, a fixed big-endian format such as `yyyyMMdd-HHmmss` ensures string order matches chronological order:

~~~text
shop##20261128-090000.war
shop##20261128-103000.war
shop##20261129-080000.war
~~~

Choose a single convention across the entire pipeline. Do not mix unpadded numbers, semantic versions, and timestamps arbitrarily, or the "latest" ordering may diverge from what the release team expects.

### 6.3. Empty version vs. named version

An artifact named `shop.war` has an empty context version. When deployed in parallel with `shop##0001.war` and `shop##0002.war`, the empty version is considered older than named versions.

Once adopting parallel deployment, apply the `##version` convention consistently to all new releases. Avoid leaving an unversioned artifact in `appBase` long-term, as it can make rollout behavior confusing.

### 6.4. Checking the running version from inside the application

Tomcat provides a specific `ServletContext` attribute:

~~~java
String webappVersion = (String) request.getServletContext()
        .getAttribute("org.apache.catalina.webappVersion");
~~~

This value reflects the context version used by Tomcat. It is useful in health endpoints, logs, or internal response headers when verifying which version processed a request.

This is a Tomcat-specific attribute, not a standard Jakarta Servlet API. If the application must run across multiple Servlet containers, also expose a separate application build version in application metadata.

## 7. Distinguishing version types

In a build and deploy workflow, several types of versions may exist:

| Version type | Example | What is it used for? |
|---|---|---|
| Maven project version | `1.2.3` in `pom.xml` | Managing artifacts in builds and repositories |
| WAR filename | `shop-1.2.3.war` | Artifact filename; during auto-deploy, this name affects the context path |
| Tomcat context version | `shop##00123.war` | Distinguishing parallel versions running at the same context path |
| Git commit/build ID | `a1b2c3d` or build number | Tracing back to the source code that produced the artifact |
| Application version | `1.2.3+build.45` | Displaying business/build version in logs or health endpoints |

These values may relate to each other without being identical. For example, Maven artifact `shop-app:1.2.3` can be packaged and renamed to `shop##20261128-001.war` during parallel deployment. The context path remains `/shop`, while the application version remains `1.2.3`.

## 8. Naming artifacts with Maven

By default, Maven typically generates WAR names in the form:

~~~text
artifactId-version.war
~~~

Example:

~~~xml
<groupId>com.example</groupId>
<artifactId>shop</artifactId>
<version>1.2.3</version>
<packaging>war</packaging>
~~~

The artifact may be generated as:

~~~text
target/shop-1.2.3.war
~~~

If placed as-is into `appBase` for Tomcat auto-deployment, the context path becomes `/shop-1.2.3`. If a stable `/shop` context path is desired, configure `finalName`:

~~~xml
<build>
    <finalName>shop</finalName>
</build>
~~~

The output artifact is then `target/shop.war`.

If parallel deployment is needed, the pipeline can rename the built artifact to:

~~~text
shop##20261128-001.war
~~~

Renaming for deployment does not alter the artifact's Maven coordinates in the repository. Record checksums and build metadata to trace the deployed WAR back to the exact source artifact.

## 9. Host settings affecting deployment

Important Host attributes:

| Attribute | Role |
|---|---|
| `appBase` | Directory containing WARs and web application directories for auto-deployment by the Host |
| `deployOnStartup` | Deploys applications from `appBase` when Tomcat starts |
| `autoDeploy` | Monitors and deploys/updates applications while Tomcat is running |
| `unpackWARs` | Whether to unpack WARs into application directories |
| `undeployOldVersions` | Allows removing unused older versions of parallel deployments per Host rules |

Example:

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployOnStartup="true"
    autoDeploy="true"
    unpackWARs="true">
    <!-- Valves and Host configuration -->
</Host>
~~~

With this configuration, WARs in `webapps` are deployed at Tomcat startup and the Host can monitor runtime changes. When deploying a new WAR, Tomcat can unpack the WAR and update the corresponding application directory.

In production, explicitly decide who owns deployment: the pipeline, Tomcat `autoDeploy`, or an administrative tool. When the pipeline already controls release timing and restarts, choose Host settings that prevent partial file copies from being detected as new deployments.

### 9.1. Do not edit unpacked directories directly when the WAR is the deployment source

If `unpackWARs=true` and `shop.war` is present, `shop/` is normally the unpacked copy of the WAR. When the WAR is newer than the directory, Tomcat can delete the old directory and re-unpack from the WAR.

Therefore, do not edit files directly in the unpacked directory and treat it as a durable release. Edit the source, build a new WAR, and deploy the artifact. If you need to manage the application as an exploded directory, establish a dedicated workflow and ensure no WAR of the same name overwrites it.

## 10. Deployment examples by scenario

### 10.1. An application with a stable URL

Goal: deploy `shop` at `/shop`.

Build WAR:

~~~text
shop.war
~~~

Place in:

~~~text
$CATALINA_BASE/webapps/shop.war
~~~

Result:

- Context path: `/shop`.
- URL: `https://example.com/shop/`.
- Context version: empty.

### 10.2. Application at the root domain

Goal: main application serving `https://example.com/`.

WAR name:

~~~text
ROOT.war
~~~

Place in the Host's `appBase`. The context path is the empty string, so requests to `/` are handled by this application.

### 10.3. Multi-level context path

Goal: deploy an application at `/company/portal`.

WAR name:

~~~text
company#portal.war
~~~

Tomcat interprets `#` in the base filename as `/` in the context path. Do not place the file as `company/portal.war` inside `appBase` if you want to express the context path via Tomcat filename conventions.

### 10.4. Deploying two versions in parallel

Goal: preserve sessions of the old version while routing new users to the new version at `/shop`.

Place two WARs:

~~~text
shop##20261128-001.war
shop##20261128-002.war
~~~

Tomcat selects version `20261128-002` for new requests without a session; active sessions belonging to the old version can continue being handled by version `20261128-001`.

After rollout completes, monitor old sessions and configure `undeployOldVersions` according to operational policy. Do not manually delete the old version's WAR or directory while that Context is still serving sessions.

## 11. Inspecting context path and version from the application

You can add an internal health endpoint to display the context path and version:

~~~java
import jakarta.servlet.ServletContext;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public class DeploymentInfoServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        ServletContext context = request.getServletContext();
        String contextPath = request.getContextPath();
        String contextVersion = (String) context.getAttribute(
                "org.apache.catalina.webappVersion");

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().printf(
                "contextPath=%s%ncontextVersion=%s%n",
                contextPath,
                contextVersion);
    }
}
~~~

This endpoint helps verify that the WAR filename was interpreted properly and which version requests reach. Do not expose detailed build metadata, internal commits, or filesystem paths on public endpoints unnecessarily.

## 12. Troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| Visiting `/shop` returns 404 | WAR named differently or placed in wrong `appBase` | Check WAR name, Host `appBase`, and deploy logs |
| App appears at `/shop-1.2.3` | Used `shop-1.2.3.war` and Tomcat treated entire base name as context path | Rename to `shop.war` or `shop##1.2.3.war` per goal |
| App runs at root unexpectedly | WAR or directory named `ROOT` | Check artifacts in `appBase` and Context descriptors |
| Multi-level context does not work | Used `/` or filename not following `#` rule | Use `foo#bar.war` for `/foo/bar` |
| Tomcat picks the wrong latest version | Version string is compared lexicographically | Check zero-padding or standardized timestamp/version format |
| Existing users still run old code after deploy | Their session is still found in the old Context version | Check sessions, cookies, and parallel deployment |
| New users land on old version | Version suffix lacks expected string ordering or new artifact failed to deploy | Check filename, Host logs, and version endpoint |
| Context descriptor deployed twice | WAR in `appBase` is also referenced by a differently named Context descriptor | Check `appBase`, `docBase`, `autoDeploy`, and `deployOnStartup` |
| `path` attribute in `META-INF/context.xml` did not change URL | WAR name determines context path in auto-deployment | Rename WAR or use appropriate Context descriptor setup |
| New WAR is not updated | `autoDeploy` off, `deployOnStartup` only runs at startup, or file undetected | Check Host settings, file timestamps, and deploy logs |
| Exploded directory gets overwritten | WAR of the same name is newer than unpacked directory | Deploy from WAR or manage exploded directory separately |
| Context descriptor reports missing `docBase` | Wrong path, unreadable by service user, or relative to unexpected `appBase` | Check path, filesystem permissions, and Host `appBase` |

When investigating, record the exact WAR name, expected context path, Host, `appBase`, `docBase`, `autoDeploy`, `deployOnStartup`, context version, and session cookies. Looking solely at the URL or Maven artifact name is insufficient to conclude Tomcat deployed the right Context.

## 13. Recommended naming and release workflow

1. Choose a stable context path aligned with the product, such as `/shop`, `/admin`, or root.
2. Choose a WAR name matching the context path: `shop.war`, `admin.war`, or `ROOT.war`.
3. Keep the Maven version in metadata/artifact repositories; avoid letting ordinary version suffixes accidentally alter the context path.
4. If parallel deployment is needed, append `##` and a context version with stable lexicographical ordering.
5. For numeric versions, use zero-padding; for timestamps, use a fixed format such as `yyyyMMdd-HHmmss`.
6. Attach checksums and build metadata to trace the deployed artifact.
7. Place the artifact in the right `appBase` or use a Context descriptor with an explicit `docBase`.
8. Avoid duplicate deployment between `appBase` and Context descriptors.
9. Verify context path and context version via logs or an internal endpoint after deployment.
10. Monitor old sessions before undeploying the prior version.
11. Retain the previous artifact and a tested rollback procedure.
12. Standardize WAR naming rules across development, staging, and production environments.

## 14. Conclusion

In Tomcat, WAR filenames and Context descriptor filenames can determine the context path during Host auto-deployment. `ROOT.war` represents the root context; `#` represents `/` in multi-level context paths. Artifact names like `shop-1.2.3.war` do not automatically carry Tomcat version semantics and create the `/shop-1.2.3` context path.

Parallel deployment uses the `##version` suffix to deploy multiple versions at the same context path. Tomcat compares versions as strings, picks the latest version for requests without sessions, and continues routing existing sessions to the version still holding those sessions. Therefore, version naming rules must be consistent, using padding or standardized timestamps.

Keep Maven artifact versions, Tomcat context versions, and context paths distinct. When deploying, verify the WAR name, Host `appBase`, Context descriptor, and `docBase` together. A consistent naming convention keeps URLs unchanged across releases, supports session-preserving rollouts, and makes rollbacks controllable.

## 15. Official references

- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context
- Apache Tomcat 10.1 - Tomcat Web Application Deployment: https://tomcat.apache.org/tomcat-10.1-doc/deployer-howto.html
- Apache Tomcat 10.1 - Manager App How-To: https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html
- Apache Tomcat 10.1 - Application Developer's Guide: Deployment: https://tomcat.apache.org/tomcat-10.1-doc/appdev/deployment.html
- Apache Tomcat 10.1 - Context API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/Context.html
