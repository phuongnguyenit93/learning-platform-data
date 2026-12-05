# Multipart Uploads and Body Parsing Order

In the `SPRING_SECURITY_HTTP_PROTECTION` module, HTTP and browser defense layers include CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session management. When a form includes **file uploads**, CSRF introduces a special problem: **to read the token from a multipart body, the server usually has to parse the body; yet parsing the body can write temporary files before the request is security-checked**.

If the application runs Spring Security checks before reading the multipart body, the hidden `_csrf` input may not be accessible as a request parameter yet. Conversely, if the multipart parser runs before the security chain, unauthenticated callers can send data that consumes temporary storage before being rejected.

This lesson belongs to the **CSRF and Forms** chapter and explains filter/reader ordering, two approaches for sending tokens in Spring MVC/Servlet, differences in WebFlux/Reactive, resource implications, and practical testing.

## 1. Objectives

After this lesson, learners can:

- Distinguish **receiving the HTTP body**, **parsing multipart**, **writing temporary files**, **validating CSRF**, and **executing business upload logic**.
- Explain why `Content-Type: multipart/form-data` requires careful configuration when the CSRF token resides in the body.
- Place `MultipartFilter` before Spring Security when required to read `_csrf` from a plain HTML form's hidden field.
- Use a **CSRF header** with `fetch + FormData` so Spring Security does not have to parse multipart just to read the token.
- Recognize the drawbacks of putting a CSRF query parameter in the form action and why it is not preferred.
- Configure file/request limits, temporary storage, file-type checks, and storage authorization; diagnose 400/403/413 responses.
- Test Servlet with MockMvc and a real container; compare Reactive with `setTokenFromMultipartDataEnabled`.

## 2. What Does a Multipart Body Contain?

Standard forms usually submit `application/x-www-form-urlencoded`, whereas forms with files use `multipart/form-data`. The body is split into multiple parts separated by a `boundary`:

```http
POST /files/upload HTTP/1.1
Cookie: JSESSIONID=<session-cookie>
Content-Type: multipart/form-data; boundary=----DemoBoundary

------DemoBoundary
Content-Disposition: form-data; name="description"

Project report
------DemoBoundary
Content-Disposition: form-data; name="_csrf"

<token-from-HTML>
------DemoBoundary
Content-Disposition: form-data; name="document"; filename="report.pdf"
Content-Type: application/pdf

<binary-file-data>
------DemoBoundary--
```

In the HTTP headers, the server sees `Content-Type` and the cookie. However, `_csrf` sits **inside a part of the body**. To expose that part as `request.getParameter("_csrf")`, the application may need `MultipartResolver`/`MultipartFilter` or the container's corresponding multipart parsing support.

If the token is instead placed in an HTTP header such as `X-CSRF-TOKEN`, `CsrfFilter` can read the header before the application's multipart decoder runs.

### 2.1. Processing Sequence

```mermaid
flowchart TB
    subgraph Body["A. Token in multipart body"]
      A1["POST multipart"] --> A2["MultipartFilter parses multipart"]
      A2 --> A3["May create temporary files"]
      A3 --> A4["CsrfFilter validates token"]
      A4 --> A5["Authentication / authorization"]
      A5 --> A6["Upload controller"]
    end
    subgraph Header["B. Token in HTTP header"]
      B1["POST multipart + CSRF header"] --> B2["CsrfFilter validates header"]
      B2 --> B3["Authentication / authorization"]
      B3 --> B4["Multipart resolver reads file"]
      B4 --> B5["Upload controller"]
    end
```

The diagram shows the order **inside the application**. A reverse proxy, API gateway, or servlet container may buffer the request body before the filter chain depending on deployment; enforce upload limits at ingress regardless of the CSRF choice.

### 2.2. Do Not Equate Temporary Files with Accepted Files

| Step | What Can Happen? | Security Status |
| --- | --- | --- |
| Receive request over network | Uses bandwidth, proxy buffers | CSRF/authentication may not have been checked yet. |
| Parse multipart | Creates part objects, reads RAM, writes temp files | May happen **before** Spring Security. |
| Validate CSRF | Compares request token against repository | Invalid token: typically 403. |
| Authentication / authorization | Checks user, roles, and resource permissions | Insufficient permission: 401/redirect/403 per configuration. |
| Controller/service | Validates file and writes to durable storage | Only runs when security permits. |

A request lacking CSRF can still create **temporary** files if multipart was already parsed, yet the controller will not save **durable** files when the filter rejects it. This creates a risk of consuming CPU, RAM, disk, or exhausting inodes even though business logic never runs.

## 3. Choosing an Approach Based on the UI

| Scenario | Where to Send CSRF Token | Appropriate Reading Order | Notes |
| --- | --- | --- | --- |
| Browser with JavaScript | **HTTP header** carrying the current request's token | Spring Security checks the header before the app parses multipart | Usually preferred; must handle `fetch` and errors. |
| Plain HTML form without JavaScript | Hidden `_csrf` field in multipart body | `MultipartFilter` runs before Spring Security to expose form parameters | Temporary files may be created before CSRF/authentication. |
| Plain form where early parsing is unacceptable | Token in form action query string (noted as a trade-off in official docs) | Security reads URL before body | Risks leaking tokens in logs and URLs; not preferred. |
| WebFlux with JavaScript | CSRF header | `CsrfWebFilter` reads header; multipart reader runs later | Still must limit body/part/codec sizes. |
| WebFlux HTML form with hidden token only | Multipart form field | Enable option to read token from multipart data | Off by default and requires resource-impact evaluation. |

**Simply adding an input does not solve filter ordering.** Thymeleaf may render the hidden input accurately, yet POST still returns 403 if the security filter runs before multipart request parameters are exposed.

## 4. Spring MVC/Servlet Example with an Upload Page

Core dependencies (Spring Boot):

```groovy
implementation 'org.springframework.boot:spring-boot-starter-web'
implementation 'org.springframework.boot:spring-boot-starter-security'
implementation 'org.springframework.boot:spring-boot-starter-thymeleaf'

testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.springframework.security:spring-security-test'
```

### 4.1. Security Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/files/**").authenticated()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

This example restricts uploads to authenticated users. CSRF remains enabled; never add `csrf.disable()` or `ignoringRequestMatchers("/files/**")` to work around multipart integration errors.

### 4.2. Controller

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
public class FileUploadController {

    public record UploadReceipt(long receivedBytes) {}

    @GetMapping("/files/upload")
    String form() {
        return "file-upload";
    }

    @PostMapping(value = "/files/upload",
                 consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @ResponseBody
    ResponseEntity<UploadReceipt> upload(
            @RequestParam("document") MultipartFile document) {
        if (document.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Please select a file");
        }

        // Example only confirms file receipt; does not persist the file durably.
        // Real systems must check file type, owner,
        // actual content, limits, and storage.
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new UploadReceipt(document.getSize()));
    }
}
```

The controller is invoked after the security chain only if every component is configured properly. `MultipartFile` may reference data in RAM/temporary files; it is not proof that the file has been safety-checked or durably stored.

### 4.3. HTML + Thymeleaf

Create `src/main/resources/templates/file-upload.html`:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Upload Document</title>
</head>
<body>
    <h1>Upload Document</h1>
    <form id="uploadForm"
          th:action="@{/files/upload}"
          method="post"
          enctype="multipart/form-data">
        <label for="document">Document</label>
        <input id="document"
               name="document"
               type="file"
               required>
        <button type="submit">Upload</button>
    </form>
</body>
</html>
```

With Thymeleaf properly integrated with Spring Security, `th:action` on a POST form automatically inserts the token via `CsrfRequestDataValueProcessor`. The **rendered** HTML will include:

```html
<input type="hidden" name="_csrf" value="server-rendered-token">
```

Never hardcode real tokens; `_csrf.parameterName` and `_csrf.token` come from Spring Security. Since Spring Security 6, the default XOR/BREACH handler may cause the rendered token string to vary across GET requests even while the session token stays the same.

**Important:** The hidden input above only puts the token inside the multipart body. It does not guarantee `CsrfFilter` can read the input if multipart has not been parsed yet. If the browser submits this form without JavaScript, you need the `MultipartFilter` strategy in Section 5.

## 5. Plain HTML Approach: MultipartFilter Before Spring Security

### 5.1. Mechanism

In Servlet, `MultipartFilter` wraps the request as a multipart-aware request. When placed **before** `springSecurityFilterChain`, it allows Spring Security to read the CSRF parameter from the parsed request body:

```text
POST /files/upload
    |
    v
MultipartFilter (reads multipart, may write temp files)
    |
    v
CsrfFilter (reads _csrf parameter, compares token)
    |
    +-- missing/wrong token -> 403, controller does NOT run
    |
    +-- valid token -> authentication/authorization
                           |
                           v
                       Controller
```

Spring Security officially documents this option along with the risk of temporary files being written before the request is authorized.

### 5.2. Servlet Applications Using Traditional Security Initializer

If the application configures `AbstractSecurityWebApplicationInitializer` manually:

```java
import jakarta.servlet.ServletContext;
import org.springframework.security.web.context.AbstractSecurityWebApplicationInitializer;
import org.springframework.web.multipart.support.MultipartFilter;

public class SecurityApplicationInitializer
        extends AbstractSecurityWebApplicationInitializer {

    @Override
    protected void beforeSpringSecurityFilterChain(
            ServletContext servletContext) {
        insertFilters(servletContext, new MultipartFilter());
    }
}
```

This example is for the Servlet initializer model. In Spring Boot, which already registers the security filter, do not add a separate initializer just to copy this snippet.

### 5.3. Spring Boot: Setting Order with FilterRegistrationBean

```java
import org.springframework.boot.autoconfigure.security.SecurityProperties;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.multipart.support.MultipartFilter;

@Configuration
public class MultipartFilterConfig {

    @Bean
    FilterRegistrationBean<MultipartFilter> multipartBeforeSecurity() {
        FilterRegistrationBean<MultipartFilter> registration =
                new FilterRegistrationBean<>(new MultipartFilter());

        registration.setName("multipartFilterBeforeSecurity");
        registration.addUrlPatterns("/*");
        registration.setOrder(
                SecurityProperties.DEFAULT_FILTER_ORDER - 1);
        return registration;
    }
}
```

`setOrder` places the multipart filter ahead of Boot's default security filter order. If your project customizes filter ordering, runs multiple filter chains, or uses custom servlet registrations, verify the **actual runtime order**. Do not assume correctness from reading code alone.

`MultipartFilter` looks up the corresponding resolver or uses `StandardServletMultipartResolver` in compatible environments. When using the Servlet Part API, the container requires multipart configuration. Spring Boot normally provides this from `spring.servlet.multipart.*`; avoid duplicate filter registrations and inspect existing resolvers.

In `application.properties`, illustrative limits:

```properties
spring.servlet.multipart.enabled=true
spring.servlet.multipart.max-file-size=5MB
spring.servlet.multipart.max-request-size=6MB
spring.servlet.multipart.file-size-threshold=0B
```

`file-size-threshold` determines when data spills to temporary files; `0B` here clearly exposes temporary disk activity. The 5 MB / 6 MB figures are for this exercise; production systems must choose business-appropriate limits, configure matching ingress limits, and bound request concurrency.

### 5.4. Trade-off: Anyone Can Put Pressure on Temporary Storage

When `MultipartFilter` runs before Spring Security, an unauthenticated sender can submit multipart requests that the filter must accept/parse before knowing whether the token is valid. If they write temporary files, an attacker can fill disk or spike CPU/IO even though the controller never runs.

Measures to combine:

- Limit `max-file-size`, `max-request-size`, part count, and header lengths at both container and proxy.
- Enforce rate limits/concurrency limits at ingress, along with connection and upload timeouts.
- Place the temporary upload directory on a quota-bounded partition with tight permissions; monitor disk space and inodes.
- Ensure cleanup on successful requests, CSRF rejections, parse errors, timeouts, and mid-upload client disconnects.
- Never write files into a public directory before authentication, scanning, and content validation succeed.

**Never** treat HTTP 403 as proof that no temporary files were created. It only proves the controller did not handle the request when CSRF failed; resources before the filter may already have been consumed.

## 6. Preferred Approach with JavaScript: CSRF in a Header

Spring Security recommends sending the token in an HTTP header when JavaScript is available, because headers can be read without opening the multipart body to locate the token. In this design, multipart parsing can wait until after security checks pass.

### 6.1. Exposing the Token in the Template

Add two meta tags inside `<head>` of `file-upload.html`:

```html
<meta name="_csrf" th:content="${_csrf.token}">
<meta name="_csrf_header" th:content="${_csrf.headerName}">
```

Keep `th:action="@{/files/upload}"` on the form so the action includes the right context path. Never hardcode the CSRF token or header name if the repository can be customized.

### 6.2. Submitting Multipart FormData via fetch

Place the status message and JavaScript below the form:

```html
<p id="uploadMessage" role="status" aria-live="polite"></p>
<script>
  const form = document.getElementById("uploadForm");
  const message = document.getElementById("uploadMessage");

  form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const token = document.querySelector('meta[name="_csrf"]').content;
    const headerName =
        document.querySelector('meta[name="_csrf_header"]').content;
    const payload = new FormData(form);
    const button = form.querySelector('button[type="submit"]');

    button.disabled = true;
    message.textContent = "Uploading...";

    try {
      const response = await fetch(form.action, {
        method: "POST",
        credentials: "same-origin",
        headers: { [headerName]: token },
        body: payload
      });

      if (response.status === 401 || response.status === 403 ||
          response.redirected) {
        message.textContent =
            "Session or security request is invalid. " +
            "Please log in again if needed and open a new upload page.";
        return;
      }

      if (!response.ok) {
        message.textContent =
            "Upload unsuccessful: HTTP " + response.status;
        return;
      }

      message.textContent = "Document received.";
    } catch {
      message.textContent =
          "Connection lost; verify upload status before retrying.";
    } finally {
      button.disabled = false;
    }
  });
</script>
```

**Do not manually set `Content-Type: multipart/form-data`.** The browser must automatically generate the `boundary` matching the `FormData`; setting `Content-Type` without a boundary causes parse failures.

`new FormData(form)` may also carry the hidden `_csrf` input added by Thymeleaf; in this pattern, **the header** is read by Spring Security first. If using a custom CSRF handler, check whether the header expects the masked or raw token, especially with BREACH protection in Spring Security 6.

JavaScript should handle 401/403 without automatically replaying important save requests. If a request times out after server processing, check the file/operation ID status before retrying to avoid duplicate uploads.

### 6.3. CORS Is Not CSRF

On the same origin, `credentials: "same-origin"` is appropriate. If the UI runs on a different origin, a custom CSRF header may trigger a **CORS preflight**; the browser needs explicit policy for origins, headers, and credentials. A failed preflight is usually not a 403 response from `CsrfFilter`. Never enable wildcard CORS with credentials or disable CSRF to work around it.

## 7. Token in URL: Know It to Evaluate It, Do Not Prefer It

Spring Security documentation notes another option: leave `MultipartFilter` **after** Spring Security and put the CSRF token in the query string of the form action so the filter reads it before the multipart body is processed.

JSP example illustrating the risk:

```jsp
<!-- Not recommended as the primary design -->
<form method="post"
      action="./upload?${_csrf.parameterName}=${_csrf.token}"
      enctype="multipart/form-data">
    <input type="file" name="document">
    <button type="submit">Upload</button>
</form>
```

URLs can leak into access logs, reverse proxies, tracing, dashboards, and shared user links. CSRF tokens should reside in the body or headers whenever possible. If parsing the body before security is unacceptable, consider a JavaScript header or another suitable upload design rather than defaulting to query-string tokens.

## 8. Upload-Specific Defenses

CSRF only verifies one condition of a request—**it does not prove the file is valid or that the user is authorized to store it**. You must check separately:

| Risk | Defense |
| --- | --- |
| Large payloads filling memory/disk | Limit size, quotas, request rate/concurrency, and timeouts at proxy/container. |
| Many tiny parts | Limit part count, multipart header length, and parsing resources. |
| Spoofed PDF/JPG files | Validate extension, declared MIME type, **magic bytes**, and actual content per business rules. |
| Filename `../../x` | Never use `getOriginalFilename()` directly to construct paths; assign a generated storage ID. |
| Files saved in web root | Store outside static/public folders or in private-ACL object storage; serve through an authorization-checked endpoint. |
| HTML/SVG files with executable scripts | Enforce content type, content disposition, CSP/sandboxing, and scanning per policy. |
| Uploading to another user's resource | Verify ownership/roles in the service layer after authentication. |
| Uncleaned temporary files | Clean up on success, parse error, timeout, client disconnect, and CSRF failure. |
| Duplicate upload submissions | Track upload ID/idempotency at the business layer if duplicates must be prevented. |

Any middleware that accepts a body before CSRF validation also needs rate limiting and storage caps. Measure both **temporary bytes** and **saved files** to understand the true cost of rejected requests.

## 9. Testing with MockMvc

`MockMvcRequestBuilders.multipart` builds multipart requests in memory; `spring-security-test` supplies `csrf()` and `csrf().useInvalidToken()`.

### 9.1. Testing Valid, Invalid, and Missing CSRF

```java
import static org.hamcrest.Matchers.is;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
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
class MultipartCsrfTests {

    @Autowired
    MockMvc mvc;

    private MockMultipartFile sample() {
        return new MockMultipartFile(
                "document",
                "report.txt",
                "text/plain",
                "demo".getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void missingTokenReturns403() throws Exception {
        mvc.perform(multipart("/files/upload")
                        .file(sample())
                        .with(user("learner")))
                .andExpect(status().isForbidden());
    }

    @Test
    void invalidTokenReturns403() throws Exception {
        mvc.perform(multipart("/files/upload")
                        .file(sample())
                        .with(user("learner"))
                        .with(csrf().useInvalidToken()))
                .andExpect(status().isForbidden());
    }

    @Test
    void validTokenReachesController() throws Exception {
        mvc.perform(multipart("/files/upload")
                        .file(sample())
                        .with(user("learner"))
                        .with(csrf()))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.receivedBytes", is(4)));
    }
}
```

These tests prove CSRF logic works at the MockMvc level and that the controller receives the file when the token is valid. **MockMvc can supply multipart data directly without a real servlet container**, so it **does not prove** `MultipartFilter` runs in the right order or that temporary files are created and cleaned up properly.

### 9.2. Checking Rendered HTML for the Token

Add this method to the test class above:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@Test
void uploadFormHasHiddenCsrfField() throws Exception {
    mvc.perform(get("/files/upload").with(user("learner")))
            .andExpect(status().isOk())
            .andExpect(content().string(containsString("name=\"_csrf\"")));
}
```

If the form uses a header token with JavaScript, also check the meta tags and form action. `with(csrf())` does not verify the HTML because it injects the token directly into the test request.

### 9.3. Integration Testing on a Real Server

Run the application in an embedded Servlet container or test environment with proper filter ordering and test using a browser/cURL:

1. GET the upload page with an authenticated session. Inspect the hidden CSRF field, cookie, and method/enctype.
2. For the **body token** approach, submit the plain HTML form. If 403 occurs, check whether `MultipartFilter` truly runs before `springSecurityFilterChain`.
3. For the **header token** approach, submit via `fetch + FormData`. Verify in Network that the header is right and `Content-Type` includes the boundary.
4. Try removing or altering the token while still sending a file. Expect the controller **not to execute** on CSRF failure; watch temp disk space to see whether the body was parsed before security.
5. Test oversized files/requests, many parts, and unusual filenames. Status codes may be decided by proxy/container/multipart resolver (400/413/5xx depending on config), not always 403.
6. Verify temporary file cleanup after parse failures, missing CSRF, client disconnects, and successful uploads.

Illustrative request example; never post real cookies/tokens to logs or issue trackers:

```bash
curl -i -X POST "https://app.example.test/files/upload" \
  -H "Cookie: JSESSIONID=<logged-in-session>" \
  -H "X-CSRF-TOKEN: <server-rendered-token>" \
  -F "document=@./report.txt"
```

`curl -F` adds the boundary automatically. Replace placeholders with values from a valid test session. Use a copy omitting the CSRF header to verify 403 and no durable write.

### 9.4. Scenario Matrix

| Request | CSRF | User | Outcome to Verify |
| --- | --- | --- | --- |
| GET form | Not required for GET by default | Logged in | 200; renders token. |
| POST multipart | Missing | Logged in | 403; controller does not run. |
| POST multipart | Invalid | Logged in | 403; controller does not run. |
| POST multipart | Valid in body | Logged in | Succeeds when multipart parameters are properly exposed. |
| POST multipart | Valid in header | Logged in | Security reads token from header, then controller receives multipart. |
| POST multipart | Valid | Unauthenticated | Redirected to login/rejected per config; token does not grant access. |
| Oversized POST | Any | Any | Parser/proxy rejects per limits; measure resource usage. |
| POST with invalid CSRF, multipart parsed first | Invalid | Unauthenticated | May write temp files, controller still blocked. |

## 10. WebFlux/Reactive: Key Differences

In WebFlux, the CSRF filter is `CsrfWebFilter`, the default repository is `WebSessionServerCsrfTokenRepository`, and the token is exposed as `Mono<CsrfToken>` on `ServerWebExchange`. Servlet's `MultipartFilter` **is not used in WebFlux**.

Spring Security Reactive provides `ServerCsrfTokenRequestAttributeHandler` and its subclass `XorServerCsrfTokenRequestAttributeHandler`. The `setTokenFromMultipartDataEnabled(boolean)` method controls reading the CSRF token from a multipart body, and **defaults to false**. Therefore, a multipart HTML form carrying only a hidden token **does not work by default** in WebFlux without an appropriate token-sending approach.

### 10.1. Preferred Approach: Use a CSRF Header

Example Reactive chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers("/files/**").authenticated()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

With a Reactive view or suitable token endpoint, the frontend can fetch the token and send it in a header alongside `FormData`. Then you do not need to enable reading tokens from multipart bodies just for CSRF.

### 10.2. When Reading the Multipart Body Is Mandatory

If the system requires plain HTML forms with a hidden CSRF field, enable the option on the XOR handler to preserve masking/BREACH protection:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;

@Configuration
public class ReactiveMultipartCsrfConfig {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        XorServerCsrfTokenRequestAttributeHandler handler =
                new XorServerCsrfTokenRequestAttributeHandler();

        handler.setTokenFromMultipartDataEnabled(true);

        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers("/files/**").authenticated()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(csrf -> csrf.csrfTokenRequestHandler(handler))
                .build();
    }
}
```

This chain **replaces** the example in Section 10.1; do not register both global chain beans in one sample application. Enabling this option causes the handler to read multipart data before the request clears CSRF, creating memory/file-storage trade-offs similar to Servlet. Do not disable XOR to avoid parsing issues; configure proper token reading and check resource impact.

### 10.3. Testing Reactive

Use `WebTestClient` and `SecurityMockServerConfigurers.csrf()` for POSTs with valid tokens, and also add tests for:

- POST without a token or with an invalid token returns 403 per configuration.
- Multipart POST with the token **in a header** works with the default handler and a valid user.
- POST with the token **only in the multipart body** behaves differently depending on whether body reading is disabled/enabled.
- Large files, many parts, or client disconnects do not exhaust resources.
- GET form/endpoint actually exposes the token from `Mono<CsrfToken>`; the test mutator does not prove the view contains the hidden input.

WebFlux multipart limits belong in codecs/part readers/WebFlux server and ingress configuration; **`spring.servlet.multipart.*` is for Servlet**—do not copy it into WebFlux assuming it controls Reactor memory/disk usage.

## 11. Quick Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Normal forms POST fine, file upload returns 403 | CSRF token is inside the multipart body and not yet exposed | Send via header or place `MultipartFilter` before security. |
| HTML has hidden CSRF, yet upload returns 403 | Wrong filter order, different-session cookie, custom handler | Check Network and runtime filter registration. |
| `fetch` upload returns 400/415 | Manually set multipart `Content-Type` without boundary | Remove manual `Content-Type` and let the browser generate it. |
| Temp files appear even when POST returns 403 | Multipart parsed before CSRF | Expected trade-off; enforce disk/rate/cleanup controls. |
| Large upload returns 413/5xx | Exceeded proxy, container, or resolver limits | Check file/request size limits and error handling. |
| Some files rejected after 201 | Validation/scan/storage logic downstream of controller | Inspect business pipeline; do not blame CSRF. |
| CSRF header does not reach server | CORS preflight, proxy stripping header, or browser credentials | Review CORS/cookies/header forwarding. |
| Valid token yet 403 | Missing resource permission or unauthenticated user | Diagnose authorization/ownership; CSRF does not grant access. |
| WebFlux body-only form returns 403 | Default Reactive handler does not read multipart body | Use header or `setTokenFromMultipartDataEnabled(true)`. |
| File missing after successful request | Only read `MultipartFile` without durable persistence | Implement saving, scanning, storage key assignment, and transaction. |
| Temporary directory fills up | Abusive uploads or broken cleanup | Enforce quotas, concurrency, part limits, and monitor metrics. |

## 12. End-of-Lesson Practice

**Context:** An internal app has a PDF upload form capped at 5 MB using session-based login. It must support both plain HTML and JavaScript, enforce CSRF protection, and prevent spoofed uploads from filling the disk.

1. Configure Spring MVC, Thymeleaf, `SecurityFilterChain`, and the `GET/POST /files/upload` controller. Verify GET HTML includes `enctype="multipart/form-data"` and the token.
2. Have the plain HTML form submit the token in the multipart body. Register `MultipartFilter` before Spring Security, and test that a valid token succeeds while missing/invalid tokens return 403.
3. Observe temporary files and check resource consumption when requests are rejected. Explain why temporary files can be created before the controller runs.
4. Submit the same form via `FormData + fetch` with a CSRF header. Omit manual `Content-Type` and observe the browser auto-generating the boundary.
5. Test oversized bodies/files, many parts, and filenames with dangerous characters; verify responses, quotas, cleanup, ownership, and file content checks.
6. Write MockMvc tests for valid/invalid/missing tokens, then inspect filter ordering in an embedded container to distinguish mock behavior from real runtime.
7. If working with WebFlux, compare the Reactive handler with `setTokenFromMultipartDataEnabled` off vs. on; test both header tokens and multipart body tokens.
8. Choose a production deployment approach and clearly state the trade-offs between **CSRF headers** and **parsing multipart before security**.

**Completion criteria:** The learner demonstrates how parsing order determines whether a token inside a multipart body can be read, picks the right solution for Servlet/Reactive, and maintains resource controls even when requests are rejected with 403.

## References

- [Spring Security — Servlet CSRF, Multipart (file upload)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): `MultipartFilter` before security, header tokens, and trade-offs.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and obtaining tokens in WebFlux.
- [Spring Security API — ServerCsrfTokenRequestAttributeHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestAttributeHandler.html): `setTokenFromMultipartDataEnabled` option.
- [Spring Framework — MultipartFilter Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/multipart/support/MultipartFilter.html): multipart filter implementation in Servlet.
- [Spring Framework — MVC Multipart Resolver](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet/multipart.html): multipart configuration and resolvers.
- [Spring Security — MockMvc CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf()` and invalid tokens.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): file types, storage, sizes, filenames, and content security.
