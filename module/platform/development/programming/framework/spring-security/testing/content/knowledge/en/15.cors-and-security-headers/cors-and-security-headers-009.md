# HSTS in Secure Request Contexts

> **Chapter:** CORS and Security Headers  
> **Module:** SPRING_SECURITY_TESTING — verifying authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. What Problem Does HSTS Solve?

A user visits an application via `https://portal.example.vn`. Later, they click an old HTTP link or type `http://portal.example.vn`. If the browser sends an HTTP request before redirecting, the initial request can travel over an unencrypted network. Cookies, paths, or exchanged content risk being observed or modified in transit.

**HTTP Strict Transport Security (HSTS)** lets the server inform the browser that this host should only be accessed over HTTPS for a period of time. The browser caches the policy and automatically upgrades subsequent HTTP visits to HTTPS before sending the network request.

Basic header:

~~~http
Strict-Transport-Security: max-age=31536000
~~~

The `max-age` value is in seconds. `31536000` equals one year. Upon receiving this header over a valid HTTPS connection, the browser remembers the policy for the host that returned the response.

In Spring Security, HSTS is a security response header written conditionally when the request is considered secure. Therefore, tests must prove two things:

- When the request is received over HTTPS/a secure context, the response includes HSTS with the value matching policy.
- When the request is insecure HTTP, the application does not mistakenly emit HSTS.

This lesson focuses on HSTS in Servlet and Reactive applications, how to configure `Strict-Transport-Security`, HTTPS proxy conditions, `includeSubDomains`/`preload` options, and testing with **MockMvc** and **WebTestClient**.

## 2. How Does the Browser Process HSTS?

### 2.1. First visit and subsequent visits

~~~mermaid
flowchart TD
    A["Browser visits HTTPS host"] --> B["Server returns Strict-Transport-Security"]
    B --> C["Browser verifies response came over secure connection"]
    C --> D["Stores policy by host and max-age duration"]
    D --> E["User visits HTTP for same host later"]
    E --> F["Browser upgrades to HTTPS before sending request"]
    F --> G["HTTPS connection and certificate verification"]
~~~

For responses received over a valid HTTPS connection, the browser stores the policy. When the user accesses HTTP for a host with an active policy, the browser upgrades the URL before sending the network request.

**First-visit limitation:** if the browser does not yet know the host uses HSTS and the host is not in the browser's preload list, the user can still make an initial HTTP visit. Dynamic HSTS only takes effect after the browser receives the policy over HTTPS. Thus, you still need HTTP-to-HTTPS redirects at the infrastructure layer and should consider preload when requirements are met.

HSTS does not replace a valid TLS certificate. When the browser upgrades to HTTPS and the server presents a wrong, expired, or untrusted certificate, the browser must block the connection under TLS rules; HSTS does not allow users to safely bypass certificate errors.

### 2.2. HSTS applies per host, not per path

If `portal.example.vn` sends HSTS from a response at `/account`, the policy applies to that host, not only that path. Browsers do not store policies per controller or endpoint.

- HSTS from `https://portal.example.vn/account` applies to host `portal.example.vn`.
- HSTS from `https://api.example.vn` applies to host `api.example.vn`.
- A subdomain does not automatically get its own HSTS policy just because the parent domain sent HSTS; that depends on `includeSubDomains` in the parent domain's policy.

### 2.3. How does the browser upgrade HTTP?

While the policy is active, the browser converts HTTP URLs to HTTPS before establishing a connection. For HTTP on default port 80, the browser switches to HTTPS default port 443; for other ports, upgrade rules preserve port information according to the user agent's HSTS handling. Do not rely on HSTS to fix service port configuration; publish proper HTTPS URLs and configure redirects in infrastructure.

## 3. Reading HSTS Directives

| Directive | Meaning | How to verify |
| --- | --- | --- |
| `max-age` | Seconds the browser remembers the policy | Positive value matching the approved duration |
| `includeSubDomains` | Applies the host's policy to its subdomains | Present only when every subdomain in scope is HTTPS-ready |
| `preload` | Expresses intent to meet browser preload list requirements | Enabled only after evaluating and executing the preload process |

Example:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

The browser stores the policy for the host and applies it to subdomains. When using `includeSubDomains`, ensure every subdomain within scope reliably serves HTTPS. A legacy subdomain, internal service, or third-party system supporting only HTTP could become unreachable.

### 3.1. How is max-age refreshed?

Each time the browser receives a valid HSTS header over HTTPS, the expiration timestamp is recalculated from the new `max-age`. For example, if the server sends one year today, the browser stores one year from when it received the response. If a subsequent response sends six months, the active policy is updated to six months from the new receipt.

If the server sends:

~~~http
Strict-Transport-Security: max-age=0
~~~

the browser deletes the stored dynamic HSTS policy for that host. However, a policy inherited from a parent domain with `includeSubDomains` or built into a preload list may still apply. `max-age=0` is not a way to immediately remove a host from every browser's preload list.

### 3.2. includeSubDomains requires scope evaluation

Suppose `example.vn` emits:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

Browsers apply the policy to `example.vn` and subdomains such as `app.example.vn`, `api.example.vn`, and `legacy.example.vn`. If `legacy.example.vn` does not support HTTPS yet, enabling this directive can prevent users from accessing that service.

Do not enable `includeSubDomains` merely to add another directive to the header. Inventory subdomains, verify certificates, redirects, and running services first.

### 3.3. preload does not automatically add the domain to the list

Putting `preload` in the header does not mean browsers immediately add the domain to their built-in list. The preload list is maintained and shipped inside browsers. The domain must meet the preload program's criteria, submit a request through the corresponding process, and wait for updates to propagate to browser releases.

Common preload program requirements include a long HSTS max-age, `includeSubDomains`, the `preload` directive, working HTTPS across subdomains, and HTTP-to-HTTPS redirection. Conditions can change by program, so check current guidelines before submitting.

**Do not enable `preload` in examples or production just to make a test pass.** It is an operational decision with broad impact, and removing a domain from preload can take time.

## 4. Default HSTS in Spring Security

Spring Security includes an HSTS writer in its default security headers configuration. Normally, the writer adds the header only when the request is considered secure. The default configuration typically uses a one-year duration without automatically enabling `includeSubDomains` or `preload`.

You can explicitly configure the policy in Servlet:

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
                .httpStrictTransportSecurity(hsts -> hsts
                    .maxAgeInSeconds(31536000)
                    .includeSubDomains(false)
                    .preload(false)))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .build();
    }
}
~~~

The example sets a one-year duration, excludes subdomains, and does not request preload. If your organization has verified every subdomain supports HTTPS, you can consider `includeSubDomains(true)`. Enable `preload(true)` only when you have decided to go through the actual preload process.

### 4.1. HSTS and secure requests

In Servlet, the HSTS writer relies on the request's secure state. Direct HTTPS requests are typically marked secure by the servlet container. Behind a reverse proxy, TLS may terminate at the proxy and the request from proxy to application is HTTP. If the application does not recognize the original scheme properly, the writer may omit HSTS.

Do not solve this by emitting HSTS unconditionally on every request. Configure the proxy and forwarded headers properly, and trust forwarded headers only from trusted proxies.

### 4.2. Multiple SecurityFilterChains

If the application has multiple `SecurityFilterChain`s, the header policy belongs to the chain selected for the request. Checking HSTS on a public endpoint does not prove the admin or API chain shares the same policy. For every protected chain, verify headers are not disabled and the HSTS writer is configured consistently.

## 5. Configuring HSTS in Spring Security Reactive

With WebFlux, configure via `ServerHttpSecurity.headers(...)`:

~~~java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .headers(headers -> headers
                .hsts(hsts -> hsts
                    .maxAge(Duration.ofDays(365))
                    .includeSubdomains(false)
                    .preload(false)))
            .authorizeExchange(auth -> auth
                .anyExchange().permitAll())
            .build();
    }
}
~~~

Method names and duration representations may differ across Spring Security versions. Check the API of your dependency; the testing principle remains verifying that HSTS appears only in a secure context and carries directives matching policy.

In Reactive, security status is derived from the request WebFlux receives. If TLS terminates at a gateway, the forwarded scheme must be handled properly and trusted only from controlled proxies.

## 6. MockMvc: Testing HSTS on Secure and Insecure Requests

MockMvc can simulate a secure request with `.secure(true)`. This tests the HSTS writer's condition at the Servlet layer without performing a TLS handshake.

### 6.1. Secure requests must include HSTS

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
class ServletHstsTests {

    @Autowired
    MockMvc mvc;

    @Test
    void secureRequestNhanHsts() throws Exception {
        mvc.perform(get("/public").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Strict-Transport-Security",
                containsString("max-age=31536000")));
    }

    @Test
    void insecureRequestKhongNhanHsts() throws Exception {
        mvc.perform(get("/public").secure(false))
            .andExpect(status().isOk())
            .andExpect(header().doesNotExist(
                "Strict-Transport-Security"));
    }
}
~~~

These tests assume the `/public` endpoint exists and returns `200`. Replace it with your application's actual endpoint. If the default policy or custom config uses a different duration, adjust the assertion to the approved value.

### 6.2. Verifying directives per policy

If the application enables `includeSubDomains`, assert this directive:

~~~java
@Test
void hstsCoIncludeSubDomainsTheoPolicy() throws Exception {
    mvc.perform(get("/public").secure(true))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Strict-Transport-Security",
            containsString("includeSubDomains")));
}
~~~

If the application does not enable `includeSubDomains`, do not check only for header existence. Assert that the value does not contain that directive so unintended configuration expansion is caught.

### 6.3. HSTS must still appear on secure error responses

HSTS is a security-layer response header, not only for controllers returning 200. You can verify rejected authentication responses:

~~~java
@Test
void unauthorizedSecureResponseVanCoHsts() throws Exception {
    mvc.perform(get("/admin/reports").secure(true))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            "Strict-Transport-Security",
            containsString("max-age=31536000")));
}
~~~

The `401` expectation assumes the application uses an entry point returning 401. With form login, status may be a redirect. What matters is that responses generated through the security chain still include HSTS when the request is considered secure.

### 6.4. What MockMvc does not prove

`.secure(true)` marks the simulated request as secure for the HSTS writer to process. It does not prove:

- A valid TLS certificate or that browsers verified the certificate.
- Production reverse proxies send forwarded headers accurately.
- The browser stored the HSTS policy.
- The browser upgrades HTTP to HTTPS on subsequent visits.
- The host has been added to a preload list.

Those require real HTTPS testing and a browser/network environment.

## 7. WebTestClient: Testing HSTS in Reactive

WebTestClient can inspect response headers within the application context. When testing HSTS, ensure the request URI is treated as HTTPS/secure according to your WebFlux version's mechanism.

Example with WebTestClient bound to the application context and an HTTPS base URL to simulate a secure request URI:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class ReactiveHstsTests {

    @Autowired
    ApplicationContext context;

    WebTestClient secureClient() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .baseUrl("https://localhost")
            .build();
    }

    @Test
    void secureUriNhanHsts() {
        secureClient().get().uri("/public")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueMatches(
                "Strict-Transport-Security",
                ".*max-age=31536000.*");
    }
}
~~~

This context test checks how reactive security handles requests with an HTTPS URI scheme in a mock environment. It performs no TLS handshake. If your project's WebFlux/test client version does not mark a request secure from the base URL alone, use an HTTPS test server or construct a request with a secure URI using the API supported by your version.

To verify both TLS and HSTS at the server level, run the application on an HTTPS test port, call it via WebTestClient `bindToServer()` with SSL trust configured for the test certificate, and then inspect the response headers. Do not disable certificate verification in production-like tests if the goal is verifying the TLS chain.

## 8. Reverse Proxies and TLS Termination

In production, a common topology is:

~~~text
Browser -- HTTPS --> Load balancer / Reverse proxy
                           |
                           +-- TLS termination
                           |
                           +-- HTTP or HTTPS --> Spring application
~~~

If the proxy terminates TLS and forwards HTTP to Spring, the application may see the request as non-secure. The HSTS writer may then omit the header if the application does not know the original scheme.

Configure forwarded headers to match the architecture; for example, Spring Boot supports:

~~~properties
server.forward-headers-strategy=framework
~~~

This is just one example of choosing a forwarded-header handling strategy. Configuration must match your proxy, and the proxy must overwrite/strip client-supplied forwarded headers. **Never trust `X-Forwarded-Proto` from the Internet unconditionally**; otherwise, clients can spoof the scheme and mislead the application's secure-state checks.

Verification steps:

1. Browser connects over HTTPS to the proxy with a valid certificate.
2. Proxy forwards the original scheme using the agreed forwarded-header mechanism.
3. Spring trusts forwarded headers only from trusted proxies.
4. Servlet/WebFlux receives the request in a secure state.
5. The final response from the proxy still contains `Strict-Transport-Security`.
6. HTTP endpoints redirect to HTTPS; do not rely on HSTS to replace redirects for browsers without a cached policy.

If the proxy adds HSTS itself, clearly establish whether the proxy or Spring owns the header. Avoid having both emit multiple inconsistent HSTS values.

## 9. Verifying HSTS in Real Environments

### 9.1. Using curl to inspect HTTPS responses

~~~bash
curl -sSI https://portal.example.vn
~~~

Verify the line:

~~~http
Strict-Transport-Security: max-age=31536000
~~~

If `includeSubDomains` or `preload` is present, confirm the directives match the approved policy. This command only reads the server response; curl does not store or enforce HSTS like a browser.

Check HTTP:

~~~bash
curl -sSI http://portal.example.vn
~~~

An HTTP response should normally redirect to HTTPS. Do not expect browsers to honor an HSTS header sent over an HTTP response; browsers ignore it per the specification.

### 9.2. Verifying the browser applied the policy

In browser tests, use a dedicated test host:

1. Visit HTTPS and receive the HSTS header.
2. Request the same host over HTTP.
3. Observe the browser upgrading the URL to HTTPS before sending a network HTTP request.
4. Verify a valid HTTPS certificate.
5. Use a fresh profile/context to test the uncached state; avoid misleading results from HSTS cached during an earlier run.

Browsers may have their own HSTS management internals; automated tests should not depend on a specific browser admin UI. What matters is observing actual network requests and confirming HTTP is not sent once the policy is cached.

### 9.3. Preload and first-visit protection

If first-visit protection is required, evaluate the preload list or mechanisms that distribute HTTPS URLs from the outset. Dynamic HSTS headers do not protect browsers before they receive the policy for the first time over HTTPS.

Preload has long-term, broad effects across subdomains. Use a test domain, complete the HTTPS inventory, and follow the corresponding program's registration/removal process.

## 10. Suggested Test Matrix

| Case ID | Request | Expectation | Evidence |
| --- | --- | --- | --- |
| HSTS-01 | Secure Servlet request | HSTS present, right max-age | MockMvc `.secure(true)` |
| HSTS-02 | Insecure Servlet request | No HSTS | MockMvc `.secure(false)` |
| HSTS-03 | Secure 401/403 request | HSTS still present | MockMvc via security chain |
| HSTS-04 | Policy enables includeSubDomains | Header includes directive | Value assertion |
| HSTS-05 | Policy disables includeSubDomains | Header lacks directive | Negative containment assertion |
| HSTS-06 | Secure Reactive request | HSTS present | WebTestClient with secure URI/HTTPS |
| HSTS-07 | HTTPS via proxy | End-of-route response has HSTS | curl/browser through proxy |
| HSTS-08 | HTTP endpoint | Redirects to HTTPS; does not rely on HSTS over HTTP | HTTP integration/browser |
| HSTS-09 | Browser with cached HSTS | HTTP access is upgraded | Browser E2E |
| HSTS-10 | Preload policy | Domain meets preload criteria | Verify process and preload list, not just header |

Do not conflate HSTS with CORS. CORS governs cross-origin response sharing; HSTS instructs browsers to use HTTPS for a host with a stored policy. An API with proper CORS yet missing HSTS may still fail transport security requirements.

## 11. Common Errors and How to Handle Them

| Symptom | Possible cause | How to investigate |
| --- | --- | --- |
| MockMvc secure request lacks HSTS | Header writer disabled, chain mismatch, or custom policy | Check headers DSL and filter chain |
| MockMvc HTTP still has HSTS | Custom writer emits unconditionally or test unexpectedly marks secure | Check all response header writers |
| Production HTTPS lacks HSTS | TLS terminated at proxy yet Spring misses original scheme | Check forwarded headers and proxy trust |
| HSTS appears only on some paths | Multiple SecurityFilterChains with different header configs | Identify chain selected per path |
| HSTS max-age is too short | Config differs across environments or writer overridden | Compare final response values |
| Subdomain becomes unreachable | Parent domain enabled includeSubDomains before subdomain had HTTPS | Inventory subdomains, certificates, and redirects |
| Browser still sends HTTP on first visit | Host has no dynamic policy yet or is not in preload list | Check first-visit/preload |
| Set max-age=0 yet browser still upgrades | Preload policy or parent domain inheritance still active | Check policy source and preload status |
| Response has multiple HSTS headers | Both proxy and Spring emit the header | Designate one policy owner |

## 12. Practice Exercise and Completion Criteria

An application has host `portal.example.test` running behind a TLS reverse proxy. The team requires one-year HSTS, with `includeSubDomains` disabled and preload not yet registered.

Perform the following:

1. Configure HSTS in Spring Security Servlet or Reactive with `max-age=31536000`, `includeSubDomains=false`, `preload=false`.
2. Write MockMvc tests ensuring secure requests receive HSTS and insecure requests do not.
3. Verify that 401/403 responses on secure requests still include HSTS per policy.
4. Write a WebTestClient test for reactive secure requests; verify how your framework version marks the secure scheme in the test client.
5. Configure forwarded headers via a trusted proxy; confirm the end-of-route HTTPS response includes HSTS.
6. Verify HTTP redirects to HTTPS and confirm you do not rely on HSTS headers on HTTP responses.
7. Use browser E2E to confirm that after receiving HSTS over HTTPS, subsequent HTTP visits are upgraded.
8. Do not enable `includeSubDomains` or `preload` without approval and a scope inventory.

**Completion criteria:** you prove that HSTS is emitted only in a secure context, has the right `max-age` and directives per policy, still appears on required security responses, works behind a TLS proxy, and is enforced by browsers after receiving the header over HTTPS.

**Key point to remember:** `.secure(true)` in MockMvc or a simulated HTTPS URI in WebTestClient only tests header-writing logic. To confirm HSTS works in production, test real HTTPS, proxy/forwarded headers, and browser request-upgrade behavior.
