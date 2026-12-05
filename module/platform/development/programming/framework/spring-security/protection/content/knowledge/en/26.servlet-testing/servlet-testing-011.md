# Testing HTTP Redirects and HSTS for Secure Requests

## 1. Objectives and Scope

In the **Servlet Testing** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, requirements do not stop at verifying that a page opens over HTTPS: you must **prove** that the application redirects an HTTP request to HTTPS and emits the proper **HTTP Strict Transport Security (HSTS)** policy on HTTPS responses. This is a key link in Spring Security's HTTP and browser defenses, combining security header configuration, Servlet mechanics, reverse proxies, and deployment failure testing.

After this lesson, learners can:

1. Distinguish an **HTTP-to-HTTPS redirect** from the **HSTS header**.
2. Configure a `SecurityFilterChain` to require secure connections and an HSTS policy with clear max-age and scope.
3. Write **MockMvc** tests for status, `Location`, scheme, host, port, and the `Strict-Transport-Security` header.
4. Test edge cases: HTTP/HTTPS, multiple filter chains, external HTTPS behind a proxy with internal HTTP, redirect loops, and missing or overwritten HSTS.
5. Understand the limitations of MockMvc and supplement it with tests over real TLS connections and browsers.

> **Scope:** Spring Security **Servlet** (`Spring MVC`, `SecurityFilterChain`, `MockMvc`). WebFlux uses `SecurityWebFilterChain` and `WebTestClient`, which are outside the code examples here.

## 2. Redirects and HSTS Solve Two Different Problems

An **HTTP → HTTPS redirect** is the server's action on a request arriving over HTTP: returning a 3xx status code with a `Location` header containing the HTTPS URL so the client can issue the follow-up request over HTTPS. Redirects are necessary when a user or HTTP client accesses the site over HTTP on first visit before learning the domain's policy.

**HSTS** is the `Strict-Transport-Security` header accepted by browsers from a **response over a valid HTTPS connection**. The browser remembers the policy to use HTTPS for subsequent visits to that host for `max-age` seconds. HSTS does not replace the initial redirect mechanism unless the host already has an active HSTS policy cached or is on the browser's preload list.

| Criterion | HTTP → HTTPS redirect | HSTS |
|---|---|---|
| Where decision occurs | Spring Security or reverse proxy | Browser after receiving header over HTTPS |
| Indicator | HTTP 3xx and `Location: https://...` | `Strict-Transport-Security: max-age=...` |
| Effect | Redirects the current HTTP request | Proactively upgrades subsequent requests to HTTPS |
| First visit over HTTP | Can redirect, though the first request already traveled over HTTP | Not yet protected unless browser already learned policy or is preloaded |
| Scope | URL, route, or host per configuration | Host emitting the header, plus subdomains if `includeSubDomains` is enabled |
| Testing | Status and `Location` | Header on HTTPS request, then browser behavior |

Expected example when accessing the hypothetical domain `app.example.test`:

~~~http
GET /public/ping HTTP/1.1
Host: app.example.test

HTTP/1.1 302 Found
Location: https://app.example.test/public/ping
~~~

Code 302 is merely illustrative: other configurations and versions may emit a different 3xx redirect status. **Checking only 3xx is insufficient** because redirecting to a login page can also return 302. Verify that `Location` actually uses HTTPS with the exact host and path.

After the client re-requests the HTTPS URL:

~~~http
GET /public/ping HTTP/1.1
Host: app.example.test

HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000 ; includeSubDomains
Content-Type: text/plain;charset=UTF-8

pong
~~~

Standards-compliant browsers ignore HSTS delivered over **plain HTTP**. Therefore writing an HSTS header onto an HTTP response does not secure the first visit. Spring Security Servlet normally emits HSTS only when the Servlet request is considered secure.

## 3. Preparing a Testable SecurityFilterChain Configuration

Choose a public endpoint to avoid interference from authentication rules: `GET /public/ping`. Using an endpoint that requires login can yield a `401` or redirect to `/login`, masking channel-transport bugs. The sample configuration below requires **all requests** to be secure while allowing public access to the test endpoint.

~~~java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class WebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/public/ping").permitAll()
                .anyRequest().authenticated()
            )
            .requiresChannel(channel -> channel
                .anyRequest().requiresSecure()
            )
            .headers(headers -> headers
                .httpStrictTransportSecurity(hsts -> hsts
                    .maxAgeInSeconds(31536000)
                    .includeSubDomains(true)
                )
            )
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
~~~

Endpoint used in the test:

~~~java
package example.security;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PingController {
    @GetMapping("/public/ping")
    public String ping() {
        return "pong";
    }
}
~~~

Meaning:

- **`requiresChannel().anyRequest().requiresSecure()`**: if the request is perceived as insecure, Spring Security applies the rule redirecting to HTTPS. This rule applies even to `permitAll` resources.
- **`httpStrictTransportSecurity()`**: writes HSTS onto responses through the security filter chain when the request is recognized as secure.
- **`maxAgeInSeconds(31536000)`**: a one-year policy, used here as an explicit test value. New environments should roll out with a shorter duration before raising it.
- **`includeSubDomains(true)`**: browsers may apply HSTS to subdomains of the host. Enable this only when every subdomain in scope properly supports HTTPS.
- **`httpBasic()`**: provides HTTP Basic auth for the remaining routes in the example; real applications may use form login or another mechanism.

Spring Security has default HSTS settings when headers are enabled and the request is secure. The example specifies `max-age` and `includeSubDomains` explicitly so tests do not depend on defaults that may change across configurations or versions. Do not blindly enable `preload` just to "be more secure": adding `preload` to the header does not automatically register the domain in browser preload lists, and its scope/impact can be long-lasting.

## 4. MockMvc Testing for HTTP Redirects and HTTPS HSTS

With Spring Boot, projects typically include `spring-boot-starter-web` and `spring-boot-starter-security`, plus `spring-boot-starter-test` and `spring-security-test` for testing. Use **`@SpringBootTest`** combined with **`@AutoConfigureMockMvc`** so `MockMvc` is built from the `WebApplicationContext` with the Spring Security filter chain.

~~~java
package example.security;

import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class SecureChannelHstsTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void httpRequestRedirectsToHttps() throws Exception {
        mockMvc.perform(get("/public/ping")
                .secure(false)
                .with(request -> {
                    request.setScheme("http");
                    request.setServerName("app.example.test");
                    request.setServerPort(80);
                    return request;
                }))
            .andExpect(status().is3xxRedirection())
            .andExpect(header().string(
                HttpHeaders.LOCATION,
                "https://app.example.test/public/ping"
            ))
            .andExpect(header().doesNotExist(
                "Strict-Transport-Security"
            ));
    }

    @Test
    void httpsRequestReceivesHstsHeader() throws Exception {
        mockMvc.perform(get("/public/ping")
                .secure(true)
                .with(request -> {
                    request.setScheme("https");
                    request.setServerName("app.example.test");
                    request.setServerPort(443);
                    return request;
                }))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Strict-Transport-Security",
                allOf(
                    containsString("max-age=31536000"),
                    containsString("includeSubDomains")
                )
            ))
            .andExpect(header().doesNotExist(HttpHeaders.LOCATION));
    }
}
~~~

### Understanding Each Assertion

In the HTTP test, **`secure(false)`** simulates the Servlet API reporting an insecure connection. **`setScheme("http")`**, **`setServerName`**, and **`setServerPort(80)`** make the redirect URL predictable. When standard ports 80/443 are used, `Location` does not need `:443`. Comparing the full URL catches unwanted host or path rewrites.

In the HTTPS test, **`secure(true)`** is the primary Servlet request signal; it does not trigger a real TLS handshake. Status 200 proves the public endpoint executes normally instead of redirecting again. The matcher verifies `max-age` and `includeSubDomains` by key tokens without relying on exact whitespace in the header.

Asserting the absence of HSTS on the HTTP response reflects Spring Security's standard HSTS header writer behavior. HSTS on an HTTP response is ignored by browsers. In infrastructure with a proxy customizing headers, the ultimate check remains **HSTS on the public HTTPS response**.

**Important note:** Constructing `MockMvc` via `standaloneSetup` without attaching `springSecurityFilterChain` skips the security filters. When constructing manually from `WebApplicationContext`, apply the Spring Security setup:

~~~java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
~~~

`MockMvcBuilders` and `springSecurity` must be imported from Spring Test and `spring-security-test`. This snippet is an alternative when not using `@AutoConfigureMockMvc`.

## 5. Testing URL and Path Variants

### 5.1. Query Strings Must Not Be Lost After Redirect

Example request `GET /public/ping?locale=vi`. The redirect should preserve the query string per contract:

~~~java
mockMvc.perform(get("/public/ping")
        .queryParam("locale", "vi")
        .secure(false)
        .with(request -> {
            request.setScheme("http");
            request.setServerName("app.example.test");
            request.setServerPort(80);
            return request;
        }))
    .andExpect(status().is3xxRedirection())
    .andExpect(header().string(
        HttpHeaders.LOCATION,
        "https://app.example.test/public/ping?locale=vi"
    ));
~~~

This test is also a security reminder: never put secrets, JWTs, or access tokens in query strings because URLs can leak in browser history, logs, and referrers.

### 5.2. Non-Default Ports

In development environments, HTTP often uses port 8080 and HTTPS uses 8443. Spring Security maps HTTP ports to HTTPS ports for redirects, which should be verified and customized if infrastructure differs from defaults. Expected behavior might be:

~~~text
http://localhost:8080/public/ping
    -> https://localhost:8443/public/ping
~~~

Do not assume `Location` always uses port 443. The port targeted for the browser must be the **public port**, not an internal proxy or container port.

### 5.3. Multiple SecurityFilterChains

An application may split chains for `/api/**` and `/admin/**`. Each request runs through only its matched chain. If the `/api/**` chain omits `requiresSecure` or disables header writers, passing tests on `/admin/**` will miss the defect. Design test cases for **every critical endpoint group** and distinct matcher.

### 5.4. Do Not Confuse HTTPS Redirects with Login Redirects

Suppose an HTTP request to `/private/orders` requires authentication. If the response `Location` points to `/login` or an OAuth2 authorization endpoint, a test checking only status 302 will pass falsely. Separate **HTTPS channel enforcement**, **authentication**, and **authorization**. Use a `permitAll` endpoint to test channel transport, and a protected endpoint to test authentication independently.

### 5.5. POST Method and Request Body

GET tests basic redirection. For POST requests carrying payloads, redirect codes `301`/`302`/`303` vs. `307`/`308` cause clients to handle methods and bodies differently. If an API might ever receive POST over HTTP, test client behavior explicitly and consider rejecting plain HTTP or ensuring clients start on HTTPS. Never conclude "POST is always preserved" solely from GET tests.

## 6. Reverse Proxy, TLS Termination, and Forwarded Headers

Production deployments commonly follow this architecture:

~~~mermaid
flowchart LR
    A["Browser"] -->|"Public HTTPS"| B["Reverse proxy"]
    B -->|"Internal network HTTP"| C["Spring MVC"]
    B -->|"Forwarded / X-Forwarded-Proto"| C
    C --> D["Spring Security Filter Chain"]
~~~

When a proxy terminates TLS, requests reaching the JVM may travel over internal HTTP even though the browser spoke HTTPS. Spring Security determines a secure channel from **the processed Servlet request info**, notably `request.isSecure()`.

If the proxy fails to forward scheme/host/port or the application misconfigures forwarded header handling, the following failures occur:

- **Redirect loop:** client sends HTTPS to proxy, backend still believes the request is HTTP, and redirects back to the same HTTPS URL.
- **Missing HSTS:** browser connects via HTTPS, yet the app's HSTS writer treats the request as insecure.
- **Location pointing to internal port or host:** the browser cannot reach the address generated by the backend.
- **Broken trust boundary:** external clients spoof `X-Forwarded-Host` or `X-Forwarded-Proto` to hijack redirects if the proxy fails to sanitize headers.

Spring Boot can be configured to process forwarded headers at the framework level:

~~~properties
server.forward-headers-strategy=framework
~~~

Depending on the environment, `native` mode with container/proxy support may also be appropriate. Never enable forwarded header processing and blindly trust headers from the Internet. **A trusted reverse proxy must strip or overwrite client-supplied forwarded headers**, and the backend must accept headers only from trusted proxies.

### MockMvc Does Not Verify Real TLS

MockMvc uses simulated request/response objects—it opens no HTTPS socket, validates no certificates, and runs no proxy. Setting `secure(true)` tests **Spring Security rules once a request is treated as HTTPS**, not whether real infrastructure produces that state accurately.

To simulate `X-Forwarded-Proto`, the test context must actually register a forwarded-header processor in the filter/container stack; adding:

~~~java
.header("X-Forwarded-Proto", "https")
~~~

**does not automatically guarantee** `request.isSecure()` becomes true in every setup. Run integration tests through the proxy because public URLs and forwarded headers are a shared responsibility between application and infrastructure.

### Which Layer Should Perform the Redirect?

A system may perform redirects in **Spring Security**, in the **proxy**, or both when coordinated cleanly. If the proxy intercepts HTTP requests and redirects before reaching the JVM, MockMvc cannot verify that redirect; issue plain HTTP directly to the public endpoint. At the application layer, MockMvc remains valuable for verifying HSTS and secure-channel constraints maintained by the app.

| Handling layer | Provable with MockMvc | Needs integration testing |
|---|---|---|
| Spring Security executes HTTP redirect | `requiresSecure`, 3xx, `Location` | Public URL and TLS |
| Proxy redirects HTTP to HTTPS | App behavior once signaled secure | Redirect at the proxy |
| Both app and proxy enforce rules | Servlet-layer behavior | No redirect loops; correct HSTS on final HTTP response |

## 7. Negative Testing and Edge Cases

**Failed HTTPS responses still need HSTS.** When a 401/403/404 response is served over HTTPS through the security filter chain with HSTS enabled, the header should still appear. Example with HTTP Basic:

~~~java
mockMvc.perform(get("/private/orders").secure(true))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        "Strict-Transport-Security",
        containsString("max-age=31536000")
    ));
~~~

This snippet assumes a protected route and HTTP Basic as configured in section 3. With form login, the response may be a 302 redirect to the login page; adjust the expected status accordingly. The key point is not tying HSTS checks solely to `200 OK` responses.

**HTTPS must never loop-redirect.** An already secure request must receive the appropriate business/security response (`200`, `401`, `403`, or intentional login redirect), never redirecting repeatedly to the same HTTPS URL. If it loops, inspect forwarded header handling and proxy port config.

**Unified HSTS.** If both a proxy and Spring Security emit HSTS, conflicting values may appear. Designate a single authoritative owner or standardize values so policies do not contradict. Check external responses through the proxy, not just MockMvc headers.

**HSTS does not fix TLS errors.** The header cannot fix expired certificates, hostname mismatches, broken chains, or weak ciphers. HSTS makes browsers stricter on TLS errors; therefore verify real HTTPS before setting a long `max-age` or `includeSubDomains`.

**Browser HSTS cache.** Once a browser learns the policy, typing `http://` upgrades to HTTPS inside the browser **without sending an HTTP request** to the server. That does not mean server redirects ceased to function—nor does MockMvc simulate HSTS caching or preloading.

**Changing policy.** `max-age=0` on an HTTPS response tells browsers to clear learned HSTS for that host, though it does not automatically clear a parent domain's policy covering subdomains or independent preload entries. Plan scope, tests, and rollback before enabling `includeSubDomains`/`preload`.

## 8. System Testing Beyond MockMvc

Once Servlet tests pass, send real requests to the public host with an HTTP client. The examples below use a placeholder domain; replace it with a host holding a valid certificate. Never skip TLS verification in production testing.

~~~bash
# Inspect initial status and Location without following redirects.
curl -I http://app.example.test/public/ping

# Inspect HTTPS response and HSTS header.
curl -I https://app.example.test/public/ping

# Inspect the full redirect chain when needed.
curl -IL http://app.example.test/public/ping
~~~

Expected outcomes:

1. HTTP returns 3xx with `Location` pointing to the public HTTPS URL with exact scheme, host, port, and path.
2. HTTPS returns the expected status with `Strict-Transport-Security` matching policy.
3. No redirect loops occur; `Location` leaks no internal hostnames or ports.
4. TLS handshake and certificate validate cleanly on the client.
5. Protected endpoints still require authentication and authorization even over HTTPS.

In DevTools → Network, inspect the initial request, redirect response, and final HTTPS response. You may see the browser upgrade the URL prior to sending if HSTS is already cached. To test server-side redirects without HSTS cache interference, use a suitable HTTP client or a fresh browser profile.

## 9. Test Matrix and Failure Identification

| ID | Scenario | Expected | Test layer |
|---|---|---|---|
| S01 | GET HTTP to `/public/ping` | 3xx, exact HTTPS `Location` | MockMvc + real client |
| S02 | GET HTTPS to `/public/ping` | 200, HSTS present, no redirect loop | MockMvc + real HTTPS |
| S03 | GET HTTP with query | Preserves query string across redirect | MockMvc |
| S04 | HTTP 8080 to HTTPS 8443 | `Location` uses mapped port | MockMvc + integration |
| S05 | Unauthenticated HTTPS `/private/orders` | 401 or valid login redirect; HSTS present | MockMvc |
| S06 | Requests matching `/api/**`, `/admin/**` chains | Correct policy per matcher | MockMvc |
| S07 | External HTTPS proxy, internal HTTP | App sees secure request, no loop | Proxy/integration |
| S08 | Browser with cached HSTS | Automatically uses HTTPS on subsequent visits | Browser |
| S09 | Both app and proxy write HSTS | Consistent value on final response | HTTP integration |
| S10 | Certificate/hostname error | TLS error detected on real client | Client/browser |
| S11 | HTTP response has HSTS without redirect | Not considered compliant secure behavior | HTTP integration |
| S12 | HSTS `includeSubDomains` changed | Header matches intended scope | MockMvc + browser |

| Failure symptom | Common root cause | Investigation direction |
|---|---|---|
| HTTP returns 200 | Missing `requiresSecure` on chain, or redirect happens outside app | Inspect filter chain and proxy |
| HTTP returns 302 to `/login` | Test conflated channel redirect with authentication | Use a `permitAll` endpoint; inspect `Location` |
| HTTPS missing HSTS | `isSecure()` is false, headers disabled, or route skipped chain | Inspect request properties and headers config |
| Infinite HTTPS redirect | Backend ignores forwarded scheme from proxy | Inspect proxy trust, Filter, and ports |
| `Location` has internal hostname | Server builds URL from internal Host/Port | Check forwarded host/port and port mapping |
| MockMvc passes yet browser rejects HTTPS | Real TLS/certificate not simulated by MockMvc | Test curl/browser against real domain |
| Browser sends no HTTP when typing `http://` | HSTS cache or preload upgraded the URL locally | Test server redirect with an HTTP client |
| Wrong HSTS `max-age` | Proxy/CDN or another chain overwrites header | Inspect raw response outside proxy |
| Added `X-Forwarded-Proto` had no effect | Forwarded header processing not registered | Verify Boot/container config and proxy |

When diagnosing, check in order: **what `request.isSecure()` returns in the JVM, which filter chain matched, which component built `Location`, which component wrote HSTS, and whether a proxy altered the response**. This evidence pins down the exact faulty layer.

## 10. Capstone Lab Exercise

**Context:** A Spring MVC admin API at `admin.example.test` exposes `/public/ping` and `/admin/reports`. HTTPS is mandatory; the app sits behind a TLS-terminating reverse proxy; HSTS cannot yet cover all subdomains because a legacy system has not migrated to HTTPS.

**Tasks:**

1. Configure HTTP-to-HTTPS redirection at the appropriate layer and document the responsible component.
2. Configure HSTS `max-age=31536000` with **`includeSubDomains(false)`** during the transition period; do not enable `preload`.
3. Write `MockMvc` tests: HTTP `/public/ping` redirects to `https://admin.example.test/public/ping`; HTTPS `/public/ping` returns 200 with exact `max-age` and no `includeSubDomains`.
4. Write a test for unauthenticated HTTPS `/admin/reports` expecting the configured rejection and HSTS present.
5. Use `curl` through the proxy to verify `Location`, HSTS, certificate validity, and absence of redirect loops.

With `includeSubDomains(false)`, the HTTPS test matcher can be written as:

~~~java
import static org.hamcrest.Matchers.not;

mockMvc.perform(get("/public/ping").secure(true))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Strict-Transport-Security",
        allOf(
            containsString("max-age=31536000"),
            not(containsString("includeSubDomains"))
        )
    ));
~~~

**Completion criteria:** tests prove **HTTP redirects to the exact HTTPS URL** and **HSTS is emitted on HTTPS responses** per the chosen policy; login redirects are not confused with HTTPS redirects; reverse proxy, port, and multi-chain impacts are verified; and real TLS results are never inferred from passing MockMvc tests alone. After Step 4, the content will undergo specialized evaluation in a dedicated Content QA process.
