# HTTP 413 and Inconsistent Upload Size Limits

HTTP `413 Content Too Large` (formerly known as `Payload Too Large`) indicates that a component along the request path refused to process the request body because its size exceeded that component's configured limit. For Java applications running on Apache Tomcat, limits can reside at the CDN, WAF, API gateway, load balancer, reverse proxy, Tomcat itself, or the application's multipart parser.

Consequently, increasing a single parameter in `server.xml` does not guarantee the error disappears. A request is accepted only if it passes every layer enforcing a relevant limit. If each layer uses a different value or calculation method, users may be able to upload small files while larger ones fail, only certain endpoints may fail, or errors may appear inconsistently across instances.

After this lesson, you will be able to pinpoint the layer raising the 413 error, distinguish per-file limits from total-request limits, configure Tomcat and the application according to their roles, align proxy limits, and build tests to verify the configuration.

## 1. Mapping the Request Path

In production environments, upload requests typically traverse multiple components before reaching a servlet:

```mermaid
flowchart LR
    C[Client / Browser] --> E[CDN / WAF / API Gateway]
    E --> L[Load Balancer]
    L --> P[Ingress / Nginx / Apache]
    P --> T[Tomcat Connector]
    T --> S[Servlet / Spring Multipart]
    S --> A[Application Storage]
```

Each layer can enforce its own policy. For example, Nginx can reject the body before forwarding the request; Tomcat can cap how much data is parsed into parameters; the Servlet container can reject an oversized part; and Spring can enforce limits on individual files and the entire multipart request.

The 413 status code alone does not identify the failing layer. Reverse proxies commonly generate a 413 response directly. At the application layer, an exception thrown by the multipart parser or container may be mapped to a different HTTP status if the application does not handle that exception explicitly. Use logs, response headers, and request traces to determine where the rejection occurred.

## 2. Distinguishing Limit Types

Before adjusting configuration, identify what each number actually measures.

| Limit type | What is measured | Example |
|---|---|---|
| File size | Bytes of each individual uploaded file | One PDF file up to 100 MiB |
| Request size | Entire HTTP request body | Files, multipart boundaries, and form fields within the same request |
| Parsed form size | POST data the container parses into request parameters | `application/x-www-form-urlencoded` or multipart fields accessed via parameter APIs |
| Part or parameter count | Number of fields, parts, or parameters | A request containing too many small fields |
| Tomcat swallowed data | Remaining body Tomcat consumes after request processing has stopped | Remainder of an upload rejected early by the application |

A 100 MiB file does not produce a request body of exactly 100 MiB. With `multipart/form-data`, the body also includes boundaries, per-part headers, field names, and extra fields. Uploading multiple files in a single request increases the total size further. Therefore, the total-request limit must normally be higher than the single-file limit.

Furthermore, not all limits measure the same thing. Tomcat's `maxPostSize` governs parsing a POST body into request parameters; it is not a general cap for all request body types. `maxSwallowSize` controls how much data Tomcat reads and discards after request processing is aborted; it does not determine how large an upload the application accepts.

## 3. Layers That Commonly Enforce Limits

### 3.1. CDN, WAF, Gateway, and Load Balancer

Services sitting in front of the application cluster may impose their own body limits, plan-tier limits, or WAF policies. Some of these limits live outside the application repository and cannot be changed through Tomcat configuration. Inspect each service's configuration, including per-route, per-HTTP-method, or per-content-type rules.

If failures occur only via the production hostname while calls to an internal test endpoint succeed, inspect intermediate layers first. Perform proxy-bypass comparisons only inside test networks or authorized operational procedures; never expose Tomcat connectors directly to the Internet for troubleshooting.

### 3.2. Nginx and Ingress Controllers

Nginx uses `client_max_body_size` to limit request body size. When exceeded, Nginx returns 413 and typically logs a message similar to `client intended to send too large body` in its error log.

Example configuration for an upload route:

```nginx
server {
    listen 443 ssl;
    server_name app.example.internal;

    location /api/files/ {
        client_max_body_size 115m;
        proxy_pass http://tomcat_backend;
    }
}
```

`client_max_body_size` can be set at the `http`, `server`, or `location` level. More specific scopes override broader ones, so verify the effective configuration after all included files are combined. Setting `0` disables Nginx's size check; avoid using it as a default fix because oversized requests will no longer be blocked at this layer.

With the NGINX Ingress Controller, the typical per-Ingress annotation is:

```yaml
metadata:
  annotations:
    nginx.ingress.kubernetes.io/proxy-body-size: "115m"
```

Annotation names and behavior depend on the installed ingress controller. Confirm the active controller is indeed NGINX Ingress, then inspect events, logs, and rendered configuration; an annotation meant for one controller has no effect on another.

### 3.3. Apache HTTP Server

If Apache HTTP Server sits in front of Tomcat, check `LimitRequestBody` in the corresponding virtual host, directory, or location. Adjust only the scope handling the upload route. When Apache proxies requests to Tomcat, Apache's limit can still reject bodies before Tomcat ever sees the request.

### 3.4. Tomcat Connector

Tomcat has several attributes that are frequently confused:

| Attribute | Role | How to interpret for uploads |
|---|---|---|
| `maxPostSize` | Limits POST body parsed by the container into request parameters | Relevant when the container parses form parameters; not a universal limit for bodies read via `getInputStream()` |
| `maxSwallowSize` | Maximum body Tomcat reads and discards when request processing aborts | Can affect whether the connection stays open or is closed after an upload rejection; does not raise the accepted file limit |
| `maxParameterCount` | Maximum number of request parameters | Caps parameter count, not file byte size |

In common Tomcat versions, `maxPostSize` and `maxSwallowSize` default to 2 MiB; verify against documentation for your running version. Example Connector configuration in `conf/server.xml`:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxPostSize="115343360"
    maxSwallowSize="120586240"
    connectionTimeout="20000"
    redirectPort="8443" />
```

In this example, `maxPostSize` is 110 MiB and `maxSwallowSize` is 115 MiB. These numbers only illustrate byte notation; choose values based on your system's upload policy. Increase `maxPostSize` only when the processing path genuinely relies on Tomcat parsing forms into parameters. For raw stream uploads, this attribute does not replace limits enforced by the application or proxy.

`maxSwallowSize` should be chosen deliberately. When the application rejects a request early, Tomcat may need to drain the remaining body to finish the request cleanly and reuse the connection. If the remaining data exceeds `maxSwallowSize`, the connection may be closed or reset, preventing the client from receiving the intended error response. Set it high enough for the maximum allowed request size while considering bandwidth and abuse risk. Avoid `-1` (unlimited) without evaluating resource impact.

### 3.5. Servlet Multipart and Spring Boot

In the Servlet API, `@MultipartConfig` declares multipart limits:

```java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/files")
@MultipartConfig(
    location = "/var/lib/myapp/upload-tmp",
    fileSizeThreshold = 0,
    maxFileSize = 100L * 1024 * 1024,
    maxRequestSize = 110L * 1024 * 1024
)
public class FileUploadServlet extends HttpServlet {
    // Process request.getParts() and store files per application policy.
}
```

The `location` directory must exist, be writable, and have sufficient disk space. `maxFileSize` applies to each individual file part; `maxRequestSize` applies to the entire multipart request. When using `request.getParts()`, configure multipart properly per the Servlet API and check how the application handles `IllegalStateException` or `ServletException` when limits are exceeded.

This code uses the `jakarta.servlet` namespace for Tomcat versions supporting Jakarta Servlet (Tomcat 10 and later). For applications running on Tomcat 9, use the corresponding `javax.servlet` packages and the Servlet API supported by that version.

In Spring Boot, multipart limits can be declared explicitly in `application.properties`:

```properties
spring.servlet.multipart.max-file-size=100MB
spring.servlet.multipart.max-request-size=110MB
```

These two properties cap individual file size and total multipart request size, respectively. Spring Boot converts `MB` into byte units; use a consistent unit convention when comparing against proxy settings, which often use MiB. Property names and Tomcat integration capabilities can vary across Spring Boot versions, so verify configuration metadata for your exact version before deploying.

If additional Tomcat Connector tuning is needed in Spring Boot, `server.tomcat.max-http-form-post-size` maps to the connector's form POST limit in versions that support it, and `server.tomcat.max-swallow-size` controls how much body Tomcat swallows. Add them only after identifying the exact behavior you need to change; neither replaces `spring.servlet.multipart.max-file-size` and `spring.servlet.multipart.max-request-size`.

## 4. Workflow to Pinpoint the Layer Causing 413

Follow these steps in order to avoid changing multiple limits at once:

1. **Capture the failing request.** Record the endpoint, HTTP method, timestamp, file sizes, file count, expected total request size, `Content-Type`, response status, response body, response headers, and request ID. Do not log file contents or credentials.
2. **Determine which layers received the request.** Search access and error logs by timestamp, request ID, or client address across CDN/WAF, load balancer, ingress/reverse proxy, and Tomcat. If the proxy logged an oversized-body error and Tomcat has no trace, the request was likely blocked before Tomcat. Confirm Tomcat logging is enabled, for the right instance, and covers the right time window before concluding.
3. **Read the error message.** Nginx may log `client intended to send too large body`. In the Java application, look for multipart exceptions such as `SizeLimitExceededException`, `MaxUploadSizeExceededException`, `IllegalStateException`, or exceptions wrapped in `MultipartException`. Messages and stack traces distinguish application parser limits from proxy limits.
4. **Test around thresholds.** Using the same endpoint and request format, test one file below the expected limit, one right near the limit, and one above it. Also test multiple files to uncover total-request limits. Do not rely solely on file size shown in the UI.
5. **Isolate by environment.** In staging, compare the proxied path against a controlled internal path. If only the proxied path fails, check proxy/gateway limits. If requests reach Tomcat and the multipart parser rejects them, inspect Servlet or Spring configuration. If failures happen intermittently, compare configs across instances and routes.
6. **Change one layer and retest.** After each change, confirm the new config was loaded, replay the failing request, and inspect logs of the modified layer. Avoid raising all limits simultaneously, which obscures the cause and widens resource consumption exposure.

## 5. Aligning Limits with a Clear Policy

Suppose the product allows up to 100 MiB per file and 110 MiB per multipart request. Thresholds can be structured as:

| Layer | Example limit | Rationale |
|---|---:|---|
| Application: per file | 100 MiB | Business rule for a single file |
| Application: entire request | 110 MiB | Leaves room for multipart overhead and extra fields |
| Nginx/Ingress | 115 MiB | Slightly higher than the application's total-request limit |
| Tomcat `maxPostSize` | 110 MiB if form parameter parsing is needed | Lets the container parse the supported form body volume |
| Tomcat `maxSwallowSize` | Aligned with max allowed request and connection close policy | Lets Tomcat drain remaining body when a request is rejected |

These are examples, not universal defaults. The effective limit is normally the lowest limit among layers that actually inspect that body type. Note that `maxSwallowSize` does not participate in upload acceptance limits; it controls post-abort draining.

When documenting the policy, specify three values: max single-file size, max total-request size, and max file/part count. Pick explicit units and convert to bytes when comparing. For example, 100 MiB is `104857600` bytes; 110 MiB is `115343360` bytes. Do not treat `100MB`, `100m`, and `100000000` as if they always denote the exact same byte count.

If uploads pass through multiple Tomcat instances or ingress replicas, deploy uniform settings across all instances. Some requests succeeding while others fail with the identical file is a classic sign of config drift across nodes, routes, or release versions.

## 6. Testing After Changes

You can use `curl` to test a multipart endpoint from an authorized environment:

```bash
curl -v \
  -F "file=@./sample-99m.bin" \
  https://app.example.internal/api/files
```

Repeat with a file right at the threshold and one exceeding it. Prepare test files of known sizes; never use customer data or sensitive files. Record status, response headers, request ID, and logs at every layer.

A minimal test suite should cover:

- File below single-file limit: request succeeds.
- File right at the limit: verifies byte math and units.
- File above single-file limit: application rejects per design and returns an actionable error.
- Multiple files where each is valid individually but total request exceeds limit: entire request is rejected.
- Many small fields or parts: verifies part/parameter count limits independently of byte limits.
- Early-rejected upload: verifies the client receives the intended response, the connection is not unexpectedly reset, and Tomcat does not consume excessive resources.

If the application supports chunked or resumable uploads, test individual chunk size, assembled total file size, chunk ordering, timeouts, and resume after disconnect separately. A single chunk request limit is not the same as the final assembled file limit.

## 7. Common Configuration Mistakes

**Increasing only the Nginx limit.** Requests reach Tomcat, but Spring still rejects them due to lower `max-file-size` or `max-request-size`. Align every relevant layer.

**Increasing `maxSwallowSize` to allow larger files.** This attribute only controls how much body Tomcat drains after request processing stops. Adjust multipart limits or the limit at the layer actually rejecting the file.

**Increasing `maxPostSize` for all upload types.** This attribute governs parsing POST bodies into parameters. For raw streams read via `getInputStream()`, check limits in the application, proxy, and stream readers.

**Setting per-file limit equal to per-request limit.** Multipart overhead and extra fields can push total request size over the limit even when every file is valid. Define the two values separately.

**Setting unlimited values to silence errors.** Values like `-1` or `0` mean different things depending on the attribute and product. They can allow an endpoint to accept massive bodies, risking exhaustion of temp disk, memory, bandwidth, or worker threads. Use them only when the component's docs confirm the exact semantics and compensating controls exist.

**Updating only one node.** When traffic is load-balanced across multiple Tomcat or ingress replicas, inconsistent settings cause sporadic failures. Verify effective config on all instances post-deployment.

**Ignoring route-specific overrides.** A specific Nginx `location`, Ingress rule, or app config may override global limits. Check the exact hostname, path, HTTP method, and deployed version serving the request.

## 8. Protecting Resources When Allowing Large Uploads

Raising limits means accepting and processing more data. Cap sizes to business needs, authenticate and authorize before saving files, enforce per-user or per-tenant quotas, bound concurrent uploads, and set appropriate timeouts. Monitor temp disk space, memory, bandwidth, processing time, and upload failure rates.

Avoid buffering entire files into the JVM heap when unnecessary. Prefer streaming to temporary storage or object storage, check free space before writing, remove temp files when requests fail, and run orphan-file cleanup jobs. Validate file types by inspecting actual content, sanitize filenames, prevent path traversal, and scan for malware per security policy. Never blindly trust client-supplied extensions or `Content-Type` headers.

For very large files, consider direct-to-object-storage uploads via short-lived signed URLs or chunked/resumable protocols. This offloads Tomcat, though you still need total-size caps, access controls, URL expiration, and post-upload verification.

When returning errors to clients, provide actionable messages such as the maximum allowed size and a request ID for support lookup. Never return stack traces, internal paths, or sensitive configuration details in responses.

## 9. Troubleshooting Checklist

- [ ] Identify the exact failing request: route, method, file count, individual file sizes, and total request size.
- [ ] Locate the layer emitting the response or exception using request IDs and timestamped logs.
- [ ] Inspect limits at CDN/WAF/gateway, load balancer, ingress/reverse proxy, Tomcat, and the application.
- [ ] Distinguish `max-file-size`, `max-request-size`, `maxPostSize`, `maxSwallowSize`, and part/parameter count limits.
- [ ] Convert all values to bytes, account for multipart overhead, and determine the effective threshold.
- [ ] Update configuration on the right route and uniformly across all instances.
- [ ] Test below threshold, at threshold, above threshold, and multi-file cases.
- [ ] Verify client responses, logs, connection behavior, temp disk space, and resource usage on rejected requests.

When handled properly, the operations team can state which component rejected the request, which limit was exceeded, and which setting needs adjustment. Maintaining a clear size policy across proxy, Tomcat, and application makes 413 errors predictable, testable, and observable in production.
