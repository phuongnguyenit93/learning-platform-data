# CSP, Frame Protection, and Application Customizations

> **Chapter:** CORS and Security Headers  
> **Module:** SPRING_SECURITY_TESTING — verifying authentication, authorization, and real HTTP protection using spring-security-test on Servlet and Reactive applications.

## 1. Goal: Control Loaded Content and Where the Application May Be Embedded

A Spring application has a login page, a dashboard, and an API. If a malicious site can embed the dashboard inside an iframe and trick users into clicking buttons, the application faces clickjacking risk. If a page allows loading scripts from untrusted sources, attackers can exploit injection vulnerabilities to run code in the application's origin.

Two groups of response headers are commonly used to mitigate these risks:

- **Content Security Policy (CSP):** restricts the sources and types of resources the browser is allowed to load or execute, while also controlling who may embed the page.
- **Frame protection:** prevents other websites from embedding sensitive UIs using X-Frame-Options and/or CSP frame-ancestors.

Spring Security can emit these headers via security header writers. However, CSP must be tailored to each application's actual resources. An overly loose policy weakens protection; an overly strict policy can break scripts, styles, images, fonts, APIs, OAuth popups, or payment integrations.

In the **SPRING_SECURITY_TESTING** module, the goal is to verify that headers are actually emitted through the filter chain, values and directives match policy, error responses do not lose headers, and browsers enforce CSP/frame policies as intended.

After this lesson, you will be able to:

1. Explain the roles of CSP, X-Frame-Options, and frame-ancestors.
2. Distinguish frame-src from frame-ancestors.
3. Design a CSP for your application's scripts, styles, images, fonts, APIs, forms, and frames.
4. Customize policies per endpoint, CDN, nonce/hash, and Report-Only mode.
5. Test Servlet with MockMvc, Reactive with WebTestClient, and verify browser behavior with E2E.

## 2. How Does Content Security Policy Work?

CSP is a set of rules the browser applies to a document. The server sends the policy via a response header:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
~~~

The browser parses the policy and uses it to decide which resources may be loaded or executed. For example:

- The page only loads scripts from its own origin.
- The page only loads images from the application's origin and an approved CDN.
- Plugins/objects are disallowed.
- Pages from any origin are disallowed from embedding the current page.
- Forms may only submit to the specified origin.

CSP does not sanitize input data itself, does not replace output encoding, and does not make HTML injection safe. It is an additional defense-in-depth layer; applications still require proper template escaping, validation, and sanitization.

### 2.1. Key directives

| Directive | Controls | Example |
| --- | --- | --- |
| **default-src** | Default source for many resource types when no dedicated directive is set | default-src 'self' |
| **script-src** | Scripts loaded or executed | script-src 'self' |
| **style-src** | CSS and styles | style-src 'self' |
| **img-src** | Images | img-src 'self' https://images.example-cdn.test |
| **font-src** | Fonts | font-src 'self' https://fonts.example-cdn.test |
| **connect-src** | Fetch, XHR, WebSocket, EventSource, and similar connections | connect-src 'self' https://api.example.test wss://socket.example.test |
| **media-src** | Audio/video | media-src 'self' |
| **object-src** | Plugins and object/embed elements | object-src 'none' |
| **frame-src** | Sources the current page is allowed to load in an iframe | frame-src https://pay.example.test |
| **frame-ancestors** | Origins allowed to embed the current page | frame-ancestors 'self' https://portal.example.test |
| **base-uri** | Valid sources for the base element | base-uri 'self' |
| **form-action** | Form submission targets | form-action 'self' https://login.example.test |
| **upgrade-insecure-requests** | Instructs browsers to upgrade insecure resource URLs to HTTPS | upgrade-insecure-requests |

### 2.2. frame-src and frame-ancestors do not replace each other

The two directives control opposite directions:

- **frame-src** answers: from where may my page embed content?
- **frame-ancestors** answers: which pages may embed my page?

For example, an admin portal that needs to embed an external payment page:

~~~http
Content-Security-Policy: default-src 'self'; frame-src https://checkout.example-pay.test; frame-ancestors 'none'
~~~

The policy allows the admin page to load the payment iframe, while preventing other websites from embedding the admin page itself. These are two independent decisions.

### 2.3. Fallbacks and resource sources

**default-src 'self'** serves as a fallback for many resource types when no specific directive exists. When you add **script-src** or **img-src**, that specific directive governs that resource type; do not assume browsers always merge sources from default-src.

Common source expressions:

- **'self'**: current origin.
- **'none'**: allow no sources.
- **https:**: any HTTPS source; quite broad, avoid if you can allowlist explicit hosts.
- **https://cdn.example.test**: a specific host.
- **'nonce-...'**: scripts/styles whose nonce matches the response.
- **'sha256-...'**: inline content matching the declared hash.

Keywords like 'self', 'none', 'unsafe-inline', and 'unsafe-eval' must be enclosed in single quotes. Source hosts and schemes are not quoted.

## 3. X-Frame-Options and Clickjacking Protection

X-Frame-Options is an older response header that remains useful for browser compatibility. Two common values:

~~~http
X-Frame-Options: DENY
~~~

Prevents the page from being embedded in any frame.

~~~http
X-Frame-Options: SAMEORIGIN
~~~

Allows framing only from the same origin.

**ALLOW-FROM** is deprecated and not consistently supported by modern browsers. When you need to allow a specific set of parent origins, use CSP frame-ancestors.

### 3.1. frame-ancestors is a finer-grained policy

For example, allowing only the same-origin portal and one trusted partner portal to embed:

~~~http
Content-Security-Policy: frame-ancestors 'self' https://partner.example.test
~~~

Only ancestors matching the policy may embed the document. Browsers inspect the entire ancestor chain; if any ancestor is disallowed, the document is blocked in the frame.

**frame-ancestors** must be sent via an HTTP response header; this directive has no effect inside a meta tag. X-Frame-Options and CSP frame-ancestors should be designed consistently. Modern browsers supporting CSP generally prioritize frame-ancestors, though X-Frame-Options can still affect older browsers.

### 3.2. When the application needs to be embedded by an external origin

If an admin page must be embedded by https://portal.example.test, the policy may be:

~~~http
Content-Security-Policy: default-src 'self'; frame-ancestors 'self' https://portal.example.test
~~~

X-Frame-Options has no equivalent value to specify an arbitrary external origin. If the response simultaneously includes X-Frame-Options DENY or SAMEORIGIN, older browsers may refuse embedding even when CSP allows it. Decide which browsers to support and configure the frame header appropriately for that endpoint. Do not disable frame protection across the entire application just to serve one embeddable page.

## 4. Designing CSP Around Actual Application Needs

A secure CSP does not always consist solely of default-src 'self'. Inventory the resources the page actually uses.

For example, an SPA has:

- Scripts and styles from the application's origin.
- Images from a CDN.
- Fonts from an approved font host.
- API and WebSocket calls to the backend.
- A payment iframe from a provider.
- A login form submitting to an identity provider.

Illustrative policy:

~~~http
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self' https://login.example.test; script-src 'self'; style-src 'self'; img-src 'self' https://images.example-cdn.test; font-src 'self' https://fonts.example-cdn.test; connect-src 'self' https://api.example.test wss://socket.example.test; frame-src https://checkout.example-pay.test
~~~

Do not copy this policy verbatim if your application uses inline scripts, a CSS framework, analytics, OAuth popups, or other resources. Inspect the browser Console and network requests to add the exact sources needed.

### 4.1. Avoid overly broad sources

The following configurations substantially weaken CSP:

- **script-src \*** allows scripts from far too many sources.
- **script-src 'unsafe-inline'** permits inline scripts without a nonce/hash.
- **script-src 'unsafe-eval'** permits mechanisms that evaluate strings as code.
- **default-src https:** permits every HTTPS host, not only trusted hosts.

If a legacy framework requires inline scripts/styles, evaluate nonces or hashes and upgrade the rendering approach. Never add unsafe-inline just to silence CSP warnings in the Console.

### 4.2. Nonces for inline scripts

A nonce is a random, unpredictable value generated fresh for each response. The server includes the nonce in CSP:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-r4nd0mPerResponseValue'
~~~

And attaches the same nonce to the authorized script:

~~~html
<script nonce="r4nd0mPerResponseValue">
  window.appConfig = { mode: "production" };
</script>
~~~

The nonce must match between the header and the script element in the same response, and must never be reused statically across multiple responses. If a nonce can be guessed or is reused over time, its protective benefit drops sharply.

With Spring MVC/Thymeleaf, one approach is generating a nonce before rendering the view, storing it in a request attribute, and using that same value in both the template and the CSP header writer. Ensure the nonce-generating filter runs before header writing/view rendering; never cache HTML containing a nonce in a way that serves an old nonce to another response.

Example of a secure nonce-generation flow:

~~~java
byte[] nonceBytes = new byte[32];
secureRandom.nextBytes(nonceBytes);
String nonce = Base64.getEncoder().encodeToString(nonceBytes);

request.setAttribute("cspNonce", nonce);
// Template reads cspNonce; CSP header writer uses the same nonce.
~~~

Use SecureRandom and Base64 with appropriate encoding. Do not log nonces or put them into data that can be cached and shared. The snippet above illustrates the data flow; the application must declare and inject SecureRandom, wire the request attribute into the template engine, and use a header writer reading the exact nonce for that request.

### 4.3. Hashes for static inline scripts

If an inline script never changes, you can use a SHA-256 hash of the script's exact content. The browser only executes inline blocks matching a declared hash. Any change in whitespace or content changes the hash; the build pipeline must update the hash whenever the source changes.

Nonces suit dynamic per-response content; hashes suit static, stable inline scripts. Both are far better than loosening unsafe-inline without control.

## 5. Report-Only for Safe CSP Rollout

CSP enforcement can break features if the policy does not yet reflect all resource sources. Before actively blocking, the application can emit:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; object-src 'none'; frame-ancestors 'none'
~~~

Browsers report violations without blocking resources under the Report-Only policy. This lets the team collect issues in staging or during a monitoring period before turning on enforcement.

Key distinctions:

- **Content-Security-Policy:** enforced policy; violating resources can be blocked.
- **Content-Security-Policy-Report-Only:** reporting-only policy; does not block under that policy.
- **report-uri** is the legacy mechanism; **report-to** uses the Reporting API and requires configuring the corresponding reporting endpoint.
- CSP reports can contain URLs, directives, and page information; the receiving endpoint must be protected against spam and avoid logging unnecessary sensitive data.

You can emit both an enforcement policy and a Report-Only policy simultaneously to observe a stricter candidate policy before enabling it. The two policies are evaluated independently; Report-Only never relaxes the enforcement policy.

## 6. Configuring CSP and Frame Protection in Spring Security Servlet

Example using Spring Security's DSL. This policy is intended for an application that does not need to be embedded in an iframe:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "base-uri 'self'; " +
                    "object-src 'none'; " +
                    "frame-ancestors 'none'; " +
                    "form-action 'self'; " +
                    "script-src 'self'; " +
                    "style-src 'self'"))
                .frameOptions(frame -> frame.deny()))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .build();
    }
}
~~~

Spring Security emits CSP and X-Frame-Options through header writers. The browser enforces the policy; server-side tests must confirm responses carry the right headers.

### 6.1. Configuring Report-Only

You can use Report-Only mode when rolling out an experimental policy:

~~~java
.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'")
        .reportOnly()))
~~~

Use Report-Only in an observation environment before switching to enforcement. When you need both an active policy and an experimental policy, intentionally configure two separate response headers; never replace an enforcement policy with Report-Only and assume content is still protected.

### 6.2. Customizing per endpoint

An application may have admin pages that forbid embedding alongside a widget page that a trusted portal must embed. Do not apply a single broad policy across the entire application if requirements differ by route.

You can organize multiple SecurityFilterChains with explicit matchers and clear ordering, or use a custom header writer/filter that chooses a policy per request. When using multiple chains, verify the first chain matching the request and confirm the policy is applied to the right paths. Do not place a catch-all chain ahead of a specialized chain.

Example desired policies:

| Endpoint | CSP frame-ancestors | Frame policy |
| --- | --- | --- |
| /admin/** | 'none' | DENY |
| /portal/widget/** | 'self' https://portal.example.test | Must evaluate X-Frame-Options compatibility |
| /public/** | Per content requirements | Choose appropriate minimal policy |

These are policy requirements; actual configuration may use separate chains or a custom writer. If external ancestors are permitted, do not emit conflicting X-Frame-Options on that endpoint for the browsers your application supports.

## 7. Configuring CSP and Frame Protection in Reactive

With WebFlux, configure via ServerHttpSecurity.headers(...):

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.XFrameOptionsServerHttpHeadersWriter;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; base-uri 'self'; " +
                    "object-src 'none'; frame-ancestors 'none'; " +
                    "form-action 'self'"))
                .frameOptions(frame -> frame
                    .mode(XFrameOptionsServerHttpHeadersWriter.Mode.DENY)))
            .authorizeExchange(auth -> auth
                .anyExchange().permitAll())
            .build();
    }
}
~~~

DSL APIs may vary across Spring Security versions. Use your project's dependency version as the reference when applying this. The testing principle stays the same: responses from the Reactive chain must include CSP/frame headers per policy, including when a request is rejected by authentication/authorization if the response traverses that chain.

## 8. Testing Servlet with MockMvc

### 8.1. Checking CSP and X-Frame-Options on success responses

Use @SpringBootTest and @AutoConfigureMockMvc so requests traverse the security filter chain:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CspHeaderTests {

    @Autowired
    MockMvc mvc;

    @Test
    void responseCoCspVaFrameProtection() throws Exception {
        mvc.perform(get("/public"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("default-src 'self'")))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("object-src 'none'")))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("frame-ancestors 'none'")))
            .andExpect(header().string(
                "X-Frame-Options", "DENY"));
    }
}
~~~

Replace /public with your application's real endpoint. Splitting assertions per directive makes failure messages clarify which policy directive is missing. Do not compare the entire string if directive ordering is not part of the contract.

### 8.2. Checking Report-Only separately from enforcement

~~~java
@Test
void responseCoCspReportOnlyTheoPolicy() throws Exception {
    mvc.perform(get("/csp-report-only"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Content-Security-Policy-Report-Only",
            containsString("object-src 'none'")));
}
~~~

This test only confirms the server emits the Report-Only header. It does not prove browsers sent reports or that the reporting endpoint works. If the application does not use Report-Only, you do not need a test for this header.

### 8.3. Security headers on error responses

~~~java
@Test
void unauthorizedResponseVanCoCspVaFrameProtection() throws Exception {
    mvc.perform(get("/admin/reports"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().exists("Content-Security-Policy"))
        .andExpect(header().string("X-Frame-Options", "DENY"));
}
~~~

The 401 expectation assumes the application has an entry point returning 401; form login may redirect. What needs verification is that protection headers still appear on responses produced by the security chain.

### 8.4. Checking an endpoint that permits a specific parent

If a widget allows a portal to embed it, verify that endpoint's exact policy:

~~~java
@Test
void widgetChoPhepPortalDuocChiDinh() throws Exception {
    mvc.perform(get("/portal/widget"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString(
                "frame-ancestors 'self' https://portal.example.test")));
}
~~~

If this endpoint does not allow external frames, check for 'none' or the corresponding policy. Do not check only for header existence; the value must reflect actual integration requirements.

## 9. Testing Reactive with WebTestClient

With WebFlux, use WebTestClient bound to the application context and Spring Security:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCspHeaderTests {

    @Autowired
    WebTestClient client;

    @Test
    void responseCoCspVaFrameProtection() {
        client.get().uri("/public")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueMatches(
                "Content-Security-Policy",
                ".*default-src 'self'.*")
            .expectHeader().valueMatches(
                "Content-Security-Policy",
                ".*frame-ancestors 'none'.*")
            .expectHeader().valueEquals(
                "X-Frame-Options", "DENY");
    }

    @Test
    void response401VanCoCsp() {
        client.get().uri("/admin/reports")
            .exchange()
            .expectStatus().isUnauthorized()
            .expectHeader().exists("Content-Security-Policy");
    }
}
~~~

These tests assume the Reactive application has the corresponding endpoints and entry point. If the test client is constructed manually, ensure it has SecurityWebFilterChain attached; tests binding only a controller do not prove security headers ran.

## 10. Verifying Browser Enforcement of CSP and Frame Policies

MockMvc/WebTestClient verify the server emits the headers; browser E2E verifies the browser enforces the policy. You can use Playwright to open a test page and observe behavior.

### 10.1. CSP blocks scripts outside the allowlist

The test page must attempt a script from a disallowed host. In the browser test, listen for the securitypolicyviolation event:

~~~typescript
import { test, expect } from "@playwright/test";

test("CSP blocks script outside allowlist", async ({ page }) => {
  await page.goto("https://app.example.test/csp-probe");

  const violation = await page.evaluate(() => {
    return new Promise(resolve => {
      document.addEventListener("securitypolicyviolation", event => {
        resolve({
          directive: event.violatedDirective,
          blockedURI: event.blockedURI
        });
      }, { once: true });

      const script = document.createElement("script");
      script.src = "https://untrusted.example.test/probe.js";
      document.head.appendChild(script);
    });
  });

  expect(violation.directive).toContain("script-src");
});
~~~

The probe page must return an enforced CSP whose script-src directive disallows the untrusted host. With Report-Only, the browser only reports the violation and may still load the script; tests must distinguish the two modes.

### 10.2. Page is blocked when embedded from a disallowed origin

An attacker test page can create an iframe pointing to the application:

~~~html
<iframe src="https://app.example.test/admin/reports"></iframe>
~~~

The browser test visits the attacker page, observes the frame/CSP error in the Console, or checks that the frame content cannot be loaded/read per policy. Do not rely solely on whether the iframe element exists: the browser still creates the iframe DOM node even when the inner navigation is blocked. Check violation events, navigation failures, or frame contents depending on the browser engine.

### 10.3. Allowed parents can still embed

If the application permits https://portal.example.test in frame-ancestors, include a positive test from that exact origin. Testing only negative cases could allow a policy that accidentally blocks all parents. Browser E2E must verify both allowed and disallowed parents.

## 11. CSP and Frame Policy According to Application Customizations

### 11.1. CDNs and external services

If a page uses CDNs, font providers, analytics, APIs, or WebSockets, add only the needed hosts to the corresponding directives. Do not add a host to default-src just because one resource type needs it; use specific directives like img-src, font-src, or connect-src.

### 11.2. SPAs and APIs

An SPA may load scripts from the frontend origin, call an API on another origin, and open a WebSocket. The frontend page's CSP needs connect-src for the API/WebSocket; the API's CORS is a separate policy letting browsers allow JavaScript to read responses. **CSP connect-src and CORS complement each other**, they do not replace each other.

### 11.3. OAuth popups and payments

Some login flows use popups, cross-origin windows, or provider iframes. Policies like frame-ancestors, frame-src, and COOP can affect these flows. Test login/payment in a real browser after header changes; response-header tests alone do not prove popups or redirects work.

### 11.4. Multiple CSP policies

If a response carries multiple CSP headers, the browser enforces all active enforcement policies; policies are not merged by taking the broadest sources. The effective result is the intersection of restrictions: a resource must satisfy every enforced policy. A proxy adding a second CSP can inadvertently prevent the page from loading.

Therefore, inspect the count and contents of CSP headers in the end-of-route response. If both a gateway and Spring manage CSP, designate one policy owner or define explicitly how they combine.

### 11.5. Multiple SecurityFilterChains

If admin pages and widgets need different policies, multiple chains can separate configuration cleanly. Check matcher ordering, avoid letting a broad chain capture requests before a specialized chain, and confirm endpoints belong to the right chain. For a route needing dynamic per-tenant or per-request policies, use a controlled custom writer instead of creating excessive chains.

## 12. Suggested Test Matrix

| ID | Scenario | Server test | Browser test |
| --- | --- | --- | --- |
| CSP-01 | Public page | CSP has mandatory directives | Legitimate resources load |
| CSP-02 | Script outside allowlist | Header excludes unknown host | Browser blocks script |
| CSP-03 | Report-Only | Report-Only header present, not confused with enforcement | Browser logs violation without blocking under that policy |
| CSP-04 | Nonce | Header has per-response nonce | Script with nonce runs; script without nonce is blocked |
| CSP-05 | CDN | Directive lists only approved CDN | Assets from CDN load |
| FRAME-01 | Admin page | frame-ancestors 'none', XFO DENY | External parent cannot embed |
| FRAME-02 | Partner widget | frame-ancestors includes specific parent | Allowed parent embeds successfully |
| FRAME-03 | Unknown parent | No unlisted origin allowed | Browser blocks embedding |
| CHAIN-01 | Admin and widget different policies | Headers match chain/path | Both flows work as required |
| PROXY-01 | Response via gateway | CSP not duplicated or wrongly overwritten | Browser receives final policy |

## 13. Common Errors and Troubleshooting

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Blank page after enabling CSP | Script/style/API/font blocked | Check Console and add specific needed sources |
| Inline script does not run | Missing nonce/hash or policy still blocks inline | Use nonce/hash; avoid enabling unsafe-inline |
| Payment iframe fails to load | frame-src does not permit provider | Add exact host to frame-src |
| Partner site cannot embed widget | frame-ancestors lacks parent or XFO conflicts | Check both CSP and X-Frame-Options |
| CSP Report-Only does not block script | This is expected Report-Only behavior | Switch to enforcement after evaluation |
| Multiple CSP headers | Spring and proxy both emit policies | Inspect end-of-route response and unify ownership |
| MockMvc passes yet browser fails | Headers right in app yet gateway/browser policy differs | Check Network, Console, and final response |
| Headers missing on 401/403 | Error response takes a different chain/handler | Check SecurityFilterChain and error path |
| Nonce cached or repeated | HTML/header wrongly cached or static nonce | Generate fresh nonce per response and adjust caching |
| Widget embeddable everywhere | frame-ancestors too broad or absent | Restrict to explicit parent origins |

## 14. Practice Exercise and Completion Criteria

An application has three pages:

- /admin/reports: must not be embedded in frames.
- /portal/widget: only portal https://portal.example.test may embed it.
- /app: loads scripts from the app origin, images from a CDN, and calls approved API/WebSocket endpoints.

Perform the following:

1. Design tailored CSP directives for script, style, image, font, connect, form, object, and frame based on actual resources.
2. Configure frame-ancestors 'none' and frame protection for the admin page.
3. Configure the widget to allow only the designated portal; handle X-Frame-Options consistently with target browsers.
4. Use Report-Only to observe the new policy before enforcing if the application loads many resources.
5. If inline scripts exist, choose nonces or hashes; never use static nonces and never cache HTML containing shared nonces.
6. Write MockMvc tests for CSP, X-Frame-Options, and error responses on Servlet; write WebTestClient equivalents for Reactive.
7. Write browser E2E tests confirming untrusted scripts are blocked, admin cannot be embedded, and widget can only be embedded by the allowed parent.
8. Inspect responses through the gateway to catch duplicate or overwritten CSP headers.

**Completion criteria:** you prove that CSP and frame policies are properly configured on responses, policies vary intentionally per endpoint, server tests verify headers through the filter chain, and browser E2E tests confirm enforcement.

**Key takeaway:** CSP is a browser-enforced policy, while MockMvc/WebTestClient verify the policy the server emits. X-Frame-Options and frame-ancestors protect in related but non-identical ways; design them alongside each page's actual embedding requirements and test both positive and negative cases.
