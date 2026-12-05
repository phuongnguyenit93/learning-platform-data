# Login Cookies and How to Evaluate CSRF for JSON APIs

## Lesson Objectives

In a Spring Security application, an API that returns and accepts JSON can still be vulnerable to **Cross-Site Request Forgery (CSRF)** if the browser automatically attaches login credentials to requests. This lesson focuses on identifying risks when an SPA calls an API using session cookies, contrasting that with APIs using Bearer tokens, designing defenses, and testing across both **Spring MVC (Servlet)** and **Spring WebFlux (Reactive)**.

After this lesson, you will be able to:

- Explain why using JSON, REST, or CORS does not automatically eliminate CSRF.
- Distinguish between **origin**, **site**, **SameSite** cookies, the **credentials** mechanism, and the impact of each factor.
- Evaluate whether a state-changing endpoint can be triggered by a malicious website.
- Configure CSRF tokens for an SPA using session cookies, choose between delivering tokens via JSON or cookies, and handle cross-origin scenarios.
- Write tests for requests with missing, invalid, and valid CSRF tokens, and diagnose 403 errors in real-world environments.

## 1. CSRF Depends on How Credentials Are Sent

CSRF is a situation where an attacker causes **a victim's logged-in browser** to send an unintended request to a target system. The key point is that the browser can automatically attach credentials, such as a session cookie, making the request valid in terms of authentication.

Suppose a user has logged into **https://api.example.com** and has a session cookie:

~~~http
Cookie: JSESSIONID=abc123
~~~

If the API updates account information based on that session, an unintended request can still be processed as the user's action:

~~~http
POST /api/account/email HTTP/1.1
Host: api.example.com
Cookie: JSESSIONID=abc123
Content-Type: application/json

{"email":"new@example.com"}
~~~

Here, **the cookie proves the browser holds a session**; it does not prove the user intentionally performed the operation. A CSRF token is an additional signal that helps the server distinguish legitimate requests initiated by its own application from requests relying solely on automatically sent cookies.

| API Authentication Type | Does the browser automatically send credentials? | CSRF Assessment Direction |
| --- | --- | --- |
| Session cookie, e.g., **JSESSIONID** | Yes, when cookie rules and credentials mode allow | Must evaluate CSRF for state-changing operations. |
| JWT stored in a cookie and the server authenticates from the cookie | Yes | For CSRF, the risk is similar to a session cookie; JWT does not solve the problem on its own. |
| **Authorization: Bearer ...** explicitly added by JavaScript, and the server only accepts this header | Typically not automatically added from another website | Traditional CSRF is usually not the primary threat; must still prevent XSS, token leakage, and improper authorization. |
| HTTP Basic cached by the browser or browser-managed automatic authentication | Possibly yes | Must evaluate automatic credential submission similarly to cookies. |
| Mobile/server-to-server using Bearer tokens, without browser session cookies | No in the standard browser model | Focus on authentication, authorization, rate limiting, and token protection. |

**Decision rule:** Do not ask "is this a JSON API?" first. Ask "**can another site cause the browser to send an authenticated request without the user's consent?**".

## 2. Why Are JSON and CORS Not Enough to Conclude Safety?

### 2.1. Browsers Can Send Requests Even Without Reading the Response

The **Same-Origin Policy** restricts JavaScript on one origin from reading data from another origin. However, CSRF usually **does not need to read the response**: the goal is to trigger an action such as changing an email, placing an order, or updating a configuration.

**CORS** governs whether the browser allows JavaScript to make and read cross-origin requests. For requests requiring a preflight, CORS can also block the actual request. However, CORS does not replace verifying the intentionality of an action:

- HTML forms can issue **GET/POST** requests with simple content types without a preflight.
- Requests with **Content-Type: application/json** from cross-origin JavaScript normally require a preflight; a CORS configuration that rejects preflight reduces exploitability via this path.
- If the API also accepts **application/x-www-form-urlencoded**, **multipart/form-data**, or **text/plain**, or parses JSON from an unintended content type, an attacker can exploit a path that requires no preflight.
- CORS allowing credentials from untrusted origins, loose Origin checks, or arbitrary origin reflection can all increase risk.
- A state-changing **GET** endpoint is a dangerous design flaw; a SameSite=Lax cookie can still accompany certain top-level GET navigations.

The following example can only cause a state change if the API **actually accepts** a **text/plain** body and the browser sends the cookie under current policies:

~~~javascript
// Illustrates an attack scenario for assessing an application you are authorized to test.
fetch("https://api.example.com/api/preferences", {
  method: "POST",
  mode: "no-cors",
  credentials: "include",
  headers: { "Content-Type": "text/plain" },
  body: JSON.stringify({ emailNotifications: false })
});
~~~

This snippet cannot forge a valid CSRF header simply by knowing the API URL. If the API rejects **text/plain** and only accepts **application/json**, this delivery path will be incompatible. That is a useful mitigation layer, but you still need to verify cookie configuration, CORS, other endpoints, and how the server validates tokens.

### 2.2. Distinguishing Origin from Site

An **Origin** consists of the tuple **scheme + host + port**. A **Site** in modern SameSite policy is defined by the scheme and registrable domain; port does not determine the site.

| Calling Page | Target API | Relationship | Meaning |
| --- | --- | --- | --- |
| https://app.example.com | https://app.example.com | Same origin | Fetch defaults to sending cookies under **same-origin** mode. |
| https://app.example.com | https://api.example.com | Cross-origin, usually same-site | JavaScript requires CORS and usually **credentials: "include"**; **SameSite=Lax** cookies can still be sent because it is same-site. |
| https://evil.example.com | https://api.example.com | Cross-origin but same-site | **SameSite** does not prevent every scenario; the trustworthiness of subdomains must be assessed. |
| https://untrusted.test | https://api.example.com | Cross-site | **Lax/Strict** cookies can block many requests, though not every navigation type or usage model. |

Therefore, a system with multiple subdomains must evaluate **third-party-controlled subdomains**, compromised subdomains, and scenarios where the web app and API are placed on different origins. Even when a request is same-site, JavaScript between two subdomains is still bound by origin and CORS rules.

### 2.3. SameSite and Cookie Attributes Assist, Not Replace, CSRF Tokens

| Attribute | Effect | Limitations to Remember |
| --- | --- | --- |
| **HttpOnly** | Prevents JavaScript from reading the cookie via **document.cookie** | The browser still automatically sends the cookie on matching requests; does not directly stop CSRF. |
| **Secure** | Only sends the cookie over secure connections, with some browser/localhost exceptions | Does not guarantee the request originated from a legitimate UI. |
| **SameSite=Strict** | Restricts cookies in cross-site contexts | Can break navigation flows, federated logins, and integrations. |
| **SameSite=Lax** | Restricts many unsafe cross-site requests | Has top-level navigation cases with safe methods; does not block requests from different origins on the same site. |
| **SameSite=None; Secure** | Allows cookies in cross-site contexts when permitted by the browser | Expands the CSRF surface and can be affected by third-party cookie blocking policies. |
| **Domain/Path** | Controls cookie scope | Cookies shared across multiple subdomains can introduce extra risk if any subdomain is less trusted. |

In session-based applications, authentication cookies should be configured with **HttpOnly**, **Secure** over HTTPS, and a **SameSite** value appropriate for the usage flow. Do not make the **JSESSIONID** cookie JavaScript-readable just to handle CSRF; the CSRF token and the login cookie serve different roles.

## 3. CSRF Assessment Workflow for Each JSON API Endpoint

Go through the following questions in order; a sound conclusion must be based on actual browser and server behavior:

1. **Where do the credentials come from?** Inspect authenticated requests in DevTools/Network: **Cookie**, **Authorization**, HTTP Basic, or a combination? If the server accepts cookies as a fallback authentication mechanism, evaluate the cookie path even if the SPA primarily sends a Bearer token.
2. **Can the browser send credentials in an attack context?** Check scheme, domain, path, SameSite, HTTP method, same-site/cross-site status, and the **credentials** setting of Fetch/Axios. Verify actual requests rather than guessing from domain names.
3. **Does the endpoint have side effects?** List **POST/PUT/PATCH/DELETE**, login/logout, uploads, configuration changes, and any **GET** that accidentally mutates data. Do not treat idempotent as exempt from CSRF: PUT and DELETE still have side effects.
4. **What request types does the server accept?** Check **Content-Type** constraints, parsers, form endpoints, **text/plain**, HTTP method overrides, and CORS/preflight behavior. Do not assume a "JSON" endpoint only accepts JSON just because the API documentation says so.
5. **How does the server verify intentionality?** Check whether the CSRF token is bound to the session or protected against forgery; whether the token header is enforced on dangerous operations; and whether token issuance uses the right session.
6. **Are auxiliary defenses accurate?** Review **Origin/Referer** checks, Fetch Metadata (**Sec-Fetch-Site**), SameSite, CORS allowlists, cookie domain scoping, and HTTPS. These are supplementary defense layers and should not replace tokens by default.
7. **Test missing, invalid, and valid requests.** Record the status codes and whether data actually changes; repeat after fresh login, logout, session expiration, and from a cross-origin subdomain.

### Practical Decision Matrix

| Scenario | Action Conclusion |
| --- | --- |
| SPA logs in with session cookie; JSON POST updates data | **Enable CSRF protection** for unsafe methods, passing the token via a header. |
| API only uses Bearer token in a header, backend does not accept cookies for auth | May **not need CSRF** for this completely stateless chain; must verify assumptions and protect tokens. |
| API uses cookies but only accepts JSON with strict CORS | Lower risk of classic cross-site attacks; still keep CSRF to guard against misconfigurations, alternative entry points, and future changes. |
| SPA on a separate subdomain, API uses host-only cookies | Requires exact-origin CORS, **credentials: "include"**, and a token channel readable by the SPA; note that JS on another subdomain cannot read the API's host-only cookie. |
| Untrusted subdomain exists on the same site | Do not rely on SameSite as a trust boundary; keep CSRF tokens, narrow cookie scope, and manage subdomains. |

## 4. Servlet Configuration: JSON API Using Session Cookies

With **Spring Security Servlet**, CSRF is enabled by default in standard web configurations. Unsafe requests such as **POST/PUT/PATCH/DELETE** require a valid token; **GET/HEAD/OPTIONS/TRACE** requests do not require a CSRF token by default. This is a good starting point for SPA applications using session cookies.

### 4.1. Preferred Approach: Issuing the Token via a JSON Endpoint

This model keeps the authentication cookie **HttpOnly** and can use **HttpSessionCsrfTokenRepository** (the default Servlet repository). The SPA fetches the token via a GET in the same session, then sends the token in a header on state-changing requests.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll()
            )
            .build();
    }
}
~~~

The following endpoint retrieves the token attached to the request by Spring Security and calls **getToken()** to materialize the token if it is deferred:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfController {
    @GetMapping("/api/csrf")
    Map<String, String> csrf(HttpServletRequest request) {
        CsrfToken csrfToken =
            (CsrfToken) request.getAttribute(CsrfToken.class.getName());

        if (csrfToken == null) {
            throw new IllegalStateException("CSRF protection is unavailable");
        }

        return Map.of(
            "headerName", csrfToken.getHeaderName(),
            "token", csrfToken.getToken()
        );
    }
}
~~~

In modern Spring Security, the token value exposed through the request attribute may be **masked** to mitigate BREACH risks; send back the exact token provided by the endpoint. The corresponding Spring Security CSRF handler will validate the format properly. Do not slice, decode, or modify the token yourself.

On a same-origin SPA:

~~~javascript
async function createOrder(order) {
  // GET must use the same login session as the POST request below.
  const tokenResponse = await fetch("/api/csrf", {
    credentials: "same-origin"
  });
  if (!tokenResponse.ok) throw new Error("Cannot obtain CSRF token");

  const { headerName, token } = await tokenResponse.json();

  const response = await fetch("/api/orders", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [headerName]: token
    },
    body: JSON.stringify(order)
  });

  if (!response.ok) throw new Error("Order request failed: " + response.status);
  return response.json();
}
~~~

**Flow to remember:** browser sends session cookie → Spring Security issues a session-bound token → SPA reads the token from an allowed response → SPA sends the token in a header → server verifies **both authentication and CSRF** before executing the state change.

In a real application, refresh the token upon login/logout, session changes, CSRF errors caused by stale tokens, or when the application initializes a new session. Spring Security may clear the old token during authentication and logout; caching the token indefinitely in SPA memory will cause 403 errors after these state transitions. Never put session tokens in URLs or logs.

### 4.2. Alternative Option: XSRF-TOKEN Cookie for a Same-Origin SPA

Some SPAs prefer reading the token directly from the **XSRF-TOKEN** cookie and sending it back in the **X-XSRF-TOKEN** header. Spring Security Servlet supports **CookieCsrfTokenRepository**:

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;

// Replace the csrf(...) configuration in the example above:
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new CsrfTokenRequestAttributeHandler())
)
~~~

**withHttpOnlyFalse()** is only appropriate for the **CSRF token** cookie that JavaScript needs to read; the authentication cookie remains **HttpOnly=true**. **CsrfTokenRequestAttributeHandler** allows accepting the raw token from the cookie via the header. This illustrative configuration targets JSON APIs that do not embed tokens in HTML; if the application also renders HTML forms, consider an SPA handler that preserves masking/BREACH protection appropriate for your Spring Security version.

Make sure the SPA triggers token generation (for example by calling **GET /api/csrf** as shown above) because Spring Security uses deferred token loading; do not assume the cookie will appear before any operation accesses the token.

~~~javascript
function readCookie(name) {
  const prefix = encodeURIComponent(name) + "=";
  const entry = document.cookie.split("; ").find(part => part.startsWith(prefix));
  return entry ? decodeURIComponent(entry.slice(prefix.length)) : null;
}

async function updateProfile(profile) {
  const token = readCookie("XSRF-TOKEN");
  if (!token) throw new Error("CSRF cookie is missing");

  return fetch("/api/profile", {
    method: "PATCH",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-XSRF-TOKEN": token
    },
    body: JSON.stringify(profile)
  });
}
~~~

This is a **double-submit cookie** variant. When using it, consider cookie injection/overwriting risks from untrusted subdomains, **Domain/Path** restrictions, HTTPS, and choosing an appropriate repository. Never use JS readability of the CSRF token as a reason to make the session cookie JS-readable. XSS can bypass many CSRF defenses, so XSS must still be addressed independently.

## 5. Cross-Origin SPA: CORS, Credentials, and Cookie Scope

Suppose the SPA at **https://app.example.com** calls the API at **https://api.example.com**:

- The two addresses are **cross-origin**: Fetch's default **credentials: "same-origin"** will not send cookies when calling the API. The SPA typically must use **credentials: "include"**.
- The server must allow the exact origin of the SPA and allow credentials via CORS; preflight requests for requests carrying CSRF/JSON headers must be handled properly.
- The session cookie must be accepted by the browser according to **SameSite**, **Secure**, cookie policies, and same-site/cross-site context; a correct CORS configuration **cannot** force the browser to send a cookie that has been blocked.
- An **XSRF-TOKEN** cookie issued by **api.example.com** with host-only scope cannot be read via **document.cookie** on **app.example.com**. A clearer approach is usually to have the SPA call **GET /api/csrf** and receive the token in JSON over controlled CORS.

Example Servlet CORS configuration when there is a cross-origin SPA:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
    config.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
    config.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
~~~

Wire this configuration into Spring Security:

~~~java
// Add to the HttpSecurity configuration chain:
.cors(Customizer.withDefaults())
~~~

Do **not** arbitrarily reflect every **Origin** combined with allowing credentials. When authenticating with cookies, the client needs **credentials: "include"** on both the token fetch and the action request; the API only issues token data to trusted origins. If the application and API are truly **cross-site**, the cookie may require **SameSite=None; Secure** and remains subject to browser third-party cookie policies. In that case, evaluate the authentication architecture (such as BFF/same-site) rather than just loosening CORS.

Cross-origin client example:

~~~javascript
const API = "https://api.example.com";

const csrf = await fetch(API + "/api/csrf", {
  credentials: "include"
}).then(response => {
  if (!response.ok) throw new Error("CSRF fetch failed");
  return response.json();
});

await fetch(API + "/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    [csrf.headerName]: csrf.token
  },
  body: JSON.stringify({ sku: "P100", quantity: 1 })
});
~~~

## 6. WebFlux/Reactive: Keeping the Same Principles

With **Spring Security WebFlux**, the corresponding mechanism lives in **SecurityWebFilterChain** and usually stores tokens in **WebSession**. Reactive APIs using session cookies still need CSRF protection on state-changing methods.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
    return http
        .csrf(Customizer.withDefaults())
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().permitAll()
        )
        .build();
}
~~~

Tokens can be issued via a JSON endpoint by obtaining the **Mono<CsrfToken>** placed in **ServerWebExchange** by the CSRF filter:

~~~java
import java.util.Map;
import reactor.core.publisher.Mono;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

@RestController
class ReactiveCsrfController {
    @GetMapping("/api/csrf")
    Mono<Map<String, String>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> token =
            exchange.getAttribute(CsrfToken.class.getName());

        if (token == null) {
            return Mono.error(new IllegalStateException("CSRF protection is unavailable"));
        }

        return token.map(t -> Map.of(
            "headerName", t.getHeaderName(),
            "token", t.getToken()
        ));
    }
}
~~~

Subscribing to the **Mono** ensures the token is materialized before returning JSON. Depending on the Spring Security version, the default configuration may use masking and deferred loading; the SPA should use the token provided by the endpoint without assuming a token format. If switching to a cookie repository in WebFlux, the relevant class is **CookieServerCsrfTokenRepository**; configure and test the appropriate Reactive request handler instead of copying Servlet classes into WebFlux.

## 7. Testing CSRF: Look at Server Results and Data State

To evaluate properly, you must test **both rejected and valid requests**. Do not only check for headers or cookies; verify that dangerous operations do not execute when the token is missing.

### 7.1. Spring MVC with MockMvc

The following test assumes a **POST /api/orders** endpoint with an authenticated user:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderCsrfTests {
    @Autowired MockMvc mockMvc;

    @Test
    void rejectsPostWithoutCsrf() throws Exception {
        mockMvc.perform(post("/api/orders")
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void acceptsPostWithCsrf() throws Exception {
        mockMvc.perform(post("/api/orders")
                .with(user("alice"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

**spring-security-test** provides **csrf()** and **user()**; ensure the corresponding test dependency is added. When an endpoint has different business rules, adjust the expected success status. Add tests with an invalid token (**csrf().useInvalidToken()**) and verify that data remains unchanged. These tests validate the Spring Security filter; also include integration tests using actual cookies, login, and token issuance flows to catch bugs after session rotation or CORS.

### 7.2. Spring WebFlux with WebTestClient

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// webTestClient configured with Spring Security:
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice")).mutateWith(csrf())
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

The Reactive snippets above are illustrative test bodies; in real tests, configure **WebTestClient**, the controller/handler, and import **Map**. Relying solely on mock-based tests without browser testing can still miss SameSite cookie issues, CORS misconfigurations, and origin restrictions.

### 7.3. Browser Test Scenarios to Include

| Case | Expected Result |
| --- | --- |
| POST/PATCH/DELETE with login cookie but **no CSRF token** | Rejected, typically **403**, no data changes. |
| Invalid token or stale token from another session | Rejected, no data changes. |
| Valid session cookie and valid token from the same session | Passes CSRF check; final outcome depends on permissions and input data. |
| Valid token but unauthenticated/insufficient permissions | Still blocked by authentication/authorization; CSRF token does not grant permissions. |
| Cross-origin page attempts to send **application/json** with a custom header | Preflight is rejected if the origin is not in the CORS allowlist. |
| Cross-origin page attempts to send a form or **text/plain** | Action must not execute; API should reject out-of-contract content types and validate tokens. |
| Re-login or logout then reuse old token | Old token is no longer considered valid per token/session lifecycle; SPA has a way to fetch a new token. |
| SPA on an allowed subdomain sends cookies and fetches JSON token | Token header, cookies, and CORS work properly for the trusted origin. |

When reproducing attacks, use an environment you are authorized to test. Observe the **Network** tab to confirm whether the request actually reaches the server and includes cookies. A **CORS error in the console**, a **401** due to missing login, and a **403** due to missing CSRF have different root causes.

## 8. Diagnosing Common Deployment Conflicts

### “The API already requires JSON, why am I still getting 403?”

Spring Security validates CSRF before the controller processes the body; a POST with valid JSON is still missing a token if the SPA does not send the header. Check **X-CSRF-TOKEN** or **X-XSRF-TOKEN**, the repository in use, the actual header name, and the session that issued the token. Inspect filter logs to distinguish **MissingCsrfTokenException** from **InvalidCsrfTokenException** when appropriate logging is configured.

### “GET /api/csrf succeeds but the subsequent POST fails”

Check whether both requests use **the same session cookie**. For cross-origin SPAs, forgetting **credentials: "include"** is a common mistake. Also check for stale tokens after login/logout, cookies blocked by SameSite, headers stripped by proxies, and whether the application mishandles masked/raw token formats.

### “CORS is allowed, yet cookies are still not sent”

CORS and cookies are two separate decision layers. Check **credentials**, **Set-Cookie**, **Secure**, **SameSite**, Domain, Path, HTTPS, and third-party cookie policies. **Access-Control-Allow-Credentials: true** does not force the browser to bypass SameSite.

### “JS cannot read XSRF-TOKEN”

Check whether the cookie was issued, **HttpOnly**, Domain, Path, and the page's origin. On **app.example.com**, JS cannot read host-only cookies belonging to **api.example.com**; use an endpoint returning the token in JSON with proper CORS instead of widening the Domain arbitrarily.

### “I want to disable CSRF for all of /api/** because the API is REST”

This decision depends on the **authentication mechanism**, not the URL prefix. If **/api/** has endpoints authenticated via cookies, disabling CSRF opens up the ability to trigger actions using the victim's session. Only consider disabling CSRF in a dedicated **SecurityFilterChain** that is genuinely stateless, uses Bearer tokens, and does not accept cookies or browser-managed credentials; test the matcher ordering between chains.

### “We already have SameSite and Origin checks, do we still need tokens?”

SameSite blocks a subset of cross-site behavior; it does not effectively isolate origins on the same site. Checking **Origin**, **Referer**, or **Sec-Fetch-Site** can add a detection and rejection layer for suspicious requests, but you must account for missing headers, navigations, proxies, and legitimate clients. A session/request-bound CSRF token remains the primary defense for APIs using session cookies.

## 9. Design Principles to Maintain

1. **Keep CSRF protection** for JSON APIs when the browser automatically sends session cookies or equivalent credentials.
2. **Never use GET for state changes**; strictly validate HTTP methods and **Content-Type**.
3. **Configure login cookies with HttpOnly, Secure, and appropriate SameSite**; only let JS read a CSRF token cookie when the architecture truly requires it.
4. **Deliver tokens to the SPA over a trusted channel**, send the token in a header on dangerous requests, and re-fetch the token whenever the session or authentication state changes.
5. **Restrict CORS origins and credentials**, especially when the SPA and API are on different origins; verify both preflight and browser cookie policies.
6. **Distinguish Servlet and Reactive**: use **SecurityFilterChain/CsrfToken** and **SecurityWebFilterChain/Mono<CsrfToken>** respectively, with the proper repository and request handler for each stack.
7. **Test missing, invalid, and valid tokens**, verify data remains unchanged when blocked, and run end-to-end login and real-browser tests.

When evaluating CSRF, the **credential source**, **browser's ability to auto-attach credentials**, **request types actually accepted by the backend**, and **mechanism for verifying intentionality** always matter more than labels like “REST”, “SPA”, or “JSON”.
