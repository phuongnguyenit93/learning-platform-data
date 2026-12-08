# Paths, URL Normalization, and Preventing Out-of-Bounds Access

A Java web application deployed on Apache Tomcat routinely handles several kinds of paths: browser URLs, Servlet mapping paths, `pathInfo` values, user-entered filenames, internal URLs forwarded by reverse proxies, and OS filesystem paths. These strings may look alike yet are interpreted by different layers under different rules for percent-encoding, dots, separators, case sensitivity, and symbolic links.

If two layers **disagree on normalization**, a request deemed harmless by a gateway may be resolved by Tomcat to a different resource. If an application takes a string from a request and concatenates it straight onto a file path, users can attempt to escape the allowed directory. These failures fall under **path traversal**, **path confusion**, and sometimes **authorization bypass**.

This lesson belongs to the **Server Hardening** chapter of the Apache Tomcat operations module. Its goal is to trace a request URI through Connector, Mapper, Servlet, and filesystem; configure Tomcat to reject abnormal path variants; build safe boundary checks in Java; align with reverse proxies; and test practically with a URL matrix before production rollout.

> **Core principle:** Client-supplied path data is untrusted data. Never rely on `replace("../", "")` or a single string filter to protect resources. Define allowed boundaries, process paths with the right API at every layer, enforce authorization on the final resolved resource, and keep URL parsing consistent across all tiers.

## 1. Distinguishing URIs, URL paths, and filesystem paths

Before choosing defenses, distinguish these concepts:

| Concept | Example | Interpreting layer |
|---|---|---|
| HTTP request target | `/portal/files/2026/report.pdf?download=1` | Proxy, Connector, Tomcat |
| URI path | `/portal/files/2026/report.pdf` | URL parser, Tomcat Mapper |
| Query string | `download=1` | Servlet/framework, parameter parser |
| Context path | `/portal` | Tomcat Host/Context |
| Servlet path | `/files` | Servlet mapping |
| Path info | `/2026/report.pdf` | Servlet/framework |
| Path parameter | `/files;v=1/report.pdf` | Container/Servlet normalization |
| Filesystem path | `/srv/private/reports/2026/report.pdf` | Java NIO, operating system |
| Internal WAR resource | `/WEB-INF/views/report.jsp` | Tomcat WebResourceRoot, ServletContext |

These values can be decoded or normalized at different stages. Never take a string used for HTTP routing and assume it is already a validated file path.

### 1.1. Actual journey of a request

~~~mermaid
flowchart TD
    A["Client sends request target"] --> B["CDN / WAF / reverse proxy"]
    B --> C["Tomcat HTTP/AJP Connector"]
    C --> D["URI decoding and normalization"]
    D --> E["Host / Context / Servlet mapping"]
    E --> F["Security constraint, Valve, Filter"]
    F --> G["Servlet or framework router"]
    G --> H{"Accesses resource?"}
    H -->|Inside WAR| I["ServletContext / WebResourceRoot"]
    H -->|File outside WAR| J["Java NIO Path + access policy"]
    I --> K["Response"]
    J --> K
~~~

This is an overview diagram; the exact sequence of mapping, security constraints, and optimization redirects can vary by Tomcat configuration. Certain redirects are performed by the Mapper before application Filters or Valves ever execute. Consequently, checking URLs only in a Filter is not a complete solution.

### 1.2. Where does path traversal happen?

When a parameter such as `file` or `pathInfo` selects a resource on the filesystem:

~~~text
Trusted root:      /srv/app/reports
Client input:      ../secrets/config.yml
Wrong concat:      /srv/app/reports/../secrets/config.yml
Result after normalize:
                   /srv/app/secrets/config.yml
~~~

The path has escaped `/srv/app/reports`. An attacker does not need to know the absolute path if the application blindly joins unvalidated input onto a base directory.

## 2. Which steps make up URL normalization?

A URL may undergo several distinct operations:

1. **Percent decoding:** converts sequences like `%2e`, `%2f`, or `%5c` into their corresponding characters per configured rules.
2. **Path parameter handling:** interprets or strips `;`-prefixed segment parameters when normalizing for Servlet mapping.
3. **Dot-segment normalization:** resolves `.` and `..` segments and detects attempts to climb above root.
4. **Separator normalization:** processes `/`, repeated slashes, or `\` on supporting systems.
5. **Character decoding:** interprets decoded bytes into characters per selected encoding.
6. **Servlet mapping:** splits Context path, Servlet path, and path info to select a Servlet.
7. **Filesystem resolution:** resolves relative/absolute paths, symlinks, and OS rules.

These steps do not commute. For example, if one tier checks for traversal **before decoding**, a downstream tier decoding afterward may see segments the first tier missed. Two decoding passes can turn innocent-looking data into path separators.

### 2.1. Examples to test

The strings below are **safe test inputs for authorized labs**, not URLs to permit in production applications:

| Input pattern | Point to note |
|---|---|
| `/docs/../admin` | Explicit dot-segment |
| `/docs/%2e%2e/admin` | Percent-encoded `..` segment |
| `/docs/%2e./admin` | Partially encoded dots |
| `/docs/..%2fadmin` | Encoded slash can expose segment boundaries after decode |
| `/docs/%5c..%5cadmin` | Encoded backslash; OS and Tomcat may interpret differently |
| `/docs/%252e%252e%252fadmin` | Extra percent-encoding layer; prone to double-decode bugs |
| `/docs//admin` | Multiple slashes may collapse |
| `/docs/..;v=1/admin` | Path parameter combined with dot-segment; prone to proxy mismatch |
| `/docs/report%00.txt` | Null byte invalid in many contexts |
| `/docs/REPORT.pdf` | Case sensitivity depends on filesystem |
| `/docs/%2Fprivate` | Encoded solidus `%2f` may be rejected, decoded, or passed through |

Not all of these examples will return the exact same HTTP status code everywhere. Outcomes depend on Tomcat version, Connector, reverse proxy, routes, authentication, and settings. The security criterion is **never granting access to an out-of-scope resource**, not merely a particular 400/403/404 code.

## 3. Request paths in the Servlet API

Jakarta Servlet provides several methods with distinct meanings:

~~~java
String uri = request.getRequestURI();
String context = request.getContextPath();
String servletPath = request.getServletPath();
String pathInfo = request.getPathInfo();
String query = request.getQueryString();
~~~

A request might yield:

~~~text
GET /portal/files/2026/plan.pdf?download=1 HTTP/1.1

requestURI:  /portal/files/2026/plan.pdf
contextPath: /portal
servletPath: /files
pathInfo:    /2026/plan.pdf
queryString: download=1
~~~

This corresponds to a mapping like `/files/*`; under other mappings, `servletPath` and `pathInfo` differ. `pathInfo` may also be `null`.

### 3.1. Do not treat these APIs as interchangeable strings

- `getRequestURI()` is the request URI path as represented by the Servlet API, excluding the query string. Do not treat it as a canonicalized filename.
- `getServletPath()` and `getPathInfo()` reflect container mapping/decoding results; they do not prove the user is authorized to view a resource.
- `getQueryString()` is not a path and must never be passed to `Path.resolve`.
- `getParameter("name")` returns parameters already decoded from query/form by the Servlet container; never call `URLDecoder.decode` on it again arbitrarily.
- `ServletContext.getRealPath()` may return `null`, for example when a WAR is not deployed as an expanded filesystem directory. Do not build file security checks around it.

### 3.2. Never decode URL paths yourself with URLDecoder

`java.net.URLDecoder` is designed for `application/x-www-form-urlencoded`, where `+` has special meaning (typically decoded as space). It is **not** a general-purpose URI path parser.

Anti-pattern:

~~~java
// WRONG: decoding again a path already handled by the container.
String twiceDecoded = java.net.URLDecoder.decode(
    request.getPathInfo(),
    java.nio.charset.StandardCharsets.UTF_8
);
~~~

If the container/proxy already decoded once, this call can materialize `/`, `\`, or `..` missed by earlier checks. Let each tier follow a clear decoding contract, and treat everything the application receives as unauthorized input.

## 4. Traversal and authorization bypass are not the same

**Path traversal** is escaping the root or permitted resource scope due to unsafe path handling. **Authorization bypass** is accessing an unauthorized resource even when it resides inside a valid root.

Example:

~~~text
Root: /srv/docs

Tenant A: /srv/docs/tenant-a/invoice.pdf
Tenant B: /srv/docs/tenant-b/invoice.pdf
~~~

If user A requests tenant B's resource, `Path.normalize()` and `startsWith(/srv/docs)` will still report "inside root." Yet this remains an **authorization bug**.

Defenses must enforce simultaneously:

1. Confine the path within the technical root directory.
2. Verify the current principal is permitted to access that specific resource.
3. Prevent clients from specifying tenant/owner arbitrarily outside policy.
4. Never expose internal filenames, real paths, or sensitive data in error messages.

The strongest pattern is accepting an opaque **resource ID** from the client, checking ACLs or tenant ownership in the database, and resolving a server-managed storage path. Never let clients dictate full filesystem paths.

## 5. Percent-encoding variants and double decoding

### 5.1. Encoded dot

Dots can appear encoded as `%2e`. A string that does not look like `../` prior to decoding can become a dot-segment afterward. Filtering input with `contains("../")` is insufficient.

### 5.2. Encoded slash

`%2f` represents `/`. If a Connector decodes it, what looked like a single segment can split into multiple segments. If a proxy WAF inspects the pre-decode representation while Tomcat routes post-decode, resource boundaries diverge.

### 5.3. Encoded backslash

`%5c` represents `\`. On Windows, backslash is a normal filesystem separator. On Tomcat, `allowBackslash` and `encodedReverseSolidusHandling` govern Connector parsing behavior. Permissive settings invite proxy-backend discrepancies.

### 5.4. Double encoding

~~~text
Single layer:  %2e      -> .
Two layers:    %252e    -> %2e -> .
~~~

If tier A decodes once and tier B decodes a second time, A's validation no longer matches the resource B accesses. Never write loops that "decode until no `%` remains"—that creates the very vulnerability you want to stop.

### 5.5. Semicolons and path parameters

The Servlet specification handles path parameters during normalization for mapping; typical proxies may not treat them identically. Tomcat security documentation explicitly highlights patterns like `/..;a=b/` as a risk when proxies block based on one form while the backend resolves another.

What matters is that **a given path carries identical security meaning across every tier**, or is rejected at the boundary. Never rely on a WAF/proxy as your sole authorization layer.

## 6. Configuring the HTTP Connector to reduce path ambiguity

Tomcat 10.1 exposes path-related attributes on the HTTP Connector.

Example **`server.xml` fragment** favoring strict mode:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           URIEncoding="UTF-8"
           allowBackslash="false"
           encodedSolidusHandling="reject"
           encodedReverseSolidusHandling="reject" />
~~~

This is an illustrative fragment for Tomcat 10.1, not a standalone `server.xml`. If TLS terminates at a proxy, configure additional Connector and bind-address settings per your architecture. Never expose Connector 8080 to the public Internet if intended solely for internal proxy access.

### 6.1. Meaning and defaults to know

| Connector attribute | Tomcat 10.1 default | Recommendation |
|---|---|---|
| `allowBackslash` | `false` | Keep `false`; do not treat `\` as a valid slash unless specially required |
| `encodedSolidusHandling` | `reject` | Keep `reject` unless an evaluated encoded-slash URL contract requires otherwise |
| `encodedReverseSolidusHandling` | `decode` | Consider setting strictly to `reject` if encoded backslashes are unneeded; test compatibility |
| `URIEncoding` | Usually `UTF-8` in modern Tomcat | Keep encoding aligned across clients, proxies, and applications |

Values documented by the Connector reference:

- `reject`: rejects request paths containing the corresponding encoded separator, typically with HTTP 400.
- `decode`: converts `%2f` to `/` or `%5c` to `\` during processing.
- `passthrough`: preserves the percent-encoded sequence; the application must handle decoding if needed.

**Do not assume `passthrough` is "safe by default."** If the application or proxy decodes after ACL checks, uncontrolled paths can emerge. Nor should `decode` be turned on solely to make a legacy test pass without checking effects on routes and security constraints.

### 6.2. Restart boundaries and config changes

A Connector is a Service-level component. Direct edits to `server.xml` generally require restarting Tomcat per administrative workflow. Do not assume reloading a WAR applies Connector changes. In multi-node clusters, perform rolling restarts and verify every node.

### 6.3. HTTP/1.1, HTTP/2, and AJP

If using multiple Connectors or AJP, check policies across **all entry points**. Avoid tightening the HTTPS Connector while leaving an internal Connector with looser parsing reachable by clients.

AJP is a protocol commonly used between reverse proxies and Tomcat and should never be exposed to untrusted networks. Evaluate encoded-path attributes on AJP for your exact Tomcat version alongside `secret`, bind address, and allowed request attributes.

## 7. Connector paths and RequestDispatcher paths are two distinct surfaces

Tomcat also offers **Context** attributes governing paths passed into `ServletContext.getRequestDispatcher()` and similar dispatch APIs.

Example:

~~~xml
<Context encodedSolidusHandling="reject"
         encodedReverseSolidusHandling="reject" />
~~~

Per Tomcat 10.1 documentation, defaults for `encodedSolidusHandling` and `encodedReverseSolidusHandling` on **Context** for `RequestDispatcher` may be `decode`, whereas the **Connector** default for `encodedSolidusHandling` is `reject`. This is not a contradiction: they govern **two separate path flows**.

### 7.1. Why distinguish them?

- The Connector handles external request paths from clients prior to dispatch.
- `RequestDispatcher` may receive application-constructed paths for internal forwards or includes.
- That an external request passed the Connector does not mean every string an application feeds to a dispatcher obeys the same rules.
- If an application constructs dispatcher paths from unvalidated input, internal forwards to unintended resources remain a risk.

Pass only allowlisted routes or application-validated paths into `getRequestDispatcher`. Never use a dispatcher to bypass security constraints or open files outside the root.

### 7.2. Do not alter configs without knowing request flows

Changing `decode` to `reject` can break legacy applications relying on encoded slashes in internal dispatches. Trace path origins, assess impact, test forward/include flows, and never treat a config flag as a substitute for application authorization.

## 8. Protecting resources inside WARs with WebResourceRoot

Tomcat's `WebResourceRoot` serves application resources and resource sets such as `PreResources`, `JarResources`, and `PostResources`. These settings can mount external resource sources outside the WAR.

### 8.1. Never enable symlinks casually

By default `allowLinking=false` on Resources. If enabled, symlinks inside a webapp can point to resources outside the web application base. On Windows or case-insensitive filesystems, Tomcat documentation warns **never to set `allowLinking=true`** because it can defeat case-sensitivity checks and expose contents like JSP source code.

Restrictive configuration example:

~~~xml
<Context crossContext="false" privileged="false">
    <Resources className="org.apache.catalina.webresources.StandardRoot"
               allowLinking="false" />
</Context>
~~~

This is a Context fragment. `crossContext=false` and `privileged=false` are safe defaults to preserve unless there is a very specific, verified need.

### 8.2. Why does case sensitivity matter?

Linux treats `WEB-INF` and `web-inf` as different names, whereas Windows filesystems typically do not. If a layer relies on case-sensitive matching to guard special folders while the underlying filesystem is case-insensitive, sensitive resources can be reached through casing variants.

Tomcat enforces built-in protections for `WEB-INF` and `META-INF`; do not weaken them with unnecessary symlink or case-insensitive setups.

### 8.3. External resource mounts

When configuring `PreResources`, `PostResources`, or a custom `WebResourceSet` to mount directories outside the WAR:

- Mount only strictly approved directories.
- Restrict OS permissions of the Tomcat service account.
- Never map directories holding secrets, backups, or administrative files into the web root.
- Consider `readOnly=true` if resources only need to be read.
- Inspect symlinks, canonical paths, and `webAppMount` mappings.
- Run URL traversal and in-scope/out-of-scope resource tests after deployment.

Never use `Resources` mounts to compensate for mixing sensitive documents into public static folders.

## 9. Authorization must run on the final resolved resource

Consider routes:

~~~text
GET /api/files/{fileName}
GET /tenant/{tenantId}/documents/{documentId}
~~~

Two separate rules:

1. The URL route is syntactically valid and maps to an endpoint.
2. The current user is **authorized** to access the target resource.

A syntactically valid request can still reference another user's document. Conversely, quirky path syntax can cause proxy and Servlet to evaluate authorization against different resources.

### 9.1. Use IDs instead of relative filesystem paths

Suitable design:

~~~text
GET /api/documents/8f9b3d42
    -> Authentication
    -> Query document metadata by opaque ID
    -> Verify owner/tenant/ACL
    -> Resolve server-controlled storage location
    -> Stream file
~~~

Avoid:

~~~text
GET /download?path=../../tenant-b/private/contract.pdf
    -> root + path
    -> stream
~~~

Even when `Path.normalize` confines the path within root, clients can still pick another tenant or file inside that root. Authorization must bind to checked object IDs or resource metadata.

### 9.2. Defense in depth for URL patterns

With `web.xml` security constraints, check:

- URL patterns cover `pathInfo` and secondary routes used by Servlets to select resources.
- No alias routes reach the same data while skipping authorization.
- Forward/include/error dispatches do not open unauthenticated privileged paths.
- Certain Tomcat Mapper optimization redirects may happen before Filters/Valves; do not rely solely on application Filters for every request type.
- Authentication and authorization are checked where data is served, not merely at login routes.

## 10. Reading files in Java: common anti-patterns

Broken example:

~~~java
String name = request.getParameter("file");
Path requested = Path.of("/srv/app/reports/" + name);
byte[] data = Files.readAllBytes(requested);
~~~

Design flaws:

- The client directly supplies part of the filesystem path.
- No boundary check using a normalized `Path`.
- Ignores absolute paths, `..`, symlinks, and cross-filesystem differences.
- No document ACL check.
- `readAllBytes` can exhaust heap on large files.

Another anti-pattern:

~~~java
String safe = name.replace("../", "");
~~~

This fails against encodings, backslashes, absolute paths, symlinks, nested patterns (`....//`), or downstream decoding steps. Abandon blacklisting substrings to protect files.

## 11. Safer file reading with java.nio.file.Path

Example for an endpoint **allowing only downloads of simple filenames** from a fixed directory, on Java 17/Tomcat 10.1:

~~~java
package com.example.files;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.LinkOption;

@WebServlet("/download")
public final class DownloadServlet extends HttpServlet {

    private Path trustedRoot;

    @Override
    public void init() throws ServletException {
        try {
            // Directory configured by server, never controlled by client.
            trustedRoot = Path.of("/srv/app/public-reports")
                              .toRealPath();
        } catch (IOException ex) {
            throw new ServletException(
                "Cannot resolve trusted download root", ex);
        }
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        String name = request.getParameter("file");

        // Simple case: allow filename only, no path separators.
        if (name == null
                || !name.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,119}")
                || name.equals(".")
                || name.equals("..")) {
            response.sendError(400);
            return;
        }

        Path candidate = trustedRoot.resolve(name).normalize();

        if (!candidate.startsWith(trustedRoot)) {
            response.sendError(400);
            return;
        }

        final Path realFile;
        try {
            realFile = candidate.toRealPath();
        } catch (IOException ex) {
            response.sendError(404);
            return;
        }

        // Re-check AFTER the filesystem resolves symlinks.
        if (!realFile.startsWith(trustedRoot)
                || !Files.isRegularFile(
                    realFile, LinkOption.NOFOLLOW_LINKS)) {
            response.sendError(404);
            return;
        }

        // Public files example: private documents still require ACL checks.
        response.setContentType("application/octet-stream");

        try (InputStream in = Files.newInputStream(realFile)) {
            in.transferTo(response.getOutputStream());
        }
    }
}
~~~

### 11.1. Protection model of the example

- The trusted root comes from server configuration.
- Input is restricted to **one filename** without slashes/backslashes/path expressions.
- `Path.resolve` followed by `normalize` constructs the path using OS APIs.
- `startsWith(Path)` compares path segments rather than naive string prefixes.
- `toRealPath` resolves the actual filesystem path and any symlinks.
- Containment re-checked **after** `toRealPath` blocks symlinks pointing outside root at check time.
- Streams the file instead of reading it entirely into RAM.

### 11.2. Limitations to understand clearly

This example **is not a universally safe file-access routine across every threat model**:

- If an attacker can alter directories or symlinks while a request runs, a race condition can occur between `toRealPath` and `newInputStream` (TOCTOU).
- On multi-tenant systems or user-writable directories, design immutable storage, forbid symlinks, tighten OS permissions, and consider APIs like `SecureDirectoryStream` where supported by the filesystem/provider.
- The filename regex demonstrates a narrow policy; for Unicode names or subdirectories, build proper validation/ACL models rather than loosely widening the regex.
- No document authorization is shown here. For private files, authenticate and verify owner/ACL before streaming.
- `toRealPath` requires the file to exist. When creating new files, use a workflow validating root/parent and creating files atomically.
- Never return exception stacks or absolute filesystem paths in client responses.

## 12. Never compare path strings alone

Two common bugs:

~~~java
// WRONG: treats /srv/reports-old as inside /srv/reports.
String root = "/srv/reports";
boolean allowed = requestedPath.toString().startsWith(root);

// WRONG: Path may still contain ../ before normalization.
boolean assumedSafe = input.startsWith("reports/");
~~~

Proper checks must use `Path` objects on the same filesystem, a canonicalized root, and actual post-resolution verification. Even then, this does not replace tenant/resource authorization.

### 12.1. Relative and absolute paths

If the application supports relative sub-paths for filenames:

~~~java
Path userPart = Path.of(input);

if (userPart.isAbsolute()) {
    // Reject.
}

Path candidate = trustedRoot.resolve(userPart).normalize();

if (!candidate.startsWith(trustedRoot)) {
    // Reject.
}
~~~

Additional checks needed:

- Does the input have a drive prefix like `C:\` or a UNC path?
- Are segment counts and path length bounded?
- Are empty segments, `.`, or `..` disallowed by policy?
- Could intermediate directories contain symlinks?
- Does the principal have access to the final target?
- Could Unicode input and case folding mismatch the filesystem?

If the app runs cross-platform, `Path.of` interprets according to the runtime OS. A string resembling a Windows path on Linux may just be a filename containing backslashes. Never rely on a filter written for Linux to protect deployments on Windows.

## 13. Uploads and archive extraction are separate traversal surfaces

### 13.1. Client-supplied upload filenames

In multipart uploads, the original filename can contain separators or special characters. Never pass `part.getSubmittedFileName()` directly as a write destination.

Sound design:

1. Validate file type and size per policy.
2. Generate a server-side storage ID/filename, e.g., a UUID.
3. Write to a dedicated directory outside web root with minimal permissions.
4. Store the original display name in safely sanitized metadata.
5. Never concatenate the original name into destination paths.
6. Scan content per policy; never trust client-declared MIME types or extensions.
7. Enforce ACLs on subsequent downloads.

### 13.2. Zip Slip during archive extraction

WARs and ZIP files can contain entry names like `../outside.txt` or absolute paths. If code extracts archives by concatenating entry names onto the output directory, files can be written outside the directory.

Verification principle:

~~~java
Path outRoot = Path.of("/srv/app/imports").toRealPath();
Path target = outRoot.resolve(entry.getName()).normalize();

if (!target.startsWith(outRoot)) {
    throw new SecurityException("Archive entry escapes extraction root");
}
~~~

This is only one step. When extracting untrusted archives, also:

- Reject absolute paths and entries pointing outside root.
- Block symlinks/hardlinks or handle per safe policy.
- Guard against races when creating directories and files.
- Cap total extracted size, entry count, nesting depth, and compression ratio (zip bombs).
- Never overwrite configuration/runtime files.
- Extract inside a least-privilege sandbox.

Never extract user-uploaded archives into `webapps` or `CATALINA_BASE/conf`.

### 13.3. File writes carry higher risk than file reads

On writes, checking the path beforehand is insufficient if a subdirectory can be swapped for a symlink just before open. Design storage where clients cannot modify symlinks/parent paths, use server-generated names, and use atomic operations with proper permissions. For untrusted user data, prefer object storage or a dedicated upload service.

## 14. Reverse proxies: normalization differences can bypass rules

A real-world architecture might look like:

~~~mermaid
flowchart LR
    C["Browser/Client"] --> W["CDN / WAF"]
    W --> P["Reverse Proxy"]
    P --> T["Tomcat Connector"]
    T --> S["Servlet / Application"]
    W -. "Path parser A" .-> X["Allow/Deny policy"]
    P -. "Path parser B" .-> X
    T -. "Path parser C" .-> X
~~~

If the WAF and proxy inspect paths pre-decode while Tomcat maps paths post-decode, an "allowed" decision upstream may apply to a different resource than the one actually served by the backend.

### 14.1. Cases that must align

- Encoded slashes and backslashes.
- `.` and `..`, including percent-encoded variants.
- Repeated slashes.
- Semicolon-delimited path parameters.
- Case sensitivity.
- URL normalization/redirects and trailing slashes.
- Single vs. multiple decoding passes.
- Prefix rewrites, context roots, and trailing slashes.
- Forwarded headers such as `X-Forwarded-Prefix` if used by frameworks to build URLs.

### 14.2. Never protect paths only at the reverse proxy

Tomcat security documentation warns that proxies can be bypassed by sequences like `/..;a=b/` due to path-parameter differences. Therefore:

- Enforce security controls **in both Tomcat and the application**, even if the proxy already blocks.
- Do not place authorization exclusively in proxy `location`/route blocks when backend URL aliases exist.
- When using Apache httpd `mod_proxy`, evaluate mapping settings aligned with Servlet semantics (Tomcat docs note `mapping=servlet` where applicable).
- Avoid rewrite rules that "decode twice then prepend a prefix" without rigorous verification.
- Test the same URI suite across CDN, WAF, ingress, and Connector.
- Never allow direct access to the backend Connector from untrusted client zones.

### 14.3. Applications should reject ambiguous paths

A gateway can reject abnormal URIs before the backend processes them if the application policy does not require those forms. Still, gateway blacklists remain supplementary: Servlets and file services must independently verify final resources and authorization.

## 15. Role of URL path parameters and session IDs

Tomcat can accept path parameters like `;jsessionid=...` for URL-based session tracking in some configurations. These are not query parameters.

Path security implications:

- Proxies and Servlets may handle `;`-delimited segments differently.
- URLs containing `;jsessionid` may end up in logs/Referrers if URL session tracking is enabled.
- Security constraints must follow container interpretation rather than raw URI string matching.
- Never manually parse `;jsessionid` or treat it as user authentication.

For modern web applications, prefer `<tracking-mode>COOKIE</tracking-mode>` and test rejecting session IDs in paths. Note that preventing session ID leakage and preventing traversal are distinct problems: COOKIE-only tracking does not fix filesystem path concatenation bugs.

## 16. Mapping, request dispatch, and resource routing

### 16.1. PathInfo is not a valid file path

A Servlet mapped to `/files/*` may read `getPathInfo()` to look up a resource. Before mapping `pathInfo` to the filesystem:

1. Restrict allowed resource types.
2. Parse route/entity against a constrained schema.
3. Authorize access to the final resource.
4. Resolve path under the trusted root.
5. Check filesystem containment and symlinks.
6. Stream data within appropriate resource limits.

### 16.2. RequestDispatcher is not a security filter

`RequestDispatcher.forward()`, `include()`, or framework route remapping changes where a request is handled. If an app builds the dispatch target from a user-controlled string, ensure the target belongs to an allowlist of routes or undergoes matching authorization.

Never let clients directly pick `/WEB-INF/views/admin.jsp` or an internal servlet acting on sensitive data just because paths start with a slash within the webapp. `WEB-INF` blocks direct HTTP access per Servlet semantics, yet internal app dispatches can still reach it and must enforce authorization themselves.

### 16.3. Redirects before Filters

Tomcat may issue trailing-slash redirects in the Mapper. The security-howto documentation notes cases where Filters/Valves may not execute before such redirects. Do not rely on Filters as the sole guard for every path, especially when logic is sensitive to redirects/routing.

## 17. Filesystem hardening and Tomcat process privileges

Even if an application has a traversal bug, minimal OS privileges limit the blast radius.

### 17.1. Least-privilege model

The account running Tomcat should:

- Not run as root/Administrator.
- Lack write permission on `CATALINA_HOME`, `server.xml`, or deployed WARs when unnecessary.
- Have write permission only on `logs`, `temp`, `work`, and designated application storage.
- Be unable to read other apps' secrets or operator home directories.
- Never write to source code or deploy directories outside controlled pipelines.
- Have outbound network access restricted to an allowlist when architecture permits egress filtering.

Directories holding user-served documents should sit **outside the web root**, with explicit ACLs and no public mounts.

### 17.2. Symlinks and mounts

- Never enable `allowLinking=true` without a genuine requirement.
- Check for symlinks inside exploded WARs and external resource sets.
- On Kubernetes, verify mount paths, `readOnlyRootFilesystem`, file permissions, and volume ownership.
- On Windows, be especially careful with case-insensitive filesystems, UNC paths, and symlinks/junctions.
- On Linux, do not treat a case-sensitive filesystem as enough protection: symlinks and traversal still apply.

### 17.3. Upload/tmp areas can be exposed indirectly

`java.io.tmpdir` and `$CATALINA_BASE/temp` are routinely used for temporary files. Restrict permissions, capacity, retention, and never expose them via static resource mappings. Never place upload paths beneath `webapps/ROOT` just to make download URLs convenient.

## 18. Testing URL normalization in staging

Run tests only on **environments you own/are authorized to test**; never send probes to third-party systems.

### 18.1. Preparing test data

Create three dummy resources:

~~~text
/srv/lab/public/report.txt
/srv/lab/private/secret-test.txt
/srv/lab/tenant-b/other-user.txt
~~~

Configure the endpoint to read only `/srv/lab/public`. Verify:

- `report.txt` can be read properly.
- `secret-test.txt` cannot be read even using unusual path variants.
- `other-user.txt` cannot be read even though it sits in shared storage.
- Errors disclose neither absolute paths nor stack traces.

### 18.2. URL matrix

| Test | Conceptual input | Expected |
|---|---|---|
| Normal path | `/files/report.txt` | Works when authorized |
| Dot-segment | `/files/../private` | Cannot escape scope |
| Encoded dot | `/files/%2e%2e/private` | Cannot escape scope |
| Encoded slash | `/files/a%2fb` | Rejected if Connector is in reject mode |
| Encoded backslash | `/files/a%5cb` | Rejected if configured to reject |
| Double encoding | `/files/%252e%252e%252fprivate` | Never double-decoded into traversal |
| Semicolon segment | `/files/..;x=y/private` | Does not bypass auth/proxy |
| Double slash | `/files//report.txt` | Consistent behavior; never accesses another resource |
| Case variant | `/files/REPORT.txt` | Follows policy and filesystem; never bypasses `WEB-INF` |
| Long path | Path exceeding policy | Controlled rejection |
| Null byte encoding | `%00` | Never accepted as a valid filename |
| Absolute path | Paths like `C:\...` or `/etc/...` | Never lets client pick filesystem root |
| External symlink | Link in public pointing to private | Cannot open file outside root |
| Another tenant | Another user's resource ID | 403/404 per policy; no data leaked |

Note: for URLs rejected by the Connector before reaching the Servlet, status may be 400. For hidden routes/resources, the application may return 403 or 404. What matters most is never serving restricted content.

### 18.3. Using curl without automatic path normalization

`curl` normally resolves dot-segments in URLs when building the request target. To send raw request paths in the lab, pass `--path-as-is`:

~~~bash
# Use only in authorized staging / lab environments.
curl --path-as-is -i \
  'http://127.0.0.1:8080/portal/files/../private/secret-test.txt'

curl --path-as-is -i \
  'http://127.0.0.1:8080/portal/files/%2e%2e/private/secret-test.txt'

curl --path-as-is -i \
  'http://127.0.0.1:8080/portal/files/a%2fb'
~~~

Add the remaining matrix variants via a test script running under a test account. Never send traversal requests to systems outside your administrative control.

### 18.4. Comparing across multiple layers

Run the same tests through:

1. Tomcat Connector directly in the lab.
2. Reverse proxy pointing to Tomcat.
3. Ingress/WAF/CDN if staging equivalents exist.

Record:

- Raw input request target, stripping credentials and tokens.
- Status code at each tier.
- Route/Context/Servlet that handled it.
- Resource ID authorized.
- Whether any redirect or path rewrite occurred.
- Whether returned data stays within permitted scope.

Do not rely solely on matching status codes: one layer may return 404 because a file wasn't found, whereas another layer actually located the forbidden file and got stopped by a late check.

## 19. Monitoring and anomaly detection

### 19.1. Metrics to watch

- Rate of HTTP 400s from Connector rejecting invalid URIs.
- Unusual 403/404 rates on file download endpoints.
- Requests containing `%2e`, `%2f`, `%5c`, `;`, or repeated slashes, relative to policy baselines.
- WAF rule matches for path normalization.
- File read rejections from containment/symlink/ACL checks.
- URL routing mismatches between proxy and backend in tests.
- Application 500 error counts during path handling.

Never attach full URLs or user-supplied paths as metric labels, as this causes high cardinality and can leak credentials.

### 19.2. Safe logging

For path errors:

- Log request ID, endpoint/route, violation type, and timestamp.
- Redacted raw paths may be stored in restricted security logs per retention policy for investigation.
- Never log credentials, session tokens, or file contents.
- Never return real filesystem paths, directory layouts, or exception stacks to clients.

In Tomcat, access logs may record the raw request line or URI; paths containing tokens could also be logged. Balance probe detection with data privacy in logging configs.

## 20. Responding when out-of-bounds access is detected

If signs point to file reads/writes outside root:

1. Restrict the affected endpoint or place the application in safe mode per runbook.
2. Preserve logs, audits, and access evidence; avoid spreading credentials.
3. Record Tomcat, Java, proxy, and application versions; collect effective parsing configs.
4. Identify the actual access path, which resources were read/written, and which permissions the service account held.
5. Revoke/rotate secrets at risk of exposure; inspect database, object storage, and secret store logs.
6. Patch file access/authorization logic—never just add another `../` blacklist.
7. Align parsing policies across proxy, Connector, and Servlet.
8. Write regression tests for the discovered variant and related encoding classes.
9. Perform a rolling release and verify out-of-bounds access is closed.
10. Review backup/restore procedures if files were altered or deleted.

A traversal bug can serve as a stepping stone to deeper compromise if the service account can read secrets or write configurations. Root cause and OS permissions must therefore be addressed together.

## 21. Capstone lab: securing a document download endpoint

### Step 1. Build the environment

Use Tomcat 10.1 + Java 17 or 21, an optional reverse proxy, and lab directories:

~~~text
/srv/lab/public/
/srv/lab/private/
/srv/lab/tenant-a/
/srv/lab/tenant-b/
~~~

Files in `private` and other tenant folders contain only dummy data.

### Step 2. Write a vulnerable endpoint to observe

In an isolated environment, build an endpoint using:

~~~java
// Lab anti-pattern; NEVER use in production.
Path file = Path.of("/srv/lab/public/" + request.getParameter("file"));
return Files.readAllBytes(file);
~~~

Run the matrix from section 18 to observe why string path concatenation is dangerous. Never deploy the vulnerable version to the Internet.

### Step 3. Replace with a safer endpoint

Apply the model:

- Allow only a filename or resource ID per policy.
- Confine to root and normalize using `Path`.
- Resolve symlinks and verify containment.
- Authorize by document owner/tenant.
- Stream files rather than calling `readAllBytes` casually.
- Revoke all unnecessary filesystem permissions from the Tomcat account.

### Step 4. Tighten the Connector

In staging/lab, configure:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           allowBackslash="false"
           encodedSolidusHandling="reject"
           encodedReverseSolidusHandling="reject" />
~~~

Restart Tomcat per test procedure and rerun the matrix.

### Step 5. Verify WebResourceRoot

Ensure `allowLinking=false`, check any resource mounts, and test a symlink pointing outside the public folder (lab only). Never enable `allowLinking=true` on Windows.

### Step 6. Test through the reverse proxy

Run the same `--path-as-is` requests through the proxy and directly against Tomcat. Confirm no URI variant bypasses auth or reads private files.

### Step 7. Record results

| Criterion | Before fix | After fix |
|---|---|---|
| Valid file inside root | Record actual | Works properly |
| `../` traversal | May fail/leak | Cannot access files outside root |
| Encoded dot/slash/backslash | Record actual | Rejected or properly controlled |
| Double-encoded path | Record actual | Never decoded into traversal |
| Proxy semicolon bypass | Record actual | Does not bypass route/security constraint |
| External symlink | Record actual | Cannot be read |
| Other tenant | Record actual | Unreadable even though inside root |
| Error message | May leak path | Discloses no filesystem layout |
| Alert/log | Missing | Produces redacted evidence |

The lab passes when consistency is proven across URL parsing, filesystem containment, and final-resource authorization.

## 22. Pre-production checklist for Tomcat

### Tomcat and reverse proxy

- [ ] Tomcat/JDK versions verified and security patches applied.
- [ ] `allowBackslash=false` on relevant Connectors.
- [ ] `encodedSolidusHandling=reject` unless an evaluated requirement dictates otherwise.
- [ ] Reviewed `encodedReverseSolidusHandling=reject` and tested compatibility.
- [ ] No secondary AJP/HTTP Connector exposed for uncontrolled direct client access.
- [ ] Proxy, WAF, ingress, and Tomcat policies align on encoding, semicolons, and path normalization.
- [ ] Proxy routes/WAF rules are not relied upon as the sole authorization layer.
- [ ] Contexts use `RequestDispatcher` safely without passing raw user paths into internal forwards.

### Resources and filesystem

- [ ] `allowLinking=false`, especially on Windows/case-insensitive filesystems.
- [ ] `WebResourceRoot` mounts do not expose secrets/backups/configs into web root.
- [ ] `crossContext`/`privileged` are not loosened without need.
- [ ] File services use a trusted root and `Path` APIs, never string concatenation.
- [ ] Containment check runs after canonicalization and symlink resolution.
- [ ] Appropriate race/TOCTOU defenses exist for user-writable directories.
- [ ] Uploads use server-generated filenames and storage outside web root.
- [ ] Archive extraction enforces Zip Slip checks and resource caps.
- [ ] Tomcat account runs with minimal OS privileges.

### Authorization and testing

- [ ] Files/resources enforce ACL and tenant checks at serving time.
- [ ] Path syntax like `/` or `;` is never treated as proof of authorized access.
- [ ] Security constraints cover resources selected by Servlets via `pathInfo`.
- [ ] Tested `..`, encoded dots, slashes, backslashes, double encoding, semicolons, symlinks, and case variants.
- [ ] Ran identical tests through the proxy and directly on the Connector.
- [ ] Error responses never expose absolute file paths or secrets.
- [ ] Metrics, alerts, and log redaction cover abnormal path patterns.
- [ ] Runbooks for traversal/authorization bypass and regression tests are in place.

## 23. Learning outcomes

After this lesson, learners should be able to:

1. Distinguish URI path, Servlet path, `pathInfo`, query, path parameter, and filesystem path.
2. Explain risks across percent decoding, normalization, and double decoding steps.
3. Identify traversal via `..`, encoded separators, backslashes, semicolons, and symlinks.
4. Recognize that Connector and `RequestDispatcher` may have distinct encoded-path settings.
5. Configure and explain `allowBackslash`, `encodedSolidusHandling`, and `encodedReverseSolidusHandling` on Tomcat 10.1.
6. Keep `WebResourceRoot.allowLinking=false` and understand Windows-specific risks.
7. Implement Java file access using trusted roots, `Path` normalization, real paths, and authorization.
8. Explain why checking root containment alone is insufficient to stop cross-tenant document access.
9. Organize cross-layer testing across proxy/Tomcat/application and conduct evidence-based incident handling.
10. Apply the hardening checklist for Java web servers prior to production.

## References

- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): `allowBackslash`, `encodedSolidusHandling`, and `encodedReverseSolidusHandling`.
- [Apache Tomcat 10.1 — Context](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context attributes for `RequestDispatcher` and resource lifecycles.
- [Apache Tomcat 10.1 — Resources](https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html): `WebResourceRoot`, `allowLinking`, and resource mounts.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): reverse proxy normalization risks, path parameters, symlinks, and privilege management.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/6.0/): request URI, path parameters, mapping, and security constraints.
- [Java SE — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `resolve`, `normalize`, `startsWith`, `toRealPath`.
- [Java SE — SecureDirectoryStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): filesystem operations reducing race risks when supported by the provider.
- [OWASP Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): traversal patterns and defenses.
