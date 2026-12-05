# HiddenHttpMethodFilter and Which HTTP Method Is Actually Checked

In the **CSRF and Forms** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module, a browser may send a form over the wire using HTTP **POST**, yet Spring MVC selects a controller annotated with `@DeleteMapping`, `@PutMapping`, or `@PatchMapping`. This happens when **`HiddenHttpMethodFilter`** reads the hidden `_method` field and wraps the request so downstream components observe an **effective HTTP method** different from the actual method on the wire.

Changing the method does not only affect routing. In Spring Security, many decisions depend on the HTTP method: **CSRF**, `requestMatchers(HttpMethod...)` authorization rules, session/authentication, and custom request matchers. If the method-override filter runs after Spring Security, **security may authorize against POST while the controller executes DELETE**. Conversely, when placed before security, both security filters and MVC see the same effective method.

This lesson examines filter ordering, sample code in **Spring MVC/Servlet**, MockMvc testing, and the corresponding approach in **Spring WebFlux/Reactive**. CSRF is one layer within the module's HTTP/browser protection alongside CORS, security headers, CSP, HSTS, HTTP firewall, and session protection; `_method` does not replace any of these layers.

## 1. Objectives

After this lesson, readers can:

- Distinguish the **HTTP method on the wire** from the method returned by `HttpServletRequest.getMethod()` after `HiddenHttpMethodFilter`.
- State the override rules: **original request is POST**, default hidden parameter `_method`, and supported target methods **PUT, PATCH, DELETE**.
- Explain why `_method` is completely different from `_csrf`: one changes the method for routing, while the other is a token protecting the request.
- Place the filter before Spring Security so CSRF matchers and authorization matchers see the true effective method.
- Explain why changing filter order generally **does not bypass default CSRF**, yet can still break authorization or custom CSRF matchers.
- Enable the filter in Spring Boot MVC, render forms with Thymeleaf, protect DELETE via CSRF/roles/ownership, and test with MockMvc.
- Separately evaluate multipart uploads when `_method` must be read, including the trade-off of parsing the body before security.
- Recognize that WebFlux uses `org.springframework.web.filter.reactive.HiddenHttpMethodFilter` as a `WebFilter` and that filter ordering matters there too.

## 2. Why Is Method Override Needed?

Traditional HTML forms only support `method="get"` and `method="post"`. Yet a REST application may use:

| HTTP Method | Common Semantics | Directly Supported by Plain HTML Forms? |
| --- | --- | --- |
| GET | Read data; no state change | Yes |
| POST | Create command/resource or process action | Yes |
| PUT | Replace resource state | No |
| PATCH | Partially modify resource | No |
| DELETE | Delete resource | No |

To make an HTML **Delete** button invoke `@DeleteMapping("/notes/{id}")`, the browser still submits a POST while adding a hidden field:

```html
<form action="/notes/101" method="post">
    <input type="hidden" name="_method" value="DELETE">
    <input type="hidden" name="_csrf" value="server-rendered-token">
    <button type="submit">Delete Note</button>
</form>
```

The HTTP request **on the wire** looks like:

```http
POST /notes/101 HTTP/1.1
Cookie: JSESSIONID=<session-cookie>
Content-Type: application/x-www-form-urlencoded

_method=DELETE&_csrf=<csrf-token>
```

Proxies, CDNs, or access logs outside Spring will still see POST. Once `HiddenHttpMethodFilter` processes it, `HttpServletRequestWrapper.getMethod()` returns **DELETE**, allowing the controller to match `@DeleteMapping`.

### 2.1. What Exactly Does the Filter Do?

On Servlet, `org.springframework.web.filter.HiddenHttpMethodFilter`:

1. Only considers overriding if the original method is **POST**.
2. Reads `request.getParameter("_method")` from the request; the parameter name can be changed via `setMethodParam(...)`.
3. Only accepts overriding to **PUT**, **PATCH**, or **DELETE**.
4. Uses a wrapper to change the effective method returned by `getMethod()`.
5. Passes the wrapped request to downstream filters and controllers.

This **does not turn the wire HTTP POST into a real DELETE** at the proxy. Nor does it turn a GET with `?_method=DELETE` into a delete command, nor automatically enable `X-HTTP-Method-Override` headers. Without the filter, the hidden field is just ordinary form data.

### 2.2. Do Not Confuse `_method` and `_csrf`

| Field | Used By | Meaning | Is It Secret? |
| --- | --- | --- | --- |
| `_method=DELETE` | `HiddenHttpMethodFilter` | Asks the server to interpret POST as DELETE | No |
| `_csrf=<token>` | `CsrfFilter` + request handler/repository | Verifies the state-changing request carries a valid token | Must avoid leaking |
| `noteId` in path/form | Controller/service | Identifies the target resource | Not proof of ownership |
| Session cookie | Security/session infrastructure | Associates the request with session/authentication state | Sensitive |

**A CSRF token does not grant DELETE permission.** Even with a valid `_csrf`, the application must still verify the user holds the required role and is permitted to delete that specific resource.

## 3. Which Method Does Spring Security Inspect?

Recommended order:

```mermaid
flowchart TD
  A["Browser: POST /notes/101<br/>_method=DELETE + _csrf"] --> B["HiddenHttpMethodFilter"]
  B --> C["RequestWrapper: getMethod() = DELETE"]
  C --> D["springSecurityFilterChain"]
  D --> E["CsrfFilter: DELETE needs valid token"]
  E --> F["Authorization: DELETE needs ROLE_EDITOR"]
  F --> G["DispatcherServlet: @DeleteMapping"]
  G --> H["Service checks owner and deletes"]
  H --> I["303 See Other → GET /notes"]
```

If `HiddenHttpMethodFilter` runs **after** security:

```text
POST /notes/101, body: _method=DELETE, _csrf=...
       |
       v
Spring Security: getMethod() = POST
    - CSRF matcher sees POST
    - Authorization matcher sees POST
       |
       v
HiddenHttpMethodFilter: changes POST to DELETE
       |
       v
Spring MVC: @DeleteMapping("/{id}") is selected
```

This creates a mismatch between the method used for **authorization** and the method used for **business execution**.

### 3.1. Authorization Mismatches Can Be Dangerous

Consider an **intentionally misconfigured** policy for illustration:

```java
// DO NOT use this configuration in production.
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.DELETE, "/admin/notes/**")
        .hasRole("ADMIN")
    .requestMatchers(HttpMethod.POST, "/admin/notes/**")
        .permitAll()
    .anyRequest().authenticated())
```

If Hidden runs after security, the authorization filter sees **POST** and matches `permitAll()`, while Spring MVC downstream receives **DELETE**. In that case, the DELETE-specific rule can be bypassed.

**Distinguish clearly:** `permitAll()` does not automatically disable CSRF. With default CSRF, POST still requires a valid token. A user holding a token for **their own session** does not gain ADMIN role from it, yet matching the broader POST rule causes delete permissions to be checked against the wrong policy. This is an **authorization mismatch** risk, not a claim that the default filter bypasses CSRF.

### 3.2. Default CSRF Still Requires a Token for Both POST and DELETE

By default, `CsrfFilter` treats unsafe methods such as **POST, PUT, PATCH, DELETE** as requiring a CSRF token. Therefore:

| Order | What `CsrfFilter` Sees | Token Required by Default? | What Authorization Sees |
| --- | --- | --- | --- |
| Hidden before Security | DELETE | Yes | DELETE |
| Hidden after Security | POST | Yes | POST |

With the default CSRF matcher, both orderings still enforce CSRF protection. The issue is **method-specific authorization**, custom request matchers, and policy consistency.

Never change the CSRF matcher to "only POST needs a token." If Hidden runs first and turns POST into DELETE, a POST-only matcher would **skip CSRF checks on DELETE**—an application CSRF configuration bug.

### 3.3. Where Do the Wire Method and Effective Method Differ?

| Component | Commonly Observed Method |
| --- | --- |
| Browser / Network tab | POST |
| Reverse proxy / gateway in front of app | POST |
| Servlet filters running before Hidden | POST |
| Servlet filters running after Hidden | DELETE |
| Spring Security placed after Hidden | DELETE |
| Spring MVC controller after Hidden | DELETE |

Never assume a proxy rule "blocking all DELETEs" automatically covers POSTs carrying `_method=DELETE`. When governing delete actions, **application authorization** must know the effective method and target resource rather than relying solely on ingress restrictions.

## 4. Spring Boot MVC Example with Real Permission Checks

The examples align with Spring Boot 3.x, Spring Framework 6.x, Spring Security 6.x, and Java 17+, using these dependencies:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-web'
implementation 'org.springframework.boot:spring-boot-starter-security'
implementation 'org.springframework.boot:spring-boot-starter-thymeleaf'
testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.springframework.security:spring-security-test'
```

### 4.1. Enabling the Filter in Boot

In `application.properties`:

```properties
spring.mvc.hiddenmethod.filter.enabled=true
```

On standard Spring Boot 3.x, this property **defaults to false**. Without enabling it, a form POST with `_method=DELETE` remains POST for handler mapping and typically returns 405 when only `@DeleteMapping` exists.

Boot has its own auto-configuration and filter ordering. After enabling it, **still verify that security sees the effective method** at runtime and in tests; do not assume flipping the property finishes authorization verification.

### 4.2. SecurityFilterChain Based on the Effective Method

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class NoteSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET,
                                "/notes", "/notes/**").authenticated()
                        .requestMatchers(HttpMethod.DELETE,
                                "/notes/*").hasRole("EDITOR")
                        // Intentionally deny POST to detect incorrect override ordering.
                        .requestMatchers(HttpMethod.POST,
                                "/notes/**").denyAll()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

In this chain, authenticated users can GET the list, while deleting individual notes requires role `EDITOR`. The POST deny rule is **for testing**: if Hidden ever runs after security, security sees POST and rejects it even though the controller supports DELETE.

If the application also creates notes via POST, you cannot keep a broad POST deny rule like this example. Design specific endpoints and authorize POST accordingly while keeping strict DELETE protection.

### 4.3. Service Checking Ownership

This example stores two notes in RAM for illustration—**do not use it as production storage**:

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class DemoNoteService {
    public record Note(long id, String owner, String label) {}

    private final Map<Long, Note> notes = new ConcurrentHashMap<>(
            Map.of(
                    101L, new Note(101L, "learner", "Note 101"),
                    102L, new Note(102L, "learner", "Note 102")
            ));

    public List<Note> forUser(String username) {
        return notes.values().stream()
                .filter(note -> note.owner().equals(username))
                .toList();
    }

    public void deleteOwned(long id, String username) {
        Note note = notes.get(id);
        if (note == null || !note.owner().equals(username)) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "Note not found");
        }

        if (!notes.remove(id, note)) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT, "Note has changed");
        }
    }
}
```

In real systems, role and ownership checks must combine appropriate persistence, transactions, and optimistic locking, never taking the owner from a submitted hidden input. Returning 404 when a resource is not owned is a design choice to avoid information disclosure; it is not automatic Spring Security behavior.

### 4.4. GET and DELETE Controller

```java
import java.net.URI;
import java.security.Principal;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;

@Controller
@RequestMapping("/notes")
public class NoteController {
    private final DemoNoteService service;

    public NoteController(DemoNoteService service) {
        this.service = service;
    }

    @GetMapping
    String list(Principal principal, Model model) {
        model.addAttribute("notes",
                service.forUser(principal.getName()));
        return "notes/list";
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> delete(@PathVariable long id,
                                Principal principal) {
        service.deleteOwned(id, principal.getName());

        // 303 See Other forces the next navigation to be a GET.
        return ResponseEntity.status(HttpStatus.SEE_OTHER)
                .location(URI.create("/notes"))
                .build();
    }
}
```

`@DeleteMapping` is selected only if `getMethod()` is DELETE at Spring MVC mapping time. Upon success, **303 See Other** redirects to the GET list; in applications with a context path, build the Location accordingly instead of hardcoding `/notes`.

### 4.5. Thymeleaf Has Two Hidden Fields with Different Roles

Template `src/main/resources/templates/notes/list.html`:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="utf-8">
    <title>Note Management</title>
</head>
<body>
    <h1>Your Notes</h1>
    <ul>
        <li th:each="note : ${notes}">
            <span th:text="${note.label()}"></span>
            <form method="post"
                  th:action="@{/notes/{id}(id=${note.id()})}">
                <input type="hidden"
                       name="_method"
                       value="DELETE">
                <button type="submit">Delete Note</button>
            </form>
        </li>
    </ul>
</body>
</html>
```

With Thymeleaf/Spring Security properly integrated, `th:action` causes `CsrfRequestDataValueProcessor` to automatically add the hidden CSRF input for the POST form. The actual HTML must contain both:

```html
<form method="post" action="/notes/101">
    <input type="hidden" name="_method" value="DELETE">
    <button type="submit">Delete Note</button>
    <input type="hidden" name="_csrf" value="server-rendered-token">
</form>
```

`_method` is **not a secret**; it requests a method override. `_csrf` is the token provided by Spring Security—**never hardcode it**. Inspect the **rendered HTML**, not just Thymeleaf source. The token value may be masked for BREACH protection; two GETs can show different token strings even when the repository holds the same expected value.

### 4.6. Path After Clicking Delete

```text
POST /notes/101
Body: _method=DELETE&_csrf=TOKEN
      |
      v
HiddenHttpMethodFilter -> getMethod() = DELETE
      |
      v
CsrfFilter -> DELETE requires token -> valid
      |
      v
Authorization -> DELETE /notes/101 requires ROLE_EDITOR
      |
      v
NoteController @DeleteMapping("/{id}")
      |
      v
DemoNoteService verifies owner and deletes
      |
      v
303 See Other, Location: /notes
      |
      v
Browser GET /notes
```

**Three independent conditions:** the request carries a valid CSRF token, the user holds the required role, and the user owns the note. None of these conditions is replaced by hidden `_method`.


## 5. Controlling Filter Order in Spring Boot

### 5.1. Enabling via Property Is the Simplest Option

In Spring Boot MVC, `spring.mvc.hiddenmethod.filter.enabled=true` enables the feature in standard configurations. However, real applications may include:

- A custom `FilterRegistrationBean` written by the team.
- Spring Security's `DelegatingFilterProxy` configured at a non-default order.
- Body-logging/caching middleware, multipart parsing, or third-party library filters.
- WAR deployments registering filters manually in the servlet container.

Therefore, verify the **runtime order**. Merely seeing a `HiddenHttpMethodFilter` bean in the application context is not enough to conclude security evaluated **DELETE**.

### 5.2. Manual Registration Instead of Auto-Configuration

When explicit order control is needed, use `FilterRegistrationBean`. **Use this instead of the automatic property**—for example, keep `spring.mvc.hiddenmethod.filter.enabled=false` so two filters with the same function are not registered:

```java
import org.springframework.boot.autoconfigure.security.SecurityProperties;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.filter.HiddenHttpMethodFilter;

@Configuration
public class HiddenMethodFilterConfig {

    @Bean
    FilterRegistrationBean<HiddenHttpMethodFilter> hiddenBeforeSecurity() {
        FilterRegistrationBean<HiddenHttpMethodFilter> registration =
                new FilterRegistrationBean<>(new HiddenHttpMethodFilter());

        registration.setName("hiddenHttpMethodBeforeSecurity");
        registration.addUrlPatterns("/*");
        registration.setOrder(
                SecurityProperties.DEFAULT_FILTER_ORDER - 1);
        return registration;
    }
}
```

Computing order from `SecurityProperties.DEFAULT_FILTER_ORDER` **only works if Spring Security uses the corresponding default order**. If the system overrides filter orders or has multiple servlet registrations, verify the actual order rather than relying on a formula. Enabling both the property and manual registration simultaneously can cause duplicate processing or complicate diagnostics.

### 5.3. HiddenHttpMethodFilter Differs from FormContentFilter

| Component | Primary Job |
| --- | --- |
| `HiddenHttpMethodFilter` | Reads `_method` in POST and wraps the request so `getMethod()` returns PUT/PATCH/DELETE. |
| `FormContentFilter` | Exposes parameters from an `application/x-www-form-urlencoded` body of PUT/PATCH/DELETE requests to the Servlet API. |
| `CsrfFilter` | Reads and validates the CSRF token per request matcher; does not change HTTP methods. |
| `AuthorizationFilter` | Checks permissions for the request observed by security. |
| `DispatcherServlet` | Selects the handler/controller based on method and path at MVC routing time. |

`spring.mvc.formcontent.filter.enabled=true` is not a substitute for `spring.mvc.hiddenmethod.filter.enabled=true`. For POST forms with hidden `_method`, changing the method is Hidden's job; for clients sending real form-urlencoded PUT/PATCH requests, `FormContentFilter` serves a different purpose.

### 5.4. Traditional Servlet Initializer

In Servlet applications without Spring Boot auto-registration, register `HiddenHttpMethodFilter` before `springSecurityFilterChain` in `web.xml` or `AbstractSecurityWebApplicationInitializer`. Conceptual ordering:

```text
<filter-mapping> HiddenHttpMethodFilter </filter-mapping>
<filter-mapping> springSecurityFilterChain </filter-mapping>
<servlet-mapping> DispatcherServlet </servlet-mapping>
```

Filter mappings, dispatcher types, and URL patterns must be configured properly. This illustrates placement, **not a complete `web.xml` snippet**. In Boot, prefer Boot configuration mechanisms and real app tests rather than adding a separate initializer.

## 6. Custom CSRF Matchers Can Introduce Severe Bugs

### 6.1. A POST-Only Matcher Is Wrong When Method Override Exists

A seemingly reasonable yet dangerous configuration:

```java
// DO NOT APPLY: illustrates a mistake only.
.csrf(csrf -> csrf.requireCsrfProtectionMatcher(request ->
        "POST".equalsIgnoreCase(request.getMethod())))
```

When `HiddenHttpMethodFilter` runs before Security and turns POST into DELETE, this matcher only sees `DELETE` and therefore **does not require a CSRF token**. Delete commands can slip past the application's CSRF protection.

This is a consequence of **a custom matcher omitting unsafe methods**, not Spring Security's default behavior. The best fix is keeping the default CSRF matcher unless there is a special requirement. If customization is unavoidable, account for POST, PUT, PATCH, DELETE, and other unsafe methods per HTTP semantics, and test overridden methods too.

### 6.2. Never Use Hidden `_method` as Proof of Access Rights

A request with `_method=DELETE` is entirely client-supplied. The application must treat it purely as a routing hint; roles and ownership must still come from the principal/policy and database.

If security only blocks native DELETE at a proxy while letting POST through, browser forms can travel as POST and turn into DELETE inside the application. **Never use proxy checks as a substitute for application-layer authorization.** Gateways and applications must share a clear threat model around method overrides.

### 6.3. A 403 Is Not Always CSRF

With the security chain in Section 4:

- POST missing `_csrf` is typically rejected with 403 by `CsrfFilter`.
- POST with valid CSRF but a `VIEWER` role user may be rejected with 403 by `AuthorizationFilter`.
- POST with valid CSRF and `EDITOR` role where ownership mismatches may return 404 from the service.
- POST with valid CSRF where Hidden did not run before Security may hit the `POST denyAll` rule, producing an authorization 403.

To diagnose accurately, identify **which filter returned the error and which method that filter saw**, rather than guessing from status codes alone.

## 7. PUT and PATCH via Forms: Still POST on the Wire

`HiddenHttpMethodFilter` also supports PUT and PATCH from POST forms:

| Form Contents | Effective Method | MVC Mapping | Protection Requirements |
| --- | --- | --- | --- |
| POST without `_method` | POST | `@PostMapping` | CSRF + POST permission |
| POST with `_method=PUT` | PUT | `@PutMapping` | CSRF + PUT permission |
| POST with `_method=PATCH` | PATCH | `@PatchMapping` | CSRF + PATCH permission |
| POST with `_method=DELETE` | DELETE | `@DeleteMapping` | CSRF + DELETE permission |
| GET with `?_method=DELETE` | GET | `@GetMapping` if present | GET must only read, never delete |

Extended example, assuming `renameOwned` is added to the service and a PATCH rule is configured for `EDITOR`:

```java
@PatchMapping("/{id}")
ResponseEntity<Void> rename(@PathVariable long id,
                            @RequestParam String label,
                            Principal principal) {
    service.renameOwned(id, principal.getName(), label);
    return ResponseEntity.status(HttpStatus.SEE_OTHER)
            .location(URI.create("/notes"))
            .build();
}
```

Corresponding form:

```html
<form method="post" action="/notes/101">
    <input type="hidden" name="_method" value="PATCH">
    <input type="text" name="label" value="New label">
    <input type="hidden" name="_csrf" value="current-session-token">
    <button type="submit">Rename</button>
</form>
```

**This is an extended snippet and will not run as-is against the initial `DemoNoteService`.** You must implement `renameOwned` and add an `HttpMethod.PATCH` authorization matcher (and similarly for PUT) per business rules. Never let a PATCH endpoint fall through to `anyRequest().authenticated()` if it requires a specific role.

### 7.1. When the Client Uses JavaScript, `_method` Is Unnecessary

A client can send a native HTTP DELETE:

```javascript
const response = await fetch("/notes/101", {
    method: "DELETE",
    credentials: "same-origin",
    headers: {
        "X-CSRF-TOKEN": csrfTokenFromCurrentPage
    }
});
```

Here, proxy, security, and controller all see DELETE from the start without needing `HiddenHttpMethodFilter`. Still, the token must match the CSRF request handler (especially if customizing repositories/cookie handlers), and the user must still be authorized and own the resource.

If the frontend runs on another origin, DELETE with custom headers usually triggers a **CORS preflight OPTIONS**. CORS differs from CSRF—never disable CSRF just because preflight failed. Method override via form POST can suit progressive enhancement, though it is not required for every REST API.

## 8. Special Case: Multipart Forms with `_method`

When a POST both uploads a file via `multipart/form-data` and includes `_method=PATCH`, the method-override filter may have to **read the multipart body** before obtaining the parameter. Spring Framework notes: `HiddenHttpMethodFilter` on Servlet must run **after multipart parsing** if the method parameter sits inside the multipart body.

Order for a body-only form:

```text
POST multipart, parts:
  _method=PATCH
  _csrf=TOKEN
  document=<file>
        |
        v
MultipartFilter
  - parses body, may write temporary files
        |
        v
HiddenHttpMethodFilter
  - getParameter("_method") -> PATCH
        |
        v
springSecurityFilterChain
  - CSRF with method PATCH
  - authorization with method PATCH
        |
        v
DispatcherServlet @PatchMapping
```

However, **temporary files may be created before CSRF and authorization run**, allowing invalid requests to consume RAM/disk/CPU. Limit file/request sizes, part counts, request concurrency, TTL, temp directory capacity, and clean up files on errors.

### 8.1. Why Adding a CSRF Header Doesn't Solve Everything

A CSRF header lets `CsrfFilter` read the token **without parsing the multipart body just to locate `_csrf`**. Yet if the app still relies on `HiddenHttpMethodFilter` switching methods **based on `_method` inside the multipart body**, Hidden still needs access to that parameter before security. Thus, early parsing **may still be required**.

Alternatives:

- Use JavaScript to send **real PATCH/PUT/DELETE**, avoiding `_method`; attach CSRF in a header when using session cookies.
- Separate file-upload POSTs from metadata PATCH/DELETE actions to control each request cleanly.
- If plain HTML forms must be supported, place `MultipartFilter` before Hidden and Security while protecting temp storage with quotas/rate/size limits.

Never put **CSRF tokens** in URL query parameters as a default way to dodge multipart parsing: tokens in URLs can leak via proxies/access logs/tracing. `_method` is not a secret, yet every request still requires proper authorization for its effective method.

### 8.2. Servlet Upload Limit Example

```properties
spring.servlet.multipart.enabled=true
spring.servlet.multipart.max-file-size=5MB
spring.servlet.multipart.max-request-size=6MB
```

Values are illustrative. A CSRF 403 does not prove no temp file was created if the multipart parser ran before the security filters.

## 9. Writing MockMvc Tests That Match HTML Form POSTs

Tests must simulate **POST with `_method=DELETE`**, not only call `MockMvcRequestBuilders.delete(...)` directly. They must also distinguish CSRF from authorization.

Example using the classes from Section 4, assuming notes 101 and 102 belong to `learner`:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
        "spring.mvc.hiddenmethod.filter.enabled=true"
})
@AutoConfigureMockMvc
class HiddenMethodCsrfTests {

    @Autowired
    MockMvc mvc;

    @Test
    void htmlFormContainsMethodOverrideAndCsrf() throws Exception {
        mvc.perform(get("/notes")
                        .with(user("learner").roles("EDITOR")))
                .andExpect(status().isOk())
                .andExpect(content().string(
                        containsString("name=\"_method\"")))
                .andExpect(content().string(
                        containsString("name=\"_csrf\"")));
    }

    @Test
    void missingCsrfIs403() throws Exception {
        mvc.perform(post("/notes/102")
                        .param("_method", "DELETE")
                        .with(user("learner").roles("EDITOR")))
                .andExpect(status().isForbidden());
    }

    @Test
    void invalidCsrfIs403() throws Exception {
        mvc.perform(post("/notes/102")
                        .param("_method", "DELETE")
                        .with(user("learner").roles("EDITOR"))
                        .with(csrf().useInvalidToken()))
                .andExpect(status().isForbidden());
    }

    @Test
    void viewerCannotDeleteDespiteValidCsrf() throws Exception {
        mvc.perform(post("/notes/102")
                        .param("_method", "DELETE")
                        .with(user("viewer").roles("VIEWER"))
                        .with(csrf()))
                .andExpect(status().isForbidden());
    }

    @Test
    void editorDeletesOwnedNoteViaPostOverride() throws Exception {
        mvc.perform(post("/notes/101")
                        .param("_method", "DELETE")
                        .with(user("learner").roles("EDITOR"))
                        .with(csrf()))
                .andExpect(status().isSeeOther())
                .andExpect(header().string("Location", "/notes"));
    }
}
```

Meaning:

- `post()` simulates the HTML form's real HTTP method; `.param("_method", "DELETE")` simulates the hidden parameter.
- `.with(csrf())` attaches a valid CSRF token to the test request, **not proving the template rendered the token**, so a separate GET test is required.
- A `VIEWER` user with a valid token must still receive an authorization 403.
- An `EDITOR` user succeeds only when the method is switched early enough and the DELETE rule applies under this setup.
- The success test deletes note 101, while the other tests use note 102 to reduce dependence on test execution order.

### 9.1. GET Must Not Become DELETE

Additional method for the test class:

```java
@Test
void getQueryWithMethodOverrideStillStaysGet() throws Exception {
    mvc.perform(get("/notes")
                    .param("_method", "DELETE")
                    .with(user("learner").roles("EDITOR")))
            .andExpect(status().isOk());
}
```

`HiddenHttpMethodFilter` only overrides POST by default. Still, applications **must avoid any side effects in GET**: never use a GET link to delete, with or without `_method`.

### 9.2. Testing When the Filter Is Disabled or Misordered

In a dedicated test environment:

1. Disable `spring.mvc.hiddenmethod.filter.enabled`, send POST `_method=DELETE`; security/MVC will see POST if no other filter overrides it.
2. Enable the filter but intentionally register it **after** security; observe security matching the POST rule while MVC matches `@DeleteMapping`.
3. Move the filter back before security; verify the DELETE rule applies to `EDITOR`.
4. Temporarily configure a POST-only custom CSRF matcher in tests and send an overridden DELETE request; demonstrate how that misconfiguration skips CSRF.
5. Restore default CSRF and proper filter ordering immediately. Never deploy broken test configs to production.

A `MockMvc` built with `standaloneSetup` may lack filters. If using `@WebMvcTest` or custom mock setups, ensure `HiddenHttpMethodFilter`, the security chain, and required filters are actually active. **Testing native `delete("/notes/101")` does not replace testing a POST body with `_method=DELETE`.**

### 9.3. Embedded Servlet Container Testing

Add integration tests with a real browser or HTTP client:

- Confirm browser Network sends POST and the form body holds `_method=DELETE` plus the CSRF token.
- Confirm proxy/server logs see the real POST; at security downstream of Hidden, the effective method is DELETE.
- Omit CSRF: request is rejected with default 403.
- `VIEWER` user with valid CSRF: rejected by authorization.
- `EDITOR` user with valid CSRF: deletion succeeds and returns 303.
- Without Hidden: method stays POST, returning 403 on POST deny or 405 at MVC depending on policy.
- Test GET, PATCH, PUT, and multipart requests separately.
- Never log `_csrf`, session cookies, or sensitive form payloads during investigation.


## 10. WebFlux/Reactive: Method Override Is a Different WebFilter

On WebFlux, the class to use is **`org.springframework.web.filter.reactive.HiddenHttpMethodFilter`**—a `WebFilter`. It is not Servlet's `OncePerRequestFilter`. Upon receiving POST form data with `_method`, the Reactive filter mutates the request via `ServerWebExchange.mutate()` so downstream components see the effective method.

Spring Security WebFlux uses `SecurityWebFilterChain`, `CsrfWebFilter`, and a default repository backed by `WebSession`. The APIs differ, yet **the principle is identical**: a `pathMatchers(HttpMethod.DELETE, ...)` policy must see DELETE if the controller will receive DELETE.

### 10.1. SecurityWebFilterChain with a DELETE Role

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveNoteSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers(HttpMethod.DELETE, "/notes/**")
                            .hasRole("EDITOR")
                        .pathMatchers(HttpMethod.GET,
                                "/notes", "/notes/**")
                            .authenticated()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

This configuration is **for a separate WebFlux application**. Never mix `SecurityWebFilterChain` with Servlet `HttpSecurity` in the same example expecting both filter stacks to behave identically.

### 10.2. Registering Reactive HiddenHttpMethodFilter

In WebFlux, you can register the `WebFilter` as a bean and use `@Order` to control ordering:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.web.filter.reactive.HiddenHttpMethodFilter;
import org.springframework.web.server.WebFilter;

@Configuration
public class ReactiveHiddenMethodConfig {

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE)
    WebFilter hiddenHttpMethodWebFilter() {
        return new HiddenHttpMethodFilter();
    }
}
```

This sets a very early precedence; in a real application, verify **this filter runs before Spring Security's `WebFilterChainProxy`** and no duplicate `WebFilter` with the same function is registered. Never use Servlet's `spring.mvc.hiddenmethod.filter.enabled` property or `FilterRegistrationBean` to configure Reactive.

### 10.3. Parsing Form Bodies and Resource Limits

In WebFlux, `HiddenHttpMethodFilter` needs to read POST form data. `getFormData()` works on URL-encoded form bodies, meaning some parsing occurs ahead of certain security steps if Hidden runs early. Enforce limits on form data, body size, codec memory, and ingress rate/size limits.

Do not assume `getFormData()` behaves identically to `getMultipartData()`. If `_method` sits **inside a multipart body**, test how the actual filter and decoder expose parameters rather than copying Servlet assumptions.

In Reactive CSRF, `ServerCsrfTokenRequestAttributeHandler.setTokenFromMultipartDataEnabled(true)` only affects **reading the CSRF token from a multipart body**, not method overriding. Sending native DELETE with a CSRF header via `fetch` avoids both body-only needs.

### 10.4. What Should a WebTestClient Suite Cover?

With `spring-security-test`, a URL-encoded form POST can be constructed with `WebTestClient`:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

// Assumes WebTestClient is configured with Security + Hidden WebFilter
// and a ROLE_EDITOR user is set up via test support.
MultiValueMap<String, String> body = new LinkedMultiValueMap<>();
body.add("_method", "DELETE");

webTestClient.mutateWith(csrf())
        .post()
        .uri("/notes/101")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .bodyValue(body)
        .exchange();
```

This is a request-building snippet, **not a standalone runnable test**: you still need the Reactive controller, mock user, status assertions, and side-effect checks. A complete suite must verify:

- POST `_method=DELETE` with valid CSRF and `ROLE_EDITOR` is routed as DELETE.
- Missing or invalid CSRF token is rejected with default 403.
- Valid CSRF token with `ROLE_VIEWER` cannot delete.
- GET with query `_method=DELETE` does not become DELETE.
- Native DELETE requests are also protected by CSRF/authorization.
- When the filter is disabled or misordered, method-specific rules fail to apply as intended.

If a test only calls `webTestClient.delete()`, you **have not tested** HTML form POST method overriding.

## 11. Common Security Conflicts

### 11.1. A 403 Can Come from CSRF or Authorization

| Symptom | Possible Rejecting Component | How to Verify |
| --- | --- | --- |
| POST `_method=DELETE` without `_csrf` | `CsrfFilter` | Inspect rendered form, request payload, and token repository. |
| Valid token, user only has `ROLE_VIEWER` | Authorization | Check principal, `HttpMethod.DELETE` rule, and effective method. |
| Valid token, `ROLE_EDITOR`, yet user does not own resource | Service/business authorization | Check owner and 404/403 response per design. |
| Valid token, yet form still gets 403 under `POST denyAll` | Authorization saw POST because filter didn't run or order was wrong | Verify `HiddenHttpMethodFilter` runs before security. |
| POST `_method=DELETE` returns 405 | Hidden not enabled or no `@DeleteMapping` | Check Boot property, handler mapping, and filter registration. |
| POST `_method=PATCH` returns 405 | Missing PATCH controller, wrong `Content-Type`, or override failed | Check endpoint, URL-encoded form body, and `_method`. |
| POST after logout/session timeout returns 403 or login redirect | CSRF token or authentication changed | Re-render form/token and re-authenticate before acting. |
| JavaScript DELETE API call returns CORS error | Preflight/origin/credentials | Check OPTIONS, CORS allowlist, and cookies; do not disable CSRF. |

### 11.2. Reviewing HTTP Firewalls and Reverse Proxies

Reverse proxies, WAFs, or HTTP firewalls may sit ahead of the method-override filter. Consequently, they see **POST**, not DELETE, and do not inherently interpret hidden `_method`.

In systems with special restrictions on DELETE, never rely solely on a proxy "deny DELETE" rule to protect resources. Enforce authorization where **the effective method**, resource ID, and current principal are known.

When auditing, log the method at **the verified layer**:

```text
requestId=abc
transportMethod=POST
effectiveMethod=DELETE
route=/notes/{id}
principal=learner
decision=ROLE_EDITOR_REQUIRED
```

Never log just the client-supplied `_method` as if it proved the executed action. Never log CSRF tokens, session cookies, sensitive form bodies, or unnecessary personal data.

### 11.3. Logout/Login, Sessions, and bfcache

An old HTML form may remain on screen after the session expires or the user logs out/in in another tab. When clicking Delete, the request carrying `_method=DELETE` and an old CSRF token may be rejected.

Overriding the method **does not restore a session or issue a new token**. Perform a GET on the current page after authenticating, use the new session's token, and check resource state before resubmitting. For deletions, never auto-retry when unsure whether the server already executed it; check state or use appropriate idempotency.

### 11.4. CORS Preflight Is Not HiddenHttpMethodFilter

OPTIONS preflights are not altered by `HiddenHttpMethodFilter` because the filter only processes POST. When a client uses JavaScript to send native DELETE/PUT/PATCH with a CSRF header, the browser may send OPTIONS first if cross-origin.

CORS and CSRF serve different roles: configure origins/headers/credentials accurately, permit preflights as required by your deployment, never turn GET into a write action, and never disable CSRF to bypass CORS errors.

### 11.5. Never Use `<form method="delete">`

HTML does not standardize `delete` as a valid `method` attribute value. The Spring-supported integration is:

```html
<form method="post" action="/notes/101">
    <input type="hidden" name="_method" value="DELETE">
    <input type="hidden" name="_csrf" value="current-token">
    <button type="submit">Delete</button>
</form>
```

Or use JavaScript `fetch` to send a true DELETE. Never rely on how a particular browser happens to handle an invalid `method` value.

## 12. Pre-Production Checklist

- [ ] Clearly identified which endpoints use POST forms with `_method` and which accept native DELETE/PATCH/PUT.
- [ ] `HiddenHttpMethodFilter` is enabled on the active stack; no duplicate registration across properties, beans, `FilterRegistrationBean`, or initializers.
- [ ] Method-override filter runs **before Spring Security**, and actual runtime order is verified via integration tests.
- [ ] Security request matchers authorize based on the **effective method**, with no overly broad POST fallback.
- [ ] Default CSRF is preserved or custom matchers cover all unsafe methods; POST, PUT, PATCH, and DELETE are all tested.
- [ ] Server-rendered forms contain both `_method` and the CSRF token, without hardcoding CSRF tokens in templates or URLs.
- [ ] Service layer verifies owner/resource, input data, and permissions—not merely path-based roles.
- [ ] GET causes no state mutations; after DELETE/PATCH, redirects/responses prevent accidental resubmission.
- [ ] For multipart bodies containing `_method`, `MultipartFilter`, size/part/rate/concurrency limits, and temp file cleanup are addressed.
- [ ] On WebFlux, Reactive `WebFilter` is used instead of Servlet filters, with verified ordering and body decoding.
- [ ] Tests cover missing CSRF, invalid token, valid token with insufficient role, non-owner user, disabled filter, and misordered filter.
- [ ] Logs and traces capture only necessary diagnostics, never tokens or session cookies.

## 13. Comprehensive Practice Exercise

**Context:** A document management app has a "Delete" button backed by an HTML POST form. The controller uses `@DeleteMapping("/documents/{id}")`, security policy allows only `ROLE_EDITOR` to delete, yet the dev team intermittently sees HTTP 405 or 403 even with a valid token.

Carry out:

1. Diagram the chain: HTTP POST → `HiddenHttpMethodFilter` → Spring Security → `DispatcherServlet`. Label POST **on the wire** and DELETE **effective**.
2. Enable `spring.mvc.hiddenmethod.filter.enabled=true` and create a Thymeleaf `method="post"` form with both hidden fields `_method=DELETE` and CSRF.
3. Configure the DELETE rule requiring `ROLE_EDITOR`, with a matching POST deny rule in the demo. Verify an `EDITOR` user with a valid token can delete an owned resource.
4. Verify a `VIEWER` user with a valid token is still rejected. Explain why this is authorization, not CSRF.
5. Remove or disable Hidden in a test environment and observe security/controller seeing POST and the resulting error.
6. Place Hidden after security in an isolated test environment; observe the mismatch where security sees POST and MVC sees DELETE, then restore the proper filter order.
7. Test a POST-only custom CSRF matcher and describe how overridden DELETE requests slip past CSRF. Restore the default matcher immediately afterward.
8. Add PATCH or PUT with matching endpoints and roles, verifying method override does not widen permissions unintendedly.
9. Build a multipart form carrying `_method` and identify the trade-off of parsing multipart before Hidden and security.
10. On WebFlux, use Reactive `HiddenHttpMethodFilter` and `WebTestClient` to test a URL-encoded POST form with `_method=DELETE`.
11. Write diagnostic notes covering: 403 from CSRF vs. authorization, 405 from routing, expired sessions, CORS preflight, and non-owner access.

**Completion criteria:** The learner can explain **which HTTP method security actually checks**, never equates `_method` with CSRF, establishes proper filter ordering, and tests PUT/PATCH/DELETE protection on both Servlet and Reactive.

## References

- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF filter, request handlers, and `HiddenHttpMethodFilter` in Servlet.
- [Spring Security — CSRF Features, HiddenHttpMethodFilter](https://docs.spring.io/spring-security/reference/features/exploits/csrf.html): hidden `_method` example and recommendation to run before security.
- [Spring Framework — HiddenHttpMethodFilter Servlet Javadoc](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/filter/HiddenHttpMethodFilter.html): overriding POST to PUT/PATCH/DELETE and ordering with multipart.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): the `spring.mvc.hiddenmethod.filter.enabled` property.
- [Spring Framework — HiddenHttpMethodFilter Reactive Javadoc](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/filter/reactive/HiddenHttpMethodFilter.html): method-override `WebFilter` in WebFlux.
- [Spring Framework — Reactive Core, WebFilters](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html): `WebFilter` registration and ordering.
- [Spring Security — MockMvc CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf()`, invalid tokens, and testing unsafe methods.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and `WebSession` tokens.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): protecting state-changing requests and complementary defenses.
