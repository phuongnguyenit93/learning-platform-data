# Testing That Nonces Change Across Responses

A Content Security Policy (CSP) can permit **specific server-approved inline scripts** to run by using a nonce. Instead of enabling `'unsafe-inline'`, the server generates an unpredictable random value, places it in the `Content-Security-Policy` response header, and attaches that exact value to trusted `<script nonce="...">` tags. The browser verifies each script's nonce against the policy before executing it.

The requirement most often implemented wrong is not merely "a nonce exists," but that **the nonce must change across independent document responses**. Within **one single response**, the CSP header and every permitted script must share **that response's nonce**; yet whenever the server generates a new document response, the nonce must be **regenerated**—never reused across the application, session, or build.

This lesson belongs to the **Browser Testing** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module covers HTTP and browser defenses in Spring Security—CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and sessions—for both Servlet and Reactive, focusing on browser behavior testing and deployment conflict diagnosis. The primary lab uses Java 17+, Spring Boot 3.x, Spring Security Servlet 6.x, Thymeleaf, MockMvc, and Playwright; the closing sections cover Spring WebFlux.

**Objectives after this lesson:**

- Explain CSP nonces, `script-src 'nonce-...'`, and the boundary between **per-response** and **per-script**.
- Generate high-entropy nonces from `SecureRandom` and avoid predictable or reused values.
- Synchronize the **CSP response header**, server-side template model, and `nonce` attributes on permitted scripts.
- Prove across two independent HTTP GETs that nonces **differ**, while all permitted scripts **within each response** carry that response's nonce.
- Verify the browser executes validly nonced scripts and blocks missing or wrong nonces.
- Handle reloads, caching, back-forward cache (bfcache), proxies, SSR, CDNs, error pages, dynamically loaded scripts, SPA nonces, CSRF, and logging.
- Write controlled server-side and browser-level tests instead of inferring security merely from a header looking valid.

## 1. What is a CSP nonce?

A CSP nonce (*number used once*) is a random value used to **authorize specific scripts within one document**. The browser allows an inline script to run only if the script's `nonce` matches a valid nonce source expression in the document's active CSP.

An illustrative **document response**:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Cache-Control: no-store
Content-Security-Policy: default-src 'none'; script-src 'nonce-Dq8UuVC5isLQxsPcb8uKNw=='; object-src 'none'; base-uri 'none'
```

Inside that exact HTML response body:

```html
<script nonce="Dq8UuVC5isLQxsPcb8uKNw==">
  document.querySelector("#status").textContent = "RAN";
</script>

<script>
  document.querySelector("#status").textContent = "Should NOT run";
</script>
```

The Base64 string above is **purely an illustration**, never a hard-coded app value. In the header, the source expression must include single quotes and the `nonce-` prefix:

```text
'nonce-<Base64-value>'
```

The HTML `nonce` attribute holds **only the Base64 value**, without `'nonce-` or CSP quotes:

```html
<script nonce="<Base64-value>"> ... </script>
```

**Do not confuse with:** OIDC nonces (binding identity responses), CSRF tokens (verifying unsafe HTTP requests), session IDs (identifying server sessions), cache-busting query strings, or Content Security Policy hashes. Each has a different purpose and lifecycle.

## 2. Core rule: fresh per response, shared within that response

Suppose the browser requests `/lab/nonce` three times and each returns a **fresh HTTP 200 document**:

| Response | CSP source expression | Nonce on script A | Nonce on script B | Expected outcome |
| --- | --- | --- | --- | --- |
| GET #1 | `'nonce-N1'` | `N1` | `N1` | Both valid |
| GET #2 | `'nonce-N2'` | `N2` | `N2` | Both valid |
| GET #3 | `'nonce-N3'` | `N3` | `N3` | Both valid |

Values in the table are **placeholders**, not real nonces to copy. Required invariants:

```text
Within response 1:
  headerNonce == scriptA.nonce == scriptB.nonce == N1

Within response 2:
  headerNonce == scriptA.nonce == scriptB.nonce == N2

Across independent responses:
  N1 != N2   (with overwhelming probability via entropy)
```

**NOT**:

```text
request 1: header nonce A, first script nonce B, second script nonce C
```

That breaks immediately even if all three values are random and "look strong." The browser has no way to know a script was "intended" if its attribute does not match the policy.

### Fresh per **HTML document response**, not per UI event

When a user clicks a button inside the same document, or an SPA updates a view without **loading a new HTML document**, you do not regenerate the CSP nonce on every interaction. The CSP already binds to the **existing document**. If trusted scripts dynamically create further script elements, authorization depends on nonces/loaders/`strict-dynamic` and browser behavior—**not requesting a brand-new nonce from the server on every click**.

### "Per request" is a qualified shorthand

Strictly speaking, a nonce must be fresh for **each server-rendered HTML document response**. Not every HTTP request produces a new HTML document:

- A JSON GET like `/api/profile` does not need HTML script CSP nonces generated for it.
- Requests for `.js` files may involve other CSP checks, while the **document's CSP** governs whether scripts load/run.
- `304 Not Modified` reuses a cached representation, so **you cannot compare a brand-new HTML body** as with HTTP `200`.
- Back-forward cache can restore the **exact previous document** without a new server response; seeing the old nonce inside a restored document is normal.

When writing a test that "the nonce changes across responses," ensure you genuinely receive **two independent HTML responses, free of cache reuse**.

## 3. Why is a static nonce a security flaw?

A constant nonce across the application:

```java
// DO NOT DO THIS:
private static final String CSP_NONCE = "fixed-app-value";
```

or a value derived from a predictable input:

```java
// DO NOT DO THIS:
String nonce = Long.toString(System.currentTimeMillis());
```

fails unpredictability and non-reuse. If a nonce repeats and an attacker observes it in one response, they can attempt to inject `<script nonce="...">` at an HTML injection point in another response sharing that same nonce.

Also never generate nonces from:

- `Math.random()` or `java.util.Random` for security-sensitive tokens;
- incrementing counters `1`, `2`, `3`;
- hashes of user ID, IP, email, `JSESSIONID`, or timestamps;
- constants in `application.properties` or environment variables;
- predictable UUIDs/prefixes or a random string generated **once at startup** and reused;
- nonces accepted verbatim from client query parameters, cookies, or request headers.

A proper implementation uses a **CSPRNG** such as `java.security.SecureRandom` and **regenerates at the document response boundary**. Nonce generation does not need to depend on the session or user identity.

### Collision probability and writing assertions

With 128 uniform random bits, the probability two independent nonces collide is roughly $2^{-128}$. Tests can safely assert `assertNotEquals(n1, n2)` because collisions are astronomically unlikely, while remembering this is an **operational sanity check**, not a mathematical proof of CSPRNG quality. Seeing identical nonces across requests signals a serious bug; a lone assertion never replaces auditing CSPRNG usage and entropy.

## 4. Entropy, Base64 encoding, and length

A practical choice is **16 bytes (128 bits)** from `SecureRandom`, Base64-encoded. The CSP header expects `'nonce-<base64>'`; use `Base64.getEncoder()` for standard Base64.

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class CspNonceFactory {

    private final SecureRandom secureRandom = new SecureRandom();

    public String freshNonce() {
        byte[] bytes = new byte[16]; // 128 bits
        secureRandom.nextBytes(bytes);
        return Base64.getEncoder().encodeToString(bytes);
    }
}
```

**Explanation:**

1. A **single `SecureRandom` instance** can safely serve concurrent requests; every `nextBytes` call produces 16 fresh bytes.
2. Base64 only **encodes the representation**—it adds zero entropy. Entropy comes strictly from the CSPRNG bytes.
3. Standard `Base64` includes `+`, `/`, and `=`; all are valid inside Base64 CSP nonces. Template engines must still quote/escape HTML attributes properly.
4. Never place nonces into URLs or query strings. A nonce belongs solely in the **CSP header and script tags of the same HTML response**.
5. Never carry a response's nonce over to the next response or store it for an entire session.

Production code must also consider logging, caching, HTML escaping, error handling, and multi-instance topologies. The lab generator illustrates the core mechanism, not a full enterprise CSP library.

This `CspNonceFactory` illustrates the generation algorithm. When building a **runnable project**, keep **only one class** matching the `@Component` version in Section 9—do not create two classes with the same name.

## 5. A nonce is not a "login secret"

CSP nonces are transmitted inside **HTML responses to the browser**; the browser must see the value to authorize scripts. It is **not a password, CSRF token, or bearer token**, and never authenticates requests to the backend.

Even so, future nonces must remain **unpredictable before a response is issued**. If untrusted HTML can arbitrarily inject `<script nonce="valid-nonce">`, CSP protection degrades. Therefore:

- **Never attach nonces to user-supplied or untrusted HTML/scripts.**
- Never copy client-supplied input into the CSP nonce.
- Never insert untrusted data into DOM/attribute positions where an attacker could piggyback on a valid nonce.
- Never log full HTML responses or CSP nonces in public telemetry.
- Never substitute nonces for output encoding, sanitization, Trusted Types, or JS dependency hygiene.

Some browsers hide nonce values from `getAttribute("nonce")` to mitigate CSS attribute-selector exfiltration; the `.nonce` DOM property follows specific access rules. **Never rely solely on `element.getAttribute("nonce")` from JavaScript** to verify header-to-HTML alignment. Compare raw HTTP response headers/bodies in server tests and actual execution in browser tests.

## 6. Flow diagram from HTTP request to browser execution

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Spring Security Filters
    participant M as MVC Interceptor/Controller
    participant T as Thymeleaf Template
    B->>F: GET /lab/nonce
    F->>M: Request permitted
    M->>M: SecureRandom generates nonce N1
    M->>T: Passes cspNonce=N1
    T-->>M: HTML valid scripts carry nonce=N1
    M-->>F: HTTP response CSP script-src nonce-N1
    F-->>B: Header + HTML synchronized
    B->>B: Runs nonce N1 scripts; blocks missing/wrong nonces
    B->>F: GET /lab/nonce again
    F->>M: New request
    M->>M: SecureRandom generates nonce N2
    M-->>B: New response CSP/HTML nonce=N2
    Note over B: Verify N1 != N2, both pages work
```

Real traffic passes through Spring MVC rendering, filters, compression, caching proxies, and browser storage. The end requirement never changes: **CSP header and HTML within one response must agree, and two independent responses must receive fresh nonces**.

### Never let multiple layers generate separate nonces

Common anti-pattern:

```text
SecurityFilterChain or Filter generates nonce N1 for the CSP header.
Controller generates nonce N2 for the Model.
Thymeleaf fragment generates nonce N3 for the script tag.

Result: N1 != N2 != N3 → browser blocks legitimate scripts.
```

The clean design generates the nonce **once in request scope**, stores it as a request attribute, and has every downstream layer **read that single attribute** without regenerating.

## 7. Lab design: one document, two valid scripts, three rejected scripts

We build an HTML endpoint `/lab/nonce` on Spring Boot:

| Component | URL/location | Purpose |
| --- | --- | --- |
| HTML document | `http://localhost:8080/lab/nonce` | Emits CSP header and template sharing one nonce |
| Valid inline script | `<script nonce="N">` inside HTML | Updates marker `#inline-ok` |
| Valid external script | `/lab/assets/allowed.js` via `<script nonce="N" src="...">` | Updates marker `#external-ok` |
| Inline script **missing nonce** | Another `<script>` | Must not run |
| Inline script **wrong nonce** | `<script nonce="not-the-issued-nonce">` | Must not run |
| External script **missing nonce** | `/lab/assets/blocked.js` | Must not run despite being same-origin |
| Client observer | Inside the valid inline script | Records `securitypolicyviolation` events and disposition |
| Browser automation | Playwright | Runs two real navigations and checks script execution |
| Server contract | MockMvc | Verifies CSP headers and raw HTML across two responses |

**Why include a blocked same-origin external script?** To prove CSP `script-src 'nonce-N'` is **not identical** to `script-src 'self'`. Under a nonce-only policy, even a same-origin file is **not automatically allowed** unless its `<script>` tag carries the matching nonce (and no other source expression permits it).

### Scenario diagram

```mermaid
flowchart LR
    A["GET /lab/nonce"] --> B["SecureRandom generates N"]
    B --> C["CSP script-src nonce-N"]
    B --> D["Thymeleaf inserts N into two trusted scripts"]
    C --> E["Browser evaluates scripts"]
    D --> E
    E --> F["Inline with N: RUN"]
    E --> G["External with N: RUN"]
    E --> H["Inline without N: BLOCK"]
    E --> I["Inline wrong N: BLOCK"]
    E --> J["External without N: BLOCK"]
```

The lab uses only dummy HTML markers—no cookies, accounts, or real tokens. Never test XSS payloads against systems outside your ownership.

## 8. Preparing Spring Boot and security headers

Core dependencies:

```text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-thymeleaf
spring-boot-starter-test       (test scope)
spring-security-test          (test scope)
```

In `application.properties`:

```properties
server.port=8080
```

Create a single `SecurityFilterChain` for the lab:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class NonceLabSecurity {

    @Bean
    SecurityFilterChain nonceLabFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/lab/nonce",
                    "/lab/assets/**")
                .permitAll()
                .anyRequest().denyAll());

        // Spring Security keeps other default headers
        // and CSRF for unsafe requests; this lab shows GET only.
        // Per-response CSP is set by the MVC interceptor.
        return http.build();
    }
}
```

**Why not set a fixed nonce in the security DSL?**

```java
// UNSUITABLE FOR PER-RESPONSE NONCES:
// .headers(headers -> headers.contentSecurityPolicy(csp ->
//     csp.policyDirectives("script-src 'nonce-some-fixed-value'")))
```

A security bean configuration runs **once at application startup**. Computing a nonce during bean creation and baking it into the policy string causes every response to reuse that same nonce. Thus the lab emits CSP **at request time**, never from a static string.

**Spring Security does not enable `script-src` CSP automatically by default across configurations.** Spring Security's default headers cover other protections; when an app needs CSP, design the policy explicitly and inspect live responses.

### Never disable CSRF or CORS to measure nonces

The lab handles only document GETs and asset GETs, requiring zero CSRF changes. When adding POST endpoints in real apps, keep CSRF enabled per security matcher. CORS governs cross-origin API interactions; **a CSP nonce grants script execution inside a document**, not permission to call APIs.

## 9. Safe nonce generator: reuse the instance, never reuse the value

Create `CspNonceFactory.java`:

```java
import java.security.SecureRandom;
import java.util.Base64;
import org.springframework.stereotype.Component;

@Component
public final class CspNonceFactory {

    private final SecureRandom secureRandom = new SecureRandom();

    public String freshNonce() {
        byte[] random = new byte[16];
        secureRandom.nextBytes(random);
        return Base64.getEncoder().encodeToString(random);
    }
}
```

Here `@Component` lets Spring manage one factory instance. `SecureRandom` stays alive across requests, while **every `freshNonce()` call generates 16 fresh bytes**. Distinguishing **reusing a CSPRNG instance** (normal) from **reusing a nonce value** (broken) is essential.

### What length is sufficient?

16 bytes = 128 bits of entropy when uniformly random; many implementations pick 16–32 bytes. Using 32 bytes is fine too, yet **lengthening a timestamp or `Math.random()` never turns it into a CSPRNG**. What matters is genuine entropy, independence across responses, and never exposing future nonces before responses are sent.

### Not every response in the system needs a nonce

Call the factory only when rendering an **HTML document protected by nonce CSP**. JSON APIs or images do not need a `nonce` in their bodies. When multiple modules/SSR routes use nonces, use one consistent request-scoped mechanism across all such documents rather than letting filters and controllers generate competing nonces.

## 10. MVC `HandlerInterceptor`: generate one nonce and attach it to the response

Create `CspNonceInterceptor.java`:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;

@Component
public class CspNonceInterceptor implements HandlerInterceptor {

    public static final String ATTRIBUTE = "cspNonce";
    private final CspNonceFactory factory;

    public CspNonceInterceptor(CspNonceFactory factory) {
        this.factory = factory;
    }

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {

        // Generate only once within the same request.
        String nonce = (String) request.getAttribute(ATTRIBUTE);
        if (nonce == null) {
            nonce = factory.freshNonce();
            request.setAttribute(ATTRIBUTE, nonce);
        }

        String policy =
            "default-src 'none'; " +
            "script-src 'nonce-" + nonce + "'; " +
            "style-src 'self'; " +
            "img-src 'self'; " +
            "connect-src 'self'; " +
            "object-src 'none'; " +
            "base-uri 'none'; " +
            "form-action 'self'; " +
            "frame-ancestors 'none'";

        response.setHeader("Content-Security-Policy", policy);
        response.setHeader("Cache-Control", "no-store");

        return true;
    }
}
```

**Why use `request.setAttribute`?** Because request attributes belong strictly to **one HTTP request**, letting the MVC controller, Thymeleaf template, and partials read **the exact same nonce**. It is never stored in `HttpSession`, cookies, static fields, or shared mutable beans.

### Preventing the "header nonce N1, HTML nonce N2" bug

The interceptor creates the nonce once, stores it on the request, and sets the CSP header from that exact variable. The controller and template in Section 12 only read that request attribute. Any Thymeleaf fragment needing a script nonce must read that same request attribute—never call `factory.freshNonce()` a second time inside a fragment.

### Why does the interceptor target only one lab route?

In production, CSP must cover every HTML document needing protection, including login, error pages, forwards, fragments, and other SSR routes. The lab scopes to `/lab/nonce` for clear testing. **Never** assume adding an interceptor for one URL protects the whole application.

### Security filters vs. response header writing

Spring Security's header writer adds default headers in the filter chain, and the interceptor sets CSP before view rendering. Because this lab has **no competing static CSP writer**, there is no conflict. If a gateway or another filter adds a second CSP, the browser enforces **multiple policies simultaneously**, which can still block valid scripts. Always inspect the final CSP received by the browser.

## 11. Registering the interceptor in Spring MVC

Create `NonceLabMvcConfiguration.java`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class NonceLabMvcConfiguration implements WebMvcConfigurer {

    private final CspNonceInterceptor nonceInterceptor;

    public NonceLabMvcConfiguration(
            CspNonceInterceptor nonceInterceptor) {
        this.nonceInterceptor = nonceInterceptor;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(nonceInterceptor)
            .addPathPatterns("/lab/nonce");
    }
}
```

`@Component` on both `CspNonceFactory` and `CspNonceInterceptor` sets up normal constructor injection—**no extra factory bean definition is needed here**. The factory is a **singleton service generating distinct values**, not a singleton nonce. Because the MVC interceptor runs before controller execution and view rendering, header and model read the same request attribute.

### Potential ordering pitfalls?

This configuration does not need to inject the nonce into `SecurityFilterChain`. If another design generates the nonce inside a `Filter`, ensure it runs before both the CSP header writer and SSR template rendering, and does not overwrite on forwards or error dispatches. With multiple `SecurityFilterChain` beans, verify matcher/order so a route never accidentally hits a chain emitting a conflicting static CSP.

### Is `Cache-Control: no-store` enough to test fresh nonces?

`no-store` prevents storing reusable cached responses, yet browsers still have navigation mechanics, bfcache, service workers, and proxies that can alter behavior. Tests must verify **each run actually received a fresh HTML response** rather than relying on a DOM change or restored page state.

## 12. Controller and Thymeleaf template: header and HTML read the same request attribute

Create `NonceLabController.java`:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
public class NonceLabController {

    @GetMapping("/lab/nonce")
    String page(HttpServletRequest request, Model model) {
        String nonce = (String)
            request.getAttribute(CspNonceInterceptor.ATTRIBUTE);

        if (nonce == null) {
            throw new IllegalStateException(
                "CSP nonce interceptor did not run for /lab/nonce");
        }

        model.addAttribute("cspNonce", nonce);
        return "nonce-lab";
    }
}
```

The controller **does not generate a nonce**. If the interceptor is accidentally omitted from MVC mappings, the controller catches the missing nonce and fails loudly instead of silently serving HTML mismatched with CSP headers.

Create `src/main/resources/templates/nonce-lab.html`:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="utf-8">
  <title>Nonce CSP per response lab</title>
</head>
<body>
  <h1>Testing CSP nonces changing across responses</h1>

  <p>Inline script with nonce:
    <output id="inline-ok">NOT run</output>
  </p>
  <p>External script with nonce:
    <output id="external-ok">NOT run</output>
  </p>
  <p>Inline script without nonce:
    <output id="inline-missing">NOT run</output>
  </p>
  <p>Inline script with wrong nonce:
    <output id="inline-wrong">NOT run</output>
  </p>
  <p>External script without nonce:
    <output id="external-missing">NOT run</output>
  </p>
  <p>CSP violations:
    <output id="violations">Not recorded</output>
  </p>
  <button id="safe-button">Try listener from valid script</button>

  <!-- N1: inline script authorized by the server. -->
  <script th:attr="nonce=${cspNonce}">
    "use strict";
    document.querySelector("#inline-ok").textContent = "RAN";
    document.addEventListener("securitypolicyviolation", event => {
      // Never print documentURI/blockedURI; they can be sensitive.
      const target = document.querySelector("#violations");
      target.textContent =
        "directive=" + event.effectiveDirective +
        "; disposition=" + event.disposition;
    });
  </script>

  <!-- N2: external script also uses THIS response's exact nonce. -->
  <script th:attr="nonce=${cspNonce}"
          src="/lab/assets/allowed.js"></script>

  <!-- Missing nonce: must be blocked by the lab policy. -->
  <script>
    document.querySelector("#inline-missing").textContent = "RAN";
  </script>

  <!-- Has nonce attribute with wrong value: still blocked. -->
  <script nonce="intentionally-wrong">
    document.querySelector("#inline-wrong").textContent = "RAN";
  </script>

  <!-- Self-hosted JS yet missing nonce, since policy is nonce-only. -->
  <script src="/lab/assets/blocked.js"></script>
</body>
</html>
```

**Remember `th:attr="nonce=${cspNonce}"`:** Thymeleaf renders the controller-supplied nonce into the **HTML output of that HTTP response**. On disk, the template shows `${cspNonce}`; in **Network → Response** or a MockMvc response body, you see the live `nonce="..."` attribute.

### Never use `th:utext` to inject untrusted HTML

A nonce authorizes only script elements carrying the matching attribute; it **does not make user-supplied HTML safe**. Never inject untrusted database/markdown HTML via `th:utext`. For user text, use `th:text` and context-aware encoding; when limited rich HTML is strictly required, run a proper sanitizer.

## 13. Two external JS files: one nonced, one not

Create `src/main/resources/static/lab/assets/allowed.js`:

```javascript
"use strict";

document.querySelector("#external-ok").textContent = "RAN";
document.querySelector("#safe-button").addEventListener("click", () => {
  document.querySelector("#external-ok").textContent =
    "CLICKED via valid script";
});
```

Create `src/main/resources/static/lab/assets/blocked.js`:

```javascript
"use strict";

document.querySelector("#external-missing").textContent = "RAN";
```

Both files reside on **the same origin** and return HTTP `200` if opened directly. Inside `/lab/nonce`, however, **only `allowed.js` loads via a matching-nonce script tag**; `blocked.js` is rejected by `script-src 'nonce-...'` because its tag lacks a nonce. This provides a stronger negative check than comparing inline scripts alone.

Browsers may cancel fetching `blocked.js` pre-network, or DevTools may display `blocked:csp`. **Never equate that Network marker with a real HTTP status from the server.** What matters is that `blocked.js` **never executes**, while `allowed.js` executes cleanly.

### Why omit `script-src 'self'` in this lab?

If you add `'self'` to the policy:

```http
Content-Security-Policy: script-src 'self' 'nonce-<N>'
```

then `blocked.js` **is permitted by `'self'`** even without a nonce. That isn't automatically wrong for every product—allowing `'self'` can be valid—but it **breaks the negative control "nonceless external script must be blocked."** Therefore the lab uses nonce sources without `'self'` inside `script-src`. In real apps, tailor policies to bundle trust and your threat model.

## 14. DevTools expectations on the first page load

Open:

```text
http://localhost:8080/lab/nonce
```

In **DevTools → Network**, select the `/lab/nonce` document and inspect response headers, for example:

```http
Content-Security-Policy: default-src 'none'; script-src 'nonce-<BASE64_N1>'; style-src 'self'; img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
Cache-Control: no-store
```

In the **Response body** (not the raw template on disk), both trusted script tags hold **that exact `N1` value**.

In the UI:

| UI field | Outcome |
| --- | --- |
| `#inline-ok` | **RAN** |
| `#external-ok` | **RAN** |
| `#inline-missing` | **NOT run** |
| `#inline-wrong` | **NOT run** |
| `#external-missing` | **NOT run** |
| `#safe-button` click | Updates marker when clicked |
| `#violations` | Typically shows directive/disposition when the browser fires the event |

In Console, the browser logs messages like "Refused to execute inline script" or "Refused to load the script" citing CSP. **Never assert exact error wording**: messages vary across browsers and versions. If `#violations` stays empty while DOM markers are right, check observer timing/setup before assuming the policy failed.

### If a validly nonced script is blocked

Check in order:

1. Does the rendered HTML actually contain `nonce="N1"` rather than an unrendered `th:attr`?
2. Does the CSP header carry `'nonce-N1'` matching **exact characters**?
3. Is **another** CSP header from Spring Security, a gateway, CDN, or error page also blocking?
4. Are `script-src-elem`, `strict-dynamic`, or other directives altering evaluation?
5. Does the script file have valid MIME and zero syntax/network errors?
6. Is the page inside a `sandbox` iframe lacking `allow-scripts`?
7. Did the browser serve **stale cached HTML/nonce** alongside a fresh CSP header?

Never work around it with `'unsafe-inline'` before fixing header-to-HTML nonce synchronization.

## 15. Mandatory experiment: two independent GETs must yield two different nonces

This is the central check. Open `http://localhost:8080/lab/nonce`, then perform a **true reload** so the browser fetches a second HTML response. In Network → Document, enable Preserve log if needed and verify **two separate HTTP 200 responses** for `/lab/nonce`—not a bfcache or disk-cache restore.

```text
Response #1:
  CSP: script-src 'nonce-N1'
  <script nonce="N1"> ... </script>
  <script nonce="N1" src="/lab/assets/allowed.js"></script>

Response #2:
  CSP: script-src 'nonce-N2'
  <script nonce="N2"> ... </script>
  <script nonce="N2" src="/lab/assets/allowed.js"></script>
```

`N1` and `N2` are placeholders, not app nonces. Required assertions:

1. The nonce in response #1's header matches **both trusted scripts in HTML #1**.
2. The nonce in response #2's header matches **both trusted scripts in HTML #2**.
3. `N1 != N2` across the two independent responses.
4. On both loads, the browser **runs validly nonced scripts** and blocks missing/wrong nonces.
5. The document is served with `Cache-Control: no-store`, enforcing CSP, and no proxy CSP interferes.

| Condition | Response #1 | Response #2 |
| --- | --- | --- |
| Fresh HTTP document | `200` | `200` |
| CSP contains nonce | `N1` | `N2` |
| Inline script nonce | `N1` | `N2` |
| External script nonce | `N1` | `N2` |
| Trusted scripts | Run | Run |
| Missing/wrong-nonce scripts | Blocked | Blocked |
| Relationship between nonces | $N_1 \ne N_2$ | Verified across both responses |

A test asserting only `nonce != null` is **insufficient**, because a static constant is also non-null. Asserting only `N1 != N2` is **also insufficient** if mismatched HTML/headers block legitimate scripts.

## 16. Reloads, new navigations, SPA updates, `304`, and bfcache

| Action | New HTML response? | Expected nonce behavior |
| --- | --- | --- |
| Open URL via new GET navigation returning `200` | Yes | Fresh nonce |
| Reload document receiving fresh `200` | Yes | Fresh nonce |
| Two tabs send two independent GETs | Yes | Two distinct nonces |
| Click button updating DOM in-place | No | Uses current document's existing nonce |
| SPA client-side route change without reload | No | Current document's CSP/nonce still applies |
| Back-forward cache restores document | **Not necessarily** | Retaining the old nonce inside the restored document is valid |
| `304 Not Modified` | No full new HTML body | Cached representation reused; must stay consistent |
| Service worker returns cached HTML | May reuse representation | Re-evaluate nonce freshness and caching strategy |
| Redirect leading to a new final document | Separate final document | Inspect CSP nonce on final HTML |

**Bfcache is not a nonce-rotation bug.** Browsers preserve the exact document/DOM in memory and restore it on Back/Forward; the old nonce belongs to the **old document**, not a reused nonce on a new server response. Browsers fire `pageshow` with `event.persisted=true`:

```javascript
window.addEventListener("pageshow", event => {
  if (event.persisted) {
    console.log("Document may have been restored from bfcache");
  }
});
```

This snippet is illustrative: on a nonce-only page, it must reside inside a validly nonced script or CSP-permitted external script.

`304 Not Modified` is likewise not a fresh `200` HTML render. If the browser keeps an old HTML body while a fresh CSP header carries a new nonce, scripts break from mismatch. In the lab, enforce `no-store` and assert navigations return `200`. Never test nonce rotation merely by reading DOM after clicking Back/Forward.

## 17. Caches and CDNs can desynchronize headers and bodies

Broken caching scenario:

```text
GET 1 at backend:
  CSP header nonce N1
  HTML nonce N1
CDN caches HTML N1

GET 2:
  Gateway emits CSP header nonce N2
  CDN serves cached HTML N1
Browser receives header N2 + HTML N1
  -> trusted scripts blocked by CSP.
```

Another broken scenario: the CDN caches **both header and HTML for `N1`** and serves them to subsequent navigations. Scripts still execute, yet the nonce is **reused across logical responses**, which DOM-only "scripts ran" tests **completely miss**.

**Mitigations:**

- For SSR HTML carrying dynamic nonces, prefer `Cache-Control: no-store` or a deliberately synchronized caching design.
- Generate the CSP header and HTML nonce **within the same response unit**; avoid two layers generating independent nonces.
- If an edge worker rewrites nonces, it must update **every** script `nonce` attribute in HTML to match the header without blindly rewriting untrusted markup.
- Never serve build-static `ETag`/`Last-Modified` validators for HTML whose representation changes per nonce.
- Test cache hits/misses, `200`/`304`, compressed responses, reverse proxies, and error pages.
- Never log raw CSP nonces, session IDs, or full sensitive HTML in telemetry.

In production, caching nonced HTML requires balancing **header/body consistency against nonce predictability/reuse**. `/lab/nonce` uses `no-store` to establish a clean baseline before testing complex edge infrastructure.

## 18. Multiple `SecurityFilterChain` beans, CSP headers, and ordering

An app often defines multiple chains:

```text
/api/**    -> JSON SecurityFilterChain
/admin/**  -> Admin SecurityFilterChain
/lab/**    -> Lab SecurityFilterChain
/**        -> Fallback SecurityFilterChain
```

If matchers or `@Order` are wrong, `/lab/nonce` might inherit a static CSP from another chain:

```http
Content-Security-Policy: script-src 'self'
```

while the interceptor emits:

```http
Content-Security-Policy: script-src 'nonce-N'
```

Three things can happen: one header **overwrites** the other, **two enforced policies** apply together, or a gateway appends a deny downstream of Spring Boot. **CSP policies never union permissions**; browsers enforce them simultaneously, requiring scripts to pass **all** active policies. One policy allowing a nonce never overrides another policy rejecting it.

With dynamic nonces, choose **one clear owner** that generates the request-scoped nonce and feeds both the header writer and SSR template. Here the MVC interceptor owns CSP for `/lab/nonce`, while Spring Security retains default HTTP protections. Never bake a static nonce string into a singleton security bean.

### Actual received headers matter more than config on paper

When MockMvc passes yet the browser fails, inspect the final response through HTTPS proxies, ingress, CDNs, custom filters, and caches. One leftover `script-src 'none'` header blocks every script even when another header supplies a valid nonce. Never add `'unsafe-inline'` to mask this.

## 19. Host allow-lists, `script-src-elem`, and `strict-dynamic`

The lab deliberately uses:

```http
Content-Security-Policy: script-src 'nonce-N'
```

For script elements:

| Script tag | Expected outcome |
| --- | --- |
| `<script nonce="N">...</script>` | Runs |
| `<script nonce="N" src="/allowed.js"></script>` | Runs |
| `<script>...</script>` | Blocked |
| `<script nonce="wrong">...</script>` | Blocked |
| `<script src="/blocked.js"></script>` | Blocked unless another source expression allows it |

If you change the policy to:

```http
Content-Security-Policy: script-src 'nonce-N' 'self'
```

same-origin files become permitted **via `'self'`** even without a nonce. While not automatically a bug in every product, it ruins a nonce-only negative control.

If `script-src-elem` is also present, browsers apply it **specifically to `<script>` elements**, altering fallback from `script-src`. `script-src-attr` governs inline event handlers like `onclick`. Read the **entire policy** before assuming nonceless scripts must be blocked.

`'strict-dynamic'` lets a nonce/hash-trusted bootstrap propagate trust to scripts it loads dynamically in CSP3. That is trust propagation, **not a guarantee that the dynamic loader is safe**: a loader taking URLs from attacker-controlled input remains exploitable. The main lab omits `'strict-dynamic'` to test direct nonce matching cleanly.

## 20. Nonces do not authorize arbitrary inline event handlers

CSP nonces apply to **script elements**, not as a blanket pass on arbitrary HTML tags:

```html
<!-- Putting nonce on a button does NOT authorize onclick. -->
<button nonce="N" onclick="doSomething()">Click</button>
```

Replace with a listener attached by a permitted script:

```html
<button id="action">Safer click</button>
<script nonce="N">
  document.querySelector("#action").addEventListener(
    "click", () => console.log("Permitted by CSP")
  );
</script>
```

In real apps, `N` must come from the template engine per response, never hard-coded. `script-src-attr` has dedicated rules for `onclick` and inline attributes. Never add `'unsafe-inline'` just to preserve inline handlers—move them into CSP-trusted JS. A script nonce also **never grants permission for inline CSS** (`style-src`) or iframe navigation (`frame-src`).

## 21. Distinguishing CSP nonces, hashes, SRI, CSRF tokens, and OIDC nonces

| Mechanism | Purpose | Lifecycle/source |
| --- | --- | --- |
| **CSP nonce** | Authorizes script elements in one document | Fresh random value per **document response** |
| **CSP hash** | Authorizes inline content matching exact byte hash | Stable for immutable scripts |
| **Subresource Integrity (SRI)** | Verifies fetched asset bytes match integrity hash | Tied to asset version/contents |
| **CSRF token** | Verifies unsafe HTTP requests | Managed by repository/session/request handler |
| **OIDC nonce** | Binds ID token to an auth flow | Per authentication transaction |
| **Session ID** | Identifies server-side session | Governed by session lifecycle and rotation |

Example CSP hash:

```http
Content-Security-Policy: script-src 'sha256-<VALID_BASE64_HASH>'
```

The string above **is a placeholder**; compute SHA-256 Base64 over the **exact inline bytes**. Any whitespace or newline change alters the hash. For SSR bootstraps varying per response, nonces are usually far easier than static hashes.

**Never use a CSRF token as a CSP nonce:**

```java
// WRONG: expected CSRF token can persist across the session.
String cspNonce = csrfToken.getToken();
```

In Spring Security Servlet, `HttpSessionCsrfTokenRepository` keeps the raw token across multiple responses; `XorCsrfTokenRequestAttributeHandler` emits masked view tokens. Neither **follows a per-response CSP nonce lifecycle**. A CSP nonce is never submitted like a hidden `_csrf` form field and never validates POSTs. Likewise, never reuse OIDC nonces, bearer tokens, or `JSESSIONID`.

A script carrying a valid nonce yet failing an SRI hash, MIME check, or JS syntax will still **not run**—check each layer before blaming CSP.

## 22. Issue nonces strictly to trusted scripts

A nonce never makes malicious code safe. Counter-example:

```html
<!-- Never attach the active nonce to user-injected scripts. -->
<script nonce="VALID_NONCE">
  console.log("This is untrusted input");
</script>
```

If an injection sink receives a valid server nonce, the browser happily executes the attacker's script. Therefore:

1. Attach nonces solely to script tags authored by trusted templates/components.
2. Context-encode HTML/JS; use `th:text` rather than `th:utext` for untrusted text.
3. Sanitize HTML inputs whenever rich text is strictly required.
4. Audit DOM sinks such as `innerHTML` and trusted dynamic loaders.
5. Never let clients specify nonces or treat nonces like login passwords.
6. Keep output encoding, authorization, CSRF, and session defenses independent.

Browsers can **hide nonce attribute values from `getAttribute("nonce")`** in many contexts, while `.nonce` DOM properties follow browser rules. Never treat a nonce as a permanent secret once a document is delivered; what matters is that **future responses' nonces cannot be predicted**.

## 23. Troubleshooting scripts not running or nonces not rotating

| Symptom | Likely cause | Evidence to inspect |
| --- | --- | --- |
| Header nonce `N1`, HTML nonce `N2` | Two layers generating separate nonces | Compare CSP and HTML **in the same response** |
| Same nonce repeats across fresh `200` HTML | Constant, session, or static reuse | Compare two navigation responses |
| Nonced self external script doesn't run | MIME, 404, SRI, or JS error | Asset GET, `Content-Type`, Console |
| Nonceless script still runs | `'self'`, `script-src-elem`, or broad policy | All enforcing CSP headers |
| Validly nonced script still blocked by CSP | Second proxy policy or attribute mismatch | Actual received CSP and HTML response |
| Fails only in production | CDN cache or edge rewrite | Cache hit/miss, headers after proxy |
| Back navigation shows old nonce | Document restored from bfcache | Was a new HTTP response sent? |
| `304` followed by CSP failure | Cached body mismatched against new header | Cache validators, `no-store` |
| Button click keeps same nonce | No new document response | Normal inside the same document |
| `onclick` blocked | `script-src-attr` | Switch to `addEventListener` |
| Script inside iframe doesn't run | `sandbox` lacks `allow-scripts` | Iframe attributes + child CSP |
| POST returns `403` | CSRF or authorization | Do not blame CSP nonces |
| `fetch` throws CORS error | ACAO, preflight, or credentials | CORS headers—do not tweak nonces |
| HTTPS page won't load HTTP script | Mixed content, HSTS, or TLS | Final URL and network error |

**Workflow:** identify the final document → read every enforcing CSP → compare header nonce vs. HTML nonce in the same response → check execution/network/MIME/SRI → inspect fresh HTML responses and cache → compare allowed vs. blocked markers in the UI. Never add `'unsafe-inline'` or wildcards merely upon seeing a `TypeError` or CSP warning.

## 24. Violation events and CSP reports do not prove nonce rotation

The lab's observer runs inside a validly nonced script. When the browser blocks a nonceless script, `securitypolicyviolation` exposes `effectiveDirective`, `disposition`, and other metadata. Browsers also log CSP notices in Console with engine-specific phrasing.

If you add a reporting endpoint:

```http
Content-Security-Policy: script-src 'nonce-N'; report-uri /csp-reports
```

browsers **may** send legacy reports:

```json
{
  "csp-report": {
    "effective-directive": "script-src-elem",
    "blocked-uri": "inline",
    "disposition": "enforce"
  }
}
```

The main lab omits a reporting endpoint to keep focus on **nonce rotation and script execution**. When extending to reporting, treat payloads as untrusted, bound body size/rate, avoid storing sensitive URLs, and apply a **narrow CSRF exemption solely on the report sink** if browsers submit tokenless reports. Never disable CSRF globally for reporting.

**Never assert report count equals blocked script count.** Reports can be dropped, batched, deduped, or blocked by browser privacy settings. Zero reports neither proves nonce rotation nor proves CSP is broken.

## 25. What DevTools, MockMvc, and Playwright each prove

| Evidence source | Best at proving | Limitations |
| --- | --- | --- |
| Network → Document | Response HTTP status, CSP, and cache headers | Whether scripts actually ran |
| Raw HTML body | `nonce` attributes on each `<script>` | Browser enforcement |
| Console | Browser CSP, network, and MIME errors | Nonce entropy or rotation |
| `securitypolicyviolation` | Violation directive and disposition | Reliable server delivery |
| Playwright DOM markers | Permitted scripts ran, forbidden ones did not | CSPRNG quality |
| MockMvc | Response-level nonce rotation and header ↔ HTML consistency | Real browsers, CDNs, bfcache |
| Tests behind HTTPS reverse proxy | Final CSP, caching, post-deploy browser behavior | Does not replace unit tests |

Acceptance testing should pair **MockMvc comparing two HTML responses** with **Playwright verifying script execution**. Only when both pass can you state "nonces rotate across responses and browsers authorize matching-nonce scripts."

## 26. MockMvc: extracting the CSP header nonce and comparing two responses

With `spring-boot-starter-test` and `spring-security-test`, create `NonceCspMvcTest.java` in a **separate lab project**:

```java
import java.util.Base64;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class NonceCspMvcTest {

    @Autowired
    MockMvc mvc;

    // Extract source expression from the live response; never generate a nonce.
    private static final Pattern HEADER_NONCE =
        Pattern.compile("script-src 'nonce-([A-Za-z0-9+/=]+)'");

    private String extractNonce(MvcResult result) {
        String csp = result.getResponse()
            .getHeader("Content-Security-Policy");
        assertNotNull(csp, "Missing CSP response header");

        Matcher matcher = HEADER_NONCE.matcher(csp);
        assertTrue(matcher.find(), "Nonce source not found");
        return matcher.group(1);
    }

    private MvcResult renderDocument() throws Exception {
        return mvc.perform(get("/lab/nonce"))
            .andExpect(status().isOk())
            .andExpect(header().exists("Content-Security-Policy"))
            .andExpect(header().exists("Cache-Control"))
            .andExpect(content().contentTypeCompatibleWith("text/html"))
            .andReturn();
    }

    @Test
    void twoIndependentHtmlResponsesMustUseDifferentNonces()
            throws Exception {
        MvcResult first = renderDocument();
        MvcResult second = renderDocument();

        String n1 = extractNonce(first);
        String n2 = extractNonce(second);

        // 128-bit CSPRNG: negligible collision probability.
        assertNotEquals(n1, n2,
            "Two HTTP 200 responses must not reuse a nonce");

        assertEquals(16,
            Base64.getDecoder().decode(n1).length);
        assertEquals(16,
            Base64.getDecoder().decode(n2).length);
    }

    @Test
    void responseHeaderAndTrustedScriptsMustShareOneNonce()
            throws Exception {
        MvcResult response = renderDocument();
        String nonce = extractNonce(response);
        String html = response.getResponse()
            .getContentAsString();

        // Template assigns this nonce to exactly 2 trusted tags.
        String marker = "nonce=\"" + nonce + "\"";
        long occurrences = Pattern.compile(
                Pattern.quote(marker))
            .matcher(html)
            .results()
            .count();

        assertEquals(2L, occurrences);
        assertTrue(html.contains("src=\"/lab/assets/allowed.js\""));

        // Wrong-nonce script remains present as a negative control.
        assertTrue(html.contains(
            "nonce=\"intentionally-wrong\""));
    }

    @Test
    void generatedResponseMustNotBePubliclyCacheable()
            throws Exception {
        MvcResult response = renderDocument();
        String cacheControl = response.getResponse()
            .getHeader("Cache-Control");
        assertNotNull(cacheControl);
        assertTrue(cacheControl.contains("no-store"));
    }
}
```

**Explanation:**

- `extractNonce()` reads the nonce **from the response CSP**, never calling the factory to mint a third nonce during assertions.
- Two `mvc.perform(get(...))` calls trigger two independent dispatches, asserting `N1 != N2`.
- The second test counts **two trusted tags** sharing that nonce; the intentionally wrong-nonce script is excluded.
- Decoding Base64 to 16 bytes catches basic generation bugs, though **never replaces CSPRNG/entropy review**.
- `Cache-Control` reduces risks of cache-based body/header reuse.

`MockMvc` executes neither JavaScript nor **browser CSP enforcement**. Passing header/HTML tests never proves scripts actually executed or were blocked—Playwright handles that next.

### Common assertion mistake

Never write:

```java
// WRONG: generating another nonce by calling the factory inside the test.
String expected = factory.freshNonce();
assertTrue(responseBody.contains(expected));
```

That `expected` value came from a **different generation call**, unrelated to the response under test. Likewise, asserting `responseBody.contains("nonce=")` never proves consistency, because the nonce value could differ.

## 27. MockMvc: verifying missing-nonce and valid-nonce scripts in HTML output

Add a test confirming **template output** retains the negative cases:

```java
@Test
void responseContainsTrustedAndUntrustedScriptVariants()
        throws Exception {
    MvcResult response = renderDocument();
    String nonce = extractNonce(response);
    String html = response.getResponse().getContentAsString();

    // Trusted inline script and trusted external script.
    assertTrue(html.contains("nonce=\"" + nonce + "\""));
    assertTrue(html.contains("/lab/assets/allowed.js"));

    // Negative controls remain in the rendered HTML:
    assertTrue(html.contains("id=\"inline-missing\""));
    assertTrue(html.contains("nonce=\"intentionally-wrong\""));
    assertTrue(html.contains(
        "<script src=\"/lab/assets/blocked.js\"></script>"));
}
```

Place this method **inside the test class from Section 26**, where `renderDocument()` and `extractNonce()` are defined. It checks HTML structure needed for CSP testing without claiming browser enforcement. If a template engine formats attributes differently, switch string checks to an HTML parser.

### Concurrency note

The `SecureRandom` factory can serve concurrent requests safely, provided each request keeps its own request attribute and fresh nonce. Never write:

```java
// NEVER store the active nonce in a shared interceptor field:
private String currentNonce;
```

Concurrent threads can overwrite `currentNonce` before template rendering completes, causing a **nonce race**: request A's header gets `N1` while request A's HTML gets request B's `N2`. Using `request.setAttribute` avoids this race.

## 28. Playwright: proving nonces change across two real navigations

In a **separate test project** with Node.js:

```bash
npm install --save-dev @playwright/test
npx playwright install chromium
```

Create `tests/csp-nonce-rotation.spec.ts`:

```typescript
import { test, expect, Page } from "@playwright/test";

const URL = "http://localhost:8080/lab/nonce";

type DocumentProof = {
  nonce: string;
  html: string;
  csp: string;
};

async function inspectDocument(
  page: Page, reload: boolean
): Promise<DocumentProof> {
  const response = reload
    ? await page.reload({ waitUntil: "load" })
    : await page.goto(URL, { waitUntil: "load" });

  expect(response).not.toBeNull();
  expect(response!.status()).toBe(200);

  const csp = response!.headers()["content-security-policy"];
  expect(csp).toBeDefined();
  const match = csp.match(
    /script-src 'nonce-([A-Za-z0-9+/=]+)'/
  );
  expect(match).not.toBeNull();

  const nonce = match![1];
  const html = await response!.text();
  return { nonce, html, csp };
}

test("fresh nonce on every HTTP document response",
  async ({ page }) => {
    const first = await inspectDocument(page, false);
    const second = await inspectDocument(page, true);

    expect(first.nonce).not.toBe(second.nonce);
    expect(first.html).toContain(`nonce="${first.nonce}"`);
    expect(second.html).toContain(`nonce="${second.nonce}"`);

    const count = (html: string, token: string) =>
      html.split(`nonce="${token}"`).length - 1;

    expect(count(first.html, first.nonce)).toBe(2);
    expect(count(second.html, second.nonce)).toBe(2);

    // Another script carries an intentionally wrong nonce.
    expect(first.html).toContain(
      'nonce="intentionally-wrong"');
    expect(second.html).toContain(
      'nonce="intentionally-wrong"');
  }
);
```

**Important detail:** `response.text()` reads the response body via **Playwright automation**, not `document.querySelector("script").getAttribute("nonce")` inside page JavaScript. This avoids DOM nonce-hiding quirks and directly matches the CSP header against raw received HTML.

### What if reload turns into `304`?

The test deliberately asserts `expect(response.status()).toBe(200)`; a `304` means you no longer have "two independent full HTML responses," so failing is right. Fix caching, CDNs, or service workers rather than relaxing the `200` assertion.

### Different nonces alone do not prove CSP enforcement

The test above proves rotation and header↔body consistency **at the HTTP layer**. You still need the browser execution test in Section 29.

## 29. Playwright: positive and negative script execution controls

Append these tests to the **same** `csp-nonce-rotation.spec.ts` file:

```typescript
test("nonced scripts run, missing/wrong nonce scripts are blocked",
  async ({ page }) => {
    await page.goto(URL);

    await expect(page.locator("#inline-ok"))
      .toHaveText("RAN");
    await expect(page.locator("#external-ok"))
      .toHaveText("RAN");

    await expect(page.locator("#inline-missing"))
      .toHaveText("NOT run");
    await expect(page.locator("#inline-wrong"))
      .toHaveText("NOT run");
    await expect(page.locator("#external-missing"))
      .toHaveText("NOT run");

    await page.locator("#safe-button").click();
    await expect(page.locator("#external-ok"))
      .toHaveText("CLICKED via valid script");
  }
);

test("after reload, valid scripts still run with the new nonce",
  async ({ page }) => {
    const before = await inspectDocument(page, false);

    await expect(page.locator("#inline-ok"))
      .toHaveText("RAN");
    await expect(page.locator("#external-ok"))
      .toHaveText("RAN");

    const after = await inspectDocument(page, true);
    expect(after.nonce).not.toBe(before.nonce);

    await expect(page.locator("#inline-ok"))
      .toHaveText("RAN");
    await expect(page.locator("#external-ok"))
      .toHaveText("RAN");
    await expect(page.locator("#inline-missing"))
      .toHaveText("NOT run");
  }
);
```

**PASS:** nonces differ across the two responses, yet **both page loads succeed** because valid scripts receive each response's fresh nonce while missing/wrong-nonce scripts **do not run**. This is far stronger than string checks or UI checks alone.

### Do not inspect raw nonces via CSS selectors

Because browsers hide nonce attributes from CSS/attributes:

```javascript
document.querySelector("script").getAttribute("nonce")
```

may not return the value tests expect. Trusted scripts reading DOM nonces can use `.nonce`, while header/HTML verification tests **should inspect raw responses** to avoid attribute-hiding behavior.

## 30. Playwright: optional violation tracking without introducing flakiness

In browsers supporting `securitypolicyviolation`, the lab's validly nonced observer writes `effectiveDirective` and `disposition` to `#violations`. You can add a **supplementary** test:

```typescript
test("browser reports CSP violation for nonceless script",
  async ({ page }) => {
    const consoleMessages: string[] = [];
    page.on("console", message => {
      // Record category only; never log URLs or tokens.
      if (message.type() === "error") {
        consoleMessages.push("console-error");
      }
    });

    await page.goto(URL);
    await expect(page.locator("#inline-missing"))
      .toHaveText("NOT run");
    await expect(page.locator("#inline-ok"))
      .toHaveText("RAN");

    // Never assert exact browser wording or exact count.
    expect(consoleMessages).toBeDefined();
  }
);
```

This is useful supplementary telemetry; **never** replace positive/negative execution markers with it. Browsers vary in violation phrasing, and observer events can be affected by timing, extensions, or reporting settings. Never require `#violations` to show an exact event count.

### Run sequentially against the lab backend

```bash
npx playwright test tests/csp-nonce-rotation.spec.ts --workers=1
```

You can expand to Chromium, Firefox, and WebKit where supported. Under CSP3, nonces and script elements are standardized, though Console output, caching/bfcache, and privacy behaviors vary. Assert **policy/HTTP/body + execution markers** rather than Console wording.

## 31. Testing behind a reverse proxy and across multiple nodes

MockMvc can prove nonce logic works inside one JVM, yet production adds gateways, load balancers, and CDNs:

```text
Browser
  -> HTTPS reverse proxy / CDN
      -> Spring Boot node A or node B
          -> CSP response + HTML
```

**Deployment-specific failure modes:**

| Scenario | Risk | What to check |
| --- | --- | --- |
| Nodes A and B share a static config nonce | Nonce reuse across nodes | Fetch multiple GETs, compare nonces |
| App emits nonce N1, gateway rewrites CSP to N2 | Header/body mismatch | Final HTTP response reaching browser |
| CDN caches one user's HTML/headers | Nonce reused across later responses | Cache hit/miss + two navigations |
| Proxy injects `script-src 'none'` | Validly nonced scripts still blocked | List all enforcing CSP headers |
| Gateway returns its own error/login page | Intended route never rendered | Final document response CSP |
| HTTP → HTTPS redirect | Scheme/resource origin shifts | Follow redirect chain and mixed content |
| HTML compression/minification | Script bytes/attributes altered | Compare final HTML and `nonce` attributes |
| React/SPA hydration inserts new scripts | New script lacks nonce or loader wrong | CSP violations + frontend init |
| Concurrent requests on one node | Shared mutable field overwritten | Run parallel requests; verify each header/HTML pair |

### Proxy testing strategy

1. Send two **HTML GET navigations** through the staging HTTPS hostname just as users do.
2. Verify both return fresh `200` documents with expected `Cache-Control`/cache headers.
3. Extract the CSP header nonce and raw HTML nonces from **each response**, matching them in pairs.
4. Confirm nonces differ between responses even when load balancing hits different nodes.
5. Run Playwright's allowed/blocked checks against the staging URL.
6. Confirm the gateway does not inject a conflicting second CSP policy.
7. Never log raw nonces, session IDs, or user HTML in logs or tickets.

**Run only against staging or systems you control.** Never probe CSP on unowned systems. When running against live production traffic, avoid mutating data or querying sensitive user records.

### Do nodes need to synchronize nonce state?

**No.** As long as each response is rendered independently and its CSP header and HTML draw from that response's nonce, any node can generate the nonce using a good CSPRNG without reusing values. Never store CSP nonces in Redis/sessions or share a cluster-wide nonce—doing so increases reuse risk. The requirement is **consistency within each response**, not identical values across nodes.

## 32. WebFlux/Reactive: request-scoped nonces via `ServerWebExchange`

CSP nonce rules belong to the **browser** and stay unchanged on Spring Security WebFlux. However, request-scoped storage and stack configuration differ:

| Spring Security Servlet | Reactive/WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpServletRequest#setAttribute` | `ServerWebExchange#getAttributes().put(...)` |
| `HandlerInterceptor` | `WebFilter` / matching reactive handler integration |
| MVC `Model` + Thymeleaf Servlet view | WebFlux reactive model/template or HTML handler |
| `MockMvc` | `WebTestClient` |
| `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| `CsrfFilter` | `CsrfWebFilter` |

**Illustrative WebFlux setup** — use strictly in a separate Reactive project, never alongside Servlet classes:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.server.WebFilter;

@Configuration
public class ReactiveNonceLabSecurity {

    @Bean
    SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/lab/nonce", "/lab/assets/**")
                .permitAll()
                .anyExchange().denyAll())
            .build();
    }

    @Bean
    WebFilter nonceWebFilter(CspNonceFactory factory) {
        return (exchange, chain) -> {
            String path = exchange.getRequest()
                .getPath()
                .pathWithinApplication()
                .value();

            if (!"/lab/nonce".equals(path)) {
                return chain.filter(exchange);
            }

            // ServerWebExchange is bound to a single request.
            String nonce = factory.freshNonce();
            exchange.getAttributes().put("cspNonce", nonce);

            ServerHttpResponse response = exchange.getResponse();
            response.getHeaders().set(
                "Content-Security-Policy",
                "default-src 'none'; " +
                "script-src 'nonce-" + nonce + "'; " +
                "object-src 'none'; base-uri 'none'; " +
                "frame-ancestors 'none'");
            response.getHeaders().set(
                "Cache-Control", "no-store");

            return chain.filter(exchange);
        };
    }
}
```

`CspNonceFactory` here is **the equivalent class from Section 9 component-scanned in the WebFlux project**. The filter generates one nonce for the chosen HTML route and stores it on `ServerWebExchange`. Never store a nonce in a field on the singleton `WebFilter`.

Minimal Reactive HTML controller:

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveNonceLabController {

    @GetMapping(
        value = "/lab/nonce",
        produces = MediaType.TEXT_HTML_VALUE)
    Mono<ResponseEntity<String>> html(ServerWebExchange exchange) {
        String nonce = exchange.getRequiredAttribute("cspNonce");

        String body = """
            <!doctype html>
            <html lang="en">
            <head><meta charset="utf-8"></head>
            <body>
              <p id="status">NOT run</p>
              <script nonce="%s">
                document.querySelector("#status").textContent =
                  "RAN";
              </script>
              <script>
                document.querySelector("#status").textContent =
                  "Should NOT run";
              </script>
            </body>
            </html>
            """.formatted(nonce);

        return Mono.just(ResponseEntity.ok()
            .contentType(MediaType.TEXT_HTML)
            .body(body));
    }
}
```

**This is a minimal lab sample** containing only server-generated CSPRNG Base64 data. In real SSR apps, never concatenate unescaped user input into HTML strings; use a reactive template engine with proper escaping. On error pages or redirects, other chains/filters/handlers may run—always inspect CSP on the **final document**.

### Why not store the nonce in `WebSession`?

`WebSession` persists across multiple requests. Storing the nonce in a session attribute makes multiple HTML responses reuse the same value, breaking rotation. `ServerWebExchange` scopes strictly to **one request**, keeping header and view synchronized for that response. Never use global static fields or unmanaged `ThreadLocal`s in reactive execution where requests interleave across threads.

### Reactive testing

`WebTestClient` can call GET `/lab/nonce` twice, extract `Content-Security-Policy` and the HTML body from `EntityExchangeResult`, and verify fresh synchronized nonces. Afterward, **Playwright is still required** to confirm browser script execution/blocking. Never treat `WebTestClient` returning `200` as proof of browser CSP enforcement.

## 33. Relationship to HSTS, CSRF, CORS, sessions, and the HTTP firewall

| Mechanism | Responsibility | Does it replace CSP nonces? |
| --- | --- | --- |
| **CSP nonce** | Authorizes designated scripts inside an HTML document | Core topic of this lesson |
| **Output encoding/sanitizers** | Stops data from becoming untrusted HTML/script | No; CSP is defense in depth |
| **CSRF tokens** | Verifies unsafe HTTP requests | No; different lifecycle and target |
| **CORS** | Cross-origin access for APIs and module loading | No; does not mint valid nonces |
| **HSTS/HTTPS** | Upgrades/enforces HTTPS for protected hosts | No; does not validate script nonces |
| **Session cookies** | Maintains session identity/state | No; nonces must not use session IDs |
| **HTTP firewall** | Rejects abnormal URLs/headers on the backend | No; browsers enforce response CSP |
| **`frame-ancestors`/XFO** | Prevents unauthorized framing / clickjacking | No; `script-src` differs from framing policy |
| **SRI / MIME `nosniff`** | Checks asset bytes and content types | No; complementary controls |

A malicious script executing inside the **application's origin** can tell the browser to dispatch requests carrying session cookies or read DOM/tokens legitimately available to the UI. Thus CSP nonces help reduce unwanted script execution, yet **preventing XSS at the source**, server-side authorization, CSRF protection, and session security remain indispensable.

### CORS does not turn a CSP nonce into API permission

A validly nonced script can call `fetch`, yet that request **still obeys** CSP `connect-src`, CORS if cross-origin, cookie rules, and server-side authorization/CSRF checks. Nonces are never sent automatically on POST headers and never replace cookie authentication.

### HSTS/HTTPS on deployment

If an HTTPS page loads a script over HTTP, the browser may block mixed content or upgrade via HSTS before CSP checks the final script URL. When a script fails to run, do not blame the nonce solely from a network failure. Inspect the final URL/scheme, CSP, MIME/SRI, and Console.

## 34. Operational rollout and regression detection plan

For a project currently using inline scripts:

1. **Inventory** script elements, inline event handlers, SSR bootstraps, dynamic loaders, and CSP headers across app and proxies.
2. **Design a policy** without broad `'unsafe-inline'`; weigh external JS, nonces, or hashes.
3. **Generate per-response nonces** via CSPRNG, passing them in request scope to both SSR templates and the CSP header.
4. **Keep negative tests**: nonceless scripts, wrong-nonce scripts, and (under nonce-only) nonceless external scripts must not run.
5. **Verify caching/edge behavior**: HTML bodies are never reused with mismatched header nonces or static nonces.
6. **Test across multiple nodes and HTTPS proxies**, including critical redirects and error pages.
7. **Roll out with report-only** if legacy pages still trigger violations; report-only measures without blocking under that policy.
8. **Enforce route by route** once positive/negative checks and business journeys pass.
9. **Maintain a regression suite**: rotation, consistency, execution, zero nonce logging, and CSP/`no-store` headers.

A policy using script nonces without rotation—or with rotation yet header/HTML mismatches—is **failing**. Simply emitting a `Content-Security-Policy` header proves nothing unless tested end-to-end.

## 35. Hands-on exercises with clear PASS criteria

### Exercise A — Two GETs must produce two distinct nonces

Open `/lab/nonce`, then reload to fetch a fresh HTTP 200 HTML response. Extract both CSP source expressions and compare `N1` and `N2`.

**PASS:** `N1 != N2`, both decode as Base64 from 16 random bytes, and Network confirms **two independent HTTP 200 documents**. Never count a bfcache Back navigation as a fresh GET.

### Exercise B — Both trusted scripts must match the header in each response

Inspect the raw HTML body of one response and locate the nonces on the valid inline script and valid external script.

**PASS:** both match the **exact nonce** in that response's `Content-Security-Policy` header—not a fresh nonce generated in test code. Independently verify the subsequent response's nonce too.

### Exercise C — Nonceless scripts are blocked

Open the page and inspect `#inline-missing`, `#inline-wrong`, and `#external-missing`.

**PASS:** all three stay `NOT run`, while `#inline-ok` and `#external-ok` show `RAN`. Never rely on Console output alone.

### Exercise D — Wrong nonce that still looks valid

In a lab copy, change a valid script to a fixed `nonce="abc123"` while keeping per-response headers.

**PASS:** that script is blocked while the other matching-nonce script runs. Explain that CSP checks **exact value equality**, not merely attribute presence.

### Exercise E — Static nonce set at application startup

In a lab copy, replace the factory with `static final String NONCE = ...` and issue two GETs.

**PASS:** the rotation test **must fail** even though both pages still render. Restore `SecureRandom` afterward and never commit that anti-pattern.

### Exercise F — Generating two nonces inside one request

In a separate copy, have the interceptor generate `N1` and the controller/template generate `N2`.

**PASS:** the header/HTML consistency check fails and the browser blocks script `N2`. Fix using a **single request attribute source**, never by switching CSP to `'unsafe-inline'`.

### Exercise G — Adding `'self'` and watching nonceless scripts

Add `'self'` to `script-src` in a lab copy and reload.

**PASS:** explain why same-origin `blocked.js` starts running even without a nonce while nonceless inline scripts remain blocked. Remove `'self'` to restore the nonce-only control.

### Exercise H — Testing bfcache and `304`

Navigate to another page then press Back, noting if the browser restored the old document; then trigger a fresh independent HTML GET.

**PASS:** never confuse a **restored document** with a **fresh response**. On `304`, inspect cache validators/representations instead of asserting a new nonce on an unreturned body.

### Exercise I — CDN/proxy introducing a mismatch

In a learner-owned staging setup, simulate a gateway rotating the CSP header nonce while serving cached HTML or appending a second `script-src 'none'` policy.

**PASS:** pinpoint whether it is a **header/body mismatch** or **multiple enforcing policies**. Never loosen policies with wildcards; fix the responsible tier.

### Exercise J — Race condition under concurrent requests

Write an integration test sending parallel GETs to `/lab/nonce` against the same node, capturing each response's header/HTML pair.

**PASS:** every pair matches, nonces across responses differ overwhelmingly, and no shared `currentNonce` field exists on the interceptor. Never replace request attributes with shared static fields.

### Exercise K — Nonces do not replace CSRF tokens

Add a POST form to another CSRF-enabled lab page; submit the CSP nonce under `_csrf` without a valid CSRF token.

**PASS:** `CsrfFilter` rejects the unsafe request; a valid script nonce grants zero permission to mutate backend state. Test strictly with dummy data without disabling CSRF.

### Exercise L — Porting to WebFlux

Use WebFlux `WebFilter`/`ServerWebExchange` to generate per-request nonces and synchronize HTML responses.

**PASS:** `WebTestClient` sees two distinct nonces matching each response; Playwright still verifies browser script execution/blocking identically to Servlet.

### Exercise M — Report without leaking nonces or sessions

Write a measurement report across at least three GETs: status, caching, whether nonce **changed/stayed same**, whether header↔body **matched/mismatched**, and allowed/blocked scripts.

**PASS:** never copy raw nonces/session IDs or export unredacted HARs; another engineer can still reproduce the checks via the test suite.

## 36. Self-check questions

1. What are CSP nonces used for, and how do they differ from CSRF tokens?
2. Why are nonces generated per **HTML response** rather than per session?
3. Why can two trusted scripts in **one response** share the same nonce?
4. Why must two independent HTML responses never share a nonce?
5. What does CSPRNG mean, and why is `SecureRandom` preferred over `Random`?
6. How many bits of entropy are in 16 random bytes, and does Base64 increase entropy?
7. Which parts of `script-src 'nonce-N'` in CSP and `nonce="N"` in HTML must match?
8. What happens if the header has nonce N1 while the script tag has nonce N2?
9. Can a script with a wrong nonce yet a same-origin `src` still run when the policy includes `'self'`?
10. How can `script-src-elem` change behavior compared to `script-src` alone?
11. Why isn't `onclick` authorized merely by adding a `nonce` attribute to `<button>`?
12. How does `strict-dynamic` let a trusted loader load JS, and what risk remains?
13. Why isn't a CSP nonce a password or authorization token?
14. Why must you never use `JSESSIONID` or an OIDC nonce as a CSP nonce?
15. Does `XorCsrfTokenRequestAttributeHandler` generate CSP nonces?
16. When an SPA switches routes without reloading the document, must the nonce change?
17. When a browser restores a page from bfcache, does seeing the old nonce prove a rotation bug?
18. Does `304 Not Modified` return a new HTML body for comparing nonces?
19. Why can a CDN caching both CSP headers and HTML let scripts run while still failing security requirements?
20. Why does a CDN rotating the CSP header while serving cached HTML break scripts?
21. With two enforced CSP policies, is having a valid nonce in only one policy enough for scripts to run?
22. When header and HTML nonces match yet a script still doesn't run, should you check SRI, MIME, sandboxes, and CORS?
23. Why isn't the CSP violation report count a reliable measure of nonce rotation?
24. What does MockMvc prove, and what still requires Playwright?
25. Why isn't `getAttribute("nonce")` the sole reliable way to inspect nonces?
26. Where must WebFlux store the request nonce instead of `HttpServletRequest`?
27. Why does a `currentNonce` field on a singleton interceptor create a race condition?
28. When a reverse proxy injects a new CSP, what measurement identifies which tier caused the mismatch?
29. Why is `Cache-Control: no-store` helpful yet insufficient to replace checking for a fresh HTTP `200`?
30. What criteria across rotation, consistency, and execution are required for a full PASS conclusion?

## 37. Acceptance checklist for per-response nonces

| Item | Passing criterion |
| --- | --- |
| Environment | Learner-controlled lab/staging only; no real accounts |
| HTML response | Fresh HTTP `200` received each time nonces are compared |
| CSP header | Valid `'nonce-<Base64>'` source expression syntax |
| Header/HTML | CSP nonce matches every trusted script within **the same response** |
| Rotation | Two independent HTML responses carry two distinct nonces |
| Entropy | CSPRNG such as `SecureRandom`, minimum 128 random bits per lab design |
| Reuse | No nonces from static fields, config, sessions, user IDs, or timestamps |
| Request scope | One nonce generated once and shared via request attribute/exchange |
| Concurrency | No shared mutable `currentNonce` across requests |
| Inline trusted script | Actually runs in the browser |
| External trusted script | Has matching nonce and actually runs |
| Inline missing nonce | Blocked under enforcing policy |
| Inline wrong nonce | Blocked |
| External missing nonce | Blocked under nonce-only policy |
| Policy completeness | No unintended `'self'` or `script-src-elem` skewing the control |
| Multiple CSPs | No conflicting enforcing policies from proxies or filters |
| No unsafe workarounds | `'unsafe-inline'`/`'unsafe-eval'` never added casually |
| Caching | Dynamic-nonce HTML never cached/reused improperly |
| bfcache | Do not expect a new nonce when no new response was issued |
| `304` | Never treat a 304 as a fresh `200` HTML render |
| SSR/Thymeleaf | Nonce escaped/rendered properly into attributes; never issued to untrusted HTML |
| Security defaults | CSRF/auth/other security headers never disabled for CSP nonces |
| MockMvc | Tests fresh nonces across two responses, header/HTML match, and `no-store` |
| Playwright | Tests allowed/blocked scripts and rotation across `200` reloads |
| WebFlux | Under Reactive, nonce stored in `ServerWebExchange` and tested with `WebTestClient` |
| Redirects/errors | Final document/page CSP verified |
| HTTPS/proxy | Browser-received CSP and HTML match without CDN drift |
| CSP events/reports | Used as extra telemetry; never assert exact counts |
| Information security | Never log raw nonces/sessions/tokens or share sensitive HARs |
| Rollout | Positive and negative tests run before and after frontend/CDN changes |

**Remember:** **CSP nonces must change across *independent HTML responses*, while remaining identical between the CSP header and permitted scripts *within the same response*.** CSPRNGs provide unpredictability, request attributes/exchanges prevent mismatches, and browser tests confirm execution. When verifying, trace **fresh HTTP 200 → CSP nonce → HTML nonces in same response → compare with next response → allowed/blocked script execution → caching/proxies**. A nonce that appears yet repeats or mismatches fails the check.

## 38. References and scope

- [MDN — CSP `script-src`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src): nonces, hashes, `'strict-dynamic'`, and inline script restrictions.
- [MDN — CSP nonce](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/nonce): HTML `nonce` attribute, per-response values, and nonce hiding.
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy): directives, multiple policies, and header enforcement.
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control): `no-store` semantics and response caching.
- [web.dev — Back/forward cache](https://web.dev/articles/bfcache): why document restoration does not issue a new HTML response.
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): nonce-based CSP, hashes, unsafe patterns, and defense in depth.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring security headers in Servlet.
- [Spring Security — WebFlux HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): response security headers in the Reactive stack.
- [Spring Framework — HandlerInterceptor](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet/handlermapping-interceptor.html): interceptor lifecycle in Spring MVC request handling.
- [Spring Framework — WebFilter](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html): request/response filtering in WebFlux.
- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/): source expressions, matching, and directive fallback.

**Scope:** Java, Thymeleaf, and TypeScript snippets in this lesson are **lab examples runnable in a compatible Spring Boot project**, not copy-paste production policies. Real-world security requires checking your Spring Security, Spring Framework, and Thymeleaf versions, browser support, proxy/CDN CSP headers, caching policies, HTML trustworthiness, and overall application posture. STEP 4 covers authoring the Markdown lesson and verifying files; build execution and in-depth academic validation belong to separately coordinated steps.
