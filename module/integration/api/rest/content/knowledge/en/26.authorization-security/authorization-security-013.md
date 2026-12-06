# Security Headers, TLS, and Environment Configuration

A REST API with accurate authentication and authorization can still leak data if tokens travel over HTTP, TLS certificates are misconfigured, client-set headers are trusted, sensitive responses are cached, or admin tools are exposed in production. Security must therefore be designed end-to-end across **connections, HTTP responses, reverse proxies, and deployment configuration**.

In the **INTEGRATION_API_REST** module, resources, URIs, HTTP methods, and status codes form the communication contract. Security headers, TLS policies, and operational configuration supply the conditions protecting that contract. This lesson belongs to the **Authorization and Security** chapter and illustrates how to apply these practices in Java/Spring Boot and REST APIs behind gateways or reverse proxies.

## 1. Objectives and Threat Model

After this lesson, learners can:

1. Explain what TLS protects, how server identity is verified, and when mTLS is needed.
2. Select appropriate HTTP security headers for JSON APIs, HTML documentation pages, and responses carrying sensitive data.
3. Configure Spring Security, HTTPS termination, and forwarded headers without letting clients spoof connection metadata.
4. Distinguish local, test, staging, and production configurations; manage secrets, observability endpoints, and operational endpoint permissions.
5. Verify TLS, headers, CORS, caching, and environment settings using HTTP tools, Spring tests, and live deployment checks.

Consider a typical architecture:

~~~mermaid
flowchart LR
    U["Browser / Java client"] -->|"HTTPS, TLS 1.2/1.3"| E["Gateway / Reverse proxy"]
    E -->|"HTTPS/mTLS or protected internal channel"| A["Spring REST API"]
    A -->|"TLS, service authentication"| B["Database / Other service"]
    C["Secret manager / CI-CD"] -->|"Provides certificates and secrets"| E
    C -->|"Provides runtime config"| A
~~~

| Weakness | Potential impact | Primary countermeasure |
| --- | --- | --- |
| Client calls unencrypted HTTP | Tokens, cookies, or data intercepted/altered | Mandatory HTTPS, HSTS for browsers, never send credentials over HTTP |
| Java client skips certificate checks | Connections spoofed despite `https://` URI | Trust appropriate CAs, verify hostname/SAN, never use trust-all |
| Proxy trusts `X-Forwarded-*` from Internet | Spoofed scheme/IP/host, broken redirects, IP-control bypass | Trust only known proxies; strip/overwrite client-sent forwarded headers |
| JSON containing PII cached unintentionally | Data exposed via browser or proxy caches | `Cache-Control: no-store` on applicable responses |
| Swagger UI or actuator public in production | Exposes API structure, metrics, or operational actions | Restrict exposure, enforce authn/authz, and restrict network access |
| TLS private keys and secrets stored in repository | Prolonged secret leak, hard to revoke | Secret manager, least privilege, rotation, and monitoring |

**No single header replaces TLS, authentication, or authorization.** Conversely, solid TLS does not automatically stop Broken Function Level Authorization (BFLA), Broken Object Level Authorization (BOLA), SQL injection, or excessive data exposure.

## 2. TLS: Protecting the Channel and Server Identity

### 2.1. What Does HTTPS Solve?

HTTPS is HTTP over TLS. When establishing a connection, TLS lets the client authenticate the peer via certificates, negotiate session keys, and protect confidentiality and integrity in transit. When connecting to `https://api.example.test`, the client must verify:

- The certificate chains to a CA trusted by the client; the full certificate chain is configured.
- The server name in the URI matches the certificate's **Subject Alternative Name (SAN)**; do not rely on a domain string in the CN field.
- The certificate is within its validity period with proper key-usage constraints; the private key is kept secure on the server or TLS terminator.
- The handshake negotiates an allowed protocol version/cipher suite; never silently downgrade to weak protocols or algorithms.

For new systems, prefer TLS 1.3; allow TLS 1.2 when legitimate clients require it and safe cipher configurations are enforced. Never enable TLS 1.0/1.1, weak ciphers, or legacy algorithms solely to accommodate an outdated client. TLS protects each **connection hop**: if a gateway terminates HTTPS and forwards HTTP to the backend, that gateway-to-backend segment must sit inside a trusted network boundary with assessed risk; across untrusted networks, continue using TLS, often mTLS for service authentication.

**mTLS (mutual TLS)** requires both server and client to present certificates. It helps authenticate service-to-service traffic, yet a service certificate only proves the caller's transport-layer identity. Sensitive endpoints still require action, object, and tenant authorization. When terminating mTLS at a gateway, the backend may trust forwarded client identity only if the gateway passes it over a protected channel and strips spoofed headers from external clients.

### 2.2. Common TLS Mistakes

- Enabling "ignore certificate verification", `curl -k`, or a trust-all `TrustManager` to bypass environment errors: tests appear to pass while connections fail to verify the real server.
- Testing only a browser request while skipping Java clients, mobile apps, workers, and webhooks; each has its own trust store and update cycle.
- Renewing the gateway certificate while forgetting certificates on secondary hostnames, gRPC endpoints, management ports, or internal links.
- Copying private keys into container images, logs, or tickets; committing keystore passwords in `application.yml`.
- Checking expiration dates only at deployment without pre-expiry alerts or testing certificate rotation procedures.

When Java calls an HTTPS service, modern HTTP libraries validate TLS by default. Example:

~~~java
HttpClient client = HttpClient.newHttpClient();
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.test/v1/status"))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());
~~~

`HttpClient.newHttpClient()` uses the JVM's default TLS/trust store configuration. For private organizational CAs, configure a properly managed trust store instead of disabling hostname verification. Never write a custom `HostnameVerifier` returning `true`, a custom `X509TrustManager` skipping validation, or SSL hacks to "fix" an environment.

### 2.3. HTTPS Redirection and HSTS

HTTP can be configured to redirect to HTTPS, such as returning `308 Permanent Redirect`. However, the initial HTTP request is unencrypted; clients **must never send Bearer tokens, sensitive cookies, or passwords over HTTP waiting for a redirect**. Always use HTTPS URLs from the start, especially in SDKs, webhooks, and service-to-service calls.

HSTS (`Strict-Transport-Security`) instructs **browsers** to use HTTPS for a host for a specified duration after receiving the header over a valid HTTPS connection:

~~~http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000
~~~

`max-age` is in seconds. Enable `includeSubDomains` only when **every** relevant subdomain supports HTTPS and a migration plan exists; `preload` requires extra caution because revoking it is slow and difficult. Start with a policy matching reality, raise `max-age` after verification, and only then consider preload. Browsers ignore HSTS headers sent over plain HTTP; HSTS also does not replace certificate checks in Java/CLI clients.

## 3. HTTP Security Headers by Context

Do not blindly copy an HTML application's header set onto a JSON API without analysis. Useful headers depend on whether a browser **renders** content or reads JSON, whether responses carry sensitive data, and whether endpoints use cookies.

| Header or group | Role | Guidance for REST APIs |
| --- | --- | --- |
| `Strict-Transport-Security` | Instructs browsers to prefer HTTPS on the host | Use on HTTPS at ingress/gateway or app, choosing `max-age` deliberately |
| `X-Content-Type-Options: nosniff` | Prevents browsers from sniffing MIME types | Recommended; pair with accurate `Content-Type` |
| `Cache-Control` | Controls caching behavior | `no-store` for tokens, PII, or non-storable data; configure separately for public APIs |
| `Content-Security-Policy` (CSP) | Restricts script, style, and frame sources for rendered documents | Critical for HTML like Swagger UI/admin consoles; minor relevance to pure JSON |
| `X-Frame-Options` / CSP `frame-ancestors` | Controls framing/embedding pages | Useful for HTML; `frame-ancestors` for modern policies |
| `Referrer-Policy` | Limits data sent in `Referer` during navigation | Use `no-referrer` or fitting policy on sensitive web pages |
| `Permissions-Policy` | Restricts certain browser features | Choose per HTML page needs; not a REST authorization control |
| `Access-Control-Allow-*` | Tells browsers which origins may read cross-origin responses | Configure CORS via allowlist; does not replace authn/authz |
| `Set-Cookie` with `Secure`, `HttpOnly`, `SameSite` | Mitigates auth cookie risks | Applies only when using cookies; must also address CSRF |
| `Content-Disposition` | Directs browser download handling | Use appropriately for file exports, avoiding client-controlled filename exploits |

### 3.1. Content-Type, nosniff, and Response Payloads

For JSON APIs, return `Content-Type: application/json` or `application/problem+json` for Problem Details errors. For HTML docs, return `text/html; charset=UTF-8`. For downloads, specify exact media types and `Content-Disposition`. `X-Content-Type-Options: nosniff` prevents certain browser MIME-sniffing misinterpretations, though it does not replace output encoding/escaping when inserting data into HTML pages.

Example response containing account data:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Content-Type-Options: nosniff
Cache-Control: no-store

{"id":"u-42","email":"user@example.test"}
~~~

`Cache-Control: no-store` instructs compliant caches not to store the request or response; it does not purge previously cached entries, stop intentional client storage, or protect against logging. `no-cache` **does not mean** "do not store": caches may store responses but must revalidate before reuse. `private` permits browser caching while blocking shared caches; use only when data policy permits. Public APIs can intentionally use `public, max-age=...` or ETags, provided resources are clearly scoped and never mix user/tenant data.

### 3.2. CSP, Framing, and API Documentation Pages

When hosting Swagger UI, Redoc, or an admin console in the same system, those are **HTML pages executing JavaScript** and need tailored CSPs. Example starter policy for fully app-controlled HTML:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'
X-Frame-Options: DENY
Referrer-Policy: no-referrer
~~~

This is a strict example and is not guaranteed to work unmodified with every Swagger UI build: some bundles need nonced or hashed scripts/styles, and `connect-src` must match the API origin. Test CSP in `Content-Security-Policy-Report-Only` mode before enforcing on live pages; never open broad `unsafe-inline` just to silence errors without understanding why.

`frame-ancestors` governs allowed embedders and **cannot be set via an HTML meta tag**. `X-Frame-Options: DENY` provides compatibility for older browsers. If a page legitimately needs framing, define a targeted policy for that page. Headers like COOP/COEP/CORP may be needed for specialized browser apps, but can break embeds or asset loading; do not apply them blindly across every JSON endpoint.

Stop recommending `X-XSS-Protection` as a primary control: that legacy mechanism is no longer reliable. CSP, context-aware escaping, safe templating, and avoiding DOM XSS are what matter for HTML.

### 3.3. Cookies, CSRF, and CORS

REST APIs using explicit `Authorization: Bearer ...` headers behave differently in browsers from APIs using auto-attached session cookies. When using cookies:

~~~http
Set-Cookie: __Host-session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`Secure` sends cookies only over encrypted links; `HttpOnly` blocks browser JavaScript access; `SameSite` helps curb some CSRF vectors **without replacing** CSRF tokens and origin checks when required. The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute in supporting browsers. `SameSite=None` requires `Secure` and should only be used when cross-site behavior is genuinely needed. Avoid long-lived cookies for high-privilege tokens and define clear logout/revocation flows.

CORS is purely a browser policy for reading cross-origin responses, **not an authentication layer**. A Java client, cURL, or another server is unaffected by a missing `Access-Control-Allow-Origin` header. Never treat a passing `OPTIONS` preflight as proof an actual request is authorized. For an API permitting an admin frontend:

~~~http
OPTIONS /api/v1/reports HTTP/1.1
Origin: https://console.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://console.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: authorization,content-type
Vary: Origin
~~~

CORS policies must permit only approved origins; never blindly reflect client `Origin` headers. When responses vary by origin, caches need `Vary: Origin`; many frameworks also add `Vary: Access-Control-Request-Method` and `Vary: Access-Control-Request-Headers`. Never combine `Access-Control-Allow-Origin: *` with credentials; cross-origin cookies require explicit allowlists, `Access-Control-Allow-Credentials: true`, and proper CSRF defenses.

## 4. TLS Termination and Forwarded Headers

When browsers connect over HTTPS to a gateway that forwards plain HTTP to the app, Spring may observe `request.isSecure() == false` and emit wrong-scheme redirects or omit HSTS unless trusted proxy handling is configured. Headers like `Forwarded`, `X-Forwarded-Proto`, `X-Forwarded-Host`, and `X-Forwarded-For` are trustworthy only when set by an **organization-managed proxy** after stripping client-supplied values.

Illustrative Nginx config for a single ingress in front of a private-network backend:

~~~nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/tls/fullchain.pem;
    ssl_certificate_key /etc/tls/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Content-Type-Options "nosniff" always;

    location / {
        proxy_pass http://api_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
~~~

In this example, `api_backend` is assumed reachable only from the gateway's private network; across untrusted hops, use HTTPS or mTLS between proxy and backend. Setting `X-Forwarded-For` to `$remote_addr` illustrates **overwriting client input** at ingress; multi-proxy setups must configure explicit hop trust/real-IP rules rather than blindly trusting the first element of a client-sent chain. In Nginx, `add_header` follows location inheritance: redefining `add_header` inside a nested location can drop parent headers unless repeated. The `always` keyword ensures headers are sent on error responses as well.

Two valid deployment patterns:

1. **TLS terminated at gateway:** the gateway owns certificates, protocols, and HSTS; the backend consumes gateway-normalized forwarded headers. Only the gateway can reach the backend, and inter-component links are protected.
2. **TLS terminated directly in Spring:** Spring owns the keystore and serves HTTPS directly. If a proxy sits in front, still define scheme, trusted hops, and HSTS ownership explicitly.

Designate **one authoritative owner** for each security header to avoid duplicated or conflicting values between gateway and app. Likewise, never use client-declared forwarded IPs to grant admin privileges or bypass rate limits.

## 5. Spring Boot and Spring Security Configuration

Example using Spring Boot 3 and Spring Security 6, illustrating a stateless JSON API with JWTs in headers and no session cookies for authentication. Spring Security enables several safe headers by default, yet applications still need settings matched to routes, sensitivity, and TLS termination placement.

### 5.1. Filter Chain for the API

~~~java
@Configuration
@EnableWebSecurity
public class ApiSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/v1/public/**").permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
            .headers(headers -> headers
                .contentTypeOptions(Customizer.withDefaults())
                .frameOptions(frame -> frame.deny())
                .referrerPolicy(ref -> ref.policy(
                    ReferrerPolicyHeaderWriter.ReferrerPolicy.NO_REFERRER))
                .httpStrictTransportSecurity(hsts -> hsts
                    .maxAgeInSeconds(31536000)
                    .includeSubDomains(false)))
            .build();
    }
}
~~~

Requires matching Spring Security imports (`HttpSecurity`, `SecurityFilterChain`, `SessionCreationPolicy`, `AbstractHttpConfigurer`, `Customizer`, `HttpMethod`, and `ReferrerPolicyHeaderWriter`). This chain covers `/api/**`; documentation URLs, health, actuator, or HTML pages need separate filter chains/policies with carefully verified order, `securityMatcher`, and fallback rules. `.anyRequest().authenticated()` requires only login; **sensitive actions still need explicit permissions/roles and service-level object authorization**.

Spring Security normally emits HSTS only when the request is deemed **secure**. Thus `.httpStrictTransportSecurity(...)` does not guarantee an HTTP-proxied backend sends HSTS unless it recognizes the scheme accurately. If the gateway already owns HSTS, omit HSTS here and verify at ingress; if Spring owns it, verify HTTPS detection through the trusted proxy.

`csrf(AbstractHttpConfigurer::disable)` fits only APIs that do not use auto-sent browser cookies for authentication. For session/cookie APIs, protect state-changing operations against CSRF; disabling CSRF mechanically creates vulnerabilities.

### 5.2. Cache-Control for Sensitive Data

Not every resource needs `no-store`: a public catalog API can be intentionally cached to cut load, whereas tokens, profile details, health records, or secrets need strict limits.

~~~java
@RestController
@RequestMapping("/api/v1/me")
class ProfileController {
    private final ProfileService profiles;

    ProfileController(ProfileService profiles) {
        this.profiles = profiles;
    }

    @GetMapping
    ResponseEntity<ProfileDto> current(Authentication authentication) {
        ProfileDto dto = profiles.findFor(authentication.getName());
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(dto);
    }
}
~~~

`ProfileService` and `ProfileDto` are assumed application types. Business layers must still authorize profile data; cache headers do not replace permission checks. When using a CDN, audit cache keys, `Authorization`, `Cookie`, `Vary`, and gateway caching policies so one user's/tenant's data is never served to another.

### 5.3. Allowlisted CORS

~~~java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://console.example.test"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
    cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
    cors.setAllowCredentials(false); // Example uses Bearer, not cookies.
    cors.setMaxAge(3600L);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
~~~

The filter chain in Section 5.1 enables `.cors(Customizer.withDefaults())` so Spring Security processes preflights before auth enforcement. Put allowed origins in managed environment config and validate values at startup; avoid wildcards and automatic origin reflection. Do not confuse `setAllowCredentials(false)` with blocking Bearer headers: it governs browser CORS credentials mode, while app-sent bearer tokens follow policy and frontend call patterns.

### 5.4. Direct TLS in Spring

When the application terminates HTTPS itself, configure a PKCS#12 keystore outside the repository:

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/api-server.p12
    key-store-type: PKCS12
    key-store-password: ${TLS_KEYSTORE_PASSWORD}
    key-alias: api-server
~~~

Alias and path must match the real keystore; `TLS_KEYSTORE_PASSWORD` is injected via runtime secret management and never committed to source control. Production needs proper certificate lifecycle/renewal/reloading; some replacement flows require restarting or reloading the service. When TLS terminates at ingress, configure HTTPS at ingress and block direct Internet access to the backend.

Behind a trusted reverse proxy, Spring Boot supports `server.forward-headers-strategy`, e.g. `framework`, to handle forwarded headers. **Enable this only when** the backend sits behind a trusted proxy that sanitizes incoming headers and direct Internet connections to the backend are blocked. If an untrusted proxy forwards unsanitized headers, this setting lets clients spoof host, scheme, redirect URLs, and IP addresses.

## 6. Environment Configuration and Operational Hardening

A single application artifact should receive per-environment settings via deployment config and secret managers rather than creating custom builds with embedded secrets. Still, "reading from environment variables" does not automatically ensure safety: env vars can leak via admin tools, logs, process dumps, or host access.

| Item | Local / Test | Staging | Production |
| --- | --- | --- | --- |
| TLS | Dev CA acceptable, isolated environments only | Valid certificates, mirroring real ingress | Trusted certificates, expiry alerts, rotation |
| Secrets | Synthetic data, never put prod secrets on dev machines | Dedicated scoped secrets | Secret manager, rotation, least privilege |
| CORS | Explicit dev origins | Exact staging origins | Trusted frontends only, no wildcard credentials |
| Logging | Controlled verbosity allowed | Used for verification | Never log tokens/PII, no prolonged debug logging |
| Swagger/OpenAPI UI | Can be enabled for learning/dev | Access-controlled | Public only if intentional; restrict/disable admin UI |
| Actuator | Health and needed dev endpoints | Matches production | Minimal exposure, protect sensitive endpoints |
| Error details | Traces visible in isolated environments | Production-like error responses | Never expose stack traces, secrets, internal details |

Example production configuration minimizing exposure:

~~~yaml
server:
  error:
    include-message: never
    include-stacktrace: never

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never

logging:
  level:
    org.springframework.security: INFO
~~~

Securing management ports, metrics, health details, and API docs also depends on network policies and real filter chains. Limiting config exposure alone does not replace ingress access blocks. Public `health` may suit probes, but should not reveal configs, dependency lists, or library versions; `env`, `configprops`, `heapdump`, and operational mutation endpoints must be locked down or unexposed.

Establish baseline config policies per environment:

1. **Secrets and certificates:** private keys, keystore passwords, DB credentials, OAuth client secrets, and API keys stay outside repositories/container images; grant minimal read access and rotate regularly or on suspected compromise. Never print secrets to console on startup failures.
2. **Configuration precedence:** clarify property priority across YAML, profiles, environment variables, and CLI arguments. Avoid leftover profile overrides that accidentally leave debug mode or broad CORS origins enabled in production.
3. **Fail closed:** if issuer, audience, required CORS allowlists, keys, or secrets are missing, fail startup or disable the feature rather than silently falling back to development defaults.
4. **Network boundaries:** expose only required public ports; backend, database, and management ports must not be directly reachable from the Internet. Cross-zone trusted links need TLS and service identities.
5. **Operations:** alert on certificate expiry, TLS handshake failures, 401/403 spikes, config changes, and anomalies on sensitive endpoints; minimize sensitive data in audit logs.
6. **Deployment and rollback:** version configuration as policy (without secrets), review gateway/HSTS/TLS/CORS changes, run live smoke tests, and keep rollback plans if a policy change causes outages.

A notable pitfall is enabling `server.forward-headers-strategy: framework` alongside rules using `X-Forwarded-For` when the backend is directly reachable. Callers can forge headers to spoof IP-based logic. Use service auth and user permissions for admin controls; proxy/firewall IP rules are only an auxiliary layer.

## 7. Testing and Verifying Real Configurations

Spring unit tests cannot validate the full real-world TLS path. Combine **application response tests**, external ingress probes, and deployment secret/certificate checks.

### 7.1. Client-Side Smoke Tests

Test against real hostnames without disabling certificate validation:

~~~bash
# Check certificate chain, hostname, and HTTPS connection.
curl -vI https://api.example.test/api/v1/public/status

# Inspect status/headers, even when API returns 401/403.
curl -sS -D - -o /dev/null https://api.example.test/api/v1/me

# Inspect TLS handshake and server certificate.
openssl s_client -connect api.example.test:443 \
    -servername api.example.test -verify_return_error
~~~

Verify from the output that the certificate matches the hostname, is unexpired, has a complete trust chain, enforces TLS policy, and emits expected headers on **both success and error responses**. `openssl s_client` inspects chains and CA trust per configured trust store; pair it with hostname-verifying clients like `curl` rather than treating "connected" as sufficient. For wildcard certs or SNI, test every real hostname; if TLS terminates at a CDN/gateway, external checks reflect that layer rather than Spring config.

Test CORS with both allowed and rejected origins:

~~~bash
curl -i -X OPTIONS https://api.example.test/api/v1/reports \
  -H "Origin: https://console.example.test" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: authorization,content-type"

curl -i -X OPTIONS https://api.example.test/api/v1/reports \
  -H "Origin: https://untrusted.example.test" \
  -H "Access-Control-Request-Method: POST"
~~~

Allowed origins should receive matching CORS headers; disallowed origins must not be granted CORS access. Preflight status codes vary by framework, but what matters is denying cross-origin browser access outside the allowlist. **Follow up with actual requests** using under-privileged tokens to prove the backend still returns `401`/`403`; CORS is not an authorization test for admin actions.

### 7.2. Spring MockMvc Header Tests

Assuming `GET /api/v1/me` returns private data and the filter chain in Section 5.1 owns HSTS:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityHeadersIT {
    @Autowired MockMvc mvc;

    @Test
    void privateApiResponseHasExpectedHeaders() throws Exception {
        mvc.perform(get("/api/v1/me")
                .secure(true)
                .with(jwt().jwt(token -> token.subject("user-42"))))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Content-Type-Options", "nosniff"))
            .andExpect(header().string("X-Frame-Options", "DENY"))
            .andExpect(header().string("Cache-Control",
                containsString("no-store")))
            .andExpect(header().string("Strict-Transport-Security",
                containsString("max-age=")));
    }
}
~~~

Example requires JUnit, MockMvc, `spring-security-test`, matchers, and Hamcrest imports; test profile fixtures must match the mocked principal. `.secure(true)` simulates HTTPS to trigger Spring's HSTS emission. If a gateway emits HSTS instead, do not force MockMvc to check gateway headers; verify **deployed HTTPS responses** externally. Spring Security Test's `jwt()` mocks authentication without checking signatures or certificates: add dedicated integration tests with real `JwtDecoder` and TLS.

Minimum verification matrix:

| Case | Required evidence |
| --- | --- |
| Valid HTTPS host and certificate | Client connects cleanly without insecure mode |
| Wrong hostname, expired cert, unknown CA | Client rejects connection; negative test against test infra |
| HSTS over HTTPS, including errors | Header present from ingress or app per ownership |
| Sensitive JSON | Proper `Content-Type`, `nosniff`, `Cache-Control: no-store` |
| Cacheable public JSON | Intentional TTL and cache key; zero tenant mixing |
| CORS allowed/disallowed origins | Preflight honors allowlist; actual requests still require authz |
| Swagger/admin HTML pages | Effective CSP/frame policies without breaking legitimate assets |
| Auth cookies | `Secure`, `HttpOnly`, `SameSite`, plus CSRF tests |
| Direct backend API access | Blocked by network policy or protected by TLS and auth |
| Production actuator/config | Only intended endpoints exposed; zero env/secret leaks |

### 7.3. Pitfalls Leading to False Conclusions

- Measuring security headers on an HTTP redirect and assuming the HTTPS response is set; verify **the final URL and every status code**.
- Checking only `200` responses while gateway `401`, `403`, `404`, and `500` responses drop required headers.
- Testing HSTS in MockMvc without marking the request secure and concluding Spring lacks HSTS support.
- Using `curl -k` in smoke tests, discarding certificate verification evidence.
- Seeing `Access-Control-Allow-Origin` and concluding the endpoint enforces authorization; Java/cURL callers ignore browser CORS.
- Seeing `no-cache` and assuming sensitive data is never stored; distinguish it from `no-store` and CDN policies.
- Testing certificates on only one ingress across multi-hostname, multi-cluster, multi-region, or secondary admin endpoints.

## 8. Practice Exercises

**Exercise 1 — Choosing headers per response type.** Design headers for three endpoints: `GET /api/v1/catalog` returning cacheable public data, `GET /api/v1/me` returning personal email, and `GET /docs` serving Swagger UI. Explain differences across `Cache-Control`, `Content-Type`, CSP, framing policies, and HSTS. Explain why strict CSP impacts Swagger UI yet does little for pure JSON.

**Exercise 2 — Fixing proxy configuration.** A gateway terminates HTTPS while the backend is directly reachable on a public port. The app enables `server.forward-headers-strategy=framework`, logs `X-Forwarded-For`, and exempts that IP from authentication. Diagram the attack, propose network/proxy fixes, fix the auth policy, and write a test proving clients cannot spoof forwarded headers for higher privileges.

**Exercise 3 — Hardening staging and production.** A system bakes private keys into container images, exposes actuator `env` publicly, returns stack traces to clients, and allows all CORS origins. Build a table of risks, config changes, owners, and post-deploy verification tests. Add a key-safe certificate rotation plan and a rollback plan if CORS/HSTS changes break clients.

**Exercise 4 — Java/Spring testing.** Build `GET /api/v1/me` and use Spring Security/MockMvc to verify `nosniff`, `no-store`, 401/403 error responses, and HSTS per TLS termination design. Write a post-deploy cURL smoke test verifying hostname/certificate and the same header set. Clearly mark what MockMvc proves versus what must be measured outside ingress.

### Evaluation Criteria

A satisfactory solution proves: (1) all public paths use HTTPS with proper certificate verification; (2) gateway/backend enforce a forwarded-header trust boundary; (3) headers fit JSON, HTML, and cookie contexts; (4) secrets, actuators, and debug modes are hardened per environment; (5) tests cover success, error, disallowed origins, and live public entry-point configuration.

## 9. Pre-Release Checklist

- [ ] TLS 1.2/1.3 configured properly; valid certificates across all hostnames, private keys and renewals managed.
- [ ] No production Java client or health check disables certificate/hostname verification.
- [ ] HTTPS termination, HSTS, and forwarded headers have clear owners, trusted proxies, and external tests.
- [ ] Sensitive JSON has `no-store`; public cached resources have intentional TTLs/cache keys; media types pair with `nosniff`.
- [ ] Swagger UI/HTML pages have CSP and frame policies tested in real UI; JSON APIs avoid meaningless policies.
- [ ] CORS allows only required origins; session cookies have `Secure`/`HttpOnly`/`SameSite` and proper CSRF defense.
- [ ] No secrets in repos, images, logs, or error bodies; actuators and management endpoints expose only what is needed.
- [ ] Automated and smoke tests verify error responses, CORS, TLS, health, and alternate access paths.

**Conclusion:** TLS protects the connection, HTTP security headers reduce client-side response risks, and environment configuration protects operational boundaries. For REST APIs, all three must be verified along the **actual request path from gateway to service**, while maintaining authentication, authorization, and data controls in the business layer.
