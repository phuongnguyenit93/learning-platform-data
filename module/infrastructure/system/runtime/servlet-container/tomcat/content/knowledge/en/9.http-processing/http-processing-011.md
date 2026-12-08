# Multipart Upload, Temporary Files, and Size Limits

HTTP multipart upload allows clients to transmit multiple data parts in a single request, typically combining form fields with one or more files. In Java applications running on Tomcat, the Servlet container parses `multipart/form-data`, enforces servlet-level limits, and may spool file contents to temporary disk storage before the application reads them.

For safe production uploads, limits must be configured across multiple layers: reverse proxy or API gateway, Tomcat Connector, Servlet multipart configuration, and application framework. You also need to manage temporary directories, file permissions, disk space, retention times, filenames, file contents, and failure handling when uploads abort or exceed limits.

## 1. How Does Multipart Upload Work?

Browsers or HTTP clients typically send files via `POST` with content type `multipart/form-data`. The body is divided into multiple parts, each separated by a boundary and carrying its own headers. One part may hold a text field while another holds file bytes.

Conceptual request example:

```http
POST /documents HTTP/1.1
Host: app.example.com
Content-Type: multipart/form-data; boundary=----UploadBoundary7MA4YWxk

------UploadBoundary7MA4YWxk
Content-Disposition: form-data; name="category"

invoice
------UploadBoundary7MA4YWxk
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

<binary file content>
------UploadBoundary7MA4YWxk--
```

The boundary lets the parser locate the start and end of every part. Each part can carry `Content-Disposition`, field name, filename, and content type. Client-supplied values are untrusted: filenames can be spoofed, content types can be wrong, and actual content may not match the declared format.

Typical processing flow:

```mermaid
flowchart TD
    A[Client sends multipart/form-data] --> B[Proxy / Gateway validates request]
    B --> C[Tomcat Connector receives HTTP body]
    C --> D[Servlet multipart parser]
    D --> E{Part exceeds limit?}
    E -->|Yes| F[Reject request / return error]
    E -->|No| G[Part held in memory or temp file]
    G --> H[Application reads and validates content]
    H --> I[Move file to permanent storage]
    I --> J[Clean up temp file and finish request]
```

Multipart parsing may occur when the application calls `getParts()`/`getPart()` or when a framework accesses multipart data. Depending on configuration, some data remains in memory while larger parts spool to temporary files. Therefore, receiving a request does not mean the file has been safely persisted in permanent storage.

## 2. Multipart Configuration in the Servlet API

The Servlet API provides `@MultipartConfig` or `<multipart-config>` in `web.xml` to configure multipart handling for a servlet. Four core attributes:

| Attribute | Meaning |
|---|---|
| `location` | Directory used for temporary files when the container spools parts to disk |
| `maxFileSize` | Maximum size of a single file part in bytes |
| `maxRequestSize` | Maximum size of the entire multipart request in bytes |
| `fileSizeThreshold` | Part size threshold in bytes before the container spills from memory to temporary disk storage |

Annotation example:

```java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/documents")
@MultipartConfig(
    location = "/var/lib/myapp/upload-tmp",
    fileSizeThreshold = 1024 * 1024,
    maxFileSize = 20L * 1024 * 1024,
    maxRequestSize = 25L * 1024 * 1024
)
public class DocumentUploadServlet extends HttpServlet {
    // Handle multipart request
}
```

In this example:

- A single file may be up to 20 MiB.
- Total multipart request size may be up to 25 MiB, including all parts and multipart overhead.
- Parts smaller than 1 MiB may remain in memory; larger parts spill to temporary storage per container mechanism.
- Temporary files are written inside the specified directory when spilled to disk.

These numbers are illustrative. Account for multiple files in one request, metadata fields, boundaries, and headers. If allowing 3 files of 20 MiB each, `maxRequestSize` must accommodate the combined file sizes plus overhead; you cannot set a 25 MiB total request limit and expect three 20 MiB files to succeed.

### 2.1. Configuration in `web.xml`

Without annotations, configure multipart settings in the deployment descriptor:

```xml
<servlet>
    <servlet-name>documentUpload</servlet-name>
    <servlet-class>com.example.DocumentUploadServlet</servlet-class>
    <multipart-config>
        <location>/var/lib/myapp/upload-tmp</location>
        <max-file-size>20971520</max-file-size>
        <max-request-size>26214400</max-request-size>
        <file-size-threshold>1048576</file-size-threshold>
    </multipart-config>
</servlet>

<servlet-mapping>
    <servlet-name>documentUpload</servlet-name>
    <url-pattern>/documents</url-pattern>
</servlet-mapping>
```

Attach multipart configuration to the servlet responsible for handling multipart requests. Configuring a different servlet does not automatically enable multipart across other endpoints. If mixing annotations and `web.xml`, determine which source takes precedence and avoid conflicting definitions.

## 3. Reading Parts with the Servlet API

Once a servlet has multipart enabled, it reads parts via `getPart()` or `getParts()`.

```java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;
import java.io.IOException;
import java.io.InputStream;

public class DocumentUploadServlet extends HttpServlet {

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws ServletException, IOException {

        Part filePart = request.getPart("file");
        if (filePart == null || filePart.getSize() == 0) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST,
                    "File is required");
            return;
        }

        try (InputStream input = filePart.getInputStream()) {
            // Validate and transfer the stream to controlled storage.
            // Do not trust getSubmittedFileName() as a storage path.
        }

        response.setStatus(HttpServletResponse.SC_CREATED);
    }
}
```

`Part.getSubmittedFileName()` returns the filename declared by the client. Never use it directly to construct a filesystem path, as it can contain path traversal sequences, control characters, collisions, or special characters. Generate a server-controlled storage key and keep the sanitized original filename as display metadata if needed.

`Part.write()` can persist a part to disk, though you must understand target path resolution and container behavior when the part already sits in temporary storage. For tighter control, stream bytes to your designed storage layer while handling errors and cleanup.

## 4. Temporary Storage and `fileSizeThreshold`

The multipart parser needs somewhere to hold part data during request processing. Depending on `fileSizeThreshold`, parts stay in memory or write to temporary files.

- `fileSizeThreshold = 0`: the container may write parts directly to disk rather than buffering them in memory.
- Positive threshold: small parts stay in memory up to the threshold; larger parts spill to temporary disk storage.
- `location`: sets the temp directory when the container writes parts to files. If omitted, the container uses its configured temporary directory.

Do not assume temporary files always live at a fixed path like `CATALINA_BASE/temp`. Actual paths depend on `location`, Context configuration, and how the container provides its temp directory. Configure an explicit path when you need strict disk quota and permission control, and verify behavior on your Tomcat version.

### 4.1. Choosing a Temporary Directory

The temporary directory should:

- Reside on a filesystem with appropriate quotas or capacity caps.
- Allow read/write only for the Tomcat service account, restricting other users.
- Never be exposed via static web resources or reverse proxies.
- Have enough headroom for concurrent uploads and uncollected temp files.
- Be covered by disk usage monitoring and orphan-file cleanup jobs after crashes.
- Sit outside deployment artifact directories to avoid accidental packaging or exposure.

Example directory setup on Linux:

```bash
sudo install -d -o tomcat -g tomcat -m 0700 /var/lib/myapp/upload-tmp
```

This assumes the service runs under user/group `tomcat`. Use the actual service account and filesystem permissions of your environment. On Windows, restrict directory ACLs to the Windows Service account running Tomcat.

### 4.2. Estimating Temporary Disk Space

Required capacity depends on concurrent uploads, request sizes, processing durations, and whether the application copies temp files to secondary staging areas.

A simple estimate:

\[
Disk_{temp} \approx ConcurrentUploads \times AvgTempBytes
\]

For example, 20 concurrent uploads averaging 15 MiB of temporary data each:

\[
20 \times 15\ MiB = 300\ MiB
\]

This covers only average in-flight temp data. Add headroom for traffic bursts, max-sized uploads, stalled transfers, aborted requests, and orphan files left after failures. If the application also retains copies in quarantine or staging storage, account for those copies too.

## 5. Size Limits Across Multiple Layers

An upload passes through several components, each enforcing its own limits. A request succeeds only if it stays within every enforced limit.

```mermaid
flowchart LR
    CLIENT[Client] --> PROXY[Proxy / Gateway limit]
    PROXY --> CONNECTOR[Tomcat Connector]
    CONNECTOR --> SERVLET[Servlet multipart limits]
    SERVLET --> FRAMEWORK[Framework limits]
    FRAMEWORK --> APP[Application validation]
    APP --> STORAGE[Storage quota]
```

| Layer | Example limits | Role |
|---|---|---|
| Client | Form or SDK limits | Rejects oversized files before upload, though not a security boundary |
| Reverse proxy / ingress | Nginx `client_max_body_size`, gateway body limit | Blocks oversized requests before reaching Tomcat |
| Tomcat Connector | `maxPostSize`, `maxSwallowSize`, version-specific parameter/part limits | Controls parameter parsing and body swallowing on rejected requests |
| Servlet multipart | `maxFileSize`, `maxRequestSize`, `fileSizeThreshold` | Caps single file part, total multipart request, and spill threshold |
| Framework | e.g., Spring Boot `spring.servlet.multipart.*` | Configures application multipart resolver / Servlet registration |
| Application | Allowed file types, user/tenant quotas, business rules | Validates file contents and upload authorization |
| Storage | Bucket, filesystem, or object store quotas | Caps permanent storage consumption |

Never configure only a single layer. If the proxy allows 100 MiB while the Servlet allows 20 MiB, the proxy may buffer a huge payload before Tomcat rejects it. Conversely, if the proxy caps at 10 MiB while the application expects 20 MiB, the proxy blocks legitimate uploads early.

## 6. Understanding Tomcat's `maxPostSize`

`maxPostSize` is a Connector attribute controlling how much POST data Tomcat parses into request parameters for cases like `application/x-www-form-urlencoded` and `multipart/form-data`. It is not a universal limit on every byte of every HTTP request body.

This is a frequent point of confusion: setting `maxPostSize="52428800"` does not replace `maxFileSize` and `maxRequestSize` in Servlet multipart configuration. Servlet-level limits still must be configured for upload requirements.

Connector example:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxPostSize="52428800"
           maxSwallowSize="2097152" />
```

Values are illustrative and must be verified per version. Never set `maxPostSize` to huge or unlimited values without evaluating the risk of requests carrying excessive parameters/parts and parsing overhead.

`maxSwallowSize` bounds how many body bytes Tomcat reads and discards (swallows) after deciding to reject a request or stop reading its body. It does not configure the accepted upload size. If remaining body bytes exceed what Tomcat is willing to swallow, the connection may close and the client may miss the error response. Weigh client experience, keep-alive behavior, and resource protection when sizing this value.

Some Tomcat versions add limits on part counts and part header sizes, such as `maxPartCount` and `maxPartHeaderSize`. These protect against multipart requests with thousands of parts or oversized part headers. Check your exact Tomcat release documentation for attribute names, defaults, and availability.

## 7. Multipart Limits in Spring Boot

In Spring Boot using embedded Tomcat and `spring-boot-starter-web`, multipart can be configured in `application.yml`:

```yaml
spring:
  servlet:
    multipart:
      enabled: true
      location: /var/lib/myapp/upload-tmp
      max-file-size: 20MB
      max-request-size: 25MB
      file-size-threshold: 1MB
```

Common properties:

- `enabled`: enables or disables automatic multipart support.
- `location`: temporary directory for multipart files.
- `max-file-size`: maximum size of one uploaded file.
- `max-request-size`: maximum size of the entire multipart request.
- `file-size-threshold`: threshold before parts spill to disk.

Spring Boot maps these properties onto Servlet multipart configuration and Spring's multipart handling. Property names and defaults can vary across releases; check metadata/documentation for your Spring Boot version. If your application registers custom `MultipartConfigElement`, `MultipartResolver`, or servlet registrations, verify which settings actually take effect.

Controller example:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
public class DocumentController {

    @PostMapping("/documents")
    public ResponseEntity<String> upload(
            @RequestParam("file") MultipartFile file) {

        if (file.isEmpty()) {
            return ResponseEntity.badRequest().body("File is empty");
        }

        // Validate content and transfer to controlled storage.
        return ResponseEntity.status(HttpStatus.CREATED)
                .body("Upload accepted");
    }
}
```

`MultipartFile` is Spring's abstraction. Avoid calling `getBytes()` on large files because it allocates an entire byte array on the heap. For large uploads, stream the input or transfer directly to controlled storage to avoid duplicating memory.

## 8. Limits at Reverse Proxies and Gateways

Proxies are often the first tier to reject oversized bodies. Nginx example:

```nginx
server {
    client_max_body_size 25m;

    location /documents {
        proxy_pass http://tomcat_backend;
    }
}
```

If a request exceeds `client_max_body_size`, Nginx normally returns HTTP 413 before forwarding to Tomcat. Some proxies buffer request bodies to their own temp directories before proxying; therefore, manage temp disk space for both the proxy and Tomcat.

When using an ingress controller or API gateway, body limits are set via policies, annotations, or route configs. Property names vary by product; check documentation for your gateway.

If a proxy buffers requests, Tomcat rejecting a multipart request does not mean the proxy avoided spending disk or network bandwidth. If the proxy streams requests directly, backpressure and client-disconnect behavior differ. Test with large payloads and aborted uploads to verify real behavior.

## 9. Handling Limit-Exceeded Errors

When a file or request exceeds limits, failures can arise at the proxy, Connector, Servlet container, or framework. Depending on layer and timing, the client may see HTTP 413, 400, or an application-mapped error response; in some cases, the connection closes before a complete response is sent.

In Servlet applications, calling `getPart()` or `getParts()` can throw an exception when multipart limits are exceeded. In Spring, you may encounter `MaxUploadSizeExceededException` or multipart parsing exceptions. Do not couple logic to a single exception class across all layers and versions.

Handle errors consistently:

- Return a clear message stating the file or request exceeded allowed limits.
- Never expose stack traces, temp directory paths, or filesystem details to clients.
- Log payload size, endpoint, correlation ID, and rejecting layer; avoid logging file contents or sensitive data.
- Never mark an upload complete before the file is safely transferred to permanent storage and verified.
- Clean up temporary resources if the application created any before failing.

Spring error handler example:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.multipart.MaxUploadSizeExceededException;

@RestControllerAdvice
public class UploadExceptionHandler {

    @ExceptionHandler(MaxUploadSizeExceededException.class)
    public ResponseEntity<String> handleTooLarge(
            MaxUploadSizeExceededException exception) {
        return ResponseEntity.status(HttpStatus.PAYLOAD_TOO_LARGE)
                .body("Uploaded content exceeds the allowed size");
    }
}
```

A different exception or status may occur if rejection happens before Spring receives the request. Test responses end-to-end across client → proxy → Tomcat → application.

## 10. Securing Filenames and File Contents

Uploaded files are untrusted input. Size limits protect only against resource exhaustion; they do not make a file safe.

Apply these security practices:

1. Never use the client-supplied filename as a direct storage path.
2. Generate a random or server-managed storage key.
3. Sanitize and validate any display filename; strip path separators, control characters, and special names.
4. Never trust client-supplied `Content-Type`; verify magic bytes or parse with a safe format-specific library.
5. Restrict extensions and content types per business rules, without relying solely on extensions.
6. Store uploaded files outside the web root and prevent direct execution.
7. Scan for malware or quarantine uploads per security requirements.
8. Enforce per-user/tenant quotas and cap concurrent uploads.
9. Protect upload endpoints with authentication, authorization, CSRF protection, and rate limiting.
10. Never expose newly uploaded files to other users before validation and scanning complete.

If accepting archive formats such as ZIP, defend against zip bombs, archive path traversal, excessive entry counts, and decompressed sizes exceeding limits. Upload size caps alone do not stop a small compressed archive from expanding into massive output.

## 11. Promoting Files from Temporary Storage to Permanent Storage

Temporary files exist only for request ingestion and parsing. After content validation, move the file to permanent storage such as a dedicated filesystem, object store, or document service.

A typical pipeline:

1. Receive the multipart part and verify actual size.
2. Generate a server-controlled storage key.
3. Write to a non-public quarantine or staging area.
4. Validate file format, checksum, malware scan, and business permissions.
5. Move or promote to permanent storage.
6. Persist metadata to the database in an appropriate transaction.
7. Delete temp files and clean up staging artifacts on success or failure.

Never mark database metadata as `AVAILABLE` before the object is durably stored. If storage and database updates span separate systems, use intermediate states, retries, or reconciliation jobs to handle partial failures.

For object storage, consider direct uploads via pre-signed URLs when the architecture permits. This offloads bandwidth and temp disk from Tomcat, though you must still constrain size, content type, URL expiration, write permissions, and post-upload verification.

## 12. Cleanup and Temporary File Lifecycle

The Servlet container manages temporary files created during multipart parsing and cleans them up per the request/part lifecycle. Applications must never assume temporary files outlive the request or explicit cleanup.

Guidelines:

- When using `Part.getInputStream()`, close the stream promptly after reading.
- When using `Part.write()`, verify target path semantics; never treat temp storage as durable storage.
- With Spring `MultipartFile`, do not retain temp file references or paths for post-request background jobs if the container/framework deletes temp files when the request ends.
- For asynchronous background processing, copy the file to durable storage first, then pass the storage key to the worker.
- Run scheduled cleanup for orphan files in staging/quarantine using clear age, state, and ownership rules.
- Never recursively wipe Tomcat's temp directory while the instance is running.

If the JVM is killed, power fails, or a filesystem errors out, normal cleanup can be skipped. Monitor disk usage and run safe orphan-cleanup jobs that avoid deleting files still used by active requests.

## 13. Large Uploads and Streaming

For large files, avoid loading the entire payload onto the heap via `getBytes()` or repeatedly copying byte arrays. Use streaming or direct-to-storage uploads to reduce heap pressure.

However, streaming in a controller does not guarantee the entire pipeline streams without buffering. The multipart parser may buffer or spool parts to temp files before the controller sees `MultipartFile`/`Part`, and proxies may also buffer requests. Verify behavior at every tier.

For very large or long-running uploads:

- Configure appropriate request and idle timeouts.
- Consider chunked/resumable uploads with an upload ID and per-chunk checksums.
- Persist upload state outside the JVM so uploads survive restarts.
- Limit total size, chunk counts, upload session TTLs, and concurrent uploads.
- Assemble chunks only after verifying sequence order, checksums, and ownership of the upload ID.
- Handle client disconnects and clean up abandoned chunks.

## 14. Calculating and Selecting Limits

Base limits on business requirements and resource budgets. Example design:

| Requirement | Illustrative value |
|---|---:|
| Max single file size | 20 MiB |
| Max files per request | 3 |
| Max total request size | 65 MiB |
| Temp spill threshold | 1 MiB |
| Target concurrent uploads | 10 |
| Minimum temp disk for max-sized uploads | ~650 MiB plus headroom |

A 65 MiB total request limit leaves room for ~60 MiB of files plus metadata and multipart overhead. The temp disk estimate assumes all concurrent uploads hit the limit simultaneously; add headroom for staging copies, slow uploads, and delayed cleanup.

Limits across tiers must align:

\[
ProxyLimit \ge ServletMaxRequestSize
\]

This ensures valid requests reach the application per policy while the proxy still protects infrastructure with its own cap. Connector `maxPostSize` must accommodate Tomcat's parameter parsing needs for your version, without acting as a substitute for Servlet `maxRequestSize`. Storage quotas must cover retained uploads over your business retention window.

Never set every limit to "unlimited". A multipart request can pack thousands of tiny parts, huge part headers, or massive payloads that exhaust CPU, memory, disk, or threads without tripping a single unconfigured threshold.

## 15. Monitoring and Troubleshooting Uploads

Metrics to track:

| Metric | Meaning |
|---|---|
| Upload request count | Number of upload requests by endpoint and tenant |
| Upload bytes | Total uploaded bytes over time |
| Rejected upload count | Requests rejected due to limits or validation failures |
| Upload duration | Time spent receiving, parsing, scanning, and storing |
| Temp directory usage | Disk bytes and inode utilization |
| Temp file age/count | Aged temp files or abnormal file accumulation |
| Storage failure rate | Failures writing to object store, filesystem, or metadata DB |
| Concurrent uploads | Active uploads and pressure on threads/disk/network |

Never put filenames, tokens, file contents, or personal data in metric labels. Use correlation IDs to link logs across proxy, Tomcat, and application.

| Symptom | Possible cause | What to check |
|---|---|---|
| Client receives HTTP 413 before app runs | Proxy/gateway body limit | Inspect proxy access/error logs and route policy |
| Upload fails when calling `getPart()` | `maxFileSize`, `maxRequestSize`, or Tomcat multipart limits | Check Servlet multipart config and Connector |
| Temp disk fills up | High upload concurrency, large files, delayed cleanup, or orphan files | Check `location`, quotas, file ages, and open handles |
| Heap spikes during upload | High threshold, `getBytes()`, multiple byte copies | Inspect heap, multipart parser, and stream handling |
| Temp file missing after request completes | Application passed temp path to background worker | Move file to durable storage before ending the request |
| Request fails after proxy finishes buffering | Proxy accepted body but Tomcat/Servlet rejected it | Compare limits and logs across every tier |
| Upload succeeds yet file missing from storage | Metadata written early, storage move failed, or wrong cleanup | Check transaction states, storage keys, and reconciliation |
| Uploads hang for long periods | Slow clients, proxy timeouts, slow disk I/O, or slow virus scan | Inspect request durations, network, temp disk, and scanner |

## 16. Production Checklist

- Define maximum single-file size, total request size, and part counts.
- Configure Servlet multipart settings (`maxFileSize`, `maxRequestSize`, `fileSizeThreshold`, `location`).
- Align reverse proxy/gateway body limits and timeouts.
- Understand `maxPostSize` and `maxSwallowSize`; never treat them as Servlet multipart limits.
- Verify part/header limits supported by your running Tomcat version.
- Place the temp directory on a quota-controlled filesystem with least-privilege permissions and monitoring.
- Never store uploaded files inside the web root.
- Never trust client-supplied filenames, content types, or extensions.
- Generate server-side storage keys, validate file contents, and quarantine/scan as required.
- Stream large files instead of calling `getBytes()`.
- Move files to permanent storage before background processing or request completion.
- Clean up temp files and orphan files safely.
- Test uploads at the limit, over the limit, multi-file uploads, client disconnects, and disk-full failures.
- Monitor temp disk usage, upload durations, rejection rates, and storage errors.

## 17. Knowledge Check

1. How is a multipart request split into parts, and what data can each part carry?
2. Distinguish `maxFileSize`, `maxRequestSize`, and `fileSizeThreshold`.
3. Why does `maxPostSize` not replace Servlet multipart limits?
4. What behavior does `maxSwallowSize` control when Tomcat rejects a request?
5. Why should `getSubmittedFileName()` never be used directly as a filesystem storage path?
6. If an upload is processed asynchronously after the HTTP request finishes, what must happen to the temporary file?
7. A request carries three files of 20 MiB each. Why must `maxRequestSize` be larger than 20 MiB?
8. Which layers should be checked when a client receives HTTP 413?
9. Why does streaming inside a controller not guarantee the proxy and multipart parser are not buffering the file?
10. Design a safe cleanup strategy for temp files left behind if Tomcat is killed unexpectedly.

## 18. Conclusion

Multipart uploads flow through the proxy, Tomcat Connector, Servlet multipart parser, and application code. `maxFileSize`, `maxRequestSize`, and `fileSizeThreshold` govern how the Servlet processes files and requests, while `location` defines temporary storage. Proxy, Connector, and storage limits each protect distinct layers, so configure them consistently and understand the exact roles of `maxPostSize` and `maxSwallowSize`. In production, secure temp directories, validate filenames and contents, move data to permanent storage before background work, clean up all resources, and monitor disk usage so large uploads never exhaust Tomcat's heap or filesystem.
