# Serving Static Resources via DefaultServlet

Apache Tomcat is a Servlet container for Java web applications, yet not every HTTP request needs to pass through a business Servlet or JSP. When a client requests a CSS file, JavaScript file, image, font, or document located in the application's public resource area, Tomcat typically delegates the request to **DefaultServlet**. This component locates the web resource, reads its contents, and builds an appropriate HTTP response, including content type, caching headers, `HEAD` handling, and sometimes partial file downloads.

Understanding `DefaultServlet` explains why `/assets/app.css` returns `404`, why JSPs work while images fail to load, why a `/*` mapping blocks static assets, or why browsers still show an older JavaScript version after deploying a new WAR. This lesson focuses on the path of static resources from URL to WAR/JAR, Servlet mapping precedence rules, safe configuration, and production verification methods.

## 1. What Is DefaultServlet?

In Tomcat, `org.apache.catalina.servlets.DefaultServlet` is the default Servlet used to serve web resources that are not handled by a more specific Servlet mapping. In a standard setup, Tomcat declares a Servlet named `default` and maps it to URL pattern `/` in the shared `conf/web.xml` configuration across applications.

`DefaultServlet` is not an application business-logic Servlet. It primarily performs the following tasks:

- Resolves the resource corresponding to the URL inside the Context's **web resource root**.
- Reads and returns publicly permitted files such as HTML, CSS, JavaScript, images, fonts, or downloadable documents.
- Returns `404` when no valid matching resource exists; handles directory requests and welcome files per configuration.
- Satisfies HTTP semantics useful for static resources such as `GET`, `HEAD`, `ETag`, `Last-Modified`, conditional requests, and byte ranges when applicable.
- Cooperates with the Connector and Tomcat's resource subsystem to optimize file transfer and internal resource caching.

**DefaultServlet is not the same as JspServlet.** JSPs are compiled into Servlets by Tomcat/Jasper and are normally handled by mappings such as `*.jsp`; `DefaultServlet` is not responsible for compiling JSPs. Likewise, if a framework registers `DispatcherServlet` or a custom Servlet covering a path, requests may not reach `DefaultServlet`.

## 2. Path of a Static Resource Request

Suppose `shop.war` is deployed as Context `/shop`, containing `assets/css/app.css`. The client sends:

```http
GET /shop/assets/css/app.css HTTP/1.1
Host: shop.example.com
Accept: text/css,*/*
```

High-level processing flow:

```mermaid
flowchart TD
    C[Browser / reverse proxy] --> CN[Tomcat HTTP Connector]
    CN --> H[Mapper selects Host]
    H --> CT[Mapper selects Context /shop]
    CT --> SM{More specific Servlet mapping?}
    SM -->|Yes| APP[Application Servlet / JSP / framework]
    SM -->|No| DS[DefaultServlet mapping /]
    DS --> RES[WebResourceRoot looks up /assets/css/app.css]
    RES --> FOUND{Public resource found?}
    FOUND -->|Yes| HTTP[Check HTTP conditions, range, and build response]
    FOUND -->|No| ERR[404 or appropriate error]
    HTTP --> C
    ERR --> C
```

Key steps to distinguish:

1. The Connector receives and parses the HTTP request.
2. The Mapper selects the matching virtual Host and Context. `/shop` is the application's context path.
3. The Mapper matches the remaining path `/assets/css/app.css` against servlet mappings in the Context.
4. If no exact, path-prefix, or extension mapping matches better, the default `/` mapping routes to `DefaultServlet`.
5. `DefaultServlet` looks up the resource by path within the application's resource space, evaluates HTTP conditions, and returns the response.

Query strings are not used to select physical files. For example, `/shop/assets/css/app.css?v=2026-11` still references `/assets/css/app.css`; `v` is a URL parameter that may affect browser/CDN cache keys, yet does not become part of a filename on disk.

## 3. Resource Locations in a WAR

A typical WAR might be built from this structure:

```text
src/main/webapp/
├── index.html
├── assets/
│   ├── css/
│   │   └── app.css
│   ├── js/
│   │   └── app.4f82c1.js
│   ├── img/
│   │   └── logo.svg
│   └── fonts/
│       └── site.woff2
└── WEB-INF/
    ├── web.xml
    ├── classes/
    ├── lib/
    │   └── ui-components.jar
    └── views/
        └── checkout.jsp
```

If the WAR is deployed at Context `/shop`, public addresses are typically:

| Resource in Webapp | Client Request URL | Expected Behavior |
|---|---|---|
| `/index.html` | `/shop/index.html` | `DefaultServlet` can return HTML |
| `/assets/css/app.css` | `/shop/assets/css/app.css` | `DefaultServlet` returns CSS |
| `/assets/js/app.4f82c1.js` | `/shop/assets/js/app.4f82c1.js` | `DefaultServlet` returns JavaScript |
| `/assets/img/logo.svg` | `/shop/assets/img/logo.svg` | `DefaultServlet` returns SVG image |
| `/WEB-INF/views/checkout.jsp` | `/shop/WEB-INF/views/checkout.jsp` | Must not be served directly from client URL |
| `/WEB-INF/lib/ui-components.jar` | `/shop/WEB-INF/lib/ui-components.jar` | Must not be downloaded directly from client URL |

The `WEB-INF` and `META-INF` directories at the web application root carry Servlet container protection rules; they are not public download directories. A JSP under `WEB-INF/views` can be used by the application via an appropriate internal dispatch, yet browsers cannot access that JSP directly by HTTP URL.

**Never store passwords, `.env` files, private keys, database backups, or internal configuration in the public resource tree**, even under hard-to-guess filenames. Protect data through storage location and access control, not by assuming a URL is unknown.

### 3.1. Resources Inside Application JARs

The Servlet specification supports static resources packaged under `META-INF/resources` inside JARs in `WEB-INF/lib`. Example:

```text
WEB-INF/lib/ui-components.jar
└── META-INF/
    └── resources/
        └── ui/
            ├── components.css
            └── icons.svg
```

Those resources can be accessed via web paths `/ui/components.css` or `/ui/icons.svg` once the container adds them to the web application's resource set and they are not shadowed by a higher-priority resource. This allows UI libraries to bundle shared assets without manually copying files into the WAR's public folder.

This example **does not mean clients are allowed to browse the entire JAR** or directly fetch `WEB-INF/lib/ui-components.jar`. Only resources matching the Servlet web resource location and rules are exposed; precedence can depend on configured resource sets and duplicate paths.

### 3.2. Document Base and WebResourceRoot

A Tomcat Context has a `docBase` pointing to the unpacked web application directory or matching WAR. Tomcat uses `WebResourceRoot` (typically `StandardRoot`) to present the Context's resources. It can combine primary resources, JAR resources, and additionally configured resource sets.

Therefore, **a URL is not an absolute OS filesystem path**. Do not take a URL string and concatenate it onto `$CATALINA_HOME` to locate files, especially when running from an unpacked-disabled WAR, using external resource sets, or running across multiple instances with different `CATALINA_BASE` paths.

## 4. Servlet Mapping Decides Who Serves the File

URL pattern precedence rules in a Servlet container generally follow this order:

1. **Exact mapping:** e.g., `/assets/manifest.json`.
2. **Longest path-prefix mapping:** e.g., `/assets/*`, `/api/*`, or `/*`; the longest matching prefix wins.
3. **Extension mapping:** e.g., `*.jsp` or `*.do`.
4. **Default mapping:** pattern `/`, normally belonging to `DefaultServlet` unless replaced.

| Request in Context `/shop` | Matching Mappings | Selected Servlet |
|---|---|---|
| `/shop/assets/app.css` | Only `/` mapping | `DefaultServlet` |
| `/shop/report.jsp` | `*.jsp` and `/` | `JspServlet` (extension mapping) |
| `/shop/api/orders` | `/api/*` and `/` | API Servlet |
| `/shop/assets/app.css` | `/assets/*` and `/` | Servlet mapped to `/assets/*` |
| `/shop/assets/app.css` | `/*` and `/` | Servlet mapped to `/*`, not `DefaultServlet` |

**Distinguish `/` from `/*`:** `/` is the default mapping used when no more specific mapping matches; `/*` is a broad path-prefix mapping that takes precedence over extension mappings like `*.jsp`. Consequently, registering a Servlet at `/*` can accidentally intercept CSS, JS, images, and JSPs, whereas registering at `/` has different semantics.

### 4.1. When Frameworks Claim the Default Mapping

Some Spring MVC applications register `DispatcherServlet` with mapping `/`. Requests not matching another Servlet then go to the framework's `DispatcherServlet` rather than automatically hitting Tomcat's `DefaultServlet`. The framework needs resource handlers or a mechanism to delegate static asset requests to the appropriate default servlet.

Example Spring MVC Java config (framework-specific illustration):

```java
@Configuration
@EnableWebMvc
public class WebMvcConfig implements WebMvcConfigurer {
    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
                .addResourceLocations("/assets/");
    }
}
```

This configuration instructs Spring MVC to serve assets from the declared resource location. That is **Spring's** resource handler logic, not evidence that Tomcat's `DefaultServlet` was called. Under other setups, the framework might use a named dispatcher to forward to the servlet named `default`; check which configuration the framework uses.

When an asset returns `404`, determine which Servlet actually received the request before concluding `DefaultServlet` could not find the file.

## 5. Configuring DefaultServlet in Tomcat

Standard Tomcat declares `DefaultServlet` in `conf/web.xml`. This shared configuration supplies the default servlet and common mappings for webapps. Behavior can be configured at the application level in `WEB-INF/web.xml` if needed, bearing in mind that overriding declarations or mappings can affect other Servlets.

Illustrative declaration in an application's `WEB-INF/web.xml`:

```xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>org.apache.catalina.servlets.DefaultServlet</servlet-class>
    <init-param>
        <param-name>listings</param-name>
        <param-value>false</param-value>
    </init-param>
    <init-param>
        <param-name>readonly</param-name>
        <param-value>true</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>default</servlet-name>
    <url-pattern>/</url-pattern>
</servlet-mapping>
```

Here, `listings=false` prevents automatic directory listings, while `readonly=true` blocks file-modification HTTP methods through `DefaultServlet`. This is the right choice for most public applications; do not enable HTTP file writes without a clear requirement and verified security controls.

Frequently referenced `DefaultServlet` parameters:

| Parameter | Meaning | Operational Note |
|---|---|---|
| `listings` | Enables/disables directory listing display | Keep `false` unless there is a very specific need |
| `readonly` | Allows or blocks modifying resources via write HTTP methods | Keep `true` for web assets |
| `sendfileSize` | Size threshold to use sendfile when the endpoint supports it | Can optimize large files; depends on Connector and environment |
| `useAcceptRanges` | Supports byte ranges per Tomcat version capabilities | Useful for downloads/seeking; verify actual responses |
| `precompressed` | Allows finding and serving precompressed variants when supported | Requires consistent configuration, compressed artifacts, and `Accept-Encoding` |

Available parameters, defaults, and exact behavior vary across Tomcat versions. Do not copy optimization configs verbatim from Tomcat 9 to Tomcat 10/11 without checking docs for the deployed version. If editing shared configuration, evaluate the impact on **every application** in the instance; if configuring per webapp, verify the configuration takes effect on redeploy.

### 5.1. Caution When Changing the `/` Mapping

If another Servlet is registered at `/`, that Servlet replaces the default mapping role for the web application; `DefaultServlet` will no longer automatically receive unmatched requests. To fix broken assets, repair routing or framework resource-serving configuration instead of adding duplicate mappings hoping the container will pick the right one.

## 6. Welcome Files and Directory Requests

When a browser requests the context root or a directory, the Servlet container uses the welcome-file mechanism to find an appropriate default resource, such as `index.html`, `index.htm`, or `index.jsp`.

Example `web.xml`:

```xml
<welcome-file-list>
    <welcome-file>index.html</welcome-file>
    <welcome-file>index.jsp</welcome-file>
</welcome-file-list>
```

Assuming `/shop/index.html` exists, a request to `/shop/` can be handled via welcome-file resolution and return that HTML resource. If only `index.jsp` exists, the request can be dispatched to the JSP mapping rather than serving raw JSP bytes through `DefaultServlet`.

If no valid welcome file exists, the container handles the directory request per `DefaultServlet` rules. With `listings=false`, do not expect automatic directory contents browsing. Exact status codes for a directory URL lacking a welcome file can depend on configuration and version; test with `curl` instead of assuming a directory page always appears.

A directory URL missing a trailing `/` may be normalized/redirected by the container to the slash-terminated URL when needed so relative URLs resolve properly. When building asset links, prefer context-relative absolute paths or framework URL rewriting to avoid fragile relative paths.

## 7. What HTTP Responses Does DefaultServlet Return?

`DefaultServlet` does more than read a file and return the full body. It supports HTTP semantics so browsers, CDNs, and clients fetch files efficiently.

### 7.1. GET and HEAD

- `GET /shop/assets/css/app.css`: returns the resource body if the file exists and the request is valid.
- `HEAD /shop/assets/css/app.css`: normally returns descriptive headers **without** sending the body.
- If the file does not exist or the path is not public, the container returns an appropriate error status; do not assume every static resource failure is `500`.

Examples:

```bash
curl -i https://shop.example.com/shop/assets/css/app.css
curl -I https://shop.example.com/shop/assets/css/app.css
```

A successful response may contain `Content-Type`, `Content-Length`, `Last-Modified`, `ETag`, `Accept-Ranges`, or other headers depending on Tomcat version, Connector, reverse proxy, and how the resource is served.

### 7.2. MIME Types

Browsers need to know whether content is CSS, JavaScript, an image, or a font. Tomcat determines MIME types from MIME mappings and the resource filename extension.

| File | Common MIME Type |
|---|---|
| `.css` | `text/css` |
| `.js` | `text/javascript` |
| `.svg` | `image/svg+xml` |
| `.png` | `image/png` |
| `.webp` | `image/webp` |
| `.woff2` | `font/woff2` |

When using an uncommon format, add a mapping in `WEB-INF/web.xml`:

```xml
<mime-mapping>
    <extension>webp</extension>
    <mime-type>image/webp</mime-type>
</mime-mapping>
```

If the browser complains that a stylesheet has an invalid MIME type, inspect both the response status and body. A CSS URL redirected to a login page or returning an HTML `404` can trigger a MIME error in the browser even when the CSS file on disk is completely fine.

### 7.3. Conditional Requests: ETag and Last-Modified

After the first download, a client can send cache validators to ask whether the file has changed:

```http
GET /shop/assets/js/app.4f82c1.js HTTP/1.1
Host: shop.example.com
If-None-Match: "etag-copied-from-previous-response"
```

If the validator still matches, the server can return `304 Not Modified` without resending the body. `If-Modified-Since` works similarly using the resource modification timestamp. Actual `ETag` headers may differ from examples; clients must send back the exact value issued by the server, including quotes or any weak validator prefix.

```bash
curl -I https://shop.example.com/shop/assets/js/app.4f82c1.js

# Replace the ETag below with the real ETag received from the prior response.
curl -i -H 'If-None-Match: "actual-etag-from-server"' \
  https://shop.example.com/shop/assets/js/app.4f82c1.js
```

`304` does not mean the file is empty or Tomcat failed to read it; it indicates the client already has a valid cached copy. When debugging cache issues, compare request headers, response headers, and asset versions rather than looking only at the status code.

### 7.4. Byte Ranges and Partial Downloads

For eligible resources, clients can request a byte slice:

```http
GET /shop/assets/video/demo.mp4 HTTP/1.1
Host: shop.example.com
Range: bytes=0-999
```

If the server honors the range and the resource is large enough, the response can be `206 Partial Content` with `Content-Range` and the corresponding slice. Invalid or out-of-bounds ranges can yield `416 Range Not Satisfiable`. When range requests are unsupported or not applied, the server may return the full resource instead of a slice.

```bash
curl -sS -D - -H 'Range: bytes=0-999' \
  https://shop.example.com/shop/assets/video/demo.mp4 \
  -o /dev/null
```

This command prints response headers via `-D -` and discards the body with `-o /dev/null`. To save the downloaded slice for inspection, replace `/dev/null` with a filename such as `partial.bin` inside a test directory.

## 8. Browser/CDN Cache vs. Tomcat's Internal Resource Cache

At least three cache layers are easily confused:

| Cache Layer | What It Stores | Where to Control/Observe |
|---|---|---|
| Tomcat web resource cache | Metadata and contents of internally looked-up web resources when eligible | `Resources` configuration, Tomcat resource metrics/logs |
| Browser HTTP cache | Downloaded responses in the browser | `Cache-Control`, `ETag`, `Last-Modified`, browser DevTools |
| Reverse proxy/CDN cache | HTTP responses at intermediary layers | CDN/proxy rules, response headers, cache keys, purge policies |

Increasing Tomcat's internal resource cache does not automatically send `Cache-Control: public, max-age=...` to browsers. Conversely, a CDN can keep serving an old JavaScript file even after a new WAR is deployed and Tomcat's resource cache has updated.

### 8.1. Cache Busting with Hashed Filenames

A common frontend release strategy renames assets using content hashes:

```text
assets/js/app.4f82c1.js
assets/js/app.91d0ae.js
assets/css/site.2d19a7.css
```

New HTML references the new name, allowing old and new assets to coexist during rollout. For content-hashed immutable assets, reverse proxies/CDNs can configure long cache lifetimes per policy. HTML entrypoints or fixed-name assets should use shorter revalidation policies so browsers notice new releases.

Never apply long public caching to per-user content, responses with tokens, or files needing quick revocation. If a CDN mistakenly caches an HTML page or error page, verify status, `Content-Type`, and cache policies before blaming `DefaultServlet`.

### 8.2. Scenarios Where Multiple Versions Coexist

During a rolling deployment, new HTML might be served from node A while the subsequent asset request hits node B still running the older WAR. If the older WAR lacks the new hashed file, browsers can receive `404` even though the new release itself is valid.

Mitigations include:

- Publish assets to a shared static origin/CDN before updating HTML references to them.
- Retain recent versions' assets during mixed-version windows if architecture permits.
- Use routing or rollout plans ensuring HTML and assets remain compatible throughout rollout.
- Do not delete old assets immediately while active users still hold pages referencing them.

## 9. Performance: sendfile, Compression, and CDN Offloading

### 9.1. Sendfile

When supported by the Connector, Tomcat can use OS `sendfile` to transfer large files more efficiently, avoiding extra copies through user space. `DefaultServlet` exposes parameters such as `sendfileSize`, and the Connector provides implementation-specific sendfile configuration.

Sendfile is not always active: Connector type, TLS termination, response filters, non-filesystem resources, and compression can affect the actual transfer path. Do not treat enabling sendfile as a blanket guarantee for every file. Measure CPU, throughput, latency, and bytes sent before and after changes.

### 9.2. Response Compression

Connectors can support HTTP compression for eligible MIME types, such as CSS and JavaScript, based on `Accept-Encoding`, size, and configuration. Some Tomcat versions also support precompressed resources, such as `.gz` or `.br` variants, via appropriate `DefaultServlet` settings.

Verify the **actual response**:

```bash
curl -I -H 'Accept-Encoding: gzip' \
  https://shop.example.com/shop/assets/js/app.4f82c1.js
```

If the server or proxy compresses the response, `Content-Encoding: gzip` may appear. Do not enable compression blindly when secrets and attacker-controlled inputs share the same response; evaluate side-channel risks in sensitive cases. Ensure proxies/CDNs vary cached variants by `Accept-Encoding` as needed.

### 9.3. When Should a CDN or Reverse Proxy Serve Static Files?

Tomcat serves static resources reliably and is well-suited for simple deployments, internal admin tools, or assets tightly coupled to a WAR. For high-traffic public systems, offloading public immutable assets to a CDN or dedicated static origin often improves latency and caching while reducing bandwidth and JVM load.

Base decisions on measurements: static request volume, cache hit ratio, file sizes, user geography, authentication needs, and invalidation workflows. Not every `.jpg` file should be public or globally cached across users.

## 10. Static Resource Security

### 10.1. Principle of Minimal Public Surface

- Package only content meant to be public in directly servable locations.
- Keep internal configs and classes/JARs under `WEB-INF`, and secrets in a secrets manager or outside the web root.
- Do not include backup files such as `database.sql`, `app.properties.bak`, `.git`, or debug files in public WAR paths.
- Do not enable directory listings on public applications unless strictly required.
- Keep `readonly=true` on `DefaultServlet`; supporting PUT/DELETE demands dedicated authentication, authorization, path validation, and auditing.
- Do not allow user-uploaded files to be downloaded directly from code-execution areas without proper validation and safe handling.

### 10.2. Special Paths and Canonicalization

Requests may contain percent-encoded characters, `..` segments, slashes, or backslashes. Tomcat and reverse proxies may normalize or reject paths differently depending on version. Never concatenate `request.getPathInfo()` onto a filesystem path and read files outside the container's resource security boundaries.

Do not disable ambiguous-path protections just to make an old URL work. When a proxy rewrites paths, verify proxy and Connector policies align so they do not create a bypass around access controls.

### 10.3. Content Types and Browser Security

Verify MIME types and protective headers on publicly served content. For instance, `X-Content-Type-Options: nosniff` helps prevent browsers from guessing an unintended content type; Content Security Policy reduces unintended script execution risks. These headers are typically set by a Filter, proxy, or security layer—do not assume `DefaultServlet` sets them automatically.

SVG and HTML can carry interactive/scripting capabilities in certain contexts; do not treat every image or text format as harmless merely because it is served as a static file. For user-uploaded files, consider isolating origins/domains, setting `Content-Disposition`, and enforcing file-type policies matching your threat model.

## 11. Hands-On Verification of Static Resources

Assume `shop.war` is deployed at `/shop` with `/assets/css/app.css`. Minimum checks:

### 11.1. Verify URL and Context

```bash
# Check HTTP status, Content-Type, and other headers.
curl -i https://shop.example.com/shop/assets/css/app.css

# HEAD: check metadata without downloading the body.
curl -I https://shop.example.com/shop/assets/css/app.css

# Missing URL: expect an error, not a silent HTML success page.
curl -i https://shop.example.com/shop/assets/missing.css
```

If `/shop/assets/css/app.css` works yet `/assets/css/app.css` returns `404`, check the context path. If a CSS response contains HTML, inspect proxy redirects, authentication, framework routing, and Servlet mappings.

### 11.2. Check Conditional Requests and Ranges

```bash
# Retrieve actual validators from the server.
curl -sS -D - -o /dev/null \
  https://shop.example.com/shop/assets/js/app.4f82c1.js

# Substitute the ETag returned by the command above.
curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "actual-etag-from-server"' \
  https://shop.example.com/shop/assets/js/app.4f82c1.js

# Byte range if supported by resource and endpoint.
curl -sS -D - -o /dev/null \
  -H 'Range: bytes=0-99' \
  https://shop.example.com/shop/assets/video/demo.mp4
```

Expected statuses can be `200`, `304`, and `206` respectively when the server applies those semantics. If requests pass through a CDN/proxy, intermediary rules may alter headers; test both the public path and direct backend path when permitted.

### 11.3. Inspect Actual Artifact Contents

```bash
# List public and internal entries in the WAR.
jar tf shop.war | grep -E '^(assets/|WEB-INF/|META-INF/)'

# Confirm the exact file is present in the WAR.
jar tf shop.war | grep '^assets/css/app.css$'
```

If the file exists in frontend sources yet is missing from the WAR, check the asset build/copy step and packaging config. If the WAR contains the file yet the URL returns `404`, check whether the Context deployed the right artifact, which mapping handles the URL, resource sets, and deployment status on the serving instance.

## 12. Common Production Issues

| Symptom | Possible Cause | First Checks |
|---|---|---|
| All assets `404` while APIs work | Wrong context path, Servlet/framework took over `/`, WAR missing assets | Confirm Context, servlet mappings, and WAR contents |
| Only assets from a JAR fail to load | Resources not under `META-INF/resources`, JAR not in `WEB-INF/lib`, or shadowed | Inspect JAR layout, resource root, and colliding paths |
| CSS rejected for wrong MIME type | URL returns error/redirect HTML or missing MIME mapping | Check status, `Content-Type`, body, and redirect chain |
| JSP downloaded instead of executed | JSP mapping blocked or misconfigured JSP servlet | Check `*.jsp`, `/*` mappings, and Jasper configuration |
| Directory URL shows file list | `listings` enabled | Check `DefaultServlet` `init-param` and shared config |
| Browser runs old JS after deploy | HTTP cache, CDN cache, or HTML pointing to old asset | Inspect `Cache-Control`, ETag, HTML, cache key, and asset hash |
| New asset randomly `404`s across nodes | Rolling deploy has nodes still running old WAR | Compare build IDs and asset inventory per node |
| `GET` works yet `HEAD` or `Range` behaves oddly | Proxy/Filter/resource handler intervening or custom endpoint rules | Test backend directly, compare request/response headers |
| Static files slow, high CPU | Poor compression setup, low cache hits, or excessive static traffic | Measure request rate, cache hits, bytes, CPU, and sendfile |
| Static request blocked before `DefaultServlet` | Security Filter, authentication, or another Servlet mapping | Inspect Filter chain and selected Servlet |
| File exists yet server denies access | Protected area or rejected by security rules | Check `WEB-INF`, `META-INF`, URL normalization, and permissions |

In logs and metrics, separate `/assets/*` requests from business requests; track asset 404 rates, bad Content-Types, response bytes, and proxy/CDN cache hit ratios. A spike in `404`s for older hashed filenames right after deployment often points to HTML/asset version skew during rollout rather than Tomcat randomly losing files.

## 13. DefaultServlet Operations Checklist

- [ ] Confirmed Context path and asset paths inside the running WAR.
- [ ] Distinguished Servlet mappings `/`, `/*`, `*.jsp`, and framework mappings.
- [ ] `DefaultServlet` or the proper resource handler actually serves static requests.
- [ ] Public resources live in web root or valid `META-INF/resources` in JARs; secrets stay outside public areas.
- [ ] `listings=false` and `readonly=true` unless explicitly approved otherwise.
- [ ] Correct MIME types for CSS, JS, SVG, images, and fonts.
- [ ] `GET`/`HEAD` work; conditional requests and byte ranges verified where required.
- [ ] Browser/CDN caching policy managed separately from Tomcat's internal resource cache.
- [ ] Assets are hashed and rollout supports mixed-version windows for rolling deployments.
- [ ] Compression, sendfile, and CDN verified with real metrics rather than assumptions.
- [ ] Proxy and Tomcat align on path handling, security, and response headers.
- [ ] Smoke-tested critical assets after every deploy and monitored 404s by version/node.

## Conclusion

`DefaultServlet` is Tomcat's default static resource component when requests do not match a more specific Servlet mapping. It resolves public resources within the Context's web resource root, implements HTTP semantics such as `GET`, `HEAD`, conditional requests, and byte ranges, and returns appropriate responses. Stable operations require understanding asset placement in WAR/JARs, Servlet mapping precedence, the difference between `DefaultServlet` and `JspServlet`/framework resource handlers, as well as caching, MIME types, and security. When an asset breaks, trace **URL and Context → Servlet mapping → resource presence in artifact → HTTP headers/proxy → deployment state** in order rather than blindly raising cache sizes or restarting Tomcat.
