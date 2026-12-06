# Receiving Files via Multipart and Limiting Data Stored in Flow

In a multi-step web journey, users may upload a contract, supporting document photo, or attachment on one screen and review details before confirming. Spring Web Flow manages the journey's states and transitions; Spring MVC together with the Servlet container handles the multipart portion of the request. Your design must coordinate both parts to receive files reliably, enforce size limits, and keep flow executions lightweight and restorable.

This lesson belongs to the **Form Binding** chapter of the **SPRING_WEB_FLOW** module. The focus is binding a file field to a form, configuring the multipart resolver and Servlet-level limits, and processing file contents immediately during the upload request. The flow should keep only reference keys and metadata needed for later steps, never large payloads in journey state.

## Learning Outcomes

After this lesson, you will be able to:

- Explain how multipart requests travel through the Servlet container, Spring MVC, and Spring Web Flow.
- Configure **StandardServletMultipartResolver** and file size limits.
- Create a JSP form with **enctype="multipart/form-data"** and bind a file input to **MultipartFile**.
- Process the file inside a flow transition and store metadata/references instead of holding file contents.
- Distinguish per-file limits, total request limits, and flow-state storage budgets.
- Clean up temporary data when users cancel, when the flow completes, or when the process expires.
- Test valid uploads, oversized payloads, invalid formats, and repeated submissions.

## 1. Which Components Does a Multipart Request Pass Through?

An HTML form submits files only when using POST and **multipart/form-data** encoding. The browser splits the request into multiple parts: text fields, file parts, and metadata for each part. The Servlet container parses multipart content per servlet configuration.

In Spring MVC integration, Spring looks up **MultipartResolver** by the default bean name **multipartResolver** inside DispatcherServlet's web application context. **StandardServletMultipartResolver** delegates to the Servlet container's multipart support. Once the request is parsed, Spring Web Flow receives it via the handler adapter and processes the event on the corresponding flow execution.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as Servlet container
    participant D as DispatcherServlet
    participant M as MultipartResolver
    participant H as FlowHandlerAdapter
    participant F as FlowExecutor
    participant S as DocumentService
    participant R as File storage

    B->>C: POST multipart/form-data
    C->>D: Forward request
    D->>M: Parse multipart
    M-->>D: Request with file part
    D->>H: Dispatch flow request
    H->>F: Resume flow execution
    F->>F: Bind form and receive upload event
    F->>S: Read MultipartFile in request
    S->>R: Stream file to temporary storage
    R-->>S: Storage key
    S-->>F: Metadata and reference
    F->>F: Store metadata in flowScope
~~~

The multipart resolver does not decide where business files live. It merely helps Spring read request parts. Content inspection, staging, malware scanning, and deciding when to commit remain application responsibilities.

If the request is not recognized as multipart, the file field may fail to bind as expected. If the container rejects the request for exceeding limits, it may fail before the flow transition ever runs. Configure and test both the Servlet layer and the flow layer.

## 2. Configuring the Multipart Resolver and Size Limits

In Spring MVC on Servlet 3.0+, register the resolver like this:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.multipart.support.StandardServletMultipartResolver;

@Configuration
public class MultipartConfig {

    @Bean(name = "multipartResolver")
    public StandardServletMultipartResolver multipartResolver() {
        return new StandardServletMultipartResolver();
    }
}
~~~

The bean must reside in the web application context serving **DispatcherServlet**. The name **multipartResolver** matters because Spring MVC looks up the resolver by this conventional bean name.

**StandardServletMultipartResolver** relies on Servlet multipart configuration. In apps using a Java-based Servlet initializer, set limits on servlet registration:

~~~java
import jakarta.servlet.MultipartConfigElement;
import jakarta.servlet.ServletRegistration;

import org.springframework.web.servlet.support.AbstractAnnotationConfigDispatcherServletInitializer;

public class WebAppInitializer
        extends AbstractAnnotationConfigDispatcherServletInitializer {

    @Override
    protected void customizeRegistration(
            ServletRegistration.Dynamic registration) {

        registration.setMultipartConfig(
                new MultipartConfigElement(
                        System.getProperty("java.io.tmpdir"),
                        10L * 1024 * 1024,
                        12L * 1024 * 1024,
                        1024 * 1024
                )
        );
    }

    // Configure root context, servlet context,
    // and servlet mappings as required by your app.
}
~~~

The example uses the **jakarta.servlet** namespace, suitable for Jakarta Servlet applications. If your project runs on an older Spring Framework and Servlet API generation, use the corresponding **javax.servlet** package instead. Never mix both namespaces in the same application.

The four parameters of **MultipartConfigElement** are:

| Parameter | Example value | Meaning |
|---|---:|---|
| Location | OS temp directory | Directory where the container may write temporary parts. Choose a dedicated writable folder outside the public web root. |
| Max file size | 10 MiB | Size limit for a single file part. |
| Max request size | 12 MiB | Total size limit for the entire multipart request, including parts and overhead. |
| File size threshold | 1 MiB | Threshold deciding whether the container keeps a part in memory or spills it to temp storage. Not a max file limit. |

In a Spring Boot application, configure equivalent limits via properties:

~~~properties
spring.servlet.multipart.max-file-size=10MB
spring.servlet.multipart.max-request-size=12MB
spring.servlet.multipart.file-size-threshold=1MB
spring.servlet.multipart.location=/var/tmp/booking-uploads
~~~

Spring Boot auto-configures multipart infrastructure from these properties under default setups. Do not manually define an extra resolver if your app already uses auto-configuration and needs no customization.

Choose limits based on document types, concurrency, and temp disk space. For example, if a single file can be up to 10 MiB and the form includes text fields, **max-request-size** must exceed the per-file limit with reasonable headroom. If a form accepts multiple files, the request cap must cover the combined size of all files plus other parts.

Servlet container limits are not the entire system. Reverse proxies, API gateways, hosting platforms, and load balancers may enforce their own request limits. Align those caps and monitor temp disk space to prevent errors during concurrent uploads.

## 3. Binding the File Field to a Form Model

Create a form object with a property receiving the file. Example:

~~~java
import org.springframework.web.multipart.MultipartFile;

public class DocumentUploadForm {

    private String description;
    private MultipartFile file;

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }

    public MultipartFile getFile() {
        return file;
    }

    public void setFile(MultipartFile file) {
        this.file = file;
    }
}
~~~

**MultipartFile** represents file content parsed by Spring from the request. It exposes original filename, content type, size, and an input stream to read content. This object is suited for handling within the current upload request.

A JSP view can submit the file and upload event like this:

~~~jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<h1>Upload Document</h1>

<form:form modelAttribute="uploadForm"
           action="${flowExecutionUrl}"
           method="post"
           enctype="multipart/form-data">

    <label for="description">Description</label>
    <form:input id="description" path="description"/>

    <label for="file">Select document</label>
    <input id="file"
           type="file"
           name="file"
           accept=".pdf,.png,.jpg,.jpeg"/>

    <button type="submit"
            name="_eventId_upload"
            value="upload">Upload</button>
</form:form>
~~~

Key points:

- **enctype="multipart/form-data"** tells the browser to send file contents as multipart data.
- **name="file"** must match the **file** property on the form model so data binding picks up the right part.
- **action="${flowExecutionUrl}"** submits the request to the current flow execution URL.
- **_eventId_upload** signals the **upload** event to the state transition handling the file.

The **accept** attribute only assists the browser's file picker UI. It is not a security control and does not stop requests from sending other formats. The server must still verify actual content.

If the app enables Spring Security CSRF, the form must submit the CSRF token per active security configuration. Uploading must also verify the user's permission for the target workflow and record.

## 4. Processing the File Inside the Transition

A flow can accept a file in the **upload** state and advance to a review screen after staging the file. Example:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="uploadForm"
         class="com.example.documents.DocumentUploadForm"/>

    <view-state id="upload"
                view="documents/upload"
                model="uploadForm">

        <transition on="upload" to="review">
            <evaluate
                expression="documentService.stage(
                    flowScope.uploadForm.file,
                    flowScope.uploadForm.description)"
                result="flowScope.stagedDocument"/>

            <set name="flowScope.uploadForm.file" value="null"/>
        </transition>

        <transition on="cancel" to="cancelled">
            <evaluate expression="documentService.discard(
                flowScope.stagedDocument)"/>
        </transition>
    </view-state>

    <view-state id="review" view="documents/review">
        <transition on="confirm" to="completed">
            <evaluate expression="documentService.confirm(
                flowScope.stagedDocument)"/>
        </transition>

        <transition on="cancel" to="cancelled">
            <evaluate expression="documentService.discard(
                flowScope.stagedDocument)"/>
        </transition>
    </view-state>

    <end-state id="completed" view="documents/completed"/>
    <end-state id="cancelled" view="documents/cancelled"/>
</flow>
~~~

In this example, **documentService.stage(...)** reads the **MultipartFile** during the upload-event request itself and saves the file to temporary storage. The service returns a descriptor for the staged file, stored in **flowScope.stagedDocument**. After staging succeeds, the form model's `file` property is reset to `null` so the flow does not continue holding a reference to the request-bound multipart object.

The **stagedDocument** object should contain only data needed for later steps, such as:

- Reference ID or storage key of the temporary file.
- Sanitized display filename.
- Verified size and content type.
- Checksum or version identifier if verification is needed.
- Processing status, e.g., pending confirmation or malware-scanned clean.

When the user confirms, **documentService.confirm(...)** promotes the temporary file to permanent storage or links it to the business record. When the user cancels, **documentService.discard(...)** deletes the temporary file and related metadata.

In production, handle mid-upload storage failures too. The service must close streams along all paths, remove partial temporary objects if saving fails, and return an appropriate error to the flow. If a flow can end via timeout or system failure without traversing the cancel transition, temporary storage needs a TTL or scheduled cleanup job to reclaim orphaned files.

## 5. Limiting Data Retained in the Flow

The single most important point is separating file contents from file reference metadata.

**Never retain the following in long-lived flow scope:**

- **MultipartFile** instances after the upload request completes.
- Large byte arrays like **byte[]** holding the entire file.
- Base64 strings of file contents.
- Open streams, request objects, or objects tied to temporary container resources.

These bloat flow executions, waste memory, and make execution snapshotting/restoration brittle. Some objects are tied to the HTTP request lifecycle and cannot be relied upon in subsequent requests.

Instead, store file bytes in proper storage and keep a tiny reference in the flow:

~~~java
public class StagedDocument {

    private String storageKey;
    private String displayName;
    private String contentType;
    private long size;
    private String checksum;
    private String status;

    // Constructors, getters, and setters
}
~~~

The storage service should stream data rather than calling **getBytes()** for large files:

~~~java
public StagedDocument stage(
        MultipartFile file,
        String description) throws IOException {

    if (file == null || file.isEmpty()) {
        throw new IllegalArgumentException("Please select a file");
    }

    // Check business limits before storing.
    // Generate a random storage key; never use the filename as a path.
    // Stream file.getInputStream() into temporary storage.
    // Close streams and return metadata plus storage key.
    return temporaryDocumentStorage.store(file, description);
}
~~~

**temporaryDocumentStorage.store(...)** is an application infrastructure service. It must close streams reliably, write files atomically/completely, and clean up partials on error. This snippet shows the processing structure; concrete storage depends on whether your app uses a private filesystem, object storage, or a document service.

Flow repository payload limits are separate from multipart request limits. A request may pass upload-layer limits yet still bloat flow state if the app stores file contents in scope. Conversely, keeping a short storage key in flow state is unaffected by uploaded file size. Verify upload limits and persisted flow-state sizes independently.

## 6. Validating Size and Content Type

Never rely solely on file extensions or browser-supplied content types. Both can be spoofed. A practical validation pipeline typically includes:

1. Verify the part exists and is non-empty.
2. Check size against business limits for that document category.
3. Sanitize the filename for display; never use the original filename directly as a filesystem path.
4. Inspect actual content or file signatures (magic bytes) against an allowlist of supported formats.
5. Scan for malware or run content-safety checks per system requirements.
6. Save to private temporary storage readable only by authorized users.
7. Move to official permanent storage only after the flow completes confirmation.

For example, if the system permits only PDF and JPEG/PNG images, inspect actual bytes to confirm the file belongs to those formats. Setting **accept=".pdf,.png,.jpg"** on the form never replaces server-side checks.

In addition to container caps, services may enforce tighter business limits. For instance, the container may accept up to 10 MiB while a specific document type caps at 5 MiB. The service must reject files exceeding business limits and return a message suitable for display in the view.

Also account for per-user or per-workflow quotas: total uploaded volume, attached file count, concurrent requests, and available temporary storage capacity. These limits prevent a single flow from exhausting resources.

## 7. Handling Upload Errors and Cleanup

Multipart failures can happen at multiple points. If a file exceeds **max-file-size** or the request exceeds **max-request-size**, the Servlet container may reject the request during multipart parsing. When that happens, the **upload** transition might never execute. Your app needs proper web-layer exception handling to present clear messages and let users retry.

Common pitfalls:

| Symptom | Where to check |
|---|---|
| File property is always null | Form lacks multipart encoding, mismatched field name, or `multipartResolver` registered in wrong context. |
| Request rejected before entering flow | File/request exceeds limits on Servlet container, reverse proxy, or gateway. |
| Upload succeeds yet next step cannot find file | Stored `MultipartFile` or request temp file instead of a durable storage key. |
| Flow state balloons after upload | Stored byte array, Base64, or file object in `flowScope`. |
| User cancels yet temp file lingers | Cancel transition did not invoke cleanup service or timed-out flows are never swept. |
| Concurrent uploads overwrite each other | Used original filename as storage name instead of unique storage key. |
| Valid extension hides malicious payload | Checked only filename or client-supplied content type. |

Temporary storage should have a clear time-to-live. Associate each staged object with its owning flow or record so only authorized users can confirm, download, or delete it. When the flow succeeds, the service promotes or binds the file to the business record. On cancel, the service deletes the temp file. For abandoned flows or expired sessions, a TTL-based cleanup job reclaims unreferenced files.

Never delete a file solely by trusting a storage key submitted from the client. Read the key from server-managed flow data and verify ownership before deleting or confirming.

## 8. Testing Uploads and Flow Limits

A strong test suite verifies multipart requests, binding, storage, and flow execution state.

| Case | Outcome to verify |
|---|---|
| Upload valid file under limit | `upload` event arrives, staging service is called, and flow retains only metadata/reference. |
| Empty file or no file selected | User sees message; no temp storage object created. |
| File exceeds per-file limit | Request rejected per config and app displays a clear error. |
| Total multipart exceeds request limit | Container rejects request; no fake flow state marks upload successful. |
| Format outside allowlist | Service rejects file and removes any temporary artifact if created. |
| User confirms | Temp file attaches to record or moves to permanent storage exactly once. |
| User cancels | Temp file deleted or marked for cleanup per policy. |
| Flow expires | Cleanup job reclaims unreferenced files. |
| Two concurrent upload flows | Each flow's storage key and data stay isolated without overwriting each other. |

In Spring MVC tests, use **MockMvc's multipart request builder** to construct requests with file parts. Preserve the same HTTP session and execution URL when simulating subsequent flow steps. Beyond in-app tests, run integration tests against a real Servlet container to verify multipart limits work end-to-end, since containers enforce those limits.

When verifying the flow holds no heavy payload, inspect objects stored in flow scope to confirm only metadata and a storage key exist. Also test mid-operation failure paths to ensure no orphaned temp files remain and no transition marks success when storage failed.

## 9. Long-Term Design Principles

Let the Servlet container and multipart resolver parse the request, let the document service validate and store contents, and let Spring Web Flow orchestrate upload, review, confirmation, and cancellation steps.

Process **MultipartFile** within the current upload request, stream contents to private storage, and clear the file reference from the form model right afterward. Keep only the storage key, metadata, and needed business status in flow state. Enforce limits at file, request, user, and infrastructure levels, backed by cleanup jobs for abandoned journeys.

This structure keeps flow executions lean and easily restorable while file bytes follow their own storage lifecycle. When the journey grows to include security scanning, approvals, or file replacement, you can add matching states and events without ever packing whole file contents into flow state.
