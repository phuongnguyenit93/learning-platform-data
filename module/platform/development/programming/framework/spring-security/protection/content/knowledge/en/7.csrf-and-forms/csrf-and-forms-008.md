# Sending the Token in a Header When Uploading Files with JavaScript

In the `SPRING_SECURITY_HTTP_PROTECTION` module, browser file uploads must coordinate **CSRF protection**, session authentication, authorization, resource limits, and file content validation. When using JavaScript to upload via `fetch` or `XMLHttpRequest`, you can place the **CSRF token in an HTTP header** rather than relying solely on a hidden input inside the multipart body. This choice brings a key advantage: Spring Security can validate the token from the header **before the application-layer multipart decoder has to read the file**.

This lesson belongs to the **CSRF and Forms** chapter and focuses on the practical workflow in **Spring MVC/Servlet**, alongside a corresponding WebFlux/Reactive example. The goal is not to disable CSRF to make uploads work, but to send the token properly, preserve other HTTP protection layers such as CORS, security headers/CSP/HSTS, HTTP firewall, and session management, and test failure cases in a controlled way.

## 1. Learning Objectives

After this lesson, learners can:

- Explain why a CSRF token in an HTTP header is more advantageous than a token only inside the multipart body when uploading files with JavaScript.
- Render `_csrf.token` and `_csrf.headerName` from Spring Security, or retrieve them via a same-origin GET endpoint.
- Build `FormData` from a form, call `fetch` with the CSRF header and session cookie, **without manually setting a multipart `Content-Type`**.
- Distinguish CSRF 403 errors, unauthenticated/redirects, missing permissions, CORS preflights, multipart 400/415 errors, and 413 size limit errors.
- Integrate upload progress tracking with `XMLHttpRequest` when displaying upload percentage.
- Test header-based CSRF with MockMvc, verify rendered HTML, and confirm processing order in a real servlet container.
- Apply the same principles on WebFlux and evaluate chunked uploads, retries, idempotency, and secure storage.

## 2. Why Move the Token into a Header?

An HTML form with a file input uses `enctype="multipart/form-data"`. The request contains *parts* for text fields, files, and potentially the CSRF token:

```http
POST /upload HTTP/1.1
Cookie: JSESSIONID=<session-cookie>
Content-Type: multipart/form-data; boundary=----example

------example
Content-Disposition: form-data; name="description"

Report
------example
Content-Disposition: form-data; name="_csrf"

<csrf-token-in-body>
------example
Content-Disposition: form-data; name="document"; filename="report.txt"
Content-Type: text/plain

<file-content>
------example--
```

The problem: `CsrfFilter` needs to validate CSRF before accepting the POST. Yet to extract `_csrf` from **a part in the body**, the system may have to parse multipart first. If `MultipartFilter` is placed before Spring Security, a request with an invalid CSRF token can still consume disk/RAM and write temporary files before receiving 403.

When JavaScript sends the token in a header:

```http
POST /upload HTTP/1.1
Cookie: JSESSIONID=<session-cookie>
X-CSRF-TOKEN: <token-rendered-by-spring-security>
Content-Type: multipart/form-data; boundary=----example

------example
Content-Disposition: form-data; name="document"; filename="report.txt"
Content-Type: text/plain

<file-content>
------example--
```

`CsrfFilter` can inspect the header before the application reads the body looking for `_csrf`. **The header name can be customized**, so retrieve it via `CsrfToken.getHeaderName()` instead of hardcoding `X-CSRF-TOKEN`.

### 2.1. Two HTTP Paths

```mermaid
flowchart TB
    subgraph Body["Token only inside multipart body"]
      A1["POST multipart"] --> A2["Multipart decoder reads body"]
      A2 --> A3["May use RAM / write temp files"]
      A3 --> A4["CsrfFilter reads _csrf parameter"]
      A4 --> A5["Authentication / authorization"]
      A5 --> A6["Upload controller"]
    end
    subgraph Header["Token sent via header"]
      B1["POST + CSRF header"] --> B2["CsrfFilter reads header"]
      B2 --> B3["Authentication / authorization"]
      B3 --> B4["Multipart resolver / controller reads file"]
    end
```

The order shown under **Header** is the target when no multipart filter runs early. If the application **already registered `MultipartFilter` before Spring Security**, adding a CSRF header **does not automatically reverse** that order: the filter can still parse multipart first. When migrating to headers, audit filter registrations and remove early parsing configuration if it is no longer needed for plain HTML forms.

Additionally, an ingress proxy, API gateway, or servlet container may buffer the body before the request reaches Spring Security. A CSRF header optimizes the check point inside the application, **without eliminating the need for upload limits at the proxy/container**.

### 2.2. CSRF, Authentication, and File Validation Are Three Separate Layers

| Layer | Check | Does the CSRF Header Solve This? |
| --- | --- | --- |
| CSRF | Does the state-changing request carry a valid token for the security context? | **Yes** — that is the header's purpose. |
| Authentication | Does the request have a valid user/session? | **No** — the token is not a login credential. |
| Authorization | Is the user permitted to upload to the target resource? | **No** — requires role/ownership checks. |
| Multipart decoding | Is the body well-formed/valid boundary and within limits? | **No** — handled by parser and limit configuration. |
| File validation | File type, size, contents, filename, malware? | **No** — enforced in service/storage. |
| Idempotency | Do repeated requests create duplicate resources? | **No** — requires operation/upload ID and persistence. |

An attacker does not need a CSRF token to consume network bandwidth or send large requests to ingress. Therefore, rate limits and size limits must exist independently of CSRF.

## 3. Preparing a Spring MVC/Servlet Application

Assume a Spring Boot project with these dependencies:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-web'
implementation 'org.springframework.boot:spring-boot-starter-security'
implementation 'org.springframework.boot:spring-boot-starter-thymeleaf'

testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.springframework.security:spring-security-test'
```

### 3.1. SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class UploadSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/upload", "/api/csrf")
                        .authenticated()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

`/upload` requires authentication for both GET and POST. Spring Security continues requiring a CSRF token for POST. `/api/csrf` is prepared for the GET endpoint option later in this lesson; it also requires authentication. The example uses default form login so no custom authentication controller is needed.

This configuration is **for Servlet**. When a real application has multiple `SecurityFilterChain` beans, verify that the GET rendering the token and the POST upload pass through compatible chains, repositories, and handlers; avoid routing GET through one chain and POST through another without an explicit design.

### 3.2. Controller Receiving Multipart

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseBody;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

@Controller
public class UploadController {

    public record UploadReceipt(long receivedBytes, String state) {}

    @GetMapping("/upload")
    String form() {
        return "upload";
    }

    @PostMapping(value = "/upload",
                 consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @ResponseBody
    ResponseEntity<UploadReceipt> upload(
            @RequestParam("document") MultipartFile document,
            @RequestParam(name = "description", defaultValue = "")
            String description) {

        if (document.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "A file must be selected");
        }

        // This is only a multipart-receipt demo and does not persist files long-term.
        // Real systems must validate MIME, magic bytes, limits,
        // permissions, and safe storage before accepting.
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new UploadReceipt(document.getSize(), "RECEIVED"));
    }
}
```

In this example, `name="document"` on the input must match `@RequestParam("document")`. The controller returns HTTP 201 to confirm the request passed security and mapped to the controller. **The `RECEIVED` status does not prove the file is safe or durably stored**.

### 3.3. Configuring Upload Limits Right Away

Example `application.properties`:

```properties
spring.servlet.multipart.enabled=true
spring.servlet.multipart.max-file-size=5MB
spring.servlet.multipart.max-request-size=6MB
```

The 5 MB / 6 MB limits are examples for this lesson; production must choose limits based on business needs, host capacity, proxies, and concurrent requests. Never raise size limits to unlimited just to avoid errors. For systems using S3 or object storage, also consider quotas, presigned upload limits, and write policies.

## 4. Rendering the Token and Header Name with Thymeleaf

With Spring MVC and Spring Security, the `_csrf` request attribute typically provides `CsrfToken`. Expose the **token** and **header name** in HTML for JavaScript to read:

Create `src/main/resources/templates/upload.html`:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Upload Document</title>

    <!-- Values from the current request's CsrfToken -->
    <meta name="_csrf" th:content="${_csrf.token}">
    <meta name="_csrf_header" th:content="${_csrf.headerName}">
</head>
<body>
    <h1>Upload Document</h1>

    <form id="uploadForm"
          th:action="@{/upload}"
          method="post"
          enctype="multipart/form-data">
        <label for="description">Description</label>
        <input id="description" name="description" type="text">

        <label for="document">Attachment</label>
        <input id="document" name="document" type="file" required>

        <button type="submit">Upload</button>
    </form>

    <p id="uploadMessage" role="status" aria-live="polite"></p>

    <script defer th:src="@{/js/upload.js}"></script>
</body>
</html>
```

`th:action="@{/upload}"` computes the URL with the right context path, while `th:content` renders the token/header from Spring Security. Placing JavaScript in a static file `src/main/resources/static/js/upload.js` is the structure described in this lesson; **this is only an illustrative path for the example and does not require creating that file in the current repository**.

With server-rendered templates and a CSP that blocks inline scripts, using an external script (and allowing only trusted sources) helps maintain a sound CSP policy. However, **CSP does not replace CSRF**; at the same time, an XSS vulnerability can read the token from the DOM and issue requests with the user's privileges.

When rendered properly, the HTML will look similar to:

```html
<meta name="_csrf" content="<current-token-value>">
<meta name="_csrf_header" content="X-CSRF-TOKEN">

<form id="uploadForm"
      action="/upload"
      method="post"
      enctype="multipart/form-data">
    <!-- form fields -->
    <input type="hidden" name="_csrf" value="<auto-token-from-thymeleaf>">
</form>
```

The hidden input line may be added automatically by Thymeleaf via `CsrfRequestDataValueProcessor` because the POST form uses `th:action`. **There is no need to remove that input for the header approach to work**. When a request carries a valid CSRF header, the filter can read the header before parsing the multipart body, provided no other filter has already parsed the body first.

Never hardcode token values. In Spring Security 6, the token value exposed on the request may be **masked** to mitigate BREACH attacks. Two GETs in the same session can return two different strings even though the expected token in the repository has not changed.

## 5. Submitting Uploads with fetch and FormData

### 5.1. Four Mandatory Rules

1. `event.preventDefault()` prevents the browser from natively submitting the form via a second request.
2. `new FormData(form)` collects all fields (including files) and constructs the proper multipart body.
3. `headers: { [csrfHeaderName]: csrfToken }` puts the token **into the request header**.
4. **Do not set `Content-Type` manually**; the browser must auto-generate the exact `multipart/form-data; boundary=...`.

On the same origin, `fetch` uses `credentials: "same-origin"` to send session cookies. Never send session cookies or CSRF tokens in the URL.

### 5.2. Complete JavaScript

Intended contents for `/js/upload.js`:

```javascript
const form = document.getElementById("uploadForm");
const statusNode = document.getElementById("uploadMessage");
const submitButton = form.querySelector('button[type="submit"]');
const fileInput = document.getElementById("document");

let uploading = false;

function readCsrfFromPage() {
    const token = document.querySelector(
        'meta[name="_csrf"]')?.content;
    const headerName = document.querySelector(
        'meta[name="_csrf_header"]')?.content;

    if (!token || !headerName) {
        throw new Error("Page does not contain valid CSRF details");
    }

    return { token, headerName };
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    if (uploading || !form.reportValidity()) {
        return;
    }

    const file = fileInput.files?.[0];
    if (!file) {
        statusNode.textContent = "Please select a file to upload.";
        return;
    }

    // This check only helps UX; the server must still enforce size limits.
    const maxBytes = 5 * 1024 * 1024;
    if (file.size > maxBytes) {
        statusNode.textContent = "File exceeds the 5 MB limit.";
        return;
    }

    let csrf;
    try {
        csrf = readCsrfFromPage();
    } catch {
        statusNode.textContent =
            "Security details are unavailable. Please reopen the page.";
        return;
    }

    // FormData preserves the file and form fields.
    const body = new FormData(form);

    uploading = true;
    submitButton.disabled = true;
    statusNode.textContent = "Uploading...";

    try {
        const response = await fetch(form.action, {
            method: "POST",
            credentials: "same-origin",
            headers: {
                [csrf.headerName]: csrf.token
            },
            body
            // Do not set Content-Type manually.
        });

        if (response.redirected || response.status === 401) {
            statusNode.textContent =
                "You may need to log in again and open a fresh upload page.";
            return;
        }

        if (response.status === 403) {
            statusNode.textContent =
                "Request rejected. Please check permissions or " +
                "open a fresh page to obtain a valid CSRF token.";
            return;
        }

        if (response.status === 413) {
            statusNode.textContent =
                "The file or total request exceeds server limits.";
            return;
        }

        if (response.status === 400 || response.status === 415) {
            statusNode.textContent =
                "Invalid file data or request format.";
            return;
        }

        if (!response.ok) {
            statusNode.textContent =
                "Upload failed, HTTP " + response.status;
            return;
        }

        const receipt = await response.json();
        statusNode.textContent =
            "Server received " + receipt.receivedBytes + " bytes.";
    } catch {
        statusNode.textContent =
            "Connection lost. Upload outcome is unknown; " +
            "please check before resubmitting.";
    } finally {
        uploading = false;
        submitButton.disabled = false;
    }
});
```

This snippet prevents double-submits within the same page while a request is in flight; **it does not guarantee the upload executes only once on the server**. For retries after timeouts, use an upload ID, transaction state, and idempotency if business rules require it.

HTTP 403 can come from **CSRF** or **authorization**. Do not repeatedly call a token endpoint for every 403; only do so when the cause relates to CSRF/session, while keeping selected inputs intact if the user stays on the same page.

### 5.3. Why Not Set Content-Type?

Here is an **incorrect** example:

```javascript
// Wrong: missing multipart boundary.
await fetch("/upload", {
    method: "POST",
    headers: {
        "Content-Type": "multipart/form-data",
        "X-CSRF-TOKEN": "<token>"
    },
    body: new FormData(document.querySelector("form"))
});
```

With multipart, `Content-Type` must include a `boundary` matching the delimiter generated by the browser. When using `FormData`, let the browser set this header. Manually assigning `multipart/form-data` without a boundary can cause the multipart parser to return 400/415 or fail reading the body.

Here is the **correct** way:

```javascript
const payload = new FormData(form);
const csrf = readCsrfFromPage();

await fetch(form.action, {
    method: "POST",
    credentials: "same-origin",
    headers: { [csrf.headerName]: csrf.token },
    body: payload
});
```

You do not need to convert files to Base64 or JSON to send them via `fetch`; `FormData` lets the browser transmit files using standard multipart encoding.

### 5.4. Sending a File Without an HTML Form

`FormData` can also be built programmatically:

```javascript
const payload = new FormData();
payload.append("document", fileInput.files[0]);
payload.append("description", "User document");

const { token, headerName } = readCsrfFromPage();

const result = await fetch("/upload", {
    method: "POST",
    credentials: "same-origin",
    headers: { [headerName]: token },
    body: payload
});
```

In this case, the CSRF token only needs to be in the header—no `_csrf` part is required. Still, the GET page must supply a valid token matching the application's request handler and repository.

## 6. Upload Progress with XMLHttpRequest

Browser `fetch` does not provide a simple, consistent **upload** progress API comparable to `xhr.upload.onprogress`. When a progress bar is needed, use `XMLHttpRequest`. The CSRF rule remains identical: set the header name and token before calling `send(FormData)`.

Example snippet that can replace the `fetch` listener (do not attach both submit listeners simultaneously):

```javascript
function uploadWithProgress(form, onProgress, onComplete) {
    const csrf = readCsrfFromPage();
    const body = new FormData(form);

    const xhr = new XMLHttpRequest();
    xhr.open("POST", form.action);
    xhr.setRequestHeader(csrf.headerName, csrf.token);

    // On the same origin, cookies are sent normally.
    xhr.upload.addEventListener("progress", (event) => {
        if (!event.lengthComputable) return;

        const percent = Math.round(
            (event.loaded / event.total) * 100
        );
        onProgress(percent);
    });

    xhr.addEventListener("load", () => {
        const contentType =
            xhr.getResponseHeader("Content-Type") || "";

        // Avoid mistaking redirected login HTML for a successful upload.
        const successfulJson =
            xhr.status >= 200 &&
            xhr.status < 300 &&
            contentType.includes("application/json");

        onComplete({
            ok: successfulJson,
            status: xhr.status,
            body: xhr.responseText
        });
    });

    xhr.addEventListener("error", () => {
        onComplete({ ok: false, status: 0 });
    });

    xhr.addEventListener("abort", () => {
        onComplete({ ok: false, status: 0 });
    });

    xhr.send(body);
    return xhr;
}
```

`event.loaded / event.total` reflects **bytes sent by the client**, not necessarily that the file has been scanned, validated, or durably saved on the server. Reaching 100% network upload does not mean backend processing is finished. To show backend processing progress, expose a separate status endpoint keyed by upload ID.

If uploading across origins, `xhr.withCredentials`, CORS, and cookies have separate requirements; never enable cross-origin credentials indiscriminately. In this same-origin example, the browser attaches the matching cookie automatically.

## 7. Fetching the CSRF Token via a GET Endpoint Without Thymeleaf HTML

An SPA or a page that does not render `_csrf` directly may need a **GET /api/csrf** endpoint. This endpoint performs no upload or data mutation; it simply supplies current token details to JavaScript. In the example, it requires an authenticated user.

### 7.1. Servlet: Reading the Token from the Request

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfEndpoint {

    public record CsrfResponse(
            String parameterName,
            String headerName,
            String token) {}

    @GetMapping("/api/csrf")
    public ResponseEntity<CsrfResponse> current(HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute(
                CsrfToken.class.getName());

        if (token == null) {
            throw new IllegalStateException(
                    "No CSRF token present in request");
        }

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(new CsrfResponse(
                        token.getParameterName(),
                        token.getHeaderName(),
                        token.getToken()));
    }
}
```

`getToken()` triggers resolution when Spring Security uses **deferred token loading**. The token must come from the current request as exposed by the handler; never query the repository directly and put a **raw token** in the header when the configured handler expects a masked value.

Sample response:

```json
{
  "parameterName": "_csrf",
  "headerName": "X-CSRF-TOKEN",
  "token": "token-for-current-request"
}
```

This is illustrative data only, not a usable token. The response should include `Cache-Control: no-store` and must never be cached by shared proxies/CDNs across requests.

### 7.2. JavaScript Fetching the Token Before Uploading

```javascript
async function loadCsrf() {
    const response = await fetch("/api/csrf", {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store",
        headers: { "Accept": "application/json" }
    });

    const type = response.headers.get("Content-Type") || "";
    if (!response.ok || response.redirected ||
        !type.includes("application/json")) {
        throw new Error("Unable to obtain token; login may be required.");
    }

    const result = await response.json();
    if (!result.headerName || !result.token) {
        throw new Error("Token response is incomplete.");
    }
    return result;
}

async function uploadFile(file, csrf) {
    const payload = new FormData();
    payload.append("document", file);

    return fetch("/upload", {
        method: "POST",
        credentials: "same-origin",
        headers: { [csrf.headerName]: csrf.token },
        body: payload
    });
}
```

`loadCsrf()` can be called during UI initialization or after authentication/session changes. There is no need to fetch a new token before **every** request if the repository and session remain valid; polling GET token too frequently increases traffic and can interfere with idle timeouts.

**Warning:** If the GET endpoint redirects to a login page, `fetch` may follow the redirect and receive HTML with status 200. Therefore, inspect `Content-Type` and `response.redirected`, not just `response.ok`. After logging in, obtain a token for the new session before retrying.

### 7.3. CookieCsrfTokenRepository and the SPA Handler

Some SPAs use `CookieCsrfTokenRepository` so the client reads an `XSRF-TOKEN` cookie and sends `X-XSRF-TOKEN`. In Spring Security 6, the default token request handler applies XOR/BREACH masking to request-exposed tokens. **A raw cookie value is not necessarily directly compatible with how the default handler resolves header tokens**.

If implementing double-submit cookie/SPA support per Spring Security documentation, review the `SpaCsrfTokenRequestHandler` pattern along with token handling after authentication/logout. Never switch to `CookieCsrfTokenRepository.withHttpOnlyFalse()` just to "make 403 go away" without evaluating XSS risks and how JavaScript reads cookies. For server-rendered applications, tokens in meta tags or a GET endpoint as above are usually easier to control.

## 8. When the Session Changes Mid-Upload

The CSRF token in the header is tied to the **security context** expected by the server. Example:

```text
Tab A: GET /upload → renders token A, session S
Tab B: logs out or session S expires
Tab A: POST /upload, header token A + old cookie
       → May return CSRF 403 or trigger session/auth handling
User logs in again → GET /upload or GET /api/csrf → valid token
User checks upload status and intentionally sends a new request
```

If an upload fails, **do not automatically retry solely because an old token got 403**. Determine whether the request was blocked before the controller or already entered processing (especially when network errors/timeouts occur while the server is writing a file). For large uploads or costly actions, the server should expose an upload ID to query outcome before retrying.

| Outcome | Possible Meaning | Action |
| --- | --- | --- |
| 403 | Invalid/missing CSRF or authorization denial | Distinguish rejection source via logs/error codes; do not refresh endlessly. |
| 401 or login redirect | Unauthenticated / session changed | Log in again and GET a fresh token before POSTing. |
| 400 | Missing `document`, malformed multipart, validation error | Inspect `FormData`, boundary, file, and server error message. |
| 413 | File/request exceeds server or proxy limits | Pick an appropriate file; never raise limits indefinitely. |
| 415 | Unsupported `Content-Type` | Check `multipart/form-data` and controller mapping. |
| 5xx | Backend/storage processing error | Check logs and upload status; do not auto-retry without checking outcome. |
| Network error (no status) | Response lost; server may already have processed it | Query upload ID/transaction status before resending. |

## 9. CORS, Cookies, CSP, and Other Protection Layers

### 9.1. Same-Origin Should Be the Default

When the page and upload API share the same origin:

- `fetch(..., credentials: "same-origin")` sends cookies in the right context.
- The CSRF header is read from same-origin meta tags/endpoints.
- No extra CORS policy is needed just for same-origin uploads.
- The form action uses `th:action` to resolve the context path accurately.

If the frontend lives on a different origin, a custom CSRF header normally causes the browser to send a **CORS preflight OPTIONS** request. The preflight can be blocked if the security chain does not configure CORS ahead of authentication appropriately. In that case, the upload POST may never even be sent to the server, which differs from a CSRF 403.

An illustrative Servlet CORS configuration for **a specific trusted origin**:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class UploadCorsConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://frontend.example.test"));
        config.setAllowedMethods(List.of("GET", "POST"));
        config.setAllowedHeaders(List.of(
                "Content-Type", "Accept", "X-CSRF-TOKEN"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/upload", config);
        source.registerCorsConfiguration("/api/csrf", config);
        return source;
    }
}
```

To activate this bean, the security chain must call `http.cors(Customizer.withDefaults())`. This is a minimal allowlist pattern, **not a blanket recommendation to enable cross-origin credentialed uploads**: if origins are cross-site, `SameSite`/`Secure` cookies, browser restrictions, and authentication strategy must also align. Never set `allowedOrigins("*")` with credentials, and never open origins to untrusted frontends.

### 9.2. A CSRF Header Does Not Replace Other Defenses

Combine it with:

- **HTTPS + HSTS:** prevent cookies and file contents from traversing unencrypted HTTP.
- **Cookie flags:** `Secure`, `HttpOnly`, and `SameSite` aligned with your threat model and proxies.
- **CSP + HTML encoding:** mitigate XSS; XSS on the page can read the CSRF token from the DOM and initiate uploads itself.
- **HTTP firewall:** block malformed requests and invalid paths/encodings per configuration.
- **Authorization:** verify the user has rights to the target folder/object.
- **File security:** check actual file type, filename, malicious content, quotas, retention, and download permissions.
- **Session management:** timeouts, login/logout token lifecycle, and multi-tab handling.

Never store CSRF tokens in URLs/queries, logs, `localStorage`, or widely shared storage for frontend convenience. Tokens exposed in meta tags should only be consumed by trusted scripts on the page, backed by full XSS defenses.

## 10. Multipart Uploads in WebFlux/Reactive

In WebFlux, Spring Security uses `CsrfWebFilter` instead of `CsrfFilter`. The default repository is typically backed by `WebSession`; the token is exposed as `Mono<CsrfToken>` on `ServerWebExchange`.

The **CSRF header with FormData** approach still holds in principle: when the token arrives in a header and the CSRF handler reads from headers, the system does not need to parse multipart just to look for a hidden CSRF field.

### 10.1. Reactive Security Chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveUploadSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers("/upload", "/api/csrf")
                        .authenticated()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

This configuration is for a **separate WebFlux application**; never mix it carelessly with Servlet `HttpSecurity` from Section 3. WebFlux multipart classes differ from Servlet: do not use `MultipartFilter` or `spring.servlet.multipart.*` to control the Reactive parser.

### 10.2. Reactive Token Endpoint

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveCsrfEndpoint {

    public record CsrfResponse(String headerName, String token) {}

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<CsrfResponse>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> tokenPublisher =
                exchange.getAttribute(CsrfToken.class.getName());

        if (tokenPublisher == null) {
            return Mono.error(new IllegalStateException(
                    "CSRF token publisher has not been exposed"));
        }

        return tokenPublisher.map(token -> ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(new CsrfResponse(
                        token.getHeaderName(), token.getToken())));
    }
}
```

Never cast `Mono<CsrfToken>` to a synchronous token or call `block()` on the event loop. This endpoint only provides the token; it does not re-authenticate a user whose session expired.

### 10.3. WebFlux Upload Endpoint (Illustrative)

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.codec.multipart.FilePart;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveUploadController {

    public record UploadReceipt(String state) {}

    @PostMapping(value = "/upload",
                 consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    Mono<ResponseEntity<UploadReceipt>> upload(
            @RequestPart("document") FilePart document) {

        // Illustrates an endpoint that passed security and was routed.
        // Has not consumed, validated, or saved FilePart contents yet.
        return Mono.just(ResponseEntity.status(HttpStatus.CREATED)
                .body(new UploadReceipt("ROUTED")));
    }
}
```

In a real application, you must **consume and process `FilePart` reactively** (e.g., streaming to a backpressure-aware storage pipeline), bound codec/part memory/disk usage, validate contents, and only confirm upload success after durable storage completes. Never return 201 as in the demo before business ingestion succeeds.

WebFlux provides `ServerCsrfTokenRequestAttributeHandler.setTokenFromMultipartDataEnabled(true)` if an application is required to read a hidden CSRF field from the multipart body. **This option is off by default**; when using headers, there is no need to enable it. Enabling it can force the system to parse the multipart body before CSRF is accepted, introducing resource trade-offs. That is a separate option, not a requirement of the header-based flow.

## 11. Testing Header-Based CSRF with MockMvc

`spring-security-test` provides `csrf().asHeader()` to attach the token to the test request's **header**. This is especially suited for testing upload controllers that do not require the token in the body.

### 11.1. Servlet Tests

```java
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.is;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class UploadHeaderCsrfTests {

    @Autowired
    MockMvc mvc;

    private MockMultipartFile sampleFile() {
        return new MockMultipartFile(
                "document",
                "sample.txt",
                "text/plain",
                "demo".getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void uploadWithoutCsrfHeaderIsRejected() throws Exception {
        mvc.perform(multipart("/upload")
                        .file(sampleFile())
                        .with(user("learner")))
                .andExpect(status().isForbidden());
    }

    @Test
    void uploadWithInvalidCsrfHeaderIsRejected() throws Exception {
        mvc.perform(multipart("/upload")
                        .file(sampleFile())
                        .with(user("learner"))
                        .with(csrf().asHeader().useInvalidToken()))
                .andExpect(status().isForbidden());
    }

    @Test
    void uploadWithValidCsrfHeaderWorks() throws Exception {
        mvc.perform(multipart("/upload")
                        .file(sampleFile())
                        .with(user("learner"))
                        .with(csrf().asHeader()))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.receivedBytes", is(4)));
    }

    @Test
    void pageRendersCsrfMetaTags() throws Exception {
        mvc.perform(get("/upload").with(user("learner")))
                .andExpect(status().isOk())
                .andExpect(content().string(
                        containsString("name=\"_csrf_header\"")))
                .andExpect(content().string(
                        containsString("name=\"_csrf\"")));
    }
}
```

In this test, `.with(csrf().asHeader())` generates a valid token and puts it into the header via Spring Security Test. It **does not prove** that client JavaScript reads the meta tags properly or that the browser builds a valid boundary. The GET test checks that the view includes CSRF metadata; to verify the full upload pipeline, test with a browser or an integration test against a real HTTP server.

### 11.2. Distinguishing Header Tests from Body Field Tests

Compare the two styles in MockMvc:

```java
// CSRF in body parameter (default for test postprocessor)
mvc.perform(multipart("/upload")
        .file(sampleFile())
        .with(user("learner"))
        .with(csrf()));

// CSRF in HTTP header
mvc.perform(multipart("/upload")
        .file(sampleFile())
        .with(user("learner"))
        .with(csrf().asHeader()));
```

Both pass CSRF validation when MockMvc constructs the multipart request in memory. They verify **how Spring Security reads the token from the test request**, without testing `MultipartFilter` ordering in a container. That is why testing real HTTP requests is essential when the main goal is **avoiding multipart parsing before security**.

### 11.3. End-to-End Verification in the Browser

Test in development:

1. Log in, open `GET /upload`; verify the HTML response includes the `_csrf` and `_csrf_header` meta tags.
2. Submit via `fetch`. In DevTools Network, confirm the POST carries the session cookie, CSRF header, and multipart body with boundary.
3. Confirm the browser-generated `Content-Type` includes `boundary=...`, not a string manually set by JavaScript.
4. Omit the CSRF header and submit. Expect 403 by default and no business file write.
5. Replace the header with an invalid token while keeping the cookie; expect 403.
6. Log out in another tab or let the session expire, then try uploading from the old page; verify the error and GET a fresh form/token after logging in.
7. Send a file exceeding `max-file-size`; inspect the response from proxy/container/MultipartResolver. It may be 400, 413, or another system code—not necessarily 403.
8. If `MultipartFilter` was previously configured before security, check filter registrations and temp storage to verify the header path is not triggering premature parsing unexpectedly.
9. Simulate a connection drop during upload; check file save status before retrying.

Never place real cookies, tokens, or sensitive file contents into issue trackers or test logs.

## 12. Handling Large Uploads, Chunking, and Retries

### 12.1. Every State-Changing Request Requires CSRF

For chunked uploads:

```text
POST /upload-sessions       + CSRF header  → issues uploadId
PATCH /upload-sessions/{id} + CSRF header  → sends each chunk
POST /upload-sessions/{id}/finish + CSRF header → completes upload
GET /upload-sessions/{id}  (reads status, normally does not need CSRF)
```

`POST`/`PATCH` methods still fall under default CSRF rules when endpoints use session cookies, even though each chunk is only part of a file. Ensure every request sends a token matching **the current session**, and when login/logout/session changes, stop sending chunks with an old token.

### 12.2. Never Use a CSRF Token as an Upload ID

A CSRF token defends against forged requests; it does not represent a specific upload session. Server-side uploads need a dedicated `uploadId`/operation ID tied to the principal, access permissions, file metadata, chunk numbers, version, and expiration. If the client retries a chunk, the service must recognize that the chunk was already processed to avoid duplicate writes.

Disabling UI buttons and sending the right header does not replace **idempotency** at the storage layer. For direct multipart uploads to object storage using presigned URLs, requests **going straight to the storage provider** use a different authentication mechanism than requests to your Spring Security app; never send your app's session cookies or CSRF tokens to a third-party storage origin unless explicitly architected for it. Restrict presigned URLs by lifetime, size, HTTP method, and permissions.

### 12.3. State When the Network Fails

When `fetch` throws due to a network error, you cannot be sure whether the server saved the file. If the request passed CSRF and began writing the object, the response may have been lost after processing succeeded. Before retrying, GET the status by upload ID, then decide whether to resend the chunk or finalize. For chunk streaming, use checksums/content hashes and size verification to detect corruption.

## 13. File Security and Resource Limits

Sending CSRF in a header keeps the filter from having to parse multipart **just to locate the token**, yet that alone cannot stop malicious files or oversized uploads.

| Risk | Additional Mitigation |
| --- | --- |
| Many concurrent uploads exhausting RAM/disk | Limit file/request sizes at gateway/container, concurrency limits, and temporary quotas. |
| Filenames containing `../` or control characters | Generate storage keys on the server; never use `getOriginalFilename()` directly as a path. |
| Spoofed PDF/image files | Validate extension, declared MIME type, and file signatures/magic bytes; scan content as needed. |
| Uploading malicious scripts/HTML/SVG | Never serve uploaded files unchecked from the same origin; use download disposition, CSP/sandboxing, and content inspection. |
| User uploading to another user's resource | Verify ownership in the service layer, not merely that the user is authenticated. |
| Temporary files lingering after errors | Verify cleanup in multipart resolver/container for parse errors, CSRF rejections, timeouts, and disconnects. |
| Upload retries creating duplicate copies | Upload ID/idempotency keys and transaction/storage constraints. |
| User leaving page mid-upload | Prompt about unfinished upload, provide status endpoints, and enforce TTL cleanup. |

In particular, never store user-uploaded files directly inside the web root or static directories. Use private storage with explicit metadata and access rules. When supporting downloads, the download endpoint must enforce authorization and return safe `Content-Type`/`Content-Disposition` headers.

## 14. Diagnostic Table

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| Upload HTML renders, yet JavaScript POST returns 403 | Missing CSRF header, stale token, or wrong-session cookie | Check meta tags, Network Request Headers, and cookies; refresh session if needed. |
| Header is present, yet server still returns 403 | Handler/repository mismatch, raw token sent to XOR handler, missing permissions | Compare configured handlers, principal, and CSRF logs (without logging tokens). |
| Plain form with hidden input works, `fetch` fails | JS not reading `headerName`/`token` properly | Read `_csrf.headerName` / `_csrf.token` from server; never hardcode. |
| `fetch` returns 400/415 | Manually set `Content-Type: multipart/form-data` without boundary | Let the browser generate the multipart boundary automatically. |
| `fetch` returns login HTML with status 200 | Browser followed redirect after session expired | Check `response.redirected`/`Content-Type`; log in and get a new token. |
| Cross-origin POST cannot be sent | Blocked CORS preflight or mismatched credentials/cookies | Inspect OPTIONS and CORS allowlist; do not disable CSRF. |
| Token GET returns a different string each time | XOR masking/BREACH protection | Do not assume repository rotated the token; test with an actual POST. |
| Header upload still writes temp files before 403 | `MultipartFilter` or proxy/container parses/buffers before security | Audit filter order and ingress; enforce size/rate/quota limits. |
| Upload fails with 413 | File/request exceeded limits | Check size policy across proxy, container, and Spring. |
| XHR reports 100% yet file is not ready | 100% only reflects bytes sent; backend processing is unfinished | Poll business/upload ID status. |
| Duplicate files after retry | Missing idempotency/upload state | Add operation IDs and server reconciliation. |
| Reactive multipart body-only returns 403 | WebFlux does not read tokens from multipart bodies by default | With JavaScript, send a header; when body-only is required, configure handler and test resources. |

## 15. Comprehensive Practice Exercise

**Context:** An internal system uses Spring MVC, Thymeleaf, session cookies, and Spring Security. Users upload documents up to 5 MB via a JavaScript button. The app must block CSRF without parsing the multipart body before security just to read the token.

1. Create `GET /upload` displaying a file input plus server-rendered `_csrf` and `_csrf_header` meta tags.
2. Create `POST /upload` accepting `MultipartFile`, keeping CSRF and authentication enabled.
3. Write `fetch + FormData`, setting the header dynamically from `_csrf.headerName`. Do not assign multipart `Content-Type` manually.
4. Verify in DevTools that the request contains the CSRF header, session cookie, and `Content-Type` with a boundary.
5. Omit or alter the header while uploading a valid file: POST is rejected with 403 and the controller does not execute.
6. Test uploading over 5 MB, empty files, and unusual filenames; verify messages and server-side limits.
7. Add progress display with `XMLHttpRequest` if needed, explaining why 100% bytes sent does not prove backend processing succeeded.
8. Log out in another tab and try uploading from the old tab; guide the user to re-login, GET a fresh token, and actively resubmit.
9. Write MockMvc tests covering `csrf().asHeader()`, missing token, and invalid token, plus HTML tests checking meta tags.
10. If using WebFlux, write an asynchronous token endpoint with `Mono<CsrfToken>`, keeping header-based CSRF without enabling body parsing just to locate tokens.
11. Sketch chunked uploads: every POST/PATCH carries the CSRF header, while the server maintains a dedicated upload ID and idempotency.

**Completion criteria:** The learner demonstrates how headers allow Spring Security to validate CSRF before the application needs to parse multipart, handles cookies and boundaries accurately, tests both normal and failure flows, and never confuses CSRF with authorization or file content validation.

## References

- [Spring Security — Servlet CSRF (Multipart and JavaScript)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): placing tokens in headers, multipart forms, and `MultipartFilter` trade-offs.
- [Spring Security — Servlet CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf().asHeader()` and `useInvalidToken()` in MockMvc.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`, `Mono<CsrfToken>`, and token handling.
- [Spring Security — WebFlux CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): testing CSRF requests with `WebTestClient`.
- [Spring Framework — Multipart Resolver](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet/multipart.html): multipart handling in Servlet.
- [MDN — FormData](https://developer.mozilla.org/en-US/docs/Web/API/FormData): sending files via JavaScript.
- [MDN — Using FormData Objects](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_FormData_Objects): multipart boundaries and submitting `FormData` with Fetch/XHR.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): file validation, storage, file size, and upload security.
