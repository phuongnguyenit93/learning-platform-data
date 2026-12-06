# Component Library Integration, File Uploads, and Related Resources

In the **SPRING_WEB_FLOW** module, JSF provides the UI processing lifecycle and component system for building multi-step forms. Libraries such as PrimeFaces or OmniFaces add advanced components, AJAX, uploads, and UI utilities. When combining them with Spring Web Flow, ensure JSF requests pass through the right flow execution, component resources are served at valid URLs, and uploaded data is handled safely within the flow lifecycle.

A JSF view can render inside a `view-state`, emit events to advance to the next state, and keep draft data in flow scope. However, uploaded files, AJAX requests, and JavaScript/CSS resources have their own lifecycles. Never treat uploaded files as something automatically restored with flow snapshots; establish an explicit strategy for staging, verification, and cleanup.

## 1. Layers involved when integrating JSF with Spring Web Flow

An application combining JSF and Web Flow typically includes these components:

| Component | Responsibility |
|---|---|
| JSF `FacesServlet` and JSF implementation | Receives JSF requests, runs the lifecycle, manages the component tree, and renders responses |
| Spring Faces / Web Flow JSF integration | Bridges the JSF lifecycle with flow execution and event-based navigation |
| `FlowHandlerMapping` | Maps URLs launching or resuming flows to the flow handler |
| `JsfFlowHandlerAdapter` | Dispatches flow requests to the Web Flow-integrated JSF execution mechanism |
| Flow registry and `FlowExecutor` | Resolves flow definitions and manages executions, states, events, and scopes |
| Component library | Provides components such as upload, date picker, dialog, data table, and AJAX |
| JSF resource handler | Serves stylesheets, scripts, images, and resources registered by component libraries |
| Multipart parser / servlet container | Parses `multipart/form-data` requests and exposes file contents to components |

These layers must align on version compatibility. A JSF stack using `javax.faces.*` namespaces and a Jakarta Faces stack using `jakarta.faces.*` cannot be mixed arbitrarily with the same Spring Faces release. Choose Spring Web Flow/Spring Faces, JSF implementation, and component library versions supporting the same API generation, then verify the actual application configuration.

## 2. Connecting the flow handler to the JSF lifecycle

In a standard Spring MVC Servlet setup, flow URLs map to the flow registry and requests are handled by the JSF-specific adapter. Illustrative XML configuration:

```xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="order" value="0" />
</bean>

<bean class="org.springframework.faces.webflow.JsfFlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

JSF integration also needs appropriate hooks for Web Flow to participate in view processing. In `faces-config.xml`-based setups, common hooks include `FlowViewHandler` and `FlowPhaseListener`:

```xml
<application>
    <el-resolver>org.springframework.web.jsf.el.SpringBeanFacesELResolver</el-resolver>
    <view-handler>org.springframework.faces.webflow.FlowViewHandler</view-handler>
</application>

<lifecycle>
    <phase-listener>org.springframework.faces.webflow.FlowPhaseListener</phase-listener>
</lifecycle>
```

`SpringBeanFacesELResolver` lets JSF EL look up Spring-managed beans; register it only when using Spring-managed backing beans and for your matching Spring version. If the app uses pure CDI beans, configure JSF's CDI/EL resolver instead.

This reflects traditional Spring Faces/JSF configuration; exact class names and registration style may vary by version. If the app uses Java configuration or auto-configuration, use the mechanism supported by that version and avoid registering the same handler twice.

The flow definition still models states and events:

```xml
<view-state id="editBooking" view="booking/edit">
    <transition on="continue" to="uploadDocuments" />
    <transition on="cancel" to="cancelled" />
</view-state>

<view-state id="uploadDocuments" view="booking/upload-documents">
    <transition on="continue" to="reviewBooking" />
    <transition on="back" to="editBooking" />
</view-state>
```

The JSF view emits events like `continue`, `back`, or `cancel`; the integration forwards those events to the flow execution to pick transitions. Never navigate via static URLs to Facelets files if the screen belongs to a flow and must preserve the execution key. Use URLs rendered by Web Flow so requests resume the right execution.

## 3. Building Facelets views and emitting flow events

A Facelets view can combine standard JSF components with third-party library widgets. Example:

```xhtml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="http://xmlns.jcp.org/jsf/html"
      xmlns:f="http://xmlns.jcp.org/jsf/core"
      xmlns:p="http://primefaces.org/ui">
<h:head>
    <title>Edit Booking</title>
</h:head>
<h:body>
    <h:form id="bookingForm">
        <p:messages id="messages" showDetail="true" />

        <p:outputLabel for="note" value="Notes" />
        <p:inputTextarea id="note" value="#{flowScope.bookingForm.note}"
                         maxlength="500" />

        <p:commandButton value="Continue" action="continue"
                         process="@form" update="messages" />
        <p:commandButton value="Cancel" action="cancel"
                         process="@this" immediate="true" />
    </h:form>
</h:body>
</html>
```

The example shows illustrative PrimeFaces namespaces; Facelets namespaces, components, and attributes may vary by JSF/PrimeFaces version. `flowScope.bookingForm` represents data held by Web Flow across states. With `process="@form"`, form components run through the lifecycle before the `continue` event is dispatched. The cancel button uses `immediate` in certain cases so validation on partially filled inputs does not block cancellation; verify intended behavior in tests and never use `immediate` to bypass security or business checks.

When `continue` fires, the flow advances to the next state if JSF processing and validation succeed. If validation fails, the current view must show messages and keep the user's entered values for correction. The event ID in `action` must match the transition's `on` attribute exactly.

## 4. Using component libraries without breaking the flow

Component libraries reduce UI boilerplate yet must respect the JSF lifecycle and request mechanics:

- Use a component library supported by your running JSF implementation and Spring Faces version.
- For AJAX components, ensure partial requests still route through the integration and carry the execution context.
- Use `process`/`execute` to specify which components decode, validate, and update the model; use `update`/`render` to specify which UI regions re-render.
- Never let an AJAX request hit a static view URL directly and drop the flow context.
- Never manually reload JSF core scripts or component library scripts if the JSF resource handler already manages them.
- With dialogs, tabs, or wizard components, verify navigation events flow through flow states rather than merely switching tabs client-side.

PrimeFaces AJAX example updating a message region:

```xhtml
<p:commandButton value="Check Code" actionListener="#{bookingView.checkCode}"
                 process="code" update="codeMessage" />
<p:inputText id="code" value="#{flowScope.bookingForm.code}" />
<p:message id="codeMessage" for="code" />
```

In this example, `checkCode` is a listener supporting interaction within the same view. To change states, emit a flow event through a matching command action. Clearly distinguish AJAX updating a UI region from transitions moving to another state.

## 5. Managing CSS, JavaScript, and image resources

JSF provides a resource handler to generate URLs and serve resources by library/name. Use standard components to reference application resources:

```xhtml
<h:head>
    <h:outputStylesheet library="css" name="booking.css" />
    <h:outputScript library="js" name="booking.js" target="body" />
</h:head>
<h:body>
    <h:graphicImage library="images" name="booking-logo.svg"
                    alt="Booking" />
</h:body>
```

Application resources typically reside in the JSF-conventional `resources` folder—such as `resources/css`, `resources/js`, and `resources/images` in the web application. Component library resources are registered by the library and rendered automatically when components need them. Do not copy PrimeFaces' internal scripts into your application directory to reference them manually; doing so risks duplicate loading or version drift.

When integrating Web Flow, verify that JSF resource requests are handled by the JSF resource handler rather than being mistaken by the flow handler for a flow launch request. Depending on servlet mappings, resource URLs may contain prefixes like `javax.faces.resource` or `jakarta.faces.resource`. `FacesServlet` mappings, filters, and security rules must allow resource requests through cleanly.

Items to verify:

- CSS and JavaScript return HTTP 200 with appropriate content types.
- Resource URLs include the right context path when deployed under a non-`/` context path.
- Resource versioning/cache busting works after library upgrades.
- Scripts do not load twice during view re-renders or AJAX updates.
- CSP, security filters, and cache headers do not block required resources.
- Private resources are not placed in public directories merely because a view displays them.

## 6. Uploading files with the standard JSF component

JSF 2.2 and higher provide `<h:inputFile>` backed by the Servlet `Part` type. The form must submit `multipart/form-data`, and the servlet/container must have multipart enabled. Example view:

```xhtml
<h:form id="attachmentForm" enctype="multipart/form-data">
    <h:outputLabel for="attachment" value="Attachment" />
    <h:inputFile id="attachment" value="#{bookingUploadView.file}" />
    <h:message for="attachment" />

    <h:commandButton value="Upload" action="uploaded" />
</h:form>
```

The receiving bean can use `Part`:

```java
import jakarta.servlet.http.Part;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;
import org.springframework.web.context.annotation.RequestScope;

@Component("bookingUploadView")
@RequestScoped
public class BookingUploadView {

    private Part file;

    @Autowired
    private AttachmentStagingService stagingService;

    public Part getFile() {
        return file;
    }

    public void setFile(Part file) {
        this.file = file;
    }

    public String uploaded() throws Exception {
        if (file == null || file.getSize() == 0) {
            return null;
        }

        try (var input = file.getInputStream()) {
            stagingService.stage(input, file.getSize(), file.getContentType(),
                    file.getSubmittedFileName());
        }
        return null;
    }
}
```

This Java snippet shows a Spring-managed backing bean; `SpringBeanFacesELResolver` in the configuration lets JSF EL resolve `bookingUploadView`. On legacy JSF stacks, replace `jakarta.servlet.http.Part` with `javax.servlet.http.Part` and use the matching Spring version. `AttachmentStagingService` is an application service responsible for validating and saving files into a staging area. Returning `null` from the upload method keeps JSF on the current view after staging; a separate `continue` button fires the event for the flow to transition. If the upload action itself should trigger a transition, return an outcome matching a transition in the flow.

In Servlet 3.x+, configure multipart on the servlet receiving requests, for example:

```xml
<servlet>
    <servlet-name>Faces Servlet</servlet-name>
    <servlet-class>jakarta.faces.webapp.FacesServlet</servlet-class>
    <multipart-config>
        <max-file-size>5242880</max-file-size>
        <max-request-size>10485760</max-request-size>
        <file-size-threshold>0</file-size-threshold>
    </multipart-config>
</servlet>
```

This is a conceptual configuration when requests go directly to that servlet. When flow URLs enter through Spring MVC's `DispatcherServlet` and `JsfFlowHandlerAdapter`, multipart parsing may need to be configured on `DispatcherServlet`'s `MultipartResolver` or `MultipartFilter`, depending on mappings and adapters. Identify which servlet/filter actually receives upload requests before choosing configuration; do not assume another servlet's `multipart-config` automatically applies to flow requests.

## 7. Uploading with a component library such as PrimeFaces

Libraries like PrimeFaces offer upload components in simple or advanced AJAX modes. Illustrative example:

```xhtml
<h:form id="uploadForm" enctype="multipart/form-data">
    <p:fileUpload id="files"
                  mode="advanced"
                  auto="true"
                  multiple="true"
                  listener="#{bookingUploadView.handleUpload}"
                  sizeLimit="5242880"
                  allowTypes="/(\.|\/)(pdf|png|jpe?g)$/" />

    <p:messages id="uploadMessages" />

    <p:commandButton value="Continue" action="continue"
                     process="@this" update="uploadMessages" />
</h:form>
```

Package names and listener signatures depend on the PrimeFaces version. Some versions use `org.primefaces.event.FileUploadEvent` and `UploadedFile`; newer versions may change the model API. Follow the documentation for your exact version. `sizeLimit` and `allowTypes` improve UX on the component side, yet do not replace server-side limits and validation.

The PrimeFaces example is an alternative to `<h:inputFile>` above, not an extra listener added onto the `Part`-based bean. `bookingUploadView` must implement `handleUpload` with the event signature matching your PrimeFaces version, reading the stream from `event.getFile()` and passing the stream plus metadata to `AttachmentStagingService`. Regardless of which UI component is used, the server-side staging service and validation rules can be shared.

With AJAX uploads, each file upload can be a separate partial request. Verify:

- Upload requests travel through the right flow execution and session.
- The multipart parser processes the request before JSF/components read contents.
- The component library is configured in the upload mode compatible with your Servlet/container.
- AJAX responses can update messages/progress without losing state or the execution key.
- The `continue` button transitions only after required files are staged and verified.

Never treat `allowTypes`, file extensions, or browser-supplied MIME types as sole proof of file type. All of those values can be spoofed.

## 8. Never store raw file contents in flow scope

Uploaded files can be large and tied to request resources like `Part`, `UploadedFile`, or streams. Never store those objects directly in `flowScope` while waiting for the user to finish multiple steps. The upload request may end, streams may close, and objects may not be serializable when the repository saves the execution.

An appropriate design is:

1. The component receives the multipart request and provides a stream.
2. A service enforces limits, reads the stream, and saves the file to a dedicated staging area.
3. The service returns an unguessable random reference token.
4. The flow stores only that token plus minimal metadata in `flowScope`, such as sanitized display name, size, and verification status.
5. When the user confirms, the service checks token ownership, scans the file, and attaches it to the booking inside a suitable transaction.
6. If the flow is cancelled or expires, a cleanup mechanism deletes unconfirmed staged files.

Example structure the flow can retain:

```java
public class StagedAttachment {
    private String token;
    private String displayName;
    private long size;
    private String detectedType;
    private String status;
}
```

Never store internal filesystem paths that could be guessed or use the original filename as the server-side storage path. Tokens must be verified as belonging to the active flow/user/booking before use. Private files should be stored outside the web root and downloaded only through authorization-checked endpoints.

## 9. Server-side file validation and resource limits

Safe uploads require multiple validation layers:

- **Size:** limit per-file size, total request size, file count, and per-user/booking staging quota.
- **Extension:** enforce an allowlist such as PDF, PNG, or JPEG per business needs; normalize casing before checking.
- **Actual content:** inspect magic bytes or parse with a dedicated library; do not trust client `Content-Type`.
- **Filename:** generate random storage names; keep only a sanitized display name and encode it when rendering.
- **Storage location:** place outside the web root with least-privilege filesystem permissions and prevent overwriting existing files.
- **Malware:** scan files or pass them through an inspection pipeline before allowing downloads or processing.
- **Authorization:** verify the user is allowed to attach files to the target booking and cannot redeem another flow's token.
- **Resources:** configure timeouts, request body limits on reverse proxies/containers, and defenses against excessive or slow uploads.

Client-side checks merely help users pick the right files. Final acceptance must happen on the server before the file is used in business workflows.

## 10. Combining file staging with transactions and the flow lifecycle

Uploading files and writing database records do not always share one transaction. Filesystems or object storage normally do not participate in standard database transactions. Therefore, design recoverable staging and finalization steps:

| Phase | Action | Failure handling |
|---|---|---|
| Upload | Write file to staging and issue token | Delete partial file, log, and return message |
| Validate | Check file type, size, malware, and permissions | Mark rejected; prevent flow confirmation |
| Confirm | Inside transaction, write attachment metadata/relation to booking | Roll back metadata on DB failure; retain staging for bounded retry or mark pending |
| Finalize | Move file to primary storage or mark attached | Use intermediate states and idempotent retries when storage is outside DB transaction |
| Cancel/expire | Delete unconfirmed staged files | Cleanup job purges orphaned files after TTL |

Never hold a database transaction open while streaming a large file or waiting on malware scanning. Stage first, run checks outside long transactions, and then open a short transaction to record metadata and business state. When metadata persistence and file movement cannot be atomic, use states such as `PENDING`, `READY`, and `REJECTED` with clear retry/compensation logic.

The flow can orchestrate `uploadDocuments`, `reviewBooking`, `confirmBooking`, and `bookingSaved`, while the service owns attachment rules, access permissions, and storage state. When a flow ends or is abandoned, cleanup must not depend solely on an `on-end` action, because processes or sessions can vanish abruptly. Use TTLs and an independent orphaned-staging cleanup job.

## 11. AJAX, validation, and error messages

With AJAX components, distinguish component errors, JSF lifecycle errors, and flow errors:

- **Component/upload errors:** file too large, unsupported format, or interrupted upload. Show messages in the upload area and allow retry.
- **JSF validation/conversion errors:** invalid field; stay on the current view and render matching messages.
- **Flow transition errors:** event has no matching transition or execution is no longer valid; handle via flow/exception handler configuration.
- **Business errors:** user lacks permission, booking already closed, or file no longer belongs to the flow; return business outcomes so the flow renders the right branch.

For AJAX partial responses, responses must follow the format expected by JSF/component libraries. Never return a full HTML error page to an AJAX request expecting an XML/partial response. Log server details with a correlation ID; never expose storage paths, stack traces, or personal data in displayed messages.

## 12. Integration testing JSF, components, and uploads

Tests should cover rendering, lifecycle, multipart requests, and flow transitions:

1. **View rendering:** JSF builds the `view-state` and library components; required scripts/styles render with valid URLs.
2. **Resource requests:** requests for CSS, JavaScript, images, and component resources succeed without being intercepted by flow handlers.
3. **Flow events:** command actions emit the right event IDs and the flow moves to the expected state.
4. **AJAX components:** partial requests retain the active execution/session, update the targeted regions, and do not trigger unrelated actions.
5. **Valid upload:** multipart upload succeeds, staging service is invoked, and the flow advances only once files are ready.
6. **Invalid upload:** test oversized files, disallowed extensions, spoofed MIME types, malformed contents, and exceeding file count limits.
7. **Non-multipart request:** confirm a clear message is returned without breaking the flow execution.
8. **Cancelling the flow:** confirm unattached staged files are marked for cleanup and do not leave permanent orphans.
9. **Database failure after upload:** confirm metadata does not partially commit and staging can retry or clean up per policy.
10. **Access control:** try redeeming an upload token from another user/booking and confirm rejection.
11. **Refresh or multiple tabs:** confirm the same file is not attached twice and finalization is idempotent.
12. **Session expiration:** confirm the flow recovers or shows an expiration notice while staged files purge per TTL.

Unit tests for `AttachmentStagingService` can test validators, filenames, limits, and cleanup against mock storage. Flow tests use Spring Web Flow test utilities to verify states and events. Multipart, JSF lifecycle, and AJAX tests should run inside a Servlet container or suitable integration environment because simple mock requests may fail to simulate resource handlers and component decoders fully.

## 13. Common integration issues

| Symptom | Common cause | Where to check |
|---|---|---|
| Component renders yet CSS/JS fails to load | Wrong resource mapping, servlet/filter blocks resource URL, or library version mismatch | Check resource URLs, HTTP status, content type, and `FacesServlet` mapping |
| AJAX works yet flow does not change state | Listener only updates component without emitting a flow event | Separate AJAX listener from event-emitting command action |
| Upload is always empty | Form lacks `multipart/form-data` or request missed multipart parser | Check `enctype` and the resolver/servlet receiving requests |
| Normal upload works yet AJAX upload fails | Upload component mode incompatible with container or partial request misses adapter | Check component library version and flow request routing |
| File disappears when returning to state | Kept only `Part`, `UploadedFile`, or stream in request | Stage file and store token in flow scope |
| File uploads yet never attaches to booking | Metadata/relation never finalized at confirm step | Check `confirm` state and service transaction |
| Cancelling flow leaves temp files | Cleanup relied only on normal end event | Use TTL and orphaned-staging cleanup job |
| Dangerous file bypasses checks | Trusted client extension or MIME header alone | Inspect actual content, scan, and enforce server-side allowlist |
| Multiple submits create duplicate attachments | Refresh/retry lacks idempotency | Use unique tokens, unique constraints, and idempotent finalization |

## 14. Implementation checklist

Before introducing a JSF component library and file uploads into a flow, confirm:

1. JSF implementation, Spring Faces/Web Flow, and component library align on versions and namespaces.
2. Flow handlers and JSF lifecycle hooks are registered properly without duplicates.
3. View-states render the right Facelets views and command actions emit events matching transitions.
4. AJAX requests resume the right flow execution; JSF resources are served via the resource handler.
5. Multipart parsing is configured on the exact servlet/filter/`DispatcherServlet` handling uploads.
6. Uploads enforce server-side limits on size, count, content type, authorization, and storage quota.
7. Files stage outside the web root; the flow retains only tokens and essential metadata.
8. File finalization and metadata writes use retries/idempotency and short database transactions.
9. Cancellation, session timeout, and flow expiration trigger orphaned-file cleanup.
10. Rendering, resource loading, AJAX, multipart, validation, authorization, and execution recovery are tested in an integrated environment.

When integrated properly, JSF owns the component lifecycle and UI, the component library supplies rich interactions, and Spring Web Flow orchestrates the journey via states and events. File uploads require a dedicated storage lifecycle covering staging, validation, finalization, and cleanup. Keeping these boundaries distinct prevents AJAX components from losing executions, ensures resources load reliably, and prevents file payloads from being conflated with flow snapshots or transactions.
