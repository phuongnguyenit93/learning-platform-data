# File Upload with Data Validation and Resource Cleanup in Spring Web Flow

## 1. Real-World Problem: One Upload Is an Entire Workflow

A file upload feature in an enterprise application rarely ends at receiving a file and writing it to disk. Users may upload an employee roster CSV, price list, or product catalog. The application must validate size, format, structure, and every data row; display errors so the user can fix them; require confirmation before importing officially; and clean up temporary files if the user cancels, the flow session expires, or the server fails.

Spring Web Flow (SWF) is well suited to orchestrate this multi-step workflow. A flow can guide the user through these states:

1. Select and upload a file.
2. Validate format, content, and per-row data.
3. Preview the results and errors.
4. Confirm the import or choose a different file.
5. Display the completion result.

Spring MVC parses the multipart request and supplies a `MultipartFile` object. Web Flow binds that object to the `view-state` model and lets a transition action process it. Once the current request finishes, the temporary multipart file managed by the Servlet/Spring layer is no longer a resource the flow can keep across requests. Therefore, the flow should hold a reference ID to a staged file, together with metadata and validation results, instead of keeping `MultipartFile` in `flowScope`.

This exercise uses an employee CSV import scenario. Each row contains an employee code, email, and department. The system accepts only UTF-8 CSVs, caps file size and row count, checks headers, required fields, emails, duplicate codes, and import permissions. Files are written to a quarantine area outside the web root; only after the user confirms does the application promote the data into the official import pipeline.

After completing this exercise, you will be able to:

1. Configure Servlet multipart parsing and Spring MVC `MultipartResolver` for a flow.
2. Bind `MultipartFile` to a `view-state` model and handle the file in a transition action.
3. Explain why `MultipartFile` must have request-scoped lifetime and why the model field should be `transient`.
4. Separate size, file type, CSV structure, and business-rule validation.
5. Stage files under server-generated names, store compact metadata in `flowScope`, and verify ownership on flow continuation.
6. Design cleanup for file replacement, flow cancellation, flow completion, session expiration, and server restarts.
7. Handle moving files from staging to permanent storage idempotently and recoverably.
8. Test successful uploads, data errors, oversized uploads, cancellation, expiration, and storage failures.

## 2. Upload Processing Architecture in Spring Web Flow

### 2.1. Separation of Responsibilities

A maintainable implementation usually splits responsibilities across four layers:

| Component | Responsibility |
|---|---|
| Servlet container | Parses multipart requests, enforces HTTP-level size limits, and manages the multipart parser's temporary files. |
| Spring MVC `MultipartResolver` | Wraps multipart requests into `MultipartHttpServletRequest` and exposes `MultipartFile` for data binding. |
| Spring Web Flow | Manages `view-state`s, model binding, events, transitions, review/confirm/cancel steps, and flow lifecycle. |
| Upload/import service | Inspects content, stages files, checks ownership, commits imports, and cleans up application-created resources. |

Never let flow XML manipulate byte streams, file paths, or SQL directly. The flow orchestrates the journey; services perform file and business operations.

### 2.2. End-to-End Flow

```mermaid
flowchart TD
    A["User selects CSV"] --> B["POST multipart/form-data"]
    B --> C["Servlet multipart parser"]
    C --> D["Spring MultipartResolver"]
    D --> E["Web Flow binds MultipartFile"]
    E --> F["Transition: upload"]
    F --> G["Validate and stage"]
    G --> H{"Data valid?"}
    H -- "No" --> I["Return row errors and delete staging"]
    I --> J["Choose another file"]
    H -- "Yes" --> K["Review preview"]
    K --> L{"User confirms?"}
    L -- "No / replace file" --> M["Discard staging"]
    M --> J
    L -- "Yes" --> N["Commit import"]
    N --> O["Result and receipt"]
    O --> P["Flow ends"]
    P --> Q["Cleanup deletes only uncommitted resources"]
```

During a single HTTP request, the Servlet container and `MultipartResolver` create the `MultipartFile` object. Web Flow binds the file into the model, and the transition action calls a service to copy its contents into an application-managed staging area and validate the data. When the flow moves to the next request, the model only needs to keep the staging ID and validation report. `MultipartFile` has finished its job during the upload request.

### 2.3. Two Distinct Kinds of Temporary Files

Distinguish between:

- **Multipart temporary file:** an intermediate file created by the Servlet container or multipart parser while reading the request. Its lifecycle and cleanup are managed by the multipart layer.
- **Application staging file:** a copy intentionally saved by the application into quarantine so the user can preview, confirm, or cancel across subsequent requests.

Never store the multipart parser's internal path in `flowScope`. Copy the contents to a staging area under a dedicated identifier, then store an `UploadId`/`UploadDraft` in the flow.

## 3. Multipart Configuration for Spring MVC

### 3.1. Registering StandardServletMultipartResolver

When integrated with Spring MVC, Spring Web Flow uses Spring MVC's `MultipartResolver`. A configuration based on the Servlet multipart API declares a bean named exactly `multipartResolver` in the `DispatcherServlet` application context:

```xml
<bean id="multipartResolver"
      class="org.springframework.web.multipart.support.StandardServletMultipartResolver" />
```

`DispatcherServlet` looks up the bean by the name `multipartResolver`. This resolver delegates to the Servlet container's multipart support; it does not define size limits by itself. Size limits and the temporary directory are configured on the servlet registration.

If your application uses a Commons FileUpload resolver or another resolver, keep the configuration aligned with your dependencies and container. Never register multiple `MultipartResolver`s for the same `DispatcherServlet`.

### 3.2. Declaring multipart-config in web.xml

For Servlet multipart parsing, the request-handling servlet must have multipart configuration enabled. The example below limits a file to 5 MiB, total request size to 6 MiB, and instructs the container to write temporary files to disk immediately:

```xml
<servlet>
    <servlet-name>Spring MVC Dispatcher Servlet</servlet-name>
    <servlet-class>
        org.springframework.web.servlet.DispatcherServlet
    </servlet-class>
    <load-on-startup>1</load-on-startup>

    <multipart-config>
        <location>/var/app/multipart-tmp</location>
        <max-file-size>5242880</max-file-size>
        <max-request-size>6291456</max-request-size>
        <file-size-threshold>0</file-size-threshold>
    </multipart-config>
</servlet>
```

These values are illustrative; choose limits based on business requirements, server resources, reverse proxies, and deployment platform constraints. The `location` directory must exist, have appropriate write permissions, and must never be served as web content. The request limit should exceed the file limit by enough margin for boundaries and form fields, while still enforcing an upper bound.

When using Java servlet registration, configure `MultipartConfigElement` while registering `DispatcherServlet`:

```java
@Override
protected void customizeRegistration(
        ServletRegistration.Dynamic registration) {

    MultipartConfigElement multipartConfig =
            new MultipartConfigElement(
                    "/var/app/multipart-tmp",
                    5L * 1024 * 1024,
                    6L * 1024 * 1024,
                    0);

    registration.setMultipartConfig(multipartConfig);
}
```

Do not enforce limits at only one layer. The reverse proxy/load balancer, Servlet container, Spring service, and CSV parser should each enforce appropriate limits. If a proxy rejects a request before it reaches the application, the flow cannot render a normal binding error; configure an appropriate HTTP-layer error response.

### 3.3. Distinguishing HTTP Limits from Business Limits

| Limit | Appropriate Layer | Example |
|---|---|---|
| Single part size | Servlet `multipart-config` | 5 MiB. |
| Total multipart request | Servlet `multipart-config` | 6 MiB. |
| Max request body | Reverse proxy/gateway | Matched to application and infrastructure limits. |
| CSV row count | Import service | 10,000 data rows. |
| Displayed errors | CSV validator | First 100 errors maximum. |
| Retention time awaiting confirmation | Staging repository/cleanup job | 30 minutes or per policy. |
| Total staging storage per user/tenant | Quota service | Based on byte volume and pending uploads. |

When a Servlet limit is exceeded, the container may reject or throw an exception before Web Flow ever receives a `MultipartFile`. When a business limit is exceeded after binding, the service can return an error message so the flow re-renders the screen.

## 4. Building the Upload Form and Flow Model

### 4.1. HTML Form Must Send multipart/form-data

The form must declare `enctype` and a file input whose `name` matches the model property:

```jsp
<form:form modelAttribute="uploadForm"
           method="post"
           enctype="multipart/form-data">

    <label for="file">Select CSV File</label>
    <input id="file"
           type="file"
           name="file"
           accept=".csv,text/csv" />

    <button type="submit" name="_eventId_upload">
        Upload and Validate
    </button>

    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form:form>
```

`accept` only helps the browser filter initial file selection; it is not a security control. Users can craft requests manually, so the server must still validate extensions, content, and data.

If the application enables Spring Security CSRF protection, the form must submit the CSRF token using the view technology's integration. Never disable CSRF just to make a multipart form work; check filter ordering and multipart parsing configuration instead.

### 4.2. Model Holds MultipartFile Only for the Current Request

Example model:

```java
package com.example.imports.flow;

import java.io.Serializable;

import org.springframework.web.multipart.MultipartFile;

public class UploadForm implements Serializable {

    private static final long serialVersionUID = 1L;

    private transient MultipartFile file;

    public MultipartFile getFile() {
        return file;
    }

    public void setFile(MultipartFile file) {
        this.file = file;
    }
}
```

`MultipartFile` is marked `transient` because it represents the upload payload of the current request. Flow executions can be serialized or snapshotted between requests; never include multipart wrappers or streams in serialized state. The transition action must read and process the file immediately during the upload request.

Once staging completes, the flow keeps a small DTO:

```java
public record UploadDraft(
        String uploadId,
        boolean accepted,
        long size,
        int rowCount,
        String detectedType,
        List<String> errors,
        Instant expiresAt
) implements Serializable {
}
```

This DTO contains no `MultipartFile`, `InputStream`, `File` handle, Servlet container temporary path, or open ORM entity. `uploadId` is a server-generated random ID; the service must still verify owner, tenant, status, and expiration every time this ID is used.

### 4.3. Why Not Store MultipartFile in flowScope?

A flow execution can span multiple requests. A `MultipartFile` is usually valid only while the multipart request is being processed; its stream may close and its temp file may be deleted by the resolver/container once the request finishes.

If you keep `MultipartFile` in `flowScope`:

- Execution serialization may fail or lose the payload because the field is `transient`.
- Subsequent requests may try to read a deleted temporary file.
- Flow snapshot/restore cannot reconstruct streams.
- The session may retain references to large payloads or invalid resources.

Use `MultipartFile` to copy content into staging; afterward keep `UploadDraft` containing the ID, status, size, row count, validation report, and expiration.

## 5. Defining the Upload Orchestration Flow

### 5.1. States and Transitions

The example flow has these states:

| State | Role |
|---|---|
| `uploadFile` | Renders the CSV selection form. |
| `routeUpload` | Decides whether to send the user to review or error feedback. |
| `uploadRejected` | Displays validation errors and lets the user choose another file. |
| `reviewUpload` | Displays valid row counts, errors, and a preview. |
| `imported` | Ends successfully and returns an import receipt. |
| `cancelled` | Ends due to user cancellation. |

Illustrative flow XML:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="uploadFile">

    <var name="uploadForm"
         class="com.example.imports.flow.UploadForm" />

    <view-state id="uploadFile"
                view="imports/upload"
                model="uploadForm">
        <binder>
            <binding property="file" />
        </binder>

        <transition on="upload" to="routeUpload">
            <evaluate
                expression="uploadWorkflow.stageAndValidate(
                    uploadForm.file, currentUser.name)"
                result="flowScope.uploadDraft" />
        </transition>

        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <decision-state id="routeUpload">
        <if test="uploadDraft.accepted"
            then="reviewUpload"
            else="uploadRejected" />
    </decision-state>

    <view-state id="uploadRejected"
                view="imports/upload-rejected">
        <transition on="chooseAnother" to="uploadFile" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="reviewUpload"
                view="imports/review-upload">
        <transition on="confirm" to="imported">
            <evaluate
                expression="uploadWorkflow.commit(
                    uploadDraft.uploadId, currentUser.name)"
                result="flowScope.importReceipt" />
        </transition>

        <transition on="replace" to="uploadFile">
            <evaluate
                expression="uploadWorkflow.discard(
                    uploadDraft.uploadId, currentUser.name)" />
            <set name="flowScope.uploadDraft" value="null" />
        </transition>

        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="imported">
        <output name="importId"
                value="flowScope.importReceipt.importId" />
    </end-state>

    <end-state id="cancelled" />

    <on-end>
        <evaluate
            expression="uploadWorkflow.discardIfUncommitted(
                flowScope.uploadDraft, currentUser.name)" />
    </on-end>
</flow>
```

This example focuses on responsibility boundaries. Bean names, view IDs, principal accessors, and events must match your application. You can replace `currentUser.name` with a service resolving the authenticated principal. Never read `ownerId` or `tenantId` from hidden form inputs.

### 5.2. What Happens When the upload Transition Runs?

1. Web Flow receives the `upload` event from the form.
2. The binder assigns `MultipartFile` to `uploadForm.file`.
3. The transition action invokes `uploadWorkflow.stageAndValidate`.
4. The service checks the file, creates a staged object, and validates CSV content.
5. The service returns an `UploadDraft` containing only metadata and normalized errors.
6. The flow stores `UploadDraft` in `flowScope`.
7. The decision state routes the user to `reviewUpload` or `uploadRejected`.
8. The request ends; the request's `MultipartFile` is no longer used.

Never carry `MultipartFile` across to the next request, store it in `conversationScope`, or pass its stream to a background thread.

### 5.3. Cancel Must Skip Binding

The `cancel` transition specifies `bind="false"`. This is essential when the user cancels the form: the binder does not need to bind or require a file before processing `cancel`.

If the binder/model has additional required fields, test cancel behavior in an integration test. A Cancel button should never fail simply because the user has not chosen a file yet.

## 6. Validating Files Before Parsing Data

### 6.1. Empty and Size Checks

First step in the service:

```java
private static final long MAX_UPLOAD_BYTES = 5L * 1024 * 1024;

private void validateBasic(MultipartFile file) {
    if (file == null || file.isEmpty()) {
        throw new UploadValidationException("No file selected.");
    }

    if (file.getSize() > MAX_UPLOAD_BYTES) {
        throw new UploadValidationException(
                "File exceeds the 5 MiB limit.");
    }
}
```

Service-level limits are still required even when the Servlet configures `max-file-size`. They protect alternative entry points and make business limits explicit. While copying the stream, count actual bytes read; do not rely solely on `file.getSize()`, as payloads can come from different implementations or change across layers.

### 6.2. Extension and Filename

For CSV imports, allow only the `.csv` extension after normalizing the name:

- Extract only the basename, discarding any client-sent directory path.
- Lowercase the extension using `Locale.ROOT`.
- Accept only `.csv`.
- Reject overly long names, control characters, and policy-disallowed filenames.
- Never use `originalFilename` as the storage path.
- Generate the server storage filename on the server, e.g., a UUID.

Keep the original filename only for escaped display or audit logging if required. Never concatenate it into a path using `resolve(originalFilename)`.

### 6.3. Content-Type Is Untrusted

`MultipartFile.getContentType()` returns the MIME type sent by the client. That value can be inaccurate or forged. Never accept a file solely because the header claims `text/csv`, and never reject a valid CSV merely because a browser sent `application/octet-stream`.

For CSV, validate content by decoding UTF-8 strictly per policy, parsing CSV syntax, and verifying headers/schema. For PDFs or images, add content/magic-byte detection or a specialized inspection library. Signature checks are one defensive layer, not sole proof that a file is safe.

### 6.4. Parser and Resource Limits

Even small files can expand into heavy workloads or cause parsers to exhaust CPU/memory. Enforce limits on:

- Maximum row count.
- Maximum field length and total line length.
- Maximum number of errors returned to the UI.
- Allowed column count.
- Parsing time.
- Number of active staged uploads per user/tenant.
- Decompressed size if the feature accepts archives.

If accepting ZIPs, check total extracted size, entry count, directory depth, and compression ratio; never decompress unbounded archives. Since this exercise accepts only CSV, archive extraction is unnecessary.

For file types requiring complex parsers or potentially carrying active content, consider sandboxed malware scanning and Content Disarm and Reconstruction (CDR) where appropriate. Enforce CPU, memory, and time limits on parsers/scanners, and keep file-parsing libraries up to date. Never send internal documents or personal data to public scanning services without a data-leakage assessment and organizational approval.

## 7. Validating CSV Structure and Data

### 7.1. Defining the Accepted Schema

Example CSV with header:

```csv
employeeCode,email,department
E-1001,an.nguyen@example.com,Engineering
E-1002,binh.tran@example.com,Finance
E-1003,chi.le@example.com,Operations
```

Data rules:

- Header must contain exactly three columns: `employeeCode`, `email`, `department`.
- Reject undeclared columns unless schema evolution is explicitly supported.
- `employeeCode` is required, matches the pattern, and is unique within the file.
- `email` is required and conforms to business format rules.
- `department` must belong to the active departments list.
- Enforce limits on row count, field length, and control characters.
- Never write rows into production tables during preview.

If the system supports optional columns, explicitly define which columns are optional and their default values. Never let the parser silently ignore misnamed columns or misalign columns.

### 7.2. Use a CSV Parser Instead of Splitting on Commas

CSV allows commas inside quoted fields, escaped quotes, and embedded newlines in certain dialects. Never use `String.split(",")` to parse real CSV data.

Use Apache Commons CSV or an approved CSV library. Conceptual example using Apache Commons CSV:

```java
try (Reader reader = Files.newBufferedReader(
        stagedPath, StandardCharsets.UTF_8);
     CSVParser parser = CSVFormat.RFC4180
        .builder()
        .setHeader()
        .setSkipHeaderRecord(true)
        .setTrim(true)
        .build()
        .parse(reader)) {

    for (CSVRecord row : parser) {
        // Validate columns, fields, and business rules.
    }
}
```

Exact `CSVFormat` configuration depends on library version. Explicitly define handling for UTF-8 BOM, blank lines, duplicate headers, unclosed quotes, and inconsistent column counts. If the library throws a parse exception, translate it into a line-numbered validation issue where possible; never return stack traces to users.

### 7.3. Row-by-Row Validation and Error Caps

A validator can return a structured report:

```java
public record RowIssue(
        long rowNumber,
        String field,
        String code,
        String safeMessage
) implements Serializable {
}

public record CsvValidationReport(
        boolean valid,
        long rowCount,
        int acceptedRows,
        List<RowIssue> issues
) implements Serializable {
}
```

Processing example:

```java
Set<String> employeeCodes = new HashSet<>();
List<RowIssue> issues = new ArrayList<>();
long rowNumber = 1;

for (CSVRecord row : parser) {
    rowNumber++;

    if (issues.size() >= MAX_VISIBLE_ERRORS) {
        break;
    }

    String code = row.get("employeeCode");
    String email = row.get("email");
    String department = row.get("department");

    if (!hasText(code)) {
        addIssue(issues, rowNumber, "employeeCode",
                "required", "Missing employee code.");
        continue;
    }

    if (!EMPLOYEE_CODE_PATTERN.matcher(code).matches()) {
        addIssue(issues, rowNumber, "employeeCode",
                "invalid", "Employee code format is invalid.");
    }

    if (!employeeCodes.add(code)) {
        addIssue(issues, rowNumber, "employeeCode",
                "duplicate", "Duplicate employee code in file.");
    }

    if (!emailValidator.isValid(email)) {
        addIssue(issues, rowNumber, "email",
                "invalid", "Invalid email address.");
    }

    if (!departmentService.isActiveDepartment(department)) {
        addIssue(issues, rowNumber, "department",
                "unknown", "Department does not exist or is inactive.");
    }
}
```

This snippet illustrates loop structure; add header validation, column-count checks, length limits, and exception handling. Cap `MAX_VISIBLE_ERRORS` to avoid returning hundreds of thousands of errors that exhaust memory or bloat the view. Clearly inform the user if validation stopped early due to the error limit.

### 7.4. Distinguishing Syntax, Data, and Business Errors

| Error Type | Example | Outcome |
|---|---|---|
| Unreadable file | Bad encoding or malformed CSV quotes | Reject file, ask user to re-upload. |
| Invalid schema | Missing `employeeCode` column | Report header error, do not import data. |
| Field error | Invalid email | Record error by row and column. |
| Intra-file duplicate | Two rows share an `employeeCode` | Report duplicate row, do not commit. |
| System data mismatch | Department is no longer active | Report business validation error. |
| Authorization error | User lacks permission to import into tenant | Reject at service authorization check. |
| Infrastructure failure | Failed to write staging storage | Report temporary error, clean up partial artifacts. |

Flow conversion/validation does not replace service-level data checks. At import confirmation, the service must re-verify conditions that may have changed while the user reviewed the preview.

## 8. Safe File Staging and Creating UploadDraft

### 8.1. Never Use the Original Filename as the Storage Name

A service can generate a random ID and write into a quarantine directory:

```java
public UploadDraft stageAndValidate(
        MultipartFile multipart,
        String authenticatedUserId) {

    validateBasic(multipart);
    validateCsvExtension(multipart.getOriginalFilename());

    String uploadId = UUID.randomUUID().toString();
    Path stagedPath = quarantineRoot.resolve(uploadId + ".part");

    boolean registered = false;
    try {
        copyWithLimit(multipart.getInputStream(),
                stagedPath, MAX_UPLOAD_BYTES);

        CsvValidationReport report = csvValidator.validate(stagedPath);

        if (!report.valid()) {
            return UploadDraft.rejected(report.issues());
        }

        stagingRepository.register(
                uploadId,
                authenticatedUserId,
                stagedPath,
                Files.size(stagedPath),
                report.rowCount(),
                Instant.now().plus(STAGING_TTL));

        registered = true;
        return UploadDraft.accepted(
                uploadId,
                Files.size(stagedPath),
                report.rowCount(),
                report.issues(),
                Instant.now().plus(STAGING_TTL));

    } catch (IOException ex) {
        throw new UploadStorageException("Unable to store temporary file.", ex);
    } finally {
        if (!registered) {
            deleteQuietly(stagedPath);
        }
    }
}
```

This is intentional pseudocode: `copyWithLimit`, `validateCsvExtension`, and `deleteQuietly` must be implemented according to your application's storage policy. If validation fails, `registered` stays `false`, so `finally` deletes the temp file. Once staging registration succeeds, the repository tracks the object until commit, discard, or expiration.

If `stagingRepository.register` fails while writing DB metadata after the file was written, `finally` still deletes the file. If the storage backend is an object store, replace `Path` with an object key and provide matching abort/delete operations.

### 8.2. Streaming Copy with Actual Byte Limits

Avoid calling `getBytes()` on large files unnecessarily, as it loads the entire payload onto the heap. Stream and count bytes instead:

```java
private void copyWithLimit(
        InputStream input,
        Path destination,
        long maxBytes) throws IOException {

    long copied = 0;
    byte[] buffer = new byte[8192];

    try (InputStream in = input;
         OutputStream out = Files.newOutputStream(
                 destination,
                 StandardOpenOption.CREATE_NEW,
                 StandardOpenOption.WRITE)) {

        int count;
        while ((count = in.read(buffer)) != -1) {
            copied += count;
            if (copied > maxBytes) {
                throw new UploadValidationException(
                        "File exceeds the allowed size limit.");
            }
            out.write(buffer, 0, count);
        }
    } catch (IOException | RuntimeException ex) {
        try {
            Files.deleteIfExists(destination);
        } catch (IOException cleanupFailure) {
            ex.addSuppressed(cleanupFailure);
        }
        throw ex;
    }
}
```

In production code, separate checked and runtime exceptions in method signatures and ensure cleanup never masks the root exception. `Files.createDirectories(quarantineRoot)` should run during storage service initialization; the root directory needs minimal permissions and must reside outside the web root.

### 8.3. Path and Permission Checks

`quarantineRoot` is a trusted server configuration, not a request value. Filenames are generated from UUIDs. Whenever resolving keys, verify the normalized path remains under the root:

```java
Path normalizedRoot = quarantineRoot.toAbsolutePath().normalize();
Path target = normalizedRoot.resolve(uploadId + ".part").normalize();

if (!target.startsWith(normalizedRoot)) {
    throw new SecurityException("Invalid staging key");
}
```

However, never pass client-supplied paths into this check. Ideally, the storage API accepts only a validated `UploadId` and maps that ID internally to a storage key or path.

### 8.4. Staging Metadata to Persist

A staging record may contain:

| Field | Purpose |
|---|---|
| `uploadId` | Server-generated UUID. |
| `ownerId` / `tenantId` | Owner and data isolation scope. |
| `storageKey` | Internal location in quarantine. |
| `status` | `STAGED`, `COMMITTING`, `COMMITTED`, `DISCARDED`, or `EXPIRED`. |
| `size` | Actual byte size. |
| `sha256` | Digest to verify integrity and prevent content substitution. |
| `detectedType` | Content type identified by the parser. |
| `rowCount` | Number of parsed rows. |
| `validationSummary` | Summary of errors or validation outcome. |
| `createdAt` / `expiresAt` | Creation and expiration timestamps. |
| `committedImportId` | Official import ID once committed. |

`flowScope` only needs `uploadId` and preview summary data for display. When the user clicks Confirm, the service must load the staging record from the repository and re-verify `ownerId`/`tenantId`, `status`, `expiresAt`, and hash.

## 9. Preview and Confirming the Import

### 9.1. Rendering the Preview

The review screen should show:

- Original filename sanitized for display.
- File size and number of rows read.
- Valid row count and error row count.
- A few sample rows.
- Table of errors by row number and column name.
- Expiration time of the staged upload.
- Confirm, Choose Another File, and Cancel buttons.

Never render raw HTML from CSV contents. Every user-uploaded value must be escaped. Prevent spreadsheet formulas in preview data from executing; if errors are later exported to CSV/Excel, neutralize CSV formula injection for values starting with `=`, `+`, `-`, or `@` according to target tool conventions.

### 9.2. Revalidating Upon Confirmation

Preview results do not guarantee the data remains valid at confirmation time. While the user inspects the preview:

- An employee may have been created by someone else.
- A department may have been deactivated.
- Import permissions may have been revoked.
- The staged file may have expired.
- Content could be tampered with if storage lacks integrity verification.

At confirm time, the service should re-verify permissions, staging status, expiration, hash, and required business constraints. If data is stale, return an updated conflict/validation outcome and ask the user to re-upload or review again.

### 9.3. Commits Must Be Idempotent

Users may double-click the confirm button or browsers may retry requests after timeouts. Use `uploadId` as an idempotency key or generate an import command ID. If the same `uploadId` is already `COMMITTED`, return the existing receipt instead of importing a second time.

State transition model:

```mermaid
stateDiagram-v2
    [*] --> STAGED
    STAGED --> COMMITTING: confirm
    STAGED --> DISCARDED: cancel / replace
    STAGED --> EXPIRED: TTL reached
    COMMITTING --> COMMITTED: success
    COMMITTING --> STAGED: retryable failure
    COMMITTING --> FAILED: permanent failure
    COMMITTED --> [*]
    DISCARDED --> [*]
    EXPIRED --> [*]
    FAILED --> [*]
```

State transitions must use atomic conditional updates—for example, transitioning `STAGED` to `COMMITTING` only when owner, tenant, and expiration match. Never rely on a boolean flag in `flowScope` to prevent duplicate imports; multiple tabs or executions could reference the same `uploadId`.

### 9.4. Filesystem and Database Do Not Share One Transaction

When files live on a filesystem or object store while import rows live in a database, a database transaction cannot automatically roll back a file move/copy. The design must account for failures occurring between those two operations.

One approach:

1. Claim the staging record with an atomic `STAGED` → `COMMITTING` transition.
2. Create an import record in `PENDING`/`PROCESSING` status with an idempotency key.
3. Promote the file to permanent storage under a server-generated key.
4. Update both the import record and staging record to `COMMITTED` inside a transaction.
5. On failure, record retryable/permanent failure state and let a reconciliation job resolve orphaned objects or records stuck in `COMMITTING`.

In large systems, use an outbox or background job to decouple file promotion from import processing. Never assume `Files.move` and a database commit form one atomic transaction. Even if storage supports atomic rename, that atomicity applies only within the same filesystem; cross-system failures between storage and DB still need handling.

## 10. Multi-Layer Resource Cleanup

### 10.1. Cleanup When the User Picks Another File

The `replace` transition from review back to `uploadFile` should invoke `discard` before clearing `UploadDraft` from `flowScope`. The service deletes only `STAGED` records/files belonging to that user/tenant. If the object is already `COMMITTED`, `discard` must reject or no-op per contract; never delete permanent files.

### 10.2. Cleanup When the User Cancels the Flow

The flow's `on-end` hook can call `discardIfUncommitted`. This provides best-effort cleanup when the flow terminates normally. The service must be idempotent: calling it twice must not throw errors or delete committed data.

If the flow cancels from `uploadFile` before `uploadDraft` exists, the method must accept `null`. If `uploadDraft` was already discarded when the user replaced the file, calling it again in `on-end` must remain safe.

### 10.3. Cleanup When Sessions Expire or Browsers Close

You cannot rely solely on `on-end`. Users close tabs, lose network connectivity, hit session timeouts, or experience abrupt server restarts. In those cases, flow cleanup hooks may never run.

The staging repository needs an `expiresAt` column and a periodic job scanning for expired `STAGED` records. The job deletes only objects in eligible states and must re-check status before deletion to avoid racing with an active commit.

Conceptual query:

```sql
SELECT upload_id, storage_key
FROM staged_upload
WHERE status = 'STAGED'
  AND expires_at < CURRENT_TIMESTAMP;
```

The job must claim each record via a conditional update or lock, transition it to `EXPIRED`, and only then delete the underlying object. If file deletion succeeds while the DB update fails, subsequent runs must recognize the object is already gone and finish updating the status idempotently.

### 10.4. Cleaning Up Incomplete Files

When stream copying or parsing fails, delete the `.part` file inside `finally`. If the process crashes before `finally`, a cleanup job should scan expired temporary files by naming convention and cross-check staging metadata before deleting them.

Never delete everything in the quarantine directory purely by file age if a commit is in progress or registration has not finished. Rely on states and timestamps; set a TTL long enough for active uploads, and add a lease/heartbeat mechanism for long-running operations.

### 10.5. Container-Managed Multipart Temporary Files

Once `MultipartResolver` finishes the request, temporary multipart resources belong to the resolver/container. The application should never hunt for internal parser temp files or delete them by guessed paths. It manages only the staged copies it explicitly created.

If the upload service runs asynchronously, copy the contents to application-managed storage before the HTTP request ends. Never pass a `MultipartFile` or `InputStream` to a background thread.

## 11. Error Handling and Recovery

| Error | Detection Point | Handling |
|---|---|---|
| No file selected | Binder/service | Render required-field error on the form. |
| File too large | Servlet container or service | Return clear size-limit error; do not parse. |
| Disallowed extension | Upload service | Reject before long-lived staging. |
| Content is not CSV | CSV detector/parser | Delete staging and ask user to re-upload. |
| Wrong header | CSV validator | Return schema error, create no import. |
| Invalid row data | CSV validator | Return row/column errors up to cap. |
| Storage full | Storage service | Clean up partial files and return temporary error. |
| Unauthorized user | Authorization service | Reject without leaking another tenant's data. |
| Staged upload expired | Staging service | Mark `EXPIRED`, require re-upload. |
| Double confirm | Import service | Return original receipt via idempotency key. |
| Error promoting file | Commit workflow | Retain `COMMITTING`/retryable state and reconcile. |
| Abnormal flow termination | Cleanup job | Locate expired staging records and delete safely. |

### 11.1. Do Not Expose Internal Exceptions

Users need to know which file or row failed. They do not need stack traces, SQL queries, absolute paths, bucket names, or configuration details. Server logs should record `uploadId`, `importId`, flow ID, state ID, error code, and correlation ID; avoid logging raw file contents or full employee PII.

### 11.2. Classifying Retryable Errors

Content validation errors usually cannot be retried unless the user uploads a new file. Transient storage outages or unavailable antivirus scanners may be retryable. Authorization failures should never auto-retry. Use distinct error codes so the flow/view chooses the right message and next action.

Never auto-retry non-idempotent commits. If the service cannot tell whether a prior commit completed, inspect the import record by idempotency key before retrying.

## 12. JSF Integration Variant

The form-binding examples above use Spring MVC views. If a flow uses JSF, adjust how multipart parsing is configured:

- JSF component libraries often parse multipart requests themselves.
- In that setup, do not also use Spring MVC's `MultipartResolver` on the same request.
- Enable Servlet multipart support on `DispatcherServlet` as required by your JSF component library and container.
- Use the upload component from your JSF library (such as PrimeFaces) following its version-specific documentation.
- Have the component listener/action hand the file off to the staging service, keeping the rule of never persisting streams or multipart wrappers across requests.
- Do not stack a component library's filter/parser with another parser unless the library explicitly instructs so.

With PrimeFaces, RichFaces, or other component suites, event APIs, temporary upload modes, and file retrieval depend on the exact version. Check the component library's docs. Service-layer staging, CSV validation, authorization, commit, and cleanup remain fully reusable.

## 13. Testing Uploads and Resource Lifecycle

### 13.1. Unit Testing the Validator

Use small CSV fixtures to test:

- Valid and invalid headers.
- Empty files.
- Encoding/BOM handling.
- Malformed quotes.
- Incorrect column counts.
- Missing `employeeCode`/`email`/`department`.
- Invalid emails.
- Duplicate employee codes.
- Non-existent departments.
- Overly long lines.
- Row counts exceeding limits.
- Error counts exceeding the display cap.

### 13.2. Unit Testing the Staging Service

Spring provides `MockMultipartFile` in its test support. Use it to test the service without a browser:

```java
MockMultipartFile file = new MockMultipartFile(
        "file",
        "employees.csv",
        "text/csv",
        """
        employeeCode,email,department
        E-1001,an@example.com,Engineering
        """.getBytes(StandardCharsets.UTF_8));

UploadDraft draft = uploadWorkflow.stageAndValidate(file, userId);

assertTrue(draft.accepted());
assertEquals(1, draft.rowCount());
assertNotNull(draft.uploadId());
```

Other critical tests:

- Empty files create no staging record.
- Wrong extensions write no data.
- Invalid CSVs have their staged files deleted.
- Copies exceeding byte limits delete `.part` files.
- Metadata write failures leave no orphaned files.
- Another user cannot read, discard, or commit an `uploadId`.
- Calling `discard` multiple times remains safe.
- `discard` never deletes `COMMITTED` files.
- `UploadDraft` contains only serializable data.
- Staged file hash matches received bytes.

### 13.3. Integration Testing with Spring MVC and Web Flow

An integration test through `DispatcherServlet`/`FlowHandlerAdapter` should verify:

1. `MultipartResolver` is resolved in the `DispatcherServlet` context.
2. Servlet registration includes `multipart-config`.
3. Multipart POST reaches the active flow execution.
4. The `file` field binds onto `UploadForm`.
5. The `upload` transition calls the service once per request.
6. Subsequent requests rely solely on `UploadDraft` metadata, not `MultipartFile`.
7. Validation failures route the user to `uploadRejected`.
8. Confirmation creates an import receipt.
9. Double confirm does not create duplicate imports.
10. Cancelling the flow triggers cleanup for uncommitted staging.
11. Flow timeouts are cleaned up by the expiry job.
12. Oversized requests are handled at the container/proxy layer with proper responses.

`MockMvc` provides a `multipart` builder for multipart requests. Conceptual example:

```java
MockMultipartFile file = new MockMultipartFile(
        "file",
        "employees.csv",
        "text/csv",
        csvBytes);

mockMvc.perform(multipart("/booking/upload")
        .file(file)
        .param("_eventId_upload", ""))
    .andExpect(status().is3xxRedirection());
```

Actual URLs, redirects, and event parameters depend on `FlowUrlHandler`, view mappings, and application configuration. Tests should assert flow state/outcome or rendered view contents rather than status codes alone.

### 13.4. Test Matrix

| ID | Scenario | Expected Verification |
|---|---|---|
| UP01 | Upload valid CSV | File is staged and preview shows accurate row count. |
| UP02 | No file chosen | Form displays required-field error. |
| UP03 | Empty file | No staging record created. |
| UP04 | File exceeds Servlet limit | Container rejects request per configuration. |
| UP05 | File exceeds service limit | Service rejects and cleans up partial file. |
| UP06 | Rename `.exe` to `.csv` | Content parser rejects file. |
| UP07 | CSV missing header | Schema error displayed. |
| UP08 | CSV contains invalid email | Exact row and column reported. |
| UP09 | Duplicate employee code | Duplicate error reported, no commit. |
| UP10 | Submit another user's `uploadId` | Authorization rejects request. |
| UP11 | Click Choose Another File | Prior staging discarded before flow loops back. |
| UP12 | Click Cancel with no file selected | `cancel` transition skips file binding. |
| UP13 | Click Cancel on review screen | Staged upload is discarded. |
| UP14 | Confirm twice | Returns prior receipt, no duplicate import. |
| UP15 | Session expires | Cleanup job deletes TTL-expired staging. |
| UP16 | Storage error mid-copy | No unmanaged `.part` file left behind. |
| UP17 | Failure between promote and DB commit | Reconciliation resolves incomplete state. |
| UP18 | Flow ends after commit | Cleanup does not delete permanent file. |
| UP19 | Missing/invalid CSRF token | Security layer rejects request. |
| UP20 | JSF upload component | JSF parser handles upload per library docs without colliding parsers. |

### 13.5. Time-Based Cleanup Testing

Do not wait for real TTLs in unit tests. Inject `Clock` into services/jobs to control time:

```java
public class StagingExpiryService {

    private final Clock clock;
    private final StagingRepository repository;
    private final UploadStorage storage;

    public void cleanupExpired() {
        Instant now = clock.instant();

        for (StagedUpload item : repository.findExpired(now)) {
            if (repository.markExpiredIfStaged(item.uploadId(), now)) {
                storage.deleteIfExists(item.storageKey());
            }
        }
    }
}
```

Test with a fixed `Clock`: create an expired record, run cleanup, and verify status becomes `EXPIRED` and the object is deleted. Create unexpired or `COMMITTING`/`COMMITTED` records and verify the job leaves them untouched. Also test the case where the storage object is already missing so cleanup still completes the state transition idempotently.

## 14. Common Issues and Diagnostics

| Symptom | Cause | What to Check |
|---|---|---|
| Request reaches flow, yet `MultipartFile` is null | Missing `multipartResolver` or bean in wrong `ApplicationContext` | Check `DispatcherServlet` context and `multipartResolver` bean name. |
| Container complains request lacks `multipart-config` | Multipart parsing not enabled on servlet | Verify `multipart-config` or `MultipartConfigElement` on the right servlet. |
| File present in request, yet model lacks it | Input name mismatch or binder blocks property | Compare `name="file"` with `UploadForm.file` and `<binder>`. |
| File disappears on next request | `MultipartFile` lives only for one request and field is `transient` | Keep only `UploadDraft`/`uploadId` in `flowScope`. |
| Flow snapshot fails serialization | Model holds `InputStream`, `File` handle, or non-transient `MultipartFile` | Inspect the `flowScope` object graph. |
| Cancelling form complains about missing file | Cancel transition still runs binding/validation | Set `bind="false"` on cancel. |
| Wrong MIME type accepted | Trusting client `Content-Type` header | Inspect contents via parser/type detector. |
| Files overwritten | Using `originalFilename` as storage key | Use UUIDs and `CREATE_NEW`/conditional puts. |
| Temp files remain after browser closes | Cleanup runs only in `on-end` | Add expiry timestamps and a cleanup job. |
| Permanent file deleted by cleanup | Cleanup ignores status | Delete only `STAGED`/`EXPIRED`, never `COMMITTED`. |
| Double-click creates duplicate import | Commit lacks idempotency | Key by `uploadId`/idempotency key and check status. |
| Memory spikes during upload | Calling `getBytes()` or loading entire CSV into a `List` | Stream payload and bound bytes/rows/errors. |
| CSV parser breaks on commas inside fields | Using `split(",")` | Use a standard CSV parser configured for quotes/encoding. |
| Preview renders unexpected HTML | Displaying file content unescaped | Escape all uploaded values before rendering. |
| JSF upload fails parsing | Using Spring `MultipartResolver` alongside JSF multipart parser | Follow component library docs and keep only one parser. |
| Staging job deletes file during commit | Cleanup fails to lock/claim status | Use conditional state transitions or leases/locks. |

When investigating issues, log `uploadId`, `importId`, flow ID, state ID, staging status, and error code. Never log file contents, CSRF tokens, cookies, sensitive internal paths, or full employee records.

## 15. Integrated Practice Assignment

### Context

An HR application has a flow to import employees from CSV. Users select a file, preview results, and confirm the import. The flow runs on Spring MVC and Spring Web Flow; files are staged outside the web root.

### Requirements

1. Configure `StandardServletMultipartResolver` in the `DispatcherServlet` context.
2. Enable `multipart-config` with file and request size limits.
3. Create `UploadForm` with a `transient` `MultipartFile` field.
4. Create `view-state uploadFile` with a model and binder allowing only the `file` property.
5. Create a `multipart/form-data` form with `upload` and `cancel` events.
6. Create `UploadWorkflowService` validating non-empty files, size, and extension.
7. Build UUID-based staging storage, never using original filenames in paths.
8. Write a CSV validator checking UTF-8, headers, column counts, employee codes, emails, and departments.
9. Cap row counts and preview errors returned.
10. Store a serializable `UploadDraft` in `flowScope`; never store `MultipartFile`.
11. Add a `decision-state` to branch valid vs. invalid uploads.
12. Add a review state supporting `confirm`, `replace`, and `cancel`.
13. Implement an idempotent commit service verifying owner/tenant and `STAGED` status.
14. Add `on-end` cleanup for normal flow termination.
15. Implement a cleanup job for expired staging records and orphaned `.part` files.
16. Write tests for valid CSV, wrong headers, invalid rows, oversized uploads, cross-tenant users, double confirm, and session timeout.
17. Simulate a failure after promoting the file but before updating the DB; design reconciliation.
18. If using JSF, replace the MVC form with the appropriate upload component and explain why Spring's `MultipartResolver` is not shared.

### Self-Assessment Questions

- Which Spring context is `MultipartResolver` detected in?
- Why is Servlet `multipart-config` still required when using `StandardServletMultipartResolver`?
- Can `MultipartFile` be retained in `flowScope` across multiple requests?
- Why is the `MultipartFile` field in `UploadForm` normally marked `transient`?
- Why must content be copied to application staging?
- Can `Content-Type` and `originalFilename` be trusted?
- Why is extension checking insufficient to determine file content?
- Which structural and data rules should a CSV validator enforce?
- When should you return per-row errors versus rejecting the entire file?
- Why isn't a preview a guarantee that data stays valid at confirmation time?
- How do you ensure confirming twice does not create duplicate imports?
- Why can't a database transaction automatically roll back a file move?
- Is `on-end` cleanup sufficient when a user closes the browser?
- How do you keep a cleanup job from deleting a file that is currently `COMMITTING`?
- How does JSF integration change multipart parsing?

A complete solution must prove three boundaries: **`MultipartFile` exists only during the upload request; `UploadDraft` represents staging state inside the flow; and a file becomes official data only after an authorized, idempotent commit step.**

## 16. Pre-Release Checklist for File Uploads

| Item | Expected Evidence |
|---|---|
| Servlet multipart parsing | `MultipartConfigElement` or `multipart-config` enabled on the target servlet |
| Spring `MultipartResolver` | `multipartResolver` bean lives in `DispatcherServlet` context |
| Request limits | `max-file-size`, `max-request-size`, and gateway limits configured |
| Form encoding | `enctype="multipart/form-data"` and input names match the model |
| Binding | Binder allows only the required `file` property |
| `MultipartFile` lifecycle | `transient` field, processed solely during the upload request |
| Staging | Server-generated storage names, files stored outside web root |
| File validation | Extension allowlist, content inspection, parser validation |
| Data validation | Schema, row count, field lengths, duplicates, and business rules |
| Quota | File count and staging storage caps per user/tenant |
| Authorization | Principal/tenant verified on every upload/review/commit/download action |
| CSRF | Multipart POSTs protected per security policy |
| Preview | Escaped data and capped rows/errors |
| Commit | Idempotency key and atomic state transitions |
| Storage consistency | Retry/reconciliation for failures between storage and DB |
| Cleanup | `on-end`, `cancel`, `replace`, TTL job, and orphan file handling |
| Logging | Only IDs/statuses/error codes logged, never file contents |
| Tests | Unit, integration, timeout, concurrency, and cleanup tests |
| JSF integration | Uses JSF component library parser per version without `MultipartResolver` conflicts |

## 17. Key Takeaways and References

Spring Web Flow handles multipart uploads by pairing Spring MVC's `MultipartResolver` with form binding. The form must submit `multipart/form-data`; `MultipartFile` is bound to the `view-state` model and can be consumed in that request's transition action. Never keep `MultipartFile` across flow requests. Mark the field `transient`, copy payloads into application-managed staging storage, and keep `UploadDraft` metadata in `flowScope`.

A secure workflow enforces size limits across layers, accepts only business-relevant file types, distrusts client `Content-Type` or filenames, parses structure and content with proper parsers, caps rows and errors, and stores files outside the web root under random names. Users confirm imports only after reviewing a preview. Commits must re-check permissions and status using an idempotency key, while cleanup must cover both `cancel`/`on-end` and a TTL job to handle closed browsers, expired sessions, and process crashes.

With JSF, component libraries typically handle multipart parsing themselves; do not also wire Spring MVC's `MultipartResolver` on the same upload flow if the library expects JSF-controlled parsing. Data validation, staging, authorization, commit, and cleanup should still reside in a shared service layer.

### Official References

1. [Spring Web Flow 3.0.2 Reference Guide — Handling File Uploads](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — multipart uploads via Spring MVC `MultipartResolver`, `MultipartFile` form binding, and processing in transition actions.
2. [Spring Web Flow 3.0.2 Reference Guide — Handling File Uploads with JSF](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — notes on JSF upload components and JSF-managed multipart parsing.
3. [Spring Framework Reference — Multipart Resolver](https://docs.spring.io/spring/reference/7.1/web/webmvc/mvc-servlet/multipart.html) — `StandardServletMultipartResolver`, `multipartResolver` bean naming, and Servlet multipart configuration.
4. [Jakarta Servlet — MultipartConfig](https://jakarta.ee/specifications/platform/10/apidocs/jakarta/servlet/annotation/multipartconfig) — `location`, `maxFileSize`, `maxRequestSize`, and `fileSizeThreshold`.
5. [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — allowlists, content inspection, random filenames, size limits, storage outside web root, antivirus/CDR, and CSRF.
