# Never Return Sensitive Data to Arbitrary Origins

## 1. Why is CORS a data protection boundary in browsers?

An API may be called by many different websites and applications. When JavaScript at `https://site-a.example` calls an API at `https://api.example`, the browser treats this as a cross-origin request because the scheme, host, or port differs. If the API returns sensitive data and allows any origin to read the response, an untrusted website can use the victim's browser to read data the victim is authorized to access.

Cross-Origin Resource Sharing (CORS) is the mechanism for a server to declare which origins the browser allows to read responses. CORS relaxes the browser's Same-Origin Policy (SOP). It is a mechanism controlling response sharing to JavaScript inside the browser, not a user authentication system or business authorization layer.

For example, a victim is logged into `https://bank.example`. They open an untrusted website. That website runs JavaScript calling `https://bank.example/api/profile` with the victim's session cookie. If the API responds with `Access-Control-Allow-Origin` for the malicious website and allows credentials, JavaScript can read the account data.

Therefore, origins permitted to read responses must be selected according to actual trust relationships. Never return sensitive data to arbitrary origins merely because a request carries a valid cookie, uses HTTPS, or comes from a website with a domain name resembling the organization's domain.

## 2. What is an Origin?

An origin is defined by the tuple:

- Scheme, for example `https`.
- Host, for example `app.example.com`.
- Port, for example `443` (default ports are typically normalized when the browser serializes an origin).

The following URLs are different origins:

| URL | Origin | Reason |
|---|---|---|
| `https://app.example.com/home` | `https://app.example.com` | Standard origin. |
| `http://app.example.com` | `http://app.example.com` | Scheme differs from HTTPS. |
| `https://admin.example.com` | `https://admin.example.com` | Different host. |
| `https://app.example.com:8443` | `https://app.example.com:8443` | Different port. |
| `https://app.example.com/settings` | `https://app.example.com` | Path is not part of the origin. |

An origin does not include the path, query, or fragment. Two websites sharing a root domain on different subdomains are still cross-origin. The *same-site* concept used in `SameSite` cookies differs from *same-origin*; the two concepts must not be used interchangeably.

The `Origin` header is sent by browsers to indicate the origin initiating the request in applicable cases. A `null` value can appear from certain opaque origin contexts such as sandboxed documents or special schemes. Do not treat `null` as a trusted internal origin.

## 3. How do browser Same-Origin Policy and CORS work?

SOP restricts how a document/script reads resources from another origin. CORS lets the server relax that restriction in a controlled way using response headers. The browser inspects the headers and decides whether JavaScript may read the response.

Important point: in some cases, the browser still sends the cross-origin request while withholding the response from JavaScript if CORS denies it. Simple requests can be sent without preflight. Consequently, CORS is not a CSRF countermeasure and does not guarantee a request causes no side effects.

### Simple requests

Requests meeting CORS-safelisted method/header/content-type conditions can be sent directly. For instance, a traditional form POST or certain GETs can be sent even when JavaScript on the other origin is barred from reading the response.

If the server executes data-modifying operations relying solely on session cookies, a malicious website can attempt to send cross-site requests. The browser may block reading the response, yet the request can still reach the server. Therefore, APIs using cookies need dedicated CSRF protection.

### Preflight requests

For non-simple requests, the browser typically sends an `OPTIONS` request first to ask the server whether the origin, method, and request headers are allowed.

For example, the browser wants to send `PATCH` with `Authorization` and `Content-Type: application/json`:

```http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
```

The server may respond:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
```

After the preflight is accepted, the browser sends the actual request. Preflight is a check of permission to perform that type of cross-origin request in the browser; it does not replace authentication or authorization on the actual request. The server must authenticate and authorize the actual request as usual.

## 4. Important CORS response headers

| Header | Meaning | Security note |
|---|---|---|
| `Access-Control-Allow-Origin` | Origin allowed to read the response, or `*` when appropriate. | Never reflect arbitrary origins; never use `*` for credentialed responses. |
| `Access-Control-Allow-Credentials` | Lets the browser share responses for requests in `include` credentials mode when set to `true`. | Valid value is the string `true`; no `*` substitute. |
| `Access-Control-Allow-Methods` | Methods allowed for cross-origin requests. | Declare only needed methods. |
| `Access-Control-Allow-Headers` | Permitted request headers. | Do not broaden arbitrarily; explicitly list `Authorization`, `Content-Type`, or genuinely required custom headers. |
| `Access-Control-Expose-Headers` | Non-safelisted response headers readable by JavaScript. | Expose only required headers; do not leak internal metadata. |
| `Access-Control-Max-Age` | Duration the browser may cache preflight results. | Long values delay policy changes taking effect on clients. |
| `Vary: Origin` | Tells caches the response may change based on `Origin`. | Required when CORS response headers are generated dynamically from request origin. |

`Access-Control-Allow-Origin` must contain a single specific valid origin or `*`; never a comma-separated list. If allowing multiple origins, the server must validate the request origin against an allowlist and return the exact approved origin for that request.

## 5. Allow only identified and trusted origins

For APIs returning sensitive data, maintain an explicit origin allowlist by environment and purpose. Example:

```text
Production:
  https://app.example.com
  https://admin.example.com

Staging:
  https://staging-app.example.com
```

Every origin needs an owner and a justification for reading responses. Do not place experimental domains, preview deployments, or user-created domains into the production allowlist without ownership and lifecycle verification controls.

### Exact origin matching

An origin allowlist should match by normalized scheme, hostname, and port. Avoid simple string checks such as:

```java
// Unsafe: an attacker can use evil-example.com.
if (origin.endsWith("example.com")) {
    allow();
}
```

If allowing a group of subdomains is genuinely required, parse the origin and verify DNS label boundaries while explicitly specifying scheme and port. For example, `app.example.com.attacker.test` is not a subdomain of `example.com`; `evil-example.com` is not `example.com` either.

Do not accept wildcards like `*.example.com` unless every subdomain has the same trust level. A forgotten legacy subdomain, a CNAME pointing to an external service, or a subdomain takeover can turn a broad allowlist into a data-exfiltration path.

### Do not reflect Origin arbitrarily

A dangerous pattern is taking the `Origin` header verbatim and assigning it to `Access-Control-Allow-Origin` without checking:

```http
Origin: https://attacker.example

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://attacker.example
Access-Control-Allow-Credentials: true
```

If the response contains sensitive data and the browser sends the victim's credentials, the attacker's website can read the response. This is a common CORS misconfiguration vulnerability.

Never use "if `Origin` is present, echo it back" logic. If the origin is not in the allowlist, do not return `Access-Control-Allow-Origin` for it. For sensitive endpoints, browser requests may be rejected under a separate policy, but do not confuse missing CORS headers with authorization: the server still needs permission checks and CSRF protection.

### Be cautious with `Origin: null`

Do not add `null` to the allowlist just to make an iframe, file, or local environment work. Many unrelated contexts can have an opaque origin serialized as `null`; allowing it can grant response read access to unintended documents. Use specific HTTPS origins for application environments and separate development configuration.

## 6. Wildcards and credentialed requests

For credentialed responses, the server must not use `Access-Control-Allow-Origin: *`. Browsers reject this wildcard when the request is in `include` credentials mode. The server must return the exact verified origin from the allowlist along with:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

In JavaScript, requests using cross-site cookies may be sent with `credentials: "include"`:

```javascript
const response = await fetch("https://api.example.com/api/profile", {
  method: "GET",
  credentials: "include",
  headers: {
    "Accept": "application/json"
  }
});

const profile = await response.json();
```

Enable credentialed CORS only for origins genuinely requiring cookies or browser-managed credentials. If the API uses a bearer token explicitly placed by JavaScript in the `Authorization` header and does not rely on cookies/browser credentials, `allowCredentials` can usually stay `false` while still permitting the `Authorization` header via `Access-Control-Allow-Headers`. Distinguish CORS credentials mode from whether a request carries a header named `Authorization`.

When using cross-site cookies, cookies typically need `SameSite=None; Secure` so browsers send them in cross-site contexts, though browser cookie policies and third-party-cookie restrictions can still apply. Do not view CORS headers as a way to toggle cookies; configure cookies and CSRF separately.

## 7. CORS is not CSRF protection

Cross-Site Request Forgery (CSRF) exploits browsers automatically sending credentials (often cookies) to a website where the user is logged in. CORS primarily decides whether JavaScript at another origin can read the response. The two mechanisms solve different problems.

For example, a malicious website can send a simple form POST to a money transfer endpoint. If the browser attaches the session cookie and the server does not check CSRF, the transfer may execute even though JavaScript cannot read the response.

For APIs using cookies/sessions:

- Use framework-appropriate CSRF tokens for state-changing operations.
- Configure `SameSite` on cookies by use case; `Strict`/`Lax` where possible, `None; Secure` only when cross-site is truly required.
- Validate `Origin` or `Referer` server-side for state-changing requests per policy; handle missing headers explicitly.
- Do not perform data modifications via `GET`/`HEAD`.
- Use content types and custom headers per contract, without treating preflight as the sole CSRF measure.
- Still authenticate and authorize by principal, object, and tenant.

With bearer tokens not automatically sent by browsers like cookies, the CSRF model can differ; nevertheless, protect tokens from XSS, avoid storing long-lived tokens in easily readable locations, and still apply CORS allowlists to limit which websites can read responses.

## 8. CORS does not replace authentication or authorization

Non-browser clients such as `curl`, server-to-server applications, or custom scripts can send requests with any `Origin` header or omit `Origin`. These clients are not constrained by browser CORS enforcement. Therefore, CORS cannot prevent them from accessing the API.

Every endpoint must still:

- Authenticate access tokens, sessions, API keys, or workload identities per contract.
- Check functional permissions, object ownership, tenant, and permitted fields.
- Validate requests and enforce resource limits.
- Protect state-changing operations against CSRF if credentials are automatically sent by browsers.
- Return the minimum necessary data; do not use CORS to hide data an endpoint should not return in the first place.

If an API is strictly backend-to-backend, CORS does not need to be enabled. An endpoint lacking CORS is not safe against non-browser callers; network controls, authentication, and authorization are required.

## 9. Caching and `Vary: Origin`

If the server selects `Access-Control-Allow-Origin` based on the request's `Origin`, responses can differ across origins. Intermediate caches must know that `Origin` is a dimension distinguishing representations.

Example:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

If `Vary: Origin` is missing, a shared cache may store a response generated for an allowed origin and serve it to a request from another origin. Exact behavior depends on cache keys and proxy/CDN configuration; do not assume all caches differentiate by `Origin` automatically.

For personal or sensitive data, consider:

```http
Cache-Control: private, no-store
```

Do not allow CDNs/shared caches to store responses tied to cookies or per-user data without designing appropriate cache keys, authorization, and invalidation. CORS does not stop caches from storing data.

## 10. Configuring CORS in Spring Security

Example Spring configuration using a specific origin allowlist:

```java
@Configuration
public class CorsConfig {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of(
            "https://app.example.com",
            "https://admin.example.com"
        ));
        config.setAllowedMethods(List.of("GET", "POST", "PATCH", "DELETE"));
        config.setAllowedHeaders(List.of(
            "Authorization",
            "Content-Type",
            "X-CSRF-TOKEN",
            "X-Request-ID"
        ));
        config.setExposedHeaders(List.of("X-Request-ID"));
        config.setAllowCredentials(true);
        config.setMaxAge(Duration.ofMinutes(10));

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
```

Enable CORS integration in the Spring Security filter chain:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .cors(Customizer.withDefaults())
        // Keep CSRF configuration aligned with the application's credential type.
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll())
        .build();
}
```

This example uses `allowCredentials(true)` assuming the browser needs to send cookies/sessions. If the API uses only bearer tokens in the `Authorization` header without browser-managed credentials, consider `false`. Do not set `allowedOrigins("*")` together with `allowCredentials(true)`. Also do not use `allowedOriginPatterns("*")` to bypass wildcard restrictions; broad patterns can still reflect untrusted origins.

CORS must be processed in the right order so `OPTIONS` preflight requests are not rejected by authentication filters before the CORS handler runs. Exact setup depends on the Spring Security version and gateway/proxy deployment; avoid enabling CORS at multiple layers with conflicting policies. Choose one clear point of management and test the final response the browser actually receives.

## 11. Designing allowlists by environment and tenant

Allowed origins can differ across local development, staging, and production. Do not share a broad dev list with production.

- Production contains only HTTPS origins confirmed by an owner.
- Localhost origins belong only in separate development configurations, never in production by default.
- Preview deployments require registration, expiration, and owner verification; do not automatically trust all preview subdomains.
- If each tenant has a custom domain, verify domain ownership before adding the origin and revoke it when the domain is no longer tied to the tenant.
- Do not let a tenant register an origin and immediately read another tenant's data; origin allowlist and tenant authorization are separate policies.
- Audit expired domains, DNS/CNAME records, unmanaged subdomains, and subdomain takeover risks.

If the allowlist is stored in a database, editing the allowlist is a security-sensitive action: it requires admin authorization, auditing, appropriate approval, origin validation, and a revocation workflow. Never take the origin list from the request body of the request currently being processed.

## 12. Common CORS mistakes

| Anti-pattern | Risk | Fix |
|---|---|---|
| Echoing any `Origin` value | An attacker's website can read responses, especially with credentials. | Match against an exact allowlist before returning ACAO. |
| `Access-Control-Allow-Origin: *` on sensitive data | Every origin can read uncredentialed responses; unsuitable for private data. | Allow only necessary origins; do not use wildcards for personal data. |
| Wildcard with `Allow-Credentials: true` | Browsers reject the CORS response; operators may try echoing origins and create a vulnerability. | Return a verified exact origin. |
| Allowing `Origin: null` | Unrelated opaque origins may be accepted. | Reject `null`; use specific origins. |
| `endsWith("example.com")` | Can accept `evil-example.com`. | Parse origin and check exact host/label boundaries. |
| Allowing all subdomains | Subdomain takeover or hosts with different trust levels can read data. | Specific origin allowlist or strict subdomain management. |
| Treating CORS as authorization | Non-browser clients bypass CORS; objects/tenants are not checked. | Authentication and authorization at the API/service. |
| Treating CORS as CSRF protection | Simple requests can still be sent and produce side effects. | CSRF tokens, SameSite, Origin/Referer checks, and method semantics. |
| Dynamic ACAO missing `Vary: Origin` | Caches can serve responses with CORS headers for the wrong origin. | Add `Vary: Origin`; configure safe caching. |
| Allowing all methods/headers | Expands browser API call capabilities beyond what is needed. | Declare only required methods/headers. |
| Exposing all response headers | JavaScript reads metadata or unnecessary headers. | Expose a minimal header allowlist. |
| Preflight blocked by auth filter | Browser does not send actual request despite valid caller. | Handle CORS/preflight in proper order; actual requests must still authenticate. |

## 13. Testing CORS and sensitive data

Testing must verify both response headers and actual browser behavior. Simply calling the API with `curl` does not test browser enforcement; integration tests with browser automation should cover critical flows.

| Test case | Request/condition | Expected result |
|---|---|---|
| Allowed origin | Request from `https://app.example.com`. | Returns exact `Access-Control-Allow-Origin` per policy. |
| Disallowed origin | Request from `https://attacker.example`. | Does not return ACAO for that origin; JavaScript cannot read response. |
| Lookalike spoofed origin | `https://app.example.com.attacker.test` or `https://evil-example.com`. | Does not match allowlist. |
| Different scheme/port | HTTP instead of HTTPS or unusual port. | Rejected if not in allowlist. |
| `null` Origin | Sent from sandboxed/opaque-origin context. | Disallowed unless an evaluated special use case exists. |
| Credentialed request | Allowed origin sends cookie with `credentials: "include"`. | Exact ACAO and `Access-Control-Allow-Credentials: true`; cookie policy still enforced. |
| Wildcard credential | Test ACAO `*` with credentials. | Configuration flagged by tests; browser rejects credentialed response. |
| Preflight | OPTIONS with allowed method/headers. | Returns policy-compliant methods/headers and reasonable max-age. |
| Out-of-allowlist method/header | Request asks for `PUT` or unknown header. | Preflight is not approved. |
| CSRF | External website sends form/simple request to state-changing endpoint. | CSRF defense rejects it; no side effects created. |
| Cache variation | Two different origins call through CDN/shared cache. | Responses do not leak CORS headers or data across origins; `Vary`/cache policy correct. |
| Non-browser caller | Call API with client setting or omitting `Origin`. | Authentication/authorization still determines access rights. |
| Tenant isolation | Valid origin, but user requests out-of-scope object/tenant. | Denied by authorization; CORS does not grant data access. |
| Error responses | API returns 401/403/500 to an allowed origin. | Consistent CORS headers if frontend needs to read errors; no stack traces/sensitive data leaked. |

Verify response bodies, cookies, exposed headers, cache behavior, and side effects. An origin unable to read a response may still have triggered an action if CSRF protection is missing.

## 14. Monitoring and incident response

Record origins, routes, methods, allow/deny decisions, preflight results, credential modes as needed, request IDs, and response statuses. Never log cookies, access tokens, CSRF tokens, or sensitive data.

Monitor:

- Requests from origins outside the allowlist and sudden volume spikes.
- Newly added origins, broadened wildcards/patterns, or `null` being enabled.
- Changes to CORS policy at the gateway, application, CDN, or reverse proxy.
- Preflight failure rates, actual request failure rates, and credential errors.
- Expiring allowlisted domains/subdomains, DNS/CNAME changes, or takeover risks.
- Sensitive responses being publicly cached or missing `Vary: Origin`.
- CSRF failures and state-changing requests from cross-site contexts.

When discovering that an unknown origin was permitted to read data, narrow the allowlist immediately, inspect access logs and caches/CDNs, identify exposed sensitive endpoints/fields, assess potentially used credentials/sessions, and revoke/rotate if needed. If an allowlisted domain is compromised, remove the origin or pause integration, remediate domain ownership, and review requests during the exposure window.

## 15. Checklist before allowing an origin

- [ ] Does the origin have an owner, use case, and specific business justification?
- [ ] Is the origin identified exactly by scheme, host, and port?
- [ ] Are domains/subdomains controlled by the organization and free of takeover risk?
- [ ] Are arbitrary `Origin` echoing, broad wildcards, and `Origin: null` avoided?
- [ ] Is credentialed CORS enabled only for needed origins using an exact ACAO?
- [ ] Are methods, request headers, and exposed response headers restricted?
- [ ] Does dynamic ACAO have `Vary: Origin` and an appropriate cache policy?
- [ ] Does the API still authenticate, enforce object/tenant authorization, and return minimal data?
- [ ] Do cookies/sessions have appropriate `SameSite`/`Secure` and do state-changing requests have CSRF protection?
- [ ] Is preflight handled properly while actual requests remain authorized?
- [ ] Do browser tests cover valid origins, unknown origins, credentials, preflight, CSRF, and caching?
- [ ] Is there auditing/alerting when the allowlist or CORS policy changes?

Allow only identified, managed origins with a genuine need to read responses. CORS should be configured with exact origin allowlists, minimal credential modes, methods, and headers; caches must honor `Vary: Origin`. CORS does not replace authentication, authorization, or CSRF protection. For sensitive data, the server must still check permissions on every endpoint and object while returning only the data the caller is authorized to receive.
