# Hash for Static Inline Resources

> **Chapter:** Content Security Policy (CSP)  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Problem: A Legitimate Inline Code Snippet That Never Changes

Suppose a dashboard page has a very small JavaScript snippet controlled by the development team:

~~~html
<script>window.appReady = true;</script>
~~~

The page also uses a stable style block:

~~~html
<style>.notice{color:#b00020}</style>
~~~

The application wants to prevent scripts or styles from untrusted content from being injected into the page. A basic policy:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'self'
~~~

allows same-origin JavaScript and CSS files, yet **does not automatically allow** the two inline blocks above. One workaround is adding `'unsafe-inline'`, yet that also grants permission to many unwanted inline payloads.

A **CSP hash** lets you select the exact inline *content* approved by the application. The browser computes a hash of the content inside the `<script>` or `<style>` block and compares it against the hashes listed in the policy. If it matches, the code block can run/apply; if it does not match, it is blocked when CSP is in enforcing mode.

Lesson objectives:

1. Distinguish hashes for inline scripts/styles from origin-based allowlisting and per-response nonces.
2. Compute SHA-256/SHA-384/SHA-512 hashes matching CSP's source expression syntax.
3. Keep actual inline code in templates synchronized with hashes declared in Spring Security.
4. Understand rules for inline event handlers and style attributes, as well as the limits of `'unsafe-hashes'`.
5. Configure Servlet/WebFlux, test in the browser, and diagnose post-build/deployment mismatches.

## 2. How Does a CSP Hash Work?

A hash value in a CSP source list has the form:

~~~text
'sha256-BASE64_DIGEST'
'sha384-BASE64_DIGEST'
'sha512-BASE64_DIGEST'
~~~

`BASE64_DIGEST` is the Base64-encoded form of the corresponding digest. This is **not** a hex string, not a nonce value, and not a filename.

Example structure of a CSP with two hashes:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'sha256-SCRIPT_HASH_BASE64'; style-src 'self' 'sha256-STYLE_HASH_BASE64'; object-src 'none'; base-uri 'self'
~~~

The two tokens `SCRIPT_HASH_BASE64` and `STYLE_HASH_BASE64` are only **explanatory placeholders**, not valid digests. When deploying, they must be replaced with the actual Base64 digests of the two inline code strings.

~~~mermaid
flowchart TD
    A[Application identifies trusted, static inline script/style] --> B[Compute SHA-256 over each block's exact content]
    B --> C[Encode digest to Base64]
    C --> D[Put sha256 source expression in CSP header]
    D --> E[Browser receives HTML and CSP]
    E --> F[Browser computes hash of inline content]
    F --> G{Does hash match an allowed value?}
    G -- Yes --> H[Allow under CSP; still subject to other checks]
    G -- No --> I[Block if CSP is enforcing]
~~~

A hash value is not a secret. An attacker can see the hash in the header, yet **knowing the digest** does not let them write a different script that matches the digest computed from trusted content, assuming the cryptographic hash algorithm remains secure. Conversely, **a code snippet with identical content to an authorized snippet can be accepted at another position** if an attacker manages to inject the element and the browser applies the same rule. Thus, a hash does not bind permission to a specific DOM location.

## 3. Which Exact Part of HTML Goes into the Hash?

For:

~~~html
<script>window.appReady = true;</script>
~~~

the content string to hash is:

~~~javascript
window.appReady = true;
~~~

Do not include the opening `<script>` tag, closing `</script>` tag, or HTML attributes in the hash input. Similarly, for:

~~~html
<style>.notice{color:#b00020}</style>
~~~

the string to hash is:

~~~css
.notice{color:#b00020}
~~~

This requires paying attention to **the exact content parsed by the browser**, including relevant whitespace and line breaks:

~~~html
<!-- Form A -->
<script>window.appReady = true;</script>

<!-- Form B: script with newlines and leading/trailing spaces -->
<script>
    window.appReady = true;
</script>
~~~

Forms A and B have **different content**, so an allowed digest for A does not automatically allow B. If a template engine, formatter, minifier, or build tool modifies the script after the hash is computed, the browser may refuse execution.

Technical notes:

- Compute over the **inline block's content**, not the entire HTML file and not an external script file's contents.
- Verify against the **final HTML received by the browser**, especially if a template engine interpolates variables or a build tool optimizes code.
- SHA-256 is represented in Base64 per CSP syntax; this differs from copying a regular hex string from a hashing utility.
- Keep newlines and encoding consistent, such as UTF-8, and test the result in a browser; HTML parsing may normalize line endings.
- For content that varies per user or response, static hashes break easily. When dynamic inline code is needed, consider per-response nonces or moving data out of scripts.

### Computing a Hash with OpenSSL

For the exact single-line JavaScript in the example, an illustrative command in a shell supporting `printf` and OpenSSL:

~~~bash
printf %s 'window.appReady = true;' | openssl dgst -sha256 -binary | openssl base64 -A
~~~

`printf %s` avoids appending a trailing newline to the string. The output is the Base64 digest, which is then placed into `'sha256-...'` inside `script-src`. For CSS:

~~~bash
printf %s '.notice{color:#b00020}' | openssl dgst -sha256 -binary | openssl base64 -A
~~~

**Do not copy the placeholders verbatim** into a production policy. Run the hash calculation on actual content and verify the policy contains the computed digests.

## 4. Computing Hashes Deterministically in Java

In a Spring project, standard Java can generate CSP source expressions from fixed strings. The example below uses `MessageDigest` and `Base64`:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;

public final class InlineContentHashes {

    // Both strings must match the EXACT content inside the HTML tags when rendered.
    public static final String INLINE_SCRIPT = "window.appReady = true;";
    public static final String INLINE_STYLE = ".notice{color:#b00020}";

    private InlineContentHashes() {
    }

    public static String sha256Source(String content) {
        try {
            byte[] bytes = content.getBytes(StandardCharsets.UTF_8);
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(bytes);
            String encoded = Base64.getEncoder().encodeToString(digest);
            return "'sha256-" + encoded + "'";
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(
                "SHA-256 is unavailable in the Java runtime",
                exception
            );
        }
    }

    public static String policy() {
        return "default-src 'self'; " +
            "script-src 'self' " + sha256Source(INLINE_SCRIPT) + "; " +
            "script-src-attr 'none'; " +
            "style-src 'self' " + sha256Source(INLINE_STYLE) + "; " +
            "style-src-attr 'none'; " +
            "object-src 'none'; " +
            "base-uri 'self'; " +
            "form-action 'self'; " +
            "frame-ancestors 'none'";
    }
}
~~~

`sha256Source(...)` returns **the complete source expression**, including single quotes and the `sha256-` prefix. Thus `policy()` can concatenate it directly into the directive string.

**Scope of the example:** this policy covers the two static inline blocks from Section 1; real applications also need `img-src`, `font-src`, `connect-src`, `frame-src`, or other sources matching their architecture. Generating digests at startup for *genuinely immutable* code is reasonable; never hash a user-controlled value and automatically authorize that script.

### Why Never Hash User-Supplied Data?

Suppose the server renders:

~~~html
<script>
  window.currentUserMessage = "CONTENT_CHANGING_PER_REQUEST";
</script>
~~~

If an application takes **the entire script containing user data** to compute a hash and adds that hash to the CSP response, it authorizes executing whatever code ended up inside that block, including code injected due to improper escaping. Hashing only ensures *the content matches a policy chosen as trusted*; it does not make untrusted content safe.

Prefer keeping scripts static and delivering data to JavaScript safely via a JSON/API response or a properly context-escaped data element. When genuinely dynamic inline scripts are required, per-response nonces must still accompany **data escaping and template governance**; nonces do not fix code injection flaws created by the application.

## 5. Spring Security Servlet: Applying Hashes for Static Scripts/Styles

Spring Security Servlet can put an application-generated policy into `Content-Security-Policy` via `HttpSecurity.headers().contentSecurityPolicy(...)`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(InlineContentHashes.policy())
            )
        );
        return http.build();
    }
}
~~~

With an HTML template outputting the exact hashed snippets:

~~~html
<!doctype html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Hash CSP demo</title>
    <style>.notice{color:#b00020}</style>
</head>
<body>
    <p class="notice">Application is ready.</p>
    <script>window.appReady = true;</script>
</body>
</html>
~~~

Once rendered, the hashes in the CSP header must match **the exact content between the tag pairs**. The single-line JavaScript and CSS snippets in the example are chosen deliberately to minimize indentation discrepancies.

If using Thymeleaf, you can keep static blocks verbatim in the template. Avoid letting the template process or transform the content of those two blocks if the hashes are computed from Java constants. A formatter that inserts newlines into inline blocks will alter the content that needs to be hashed.

### Registering HeaderWriter Directly

If the application already manages `HeaderWriter` instances manually in the Servlet stack, you can also use:

~~~java
import org.springframework.security.web.header.writers.ContentSecurityPolicyHeaderWriter;

ContentSecurityPolicyHeaderWriter cspWriter =
    new ContentSecurityPolicyHeaderWriter(InlineContentHashes.policy());

http.headers(headers -> headers.addHeaderWriter(cspWriter));
~~~

This is an **alternative** to the DSL in the previous example within the same chain. Do not register both just to produce the same CSP without a clear reason. If the server/proxy emits multiple enforcing CSPs simultaneously, the browser applies **all** of those policies; another policy can block the inline block even if its hash is valid in the policy you are looking at.

**Spring Security does not read templates to compute hashes automatically.** The values passed to `policyDirectives(...)` or the writer are application-supplied directives; the application must keep them synchronized with the actual HTML.

## 6. Spring Security Reactive/WebFlux

With WebFlux, the CSP configuration is similar, using `ServerHttpSecurity` and `SecurityWebFilterChain`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(InlineContentHashes.policy())
            )
        );
        return http.build();
    }
}
~~~

`InlineContentHashes` is a plain Java utility, so it can be reused across Servlet and Reactive. The meaning of `sha256-...` is also identical: **the browser** hashes the inline code and enforces CSP. If HTML is served from a CDN or separate-origin frontend server while the WebFlux backend returns only JSON, the CSP header must be placed on **the actual HTML responses** returned by the frontend server rather than only on API responses.

For reactive templates with static inline content, synchronization still means ensuring the final template renders the exact hashed code. You do not need per-request nonces merely to allow truly immutable inline content; that exact property makes hashes convenient for pages with cached HTML.

## 7. How Browsers Handle Script/Style Hashes and Granular Directives

In CSP, a hash only takes effect when placed in the directive matching the content type. The table below assumes a browser supporting CSP Level 3:

| Content | Priority Directive | Fallback if Priority Directive Is Absent |
|---|---|---|
| `<script>...</script>` | `script-src-elem` | `script-src` → `default-src` |
| `<script src="...">` | `script-src-elem` | `script-src` → `default-src` |
| `onclick`/`onerror` handler | `script-src-attr` | `script-src` → `default-src` |
| `<style>...</style>` | `style-src-elem` | `style-src` → `default-src` |
| External stylesheet | `style-src-elem` | `style-src` → `default-src` |
| `style="..."` | `style-src-attr` | `style-src` → `default-src` |

### Pitfall 1: Hash Is in script-src While script-src-elem Is Declared Separately

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self' 'sha256-SCRIPT_HASH_BASE64'; script-src-elem 'self'
~~~

In browsers supporting `script-src-elem`, `<script>...</script>` is checked against `script-src-elem 'self'`. Because that directive contains neither the hash nor another inline allowance, the inline script can **still be blocked**, even though the hash exists in `script-src`.

If granular directives are needed, put the hash into the exact allowlist controlling it:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; script-src-elem 'self' 'sha256-SCRIPT_HASH_BASE64'; script-src-attr 'none'
~~~

For `<style>...</style>`, the same rule applies when `style-src-elem` is present: the style block's hash must reside in the directive actually governing style elements. In this learning module, the production examples in Sections 5 and 6 keep policies simple with `script-src`/`style-src` without declaring specialized `-elem` directives.

### Pitfall 2: A Script Block Hash Does Not Automatically Allow onclick

~~~html
<script>saveDraft();</script>
<button onclick="saveDraft()">Save</button>
~~~

The two JavaScript strings look similar, yet one is a script element and the other is an event handler inside an HTML attribute. A hash placed in `script-src` for a script element **does not automatically** authorize an event handler.

With CSP Level 3, `'unsafe-hashes'` combined with a hash exists for certain inline attribute contents:

~~~http
Content-Security-Policy: script-src 'self'; script-src-attr 'unsafe-hashes' 'sha256-HANDLER_HASH_BASE64'
~~~

This is a **syntax illustration**. `HANDLER_HASH_BASE64` must be the real digest of the handler's content. This mechanism authorizes that exact handler string anywhere it appears and has browser-support limitations; therefore **prefer moving handlers to `addEventListener(...)` in a trusted JavaScript file**.

Similarly, a `<style>` block's hash does not automatically authorize a `style="..."` attribute. `'unsafe-hashes'` can be used with the appropriate directive for style attributes in supporting environments, though CSS classes should still be preferred over inline style attributes.

## 8. Do Not Confuse CSP Hash, Nonce, and Subresource Integrity

These three concepts often appear together, yet protect in different ways.

| Technique | Where Used | Primary Purpose |
|---|---|---|
| **CSP hash** | In `script-src`/`style-src` and matching granular directives | Authorizes inline content with an exact digest; useful when content is stable |
| **CSP nonce** | CSP header and `nonce` attribute on trusted script/style tags | Authorizes tags with an unpredictable nonce generated fresh per response |
| **Subresource Integrity (SRI)** | `integrity` attribute on elements loading external resources | Verifies downloaded resource bytes match the declared digest |

Example SRI for an external script file:

~~~html
<script
  src="https://static.example.net/app.js"
  integrity="sha384-BASE64_DIGEST_OF_FILE"
  crossorigin="anonymous"></script>
~~~

`BASE64_DIGEST_OF_FILE` is only a placeholder. SRI verifies *bytes of a downloaded resource*, whereas inline CSP hashes in previous examples verify *content inside script/style tags*. They can be used together, but do not replace each other.

For external script/style resources, CSP has specific interaction rules with hashes and SRI/`integrity` in supporting browsers; do not assume merely adding a file's hash to `script-src` automatically authorizes an external URL the way it does for inline content. This lesson primarily uses CSP hashes for **static inline content**, while external resources require proper source lists and SRI.

### When to Choose Hash, Nonce, or External File?

| Scenario | Usually Suitable Choice | Reason |
|---|---|---|
| JS/CSS can be moved to same-origin files | External file + tight source list | Easy to cache, test, update, and inventory |
| 1–2 line inline script, immutable across responses | CSP hash | No need to issue a fresh value per response |
| Immutable inline style block | CSP hash | Digest stays fixed across loads |
| Inline script that truly must vary per response | Per-response nonce + context-aware data escaping | Avoids constantly updating hashes |
| Script loaded from CDN | Appropriate source list, consider SRI | Separates loading origin and file integrity |
| Inline event handlers in legacy HTML | Move to JS file, use `addEventListener` | Avoids relaxing rules via `'unsafe-hashes'` |

Hashes cannot protect if an application deliberately hashes injected content. Nonces cannot protect if an attacker controls a script that already received a nonce. Both are defense layers supporting **preventing unauthorized code execution**, not replacements for safe HTML handling architecture.

## 9. Lifecycle of a Hash in Templates and Build Pipelines

For **static** inline content, hashes do not need per-response generation like nonces. However, that content can change when code is built, formatted, or deployed:

~~~mermaid
flowchart LR
    A[Trusted JS/CSS snippet in source] --> B[Build or render template]
    B --> C[Final HTML sent to browser]
    A --> D[Compute CSP hash]
    D --> E[Attach digest to CSP header]
    C --> F{Do inline content and hash match?}
    E --> F
    F -- Yes --> G[Inline code works under CSP]
    F -- No --> H[Browser blocks; DevTools reports violation]
~~~

If step B transforms the content (minifying, adding whitespace, interpolating template variables, changing line endings), path A → D can produce a digest **different** from path B → C. How to control it:

1. Pick a single **source of truth** for inline code content, such as a shared constant string or the final HTML artifact.
2. Compute the hash from the exact code **after any transformations that alter content**, not from a draft differing from the output.
3. Whenever inline content changes, update the digest and CSP **in the same release**.
4. Add an integration test comparing the final HTML against the hash in the response header.
5. When deploying behind a reverse proxy/CDN, confirm no layer adds or alters CSP without staying synchronized with HTML content.

**Types of changes that easily break hash alignment:**

| Change | Consequence |
|---|---|
| Adding newlines/indentation inside `<script>` | Changes the content to hash |
| Changing quotes, semicolons, comments, or spaces | New hash differs even if JavaScript behavior is unchanged |
| Moving script from static template to template with variables | Content may vary across renders |
| CDN minifies HTML or injects scripts | HTML parsed by the browser differs from hashed source |
| CSP config cached longer than HTML version | New script/style can be blocked by stale policy |
| Multiple enforcing CSP headers exist | Code must satisfy all policies, not only the one containing the hash |

In systems with static HTML caching, CSP hashes are often **more cache-friendly than nonces**, because the policy remains unchanged as long as the inline code stays untouched. Still, never leave an old hash behind after inline content changes.

## 10. Server-Side Testing: Does the Hash Match Rendered HTML?

A test checking only that the header contains `sha256-` is not enough. You must verify that the hash in the header was computed from the actual inline content.

### 10.1. Testing the Java Helper

JUnit 5 example:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class InlineContentHashesTest {

    @Test
    void producesSha256SourcesForTrustedInlineCode() {
        String scriptSource =
            InlineContentHashes.sha256Source(InlineContentHashes.INLINE_SCRIPT);
        String styleSource =
            InlineContentHashes.sha256Source(InlineContentHashes.INLINE_STYLE);

        assertTrue(scriptSource.matches("'sha256-[A-Za-z0-9+/]+={0,2}'"));
        assertTrue(styleSource.matches("'sha256-[A-Za-z0-9+/]+={0,2}'"));

        String policy = InlineContentHashes.policy();
        assertTrue(policy.contains("script-src 'self' " + scriptSource));
        assertTrue(policy.contains("style-src 'self' " + styleSource));
    }
}
~~~

The test above checks formatting and source expression assembly. It **does not** prove the template code stayed identical because the test has not read the rendered HTML.

### 10.2. Servlet Integration Test with MockMvc

Assuming the application has the `/hash-demo` HTML route using the template from Section 5 and Spring Security filters are enabled in the test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CspHashResponseTest {

    @Autowired
    MockMvc mvc;

    @Test
    void htmlAndCspHeaderUseTheSameTrustedInlineContent() throws Exception {
        MvcResult result = mvc.perform(get("/hash-demo"))
            .andExpect(status().isOk())
            .andReturn();

        String policy = result.getResponse()
            .getHeader("Content-Security-Policy");
        String html = result.getResponse().getContentAsString();
        assertNotNull(policy);

        assertTrue(policy.contains(InlineContentHashes.sha256Source(
            InlineContentHashes.INLINE_SCRIPT)));
        assertTrue(policy.contains(InlineContentHashes.sha256Source(
            InlineContentHashes.INLINE_STYLE)));

        assertTrue(html.contains(
            "<script>" + InlineContentHashes.INLINE_SCRIPT + "</script>"));
        assertTrue(html.contains(
            "<style>" + InlineContentHashes.INLINE_STYLE + "</style>"));
    }
}
~~~

This test fits **that exact sample HTML template**: it checks that both blocks render verbatim and the policy contains hashes from the same constants. In a project with formatters or code-transforming templates, you can extract the content between tags in rendered HTML and re-hash it rather than only checking exact sample strings.

If the actual route requires login, configure an appropriate mock user or authentication in the test; HTTP 302/401/403 from authorization does not prove whether the CSP hash is right or wrong.

### 10.3. Checking Responses on WebFlux

With a WebFlux application serving HTML at `/hash-demo`:

~~~java
import static org.junit.jupiter.api.Assertions.*;

var result = webTestClient.get()
    .uri("/hash-demo")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class)
    .returnResult();

String policy = result.getResponseHeaders()
    .getFirst("Content-Security-Policy");
String html = result.getResponseBody();

assertNotNull(policy);
assertNotNull(html);
assertTrue(policy.contains(InlineContentHashes.sha256Source(
    InlineContentHashes.INLINE_SCRIPT)));
assertTrue(html.contains(
    "<script>" + InlineContentHashes.INLINE_SCRIPT + "</script>"));
~~~

Server tests verify **response content**. They do not replace browser compatibility and CSP behavior testing.

## 11. Browser Testing: Matching Hash, Mismatched Hash, Injected Script

In a demo environment you manage:

1. Serve the HTML containing the two inline blocks from Section 5 and the CSP header with each block's actual hash. In Network → Response Headers, confirm `script-src` and `style-src` contain the appropriate source expressions.
2. Load the page; verify `window.appReady` is initialized and `.notice` CSS applies properly.
3. Add just a single space or newline inside the template's script block **without changing the hash in the header**. After re-rendering, the browser must reject the script block under the active enforcing CSP.
4. Update the digest to match the new content, reload the page, and confirm the legitimate script works.
5. Inject another script without an allowed hash in the test environment. Watch Console to see which directive rejects that content.
6. Test `onclick="..."` and `style="..."` to confirm script/style block hashes do not automatically authorize these attributes.
7. Temporarily add a stricter enforcing CSP header in the test environment to observe multiple policies taking effect together; remove the overlapping config afterward.

**Distinguishing enforcement from Report-Only:** the `Content-Security-Policy` header blocks violating behavior; `Content-Security-Policy-Report-Only` only records violations against that policy. You can test a candidate hash policy with Report-Only before enabling enforcement on a live frontend. A script allowed by another enforcing policy can still trigger a violation report under Report-Only, and vice versa.

Browsers sometimes print a suggested hash in the `Refused to execute inline script` message. Treat that as a **technical hint** and only add a hash to the allowlist after verifying the script/style is genuinely trusted by the application. Never blindly allowlist every hash that appears in reports.

## 12. Diagnosing Common Conflicts

| Symptom | Cause to Check | Resolution |
|---|---|---|
| Legitimate inline script blocked despite having a hash | Digest computed from string differing from rendered HTML | Compare script bytes/content; check newlines, indentation, build, template |
| Inline CSS fails to work | `style` hash differs from actual content or sits in wrong directive | Hash the exact style block and place it in the proper `style-src`/`style-src-elem` |
| Browser reports invalid hash | Used hex, wrong Base64, or missing `'sha256-...'` syntax | Compute binary digest, Base64-encode, and wrap in single quotes |
| Script has hash in `script-src` yet still blocked | `script-src-elem` is configured separately | Put the hash in the directive governing script elements |
| `onclick` blocked even though script block is allowed | Hash for script element does not automatically open event handlers | Use `addEventListener` inside trusted JS |
| Works locally, fails in production | Minifier, CDN, template formatter, or actual response differs | Inspect final HTML; synchronize CSP with the build version |
| Code valid in one CSP yet blocked | Multiple enforcing CSPs from app/proxy/CDN exist | Inspect all response headers and check every policy |
| Script changes per request, hash unstable | Inline content holds dynamic data | Separate data from script or use per-response nonce with context-aware escaping |
| Script runs despite Report-Only reporting violation | Report-Only does not block | Evaluate policy and promote to enforcement when ready |
| Hash of external JS file fails to allow script load | Confused inline block hash with external file/SRI mechanics | Check `script-src`, URL, SRI, and `integrity` attributes per case |
| CSP emitted on API, missing on HTML page | Frontend served by another origin | Place CSP on HTML responses, not only JSON responses |

When diagnosing, prioritize checking **the final headers and HTML in the browser**. If the server returns a redirect to login, inspect the target page's HTML response. If multiple `SecurityFilterChain` beans exist, check which chain serves the document. Also distinguish CSP errors from CORS, CSRF, TLS, HTTP 404/500, and non-CSP JavaScript bugs.

### Security Decisions Not to Overlook

- Do not replace a hash with `'unsafe-inline'` just to clear an error, as many inline payloads could also become permitted.
- Do not generate a hash for code built from unescaped/unsanitized user data; doing so authorizes potentially injected content.
- Do not assume a hash authorizes only one location in HTML. Permission is determined by matching content and directive context.
- Do not assume every same-origin script is safe; when allowing `'self'`, the application must still control which files can be served from that origin.
- Do not let the CSP header get replaced by an outdated policy while the frontend has already deployed new inline code.
- Do not use CSP to replace other HTTP defenses: CSRF tokens, CORS, HSTS, secure cookies/sessions, HTTP firewall, and output encoding each serve their own role.

## 13. Capstone Practice Exercise

**Context:** A Spring Boot page renders HTML with Thymeleaf and has one UI-initialization script plus one static CSS block. The team wants to keep them working without allowing arbitrary inline JavaScript to run.

1. Place the single-line script `window.appReady = true;` and style `.notice{color:#b00020}` in the template exactly as in Section 5.
2. Use OpenSSL or Java `MessageDigest` to compute the Base64 SHA-256 of **the content inside the tags**, excluding the HTML tags themselves.
3. Build a CSP containing `script-src 'self' 'sha256-...'` and `style-src 'self' 'sha256-...'`, plus `object-src 'none'`, `base-uri 'self'`, and other directives needed by the application.
4. Configure the policy in Spring Security Servlet, and read the header from HTML requests via MockMvc and the browser.
5. Change one character in the script without updating the hash to reproduce a CSP violation; then fix the digest.
6. Test an inline `onclick` event handler, explain why the script block hash does not authorize the handler, and refactor to `addEventListener`.
7. Write the equivalent configuration using `ServerHttpSecurity` for WebFlux and compare the actual received HTTP headers.
8. Test enabling Report-Only when changing a deployed policy, triaging legitimate violations before enabling enforcement.
9. Change the template to an inline script whose content varies per request and explain why a static hash no longer fits; propose per-response nonces or moving code to files.

**Self-assessment questions:**

1. Why must the hash computed from `<script>window.appReady = true;</script>` exclude the opening/closing tags?
2. Can a hex-encoded SHA-256 digest be placed as-is into CSP's `'sha256-...'`?
3. How will a script line with identical behavior but different newlines/indentation be handled?
4. Why does a hash for `<script>` not automatically authorize `onclick` or `javascript:` URLs?
5. When `script-src-elem` is present, does a hash placed in `script-src` always authorize inline scripts?
6. What is the main difference between CSP hashes, nonces, and SRI?
7. Why should you never compute a hash over a script containing freshly submitted user input and immediately put it in the CSP header?
8. If HTML is served from a CDN and APIs from Spring Security, where must the document's CSP be emitted?
9. When fixing a build issue that causes a hash mismatch, why is adding `'unsafe-inline'` not a good choice?

## 14. Key Takeaways

**CSP hashes suit inline scripts and styles with static content vetted as trusted.** The server declares Base64 digests in the appropriate directive; the browser compares them against the document's exact inline content. Even a whitespace or code change can break digest matching. Hashes **are not secrets**, are not bound to a single DOM position, and do not fix HTML injection bugs.

In Spring Security Servlet or WebFlux, the application must manage the directive string and ensure hashes match the final served HTML. Prefer moving JS/CSS to external files when practical; use hashes for immutable inline snippets, nonces for snippets requiring per-response authorization, and test both server and browser. CSP is one risk-mitigation layer alongside safe HTML handling, CSRF, CORS, HSTS, HTTP firewall, and session protection.
