# Applying TLS, Origin Validation, and Listening Address Restrictions

## 1. Why Does an MCP Server Need Three Connection Defense Layers?

In **SPRING_AI_MCP**, a Spring Boot application can host an MCP Server so AI can access **tools**, **resources**, and **prompts**. A tool may read customer data, look up orders, or initiate business-state changes. If the MCP endpoint is exposed beyond its intended scope, unauthorized callers can discover tools, probe resources, or trigger actions.

Consider three scenarios:

1. An HTTP MCP Server serves an internal assistant over the network using plain HTTP. Tokens and tool payloads can be eavesdropped on or tampered with in transit.
2. An MCP Server runs on a developer machine at `http://127.0.0.1:8081/mcp`. A malicious website opened by the user can attempt to send requests to the local endpoint from the browser, including **DNS rebinding** attack variants.
3. A developer sets `server.address: 0.0.0.0` "to make testing easy" and inadvertently makes the service listen on internal network interfaces or externally reachable interfaces.

These three risks call for three coordinated measures:

- **TLS/HTTPS:** protects confidentiality and integrity of messages in transit and verifies the server via a trusted certificate.
- **`Origin` validation:** rejects requests coming from web origins outside an allowlist when they present an `Origin` header; a key part of HTTP MCP defense against browser-based attacks and DNS rebinding.
- **Listening address restriction:** prevents the server from accepting connections on interfaces the application never intended to serve.

**None of these replaces authentication or authorization.** A request with valid HTTPS and a valid `Origin` still requires verified tokens/identity and permission to run the tool on the business object.

This lesson belongs to the **MCP Authentication and Connection Security** chapter and focuses on applying these three layers when building a **Spring AI MCP Server/Client**, especially over **Streamable HTTP**. It also explains why **STDIO** protections differ from HTTP servers and how to test misconfiguration scenarios.

### Learning Objectives

After this lesson, you can:

1. Choose TLS boundaries, TLS termination points, and certificate verification requirements.
2. Distinguish `Origin` from `Host`, CORS, CSRF, bearer tokens, and user identity.
3. Configure `server.address` appropriately for loopback, co-located reverse proxies, and container deployments.
4. Design strict `Origin` checks for an HTTP MCP endpoint.
5. Configure an example Spring Security setup protecting an MCP endpoint with bearer JWTs without treating `Origin` as authentication.
6. Test valid access, unknown web origins, exposed network endpoints, misconfigured proxies, and certificate errors.

## 2. Identifying the Exact Attack Surface of Each Transport

### 2.1. Streamable HTTP

With **Streamable HTTP**, the MCP Client sends JSON-RPC messages via HTTP POST to the MCP endpoint. Depending on version and capabilities, the server may return JSON or SSE; GET/DELETE methods may participate in receiving message streams and managing sessions per specification.

Paths like `/mcp` are **illustrative deployment paths**, not fixed constants across all Spring AI MCP Server releases. Verify the actual URLs and transport of your pinned starter/SDK version.

At the HTTP layer, what needs protection includes:

| Surface | Risk | Defense |
|---|---|---|
| HTTP traffic | Eavesdropping on tokens, resource/tool payloads; tampering | HTTPS/TLS, certificate verification |
| Endpoint on network interface | Service accessed by unintended hosts | Proper bind address, firewall, NetworkPolicy |
| Browser requests | Malicious site calls the MCP server | Origin validation, strict CORS, auth, and CSRF where applicable |
| Session/auth tokens | Leakage, replay, or wrong audience | Bearer/JWT validation, scopes, expiry, and secret management |
| MCP `tools/call` | Unauthorized tool invocation, illegal writes | Tool allowlists, backend ACLs, approvals, and idempotency |
| MCP `resources/read` | Unauthorized document access | URI/tenant authorization and content filtering |
| GET SSE/session | Long-lived streams, resource exhaustion, cross-session access | Auth, quotas, timeouts, and session management |

### 2.2. STDIO

When an MCP Host launches an MCP Server over **STDIO**, both sides exchange JSON-RPC over stdin/stdout between processes. This stream is **not an HTTP endpoint**, so there are no TLS certificates, `Origin`, or `server.address` settings for the STDIO connection itself.

The corresponding controls are:

- Launch only binaries or JARs from trusted sources; verify paths, signatures, or checksums if required by policy.
- Restrict OS process account permissions, filesystem, environment, and network access.
- Do not pass unnecessary secrets to the child process.
- Never allow the LLM to supply `command` values to run arbitrary programs.
- Keep stdout dedicated solely to MCP JSON-RPC; send logs to stderr or a suitable sink.
- If a STDIO process also opens a separate HTTP server, **that HTTP server still requires independent protection**.

### 2.3. Legacy HTTP+SSE

Older MCP Servers may use an HTTP+SSE transport that differs from Streamable HTTP. Before adding security filters or reverse proxy routes, identify the **exact active endpoints**: the SSE endpoint, the POST endpoint, and any secondary paths.

Do not protect only `/mcp` if the server actually uses `/sse` and a separate message endpoint. Nor should legacy HTTP+SSE be cited as proof that GET SSE is always mandatory in newer Streamable HTTP.

## 3. Defense-in-Depth Along the Request Path

```mermaid
flowchart LR
    B[Browser or MCP Client] --> N[Network / Firewall]
    N --> T[TLS endpoint or trusted ingress]
    T --> O[Origin/Host validation]
    O --> A[Authentication]
    A --> Z[Scope / tenant / tool authorization]
    Z --> M[MCP Server: initialize, tools/call, resources/read]
    M --> S[Spring service]
    S --> D[(Backend data)]
```

This illustrative diagram separates responsibilities; it does not prescribe the exact ordering of every Spring servlet filter, proxy, or Spring Security filter chain. Some steps may be enforced at both ingress and application layers.

**Prerequisite:** if a request is rejected for TLS, Origin, or permission reasons, never let it reach a state-mutating Spring service. When access is denied, never return tool catalogs or sensitive resource metadata.

An MCP session ID only manages protocol/SDK session state—**it is not an access credential**. An attacker knowing `Mcp-Session-Id` must not bypass authentication and tool checks. Real identity must come from a verified channel.

## 4. Applying TLS to MCP HTTP

### 4.1. What Does TLS Protect?

TLS over HTTPS provides:

- **Channel confidentiality:** passive network observers cannot read request/response payloads or bearer tokens when TLS works properly.
- **Integrity:** detects in-transit message tampering.
- **Endpoint verification:** the MCP Client checks certificate chains, hostnames, and certificate validity against its trust store/policy.
- **Foundation for stronger auth:** pairs with bearer tokens, OAuth, or mTLS when architecture requires.

TLS **does not** indicate whether a tool is authorized, **does not** catch flawed backend logic, and **does not** turn resource content into trusted instructions. HTTPS also does not stop a malicious web page from attempting requests from the user's own browser to a local endpoint; Origin validation and authorization are still required.

### 4.2. Direct TLS in Spring Boot

Example Spring Boot configuration serving HTTPS directly on loopback:

```yaml
server:
  address: 127.0.0.1
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/mcp-server.p12
    key-store-type: PKCS12
    key-store-password: ${MCP_KEYSTORE_PASSWORD}
    key-alias: mcp-server
```

This is an **illustrative configuration**, not an existing keystore. The path assumes Linux/containers; adjust for Windows or other environments. Spring Boot starts only if the keystore exists, the password is valid, and keys/certificates are properly configured.

An MCP Client connecting to `https://localhost:8443/mcp` must trust the CA or certificate validly issued for `localhost` (with matching SAN). If the client uses `127.0.0.1`, the certificate must also pass corresponding IP/name verification.

Never commit keystore passwords to repositories, print secrets in logs, or **disable certificate/hostname verification** to "fix" TLS errors. In development, use controlled dev certificates and trust stores; in production, use trusted certificates, rotation policies, and expiration monitoring.

### 4.3. TLS Termination at Reverse Proxy / Ingress

An alternative architecture:

```mermaid
flowchart LR
    C[MCP Client] -->|HTTPS 443| I[Trusted reverse proxy / ingress]
    I -->|HTTP on co-located loopback<br/>or TLS on internal network| S[Spring Boot MCP Server]
    S --> B[Spring business service]
```

When proxy and app run on the **same host**, the backend may listen only on `127.0.0.1` on an internal port and let the proxy terminate TLS. When proxy/ingress and app run on **separate hosts or containers**, `127.0.0.1` inside the app container will not be reachable from the proxy. In that case, bind to an appropriate private network interface, restrict ports via firewall/NetworkPolicy, and consider TLS/mTLS between proxy and backend depending on network risk.

Notes:

- Allow only authorized ingress/proxies to forward traffic to the backend MCP endpoint.
- Public hostnames/certificates must belong to approved endpoints.
- `Forwarded` or `X-Forwarded-*` headers must be accepted **only from trusted proxies**; never trust headers supplied directly by external clients.
- When using SSE/streaming, verify proxy buffering, idle timeouts, and connection limits.
- Protect **all active MCP methods**, not just POST.
- If a separate health endpoint exists, do not expose it with the same privilege level as MCP operations.

### 4.4. Spring Boot and Forwarded Headers

When terminating TLS at ingress, Spring Boot may need to know the public URL is HTTPS to build redirects/links or enforce scheme-dependent checks. Spring Boot offers forwarded-header strategies depending on version, for example:

```yaml
server:
  forward-headers-strategy: native
```

**Never enable this blindly** when the app can be reached directly from untrusted networks. Before enabling, confirm the proxy **strips/overwrites client-supplied forwarded headers**, the backend network is isolated, and the container/servlet engine recognizes trusted proxies. Otherwise, attackers can forge `X-Forwarded-Proto` or `Host` to mislead the app about TLS termination.

### 4.5. OAuth/JWT Authentication Is Not TLS

For HTTP MCP flows using authorization, bearer access tokens must be validated for signature/issuer, lifetime, **audience/resource**, and appropriate permissions/scopes per design. Sending a token over HTTPS is insufficient if the token was issued for another API or expired. Specific details depend on your MCP Authorization Specification version and OAuth profile.

Never forward a bearer token meant for `orders-mcp` verbatim to `partner-mcp`. An MCP Host connecting to multiple servers must keep tokens scoped per resource server and matching user/delegation identity.

## 5. `Origin`, `Host`, CORS, and CSRF: Four Distinct Concepts

### 5.1. `Origin` Tells Where a Browser Caller Came From

The HTTP `Origin` header identifies the **web origin** by scheme, hostname, and port:

```http
Origin: https://assistant.example.test
```

`https://assistant.example.test` differs from:

- `http://assistant.example.test` — different scheme.
- `https://assistant.example.test:8443` — different port.
- `https://attacker.example.test` — different hostname.
- `null` — special value, often from opaque origins, never a trusted origin.

An allowlist should contain the **exact origins** of frontends/hosts permitted to call MCP. For browser origins, never use wildcard `*` on privileged MCP endpoints, and avoid prefix checks like `startsWith("https://assistant.example.test")` because `https://assistant.example.test.attacker.invalid` shares the same prefix.

### 5.2. `Host` Identifies the Target Server

The `Host` header (or `:authority` in HTTP/2) identifies the server address the request targets:

```http
Host: 127.0.0.1:8081
Origin: https://attacker.example.test
```

With DNS rebinding, an attacker can use a domain they control to make a browser target a local service. Therefore, validate allowed web origins, restrict listening addresses, reject unexpected host headers, and still enforce authentication. `Host` never proves who the user is.

`Host`/authority checks must also account for legitimate reverse proxies, public names, and proxy-normalized forwarded headers. Never use raw `Host` to build sensitive URLs or select tenants without an explicit policy.

### 5.3. CORS Controls Whether Browsers May Read Responses

**CORS** is a browser mechanism deciding whether scripts from origin A may read responses from origin B. Servers configure `Access-Control-Allow-Origin` and related headers to support permitted frontends.

However, **CORS does not replace server-side Origin checks**:

- Some simple requests can still be transmitted by browsers even when JavaScript is blocked from reading the response.
- Non-browser tools like `curl` can set arbitrary `Origin` headers.
- CORS does not authenticate users, grant scopes, or check tool permissions.
- A CORS config that "omits allow headers" is not a complete backend request-rejection policy.

For HTTP MCP, reject requests from disallowed Origins **before reaching business handlers**, while configuring CORS cleanly when legitimate cross-origin frontends exist.

### 5.4. CSRF and Cookie-Based Sessions

**CSRF** occurs when a browser automatically attaches cookies/credentials and another site tricks it into sending state-changing requests. If the MCP endpoint uses **cookie sessions**, enforce proper CSRF protections: CSRF tokens, SameSite cookies, Origin/Referer checks, and session policies.

If the MCP endpoint is a **stateless API accepting only bearer tokens in the Authorization header**, never accepting cookies for authentication, and enforcing independent Origin checks, a different CSRF policy may apply. Never copy `csrf.disable()` from an example without verifying all bearer-only assumptions and confirming no side effects are reachable via ambient credentials.

### 5.5. DNS Rebinding and Why Localhost Alone Is Not Enough

Restricting `server.address` to `127.0.0.1` stops other machines from opening direct TCP connections over external network interfaces. However, a **browser running on the user's own machine** can be steered by an attacker to loopback via an attacker-controlled domain. Thus binding localhost alone cannot stop all attacks from malicious web pages.

A defense strategy includes:

1. Bind loopback if only co-located clients exist.
2. Validate `Origin` whenever the header is present; reject disallowed Origins.
3. Control `Host`/authority and policies for forwarded headers.
4. Authenticate and authorize MCP requests even when originating from localhost.
5. Restrict dangerous APIs; require confirmation and backend authorization on write tools.

## 6. Validating Origin Properly at the MCP HTTP Endpoint

### 6.1. Allowlist Policy

Suppose an MCP Server allows browser access only from `https://assistant.example.test`. Design the rules as:

| Received Origin | Handling |
|---|---|
| `https://assistant.example.test` | Passes Origin check; still requires authentication and authorization |
| `https://assistant.example.test:8443` | Blocked unless explicitly in allowlist |
| `http://assistant.example.test` | Blocked due to different scheme |
| `https://attacker.example.test` | Blocked |
| `null` | Blocked |
| Multiple Origin headers or malformed value | Blocked |
| Missing Origin header | May proceed for non-browser clients, **but must authenticate independently**; if endpoint is browser-only, block missing Origin |

Because non-browser HTTP clients can **spoof `Origin`**, an allowlisted value only passes the web-origin check—it **does not prove identity**. Beyond `Origin`, never accept unauthenticated connections merely because they arrive from internal addresses.

### 6.2. Example Spring MVC `OncePerRequestFilter`

The following illustrates checking a **present Origin** across all HTTP methods hitting `/mcp`. It assumes Spring Boot MVC and a separate auth layer protecting the endpoint. Adjust the MCP path to match your actual starter/version.

```java
package dev.example.mcpsecurity;

import java.io.IOException;
import java.util.Enumeration;
import java.util.Set;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public final class McpOriginFilter extends OncePerRequestFilter {

    private static final Set<String> ALLOWED_ORIGINS =
            Set.of("https://assistant.example.test");

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String uri = request.getRequestURI();
        String contextPath = request.getContextPath();
        if (!contextPath.isEmpty() && uri.startsWith(contextPath)) {
            uri = uri.substring(contextPath.length());
        }
        return !uri.equals("/mcp") && !uri.startsWith("/mcp/");
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        Enumeration<String> origins = request.getHeaders("Origin");

        if (origins.hasMoreElements()) {
            String origin = origins.nextElement();

            // Block multiple Origin headers, Origin:null, and names outside
            // the allowlist. Exact match rather than startsWith/contains.
            if (origins.hasMoreElements()
                    || !ALLOWED_ORIGINS.contains(origin)) {
                response.sendError(
                        HttpServletResponse.SC_FORBIDDEN,
                        "Origin not allowed");
                return;
            }
        }

        // Missing Origin only passes this check layer;
        // Spring Security MUST still authenticate the request.
        chain.doFilter(request, response);
    }
}
```

**Limitations of this example:**

- This is an **application-added** Spring MVC filter, not a claim that Spring AI auto-configures an Origin filter.
- `https://assistant.example.test` and `/mcp` are example values; in production, load allowlists from reviewed configuration.
- Allowing requests **without `Origin`** to reach the auth layer fits non-browser MCP clients authenticating via bearer/mTLS. For browser-only architectures, enforce a stricter policy.
- If a proxy normalizes or rewrites internal URLs, verify actual routes before relying on `shouldNotFilter`; do not let other MCP endpoints slip outside the filter.
- Apply the filter to POST, GET SSE, DELETE/session, and OPTIONS if supported by the endpoint. Never filter only the first request and skip subsequent streams.
- Origin validation does not replace request size limits, quotas, Host validation, and backend authorization.

### 6.3. Unsafe Validation Patterns

Avoid:

```java
// ANTI-EXAMPLE: accepts spoofed domains sharing a prefix.
if (origin.startsWith("https://assistant.example.test")) {
    allow();
}

// ANTI-EXAMPLE: origin is not an authentication mechanism.
if ("https://assistant.example.test".equals(origin)) {
    skipAuthentication();
}

// ANTI-EXAMPLE: wildcard CORS is not protection for an MCP endpoint.
response.setHeader("Access-Control-Allow-Origin", "*");
```

`allow()` and `skipAuthentication()` here are **pseudocode showing anti-patterns**, not real Java methods. Real implementations must match origins exactly and always enforce authentication and authorization.

## 7. Configuring Spring Security and CORS Alongside Origin Validation

### 7.1. Example Bearer JWT API

This is an **optional template** for a **stateless** HTTP MCP Spring Boot app where every MCP call requires a bearer JWT and cookies are never used for authentication. The project needs Spring Security, OAuth2 Resource Server, and matching JWT issuer/JWKS settings:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Illustrative bean:

```java
package dev.example.mcpsecurity;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain mcpChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/mcp", "/mcp/**")
            .cors(Customizer.withDefaults())
            // Appropriate only when MCP endpoint does NOT authenticate via cookies.
            // CSRF policies for other web endpoints must be kept separate.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain denyOtherEndpoints(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
```

This example does not automatically verify **audience** and business **scopes**; configure a dedicated JWT validator and authorization policy confirming the token is meant for this MCP resource server and authorized for the tool. Passing `authenticated()` only shows the request carries a valid principal per the resource server—it **does not prove permission to view orders or cancel orders**.

Sample issuer configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test/realms/demo
```

The hostname is illustrative. Production requires matching the real provider, exact issuer, keys, token validation, and network path. Never use fake JWTs or configure `permitAll()` on the MCP endpoint just to silence 401 errors.

**Crucial point:** `csrf.disable()` in the chain above is considered only because the chain is scoped to a **stateless bearer-only** endpoint. If the app uses cookies/sessions or browsers attach credentials automatically, redesign CSRF protection rather than copying this disablement.

### 7.2. CORS for Approved Frontends

If a web app at `https://assistant.example.test` needs to call an MCP endpoint on another origin, grant CORS strictly to that frontend:

```java
package dev.example.mcpsecurity;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class McpCorsConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cfg = new CorsConfiguration();
        cfg.setAllowedOrigins(List.of(
                "https://assistant.example.test"));
        cfg.setAllowedMethods(List.of(
                "GET", "POST", "DELETE", "OPTIONS"));
        cfg.setAllowedHeaders(List.of(
                "Authorization", "Content-Type",
                "Mcp-Session-Id", "MCP-Protocol-Version",
                "Last-Event-ID"));
        cfg.setExposedHeaders(List.of("Mcp-Session-Id"));
        cfg.setAllowCredentials(false); // Bearer-only example, no cookies.

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/mcp", cfg);
        source.registerCorsConfiguration("/mcp/**", cfg);
        return source;
    }
}
```

CORS answers "may the browser read the response"; `McpOriginFilter` answers "does the server accept a request carrying this Origin." Use the **same reviewed allowlist** so one layer does not allow what the other denies.

If you do not serve cross-origin browser frontends, do not enable broad CORS. Specific headers or methods may change across MCP transport versions, especially for SSE/session flows; review the exact headers used. When users rely on cookie credentials, redesign `allowCredentials`, SameSite, CSRF, and auth rather than copying bearer-only config.

### 7.3. Avoid Exposing Other Paths

When defining a `SecurityFilterChain` scoped to `/mcp`, the app may still have REST endpoints, health checks, actuator, or legacy SSE routes. **Configure security chains for all remaining routes**. `denyOtherEndpoints` is an intentional deny-by-default choice, not a complete configuration for a product with public APIs.

If the MCP server uses a different path, update all of these together:

- Spring Security matchers.
- Origin filter matchers.
- CORS mappings if serving browsers.
- Reverse proxy routes and network policies.
- Real GET/POST/DELETE tests.

Never leave a secondary endpoint uncovered merely because the lab assumed `/mcp`.

## 8. Restricting Listening Addresses per Environment

### 8.1. Loopback for a Local MCP Server

For Spring Boot serving only MCP Clients on the **same machine**, configure:

```yaml
server:
  address: 127.0.0.1
  port: 8081
```

Effect: the server listens only on this IPv4 loopback address. Other machines cannot directly open TCP connections to `192.168.x.x:8081` via the host's network interface. If the MCP Client uses IPv6 `::1` or `localhost` resolves to IPv6 first on the OS, align the exact bind address and client target.

This setting **does not replace auth/Origin validation**, because a browser on the same machine can still send requests to loopback. Use `http://127.0.0.1` in local development only when your threat model and policy permit; for sensitive data or network traversal, use HTTPS.

### 8.2. Why Is `0.0.0.0` a Significant Decision?

Configuring:

```yaml
server:
  address: 0.0.0.0
  port: 8081
```

causes the server to listen on **all IPv4 addresses** in the runtime environment. It **does not automatically expose the service to the public Internet**, since firewalls/routers/NAT/ingress govern reachability; however, it **expands the reachable attack surface** wherever the network permits. Make this a deliberate choice paired with firewalls, authentication, TLS, and route controls.

In containers/Kubernetes, a backend may need to bind `0.0.0.0` so Services/ingress can reach the pod. In that case:

- Use a private ClusterIP/service rather than casually exposing public NodePort/LoadBalancer services.
- Restrict ingress traffic using NetworkPolicy or equivalent controls.
- Allow only authorized proxies/clients to call the endpoint.
- Enforce TLS at ingress and, where required, on the ingress-to-workload hop.
- Never expose actuator, management ports, and debug endpoints on the same public path.
- Ensure MCP Client configuration targets the right DNS/port/transport.

### 8.3. Co-Located Reverse Proxy

If Nginx/HAProxy and Spring Boot run on the same host:

```text
Internet / trusted internal clients
         |
      HTTPS :443
         |
   Reverse proxy (TLS)
         |
  127.0.0.1:8081
         |
   Spring Boot MCP
```

Here `server.address: 127.0.0.1` is a useful boundary. However, if Nginx runs in a **separate container**, the proxy container's `127.0.0.1` is not the backend container's loopback. Bind an appropriate private interface/named network and secure it.

### 8.4. Checking Whether a Port Is Truly Exposed

In a lab environment, inspect listening sockets:

```bash
# Linux: check bind address on the server host.
ss -ltnp | grep 8081

# Test from the server host itself.
curl -v http://127.0.0.1:8081/mcp
```

With PowerShell on Windows:

```powershell
Get-NetTCPConnection -LocalPort 8081 -State Listen |
    Select-Object LocalAddress, LocalPort, State, OwningProcess
```

These commands **verify connectivity and binding**, not full MCP protocol behavior. `curl` may return 401, 405, or a protocol error when GET is unsupported; that still proves socket reachability. To verify the server is **not externally exposed**, test from another authorized machine in the test network alongside firewall/ingress inspection. Never scan systems you do not own or manage.

## 9. Separating Proxy Protection from Application Protection

### 9.1. Responsibility Matrix

| Control Area | Proxy / Ingress | Spring Boot / MCP Server |
|---|---|---|
| TLS cert for public hostname | Usually managed here | If TLS terminates at proxy, app need not hold public cert |
| TLS from proxy to backend | Configurable | Backend must support when architecture requires |
| Origin allowlist | Can filter early | Should re-verify in app or trusted gateway |
| Host/authority | Block mismatched hosts | Never trust raw forwarded headers |
| Tokens and scopes | Can check at gateway | Must receive trusted identity and enforce business rights |
| Path/method routing | Expose only needed endpoints | Protect every active MCP method |
| Rate limits, body size, SSE connections | Block excessive traffic | Enforce tighter limits at app/service layer |
| Tool permissions | Cannot be fully inferred from generic URL | Enforce tool/user/tenant and business impact |

### 9.2. When the Proxy Adds CORS

Never leave an overly permissive CORS rule at the proxy (such as `Access-Control-Allow-Origin: *` for all origins) while assuming Spring Security restricts access. Align both layers so they never return conflicting CORS headers.

Restricting a proxy to internal network traffic also does not make every MCP request trustworthy. A compromised device inside the internal network can still send requests; authentication and authorization remain essential.

### 9.3. TLS Termination and Request Origin Details

If the application receives plain HTTP from a proxy, `request.isSecure()` may be `false` even though the user connected over HTTPS to ingress. Rely only on forwarded metadata normalized by a trusted proxy to determine the public scheme. Never treat raw `X-Forwarded-For` from direct requests as proof of real client IP, and never grant permissions solely from client-supplied IPs.

## 10. Integration Testing Origin, TLS, and Bind Address

### 10.1. Testing Origin at the Filter Layer

You can test the Java filter **independently of MCP transport** with MockMvc to catch allowlist bugs before testing the full MCP flow:

```java
package dev.example.mcpsecurity;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

class McpOriginFilterTest {

    private MockMvc mvc;

    @RestController
    static class DummyEndpoint {
        @PostMapping("/mcp")
        ResponseEntity<String> mcp() {
            return ResponseEntity.ok("test only");
        }
    }

    @BeforeEach
    void setUp() {
        mvc = MockMvcBuilders
                .standaloneSetup(new DummyEndpoint())
                .addFilters(new McpOriginFilter())
                .build();
    }

    @Test
    void unknownOriginIsRejected() throws Exception {
        mvc.perform(post("/mcp")
                .header("Origin", "https://attacker.example.test"))
                .andExpect(status().isForbidden());
    }

    @Test
    void trustedOriginPassesThisFilter() throws Exception {
        mvc.perform(post("/mcp")
                .header("Origin", "https://assistant.example.test"))
                .andExpect(status().isOk());
    }

    @Test
    void nullOriginIsRejected() throws Exception {
        mvc.perform(post("/mcp")
                .header("Origin", "null"))
                .andExpect(status().isForbidden());
    }

    @Test
    void prefixAttackIsRejected() throws Exception {
        mvc.perform(post("/mcp")
                .header("Origin",
                        "https://assistant.example.test.attacker.invalid"))
                .andExpect(status().isForbidden());
    }
}
```

**Test-scope warning:** `isOk()` above passes only because **DummyEndpoint in standalone MockMvc has no Spring Security attached**. It proves only that the Origin filter allows the request onward. In the real application, a request lacking a bearer token **must still be rejected** by the security chain. Run Spring Security tests separately in a context with real auth config and valid mocked identities.

### 10.2. Testing HTTPS and Certificates

In a test HTTPS environment with valid certificates:

```bash
# Check handshake, trust chain, and URL.
curl -v https://mcp.example.test/mcp
```

Output may be 401 or method-not-allowed when no bearer token or valid MCP payload is sent. First confirm TLS handshake, certificate subject/SAN, CA trust, and routing to the right endpoint.

Never use `curl -k` or "trust all certificates" client settings as an operational workaround. For self-signed certs in test environments, add the test CA to the trust store or use `--cacert` with a CA you control.

### 10.3. End-to-End Test Scenarios

| Test Case | Configuration / Scenario | Expected Result |
|---|---|---|
| Valid TLS | Cert matches hostname/CA, no auth yet | TLS passes; HTTP auth returns 401 |
| TLS hostname mismatch | Client calls a name absent from SAN | Handshake/hostname verification fails |
| Untrusted CA | Self-signed cert not in trust store | Client refuses connection |
| External HTTP access disallowed | MCP binds loopback only | Direct TCP connections from other hosts fail |
| Local browser sends unknown Origin | `Origin: https://attacker.example.test` | Rejected by Origin filter |
| Valid Origin, invalid token | Approved frontend, bad JWT | Still rejected by authentication |
| Missing Origin, no token | Non-browser MCP client omits Origin | Still rejected by authentication |
| Prefix-spoofed Origin | `https://assistant.example.test.attacker.invalid` | Blocked |
| `null` Origin | Opaque-origin page | Blocked |
| CORS preflight from valid source | `OPTIONS` with allowlisted Origin | Preflight handled per config; grants no tool permission |
| CORS preflight from unknown source | `OPTIONS` with non-allowlisted Origin | Rejected by CORS / Origin filter |
| Authenticated POST MCP | Protocol-valid `initialize`/`tools/list` | Server responds per capabilities and permissions |
| GET SSE if supported | Long-lived stream connection | Enforces auth, Origin check, and timeouts |
| DELETE session if supported | Session termination | Enforces auth/Origin checks; cannot delete others' sessions |
| Public HTTPS proxy / loopback backend | Proxy and app on same host | Public HTTPS works; backend hidden from external interfaces |
| Proxy and app in different containers | Backend wrongly binds `127.0.0.1` | Unreachable; fix controlled private-network binding |
| Spoofed Forwarded header | Client sends `X-Forwarded-Proto: https` | Cannot spoof scheme or identity |
| Unauthorized write tool | User has token but lacks permission | Backend rejects without committing |
| Exposed legacy SSE endpoint | Only `/mcp` protected | Test catches unprotected route and demands fix |

### 10.4. Evaluating Test Results at the Right Layer

A request can receive HTTP 403 from the **Origin filter**, **Spring Security authorization**, or **backend authorization**. A bare 403 status does not show which layer rejected it. Internal logs should record structured reason codes/traces without leaking secrets:

```text
event=mcp.request.denied
reason=origin_not_allowed
method=POST
path=/mcp
connection=knowledge-http
trace_id=trace-7fa
```

Avoid logging full bearer tokens, cookies, raw request bodies, or private data. With STDIO, log to stderr and never interleave logs with JSON-RPC on stdout.

## 11. Lab: Securing an MCP Server Locally and Behind a Proxy

### 11.1. Requirements

Prepare a Spring Boot MCP Server with a read-only tool `get_catalog_item(sku)` and an MCP Client/host consuming it. Select a compatible Java/Spring Boot/Spring AI version set, the HTTP transport MCP Server starter, and Spring Security.

To avoid transactional risk, use **mock data**, never production secrets or real write tools. The goal is **securing the connection**, not building a full business system.

### 11.2. Part A — Local Host Protection

1. Bind the MCP Server to `127.0.0.1` on a dedicated development port.
2. Confirm the real MCP path (e.g., `/mcp`) and HTTP methods supported by your starter.
3. Add `McpOriginFilter` with a single development frontend origin such as `http://localhost:5173` **only in the local profile**.
4. Ensure non-browser clients omitting `Origin` still undergo authentication.
5. Use MockMvc to test valid, invalid, `null`, and prefix-spoofed Origins.
6. Run `ss` or `Get-NetTCPConnection` to inspect bind addresses. From another host in the test network, confirm the port is unreachable directly.
7. Enable safe logging without recording tokens or sensitive tool payloads.

### 11.3. Part B — Moving to HTTPS

1. Create a valid test certificate for your chosen hostname and provision the matching CA.
2. Enable TLS directly in Spring Boot **or** deploy a trusted HTTPS reverse proxy.
3. Verify certificate names, CA trust, timeouts, hostnames, and MCP paths.
4. Add token authentication and confirm unauthenticated requests are rejected.
5. If serving a cross-origin frontend, configure exact CORS for the approved Origin without wildcards.
6. Test POST requests and SSE GET/DELETE if your server actually supports those methods.
7. Verify the proxy never forwards client-supplied `Forwarded` or `X-Forwarded-*` headers directly into the application.

### 11.4. Part C — Testing Permission Boundaries

1. Create one user/token with catalog read rights and one without.
2. Verify the server refuses catalog data for invalid or wrong-audience tokens.
3. If adding a mock write tool, require confirmation and check backend ACLs independently of Origin.
4. Simulate a `server.address: 0.0.0.0` misconfiguration inside a test network and document the expanded surface; **never test this on production hosts**.
5. Build an evaluation table specifying which layer blocked each request: TLS, Origin, JWT, backend permission, or network.
6. Verify MCP Client/`ChatClient` behavior when the server rejects connections or returns errors: the app must state it could not access the data rather than fabricating results.

### 11.5. Passing Criteria

| Criterion | Evidence |
|---|---|
| Transport identified | Distinguishes STDIO, Streamable HTTP, and legacy HTTP+SSE |
| TLS accurate | Client verifies certificate, hostname, and trust chain |
| Origin validated | Unknown and `null` Origins blocked; valid Origins still require auth |
| CORS properly scoped | Only approved frontends can read cross-origin responses |
| No unintended open ports | Loopback or private-network bind with firewall/NetworkPolicy |
| Trusted proxy | Forwarded headers controlled; backend not directly exposed |
| Authn separated from authz | Valid JWT alone is insufficient for out-of-scope data |
| No fake security | Session ID, `serverInfo`, and Origin are never treated as user identity |
| Failures testable | Distinguishes certificate, connection, Origin, auth, and tool errors |
| No info leakage | Logs free of tokens/secrets and out-of-scope data |

## 12. Common Misconceptions to Avoid

- **"MCP running on localhost is completely safe."** False: local browsers, DNS rebinding, and co-located processes remain attack surfaces.
- **"With HTTPS enabled, Origin checks are unnecessary."** False: TLS does not block requests from unauthorized web origins.
- **"A valid `Origin` means the user is logged in."** False: Origin is not an authenticated identity.
- **"CORS automatically blocks all malicious requests."** False: CORS primarily governs browser response reads and does not replace server-side checks.
- **"Only POST matters; GET SSE and DELETE don't."** False: every supported MCP HTTP method must be protected.
- **"`0.0.0.0` always means public Internet exposure."** Not necessarily: firewalls/networks control routing, yet it widens the listening interface.
- **"Binding `127.0.0.1` inside a container still allows ingress from another container."** False in standard container networking; bind the proper private interface.
- **"`X-Forwarded-Proto: https` proves the request used TLS."** False if the header can come from an untrusted source.
- **"Using `curl -k` is how you handle production certificates."** False: disabling TLS checks eliminates endpoint verification.
- **"A valid JWT grants permission to call every tool."** False: you still need audience, scope, and business authorization checks.
- **"Having an MCP Session ID means the caller is authenticated."** False: session IDs never replace user identity.
- **"STDIO also needs SSL and an Origin filter."** No: STDIO itself is not HTTP; restrict process/OS privileges and secure any separate outbound network connections the process makes.
- **"Adding Spring Security automatically secures every MCP endpoint."** Not necessarily: check exact paths, methods, filter chains, and legacy endpoints.
- **"403 always means missing business permission."** No: it may stem from Origin, authentication/authorization, or a proxy; trace per layer.

## 13. Summary

To protect a **Spring AI MCP HTTP** connection, combine three layers aligned with your deployment architecture:

1. **TLS/HTTPS** protects and verifies the transport channel, including across reverse proxies and multi-hop networks.
2. **Origin validation** rejects unlisted web origins, forming an essential defense against unwanted browser requests and DNS rebinding; it is neither CORS nor authentication.
3. **Bind address / network boundaries** ensure the MCP Server listens only on intended interfaces, backed by firewalls, ingress rules, or NetworkPolicies.

Alongside these, always enforce **user-, tool-, and resource-level authentication and authorization**, sanitize proxy/forwarded headers, bound request sizes and timeouts, and test failure scenarios. For STDIO, security centers on OS processes and privileges. When every layer is verified, `ChatClient` and the MCP Client can integrate tools, resources, and prompts over a far more trustworthy channel without leaving doors open to sensitive systems or data.
