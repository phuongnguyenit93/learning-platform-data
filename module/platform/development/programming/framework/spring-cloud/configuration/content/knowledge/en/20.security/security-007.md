# Restricting Exposure, Access Permissions, and CSRF per Administrative Endpoint

Spring Cloud Config Server and Config Clients expose several operational endpoints: reading configuration, encrypting/decrypting secrets, refreshing the `Environment`, broadcasting events over the Bus, and receiving webhooks from Git. These endpoints carry different levels of sensitivity. Enabling all endpoints and letting everyone share a single admin account means one misconfiguration or leaked credential could allow callers to read secrets, decrypt data, or refresh the entire system.

Proper protection separates three layers. **Exposure** determines which endpoints are published over HTTP. **Authentication and authorization** determine who can call which endpoint, with which HTTP method, and within what scope. **CSRF** protects state-changing requests when browsers automatically attach credentials such as session cookies. These layers complement one another; enabling exposure does not grant access, and successful authentication does not automatically make a POST request safe against CSRF.

This lesson teaches how to design an endpoint allowlist, authorize by path and HTTP method, isolate a `SecurityFilterChain` for administrative APIs, apply CSRF according to credential type, protect webhooks, and test an access matrix.

After this lesson, you will be able to:

- Distinguish endpoint exposure from authentication and authorization.
- Expose only strictly necessary administrative endpoints.
- Create separate permissions for reading configuration, encrypting, decrypting, refreshing, and webhooks.
- Restrict permissions by HTTP method and destination path.
- Organize separate `SecurityFilterChain` instances for administrative APIs and browser UIs.
- Understand when CSRF must be kept and when it can be waived for bearer-token APIs.
- Protect endpoints on a management port, internal network, and broker.
- Test 401, 403, CSRF failures, and out-of-scope access cases.

## 1. Three Endpoint Protection Layers

An endpoint should only be reachable when both the publishing policy and the security policy allow it.

| Layer | Question | Typical Mechanism |
|---|---|---|
| Exposure | Is the endpoint published over HTTP? | Actuator web exposure, routes, and network binding |
| Authentication | Who is the caller? | OAuth2/JWT, session login, mTLS, or service identity |
| Authorization | What is that identity allowed to do? | Roles, authorities, scopes, method/path matchers |
| CSRF | Could the request be sent unintentionally by a browser? | CSRF tokens, cookie policies, API credential design |

For example, exposing <code>refresh</code> in Actuator only allows the route to be served over HTTP. It does not mean everyone is allowed to call <code>POST /actuator/refresh</code>. Similarly, a logged-in account can still be rejected if it lacks refresh permissions.

CSRF addresses a different problem: a browser may automatically include a session cookie with a request triggered by a malicious site. The attacker does not need to know the cookie or read the response to make the browser submit the request. Therefore, a cookie-authenticated POST endpoint must verify a CSRF token.

## 2. Classifying Endpoints Before Granting Access

Not every Config Server endpoint carries the same level of risk.

| Endpoint or Group | Purpose | Primary Risk | Baseline Policy |
|---|---|---|---|
| <code>GET /{application}/{profile}</code> and label variants | Return `Environment` to clients | Exposes configuration or decrypted secrets | Only client identities reading their authorized scope |
| <code>POST /encrypt</code> | Encrypt plaintext | Resource abuse or arbitrary data encryption | Configuration/secret operators only |
| <code>POST /decrypt</code> | Return plaintext from ciphertext | Direct secret exposure | Highly restricted permissions, separately audited |
| <code>POST /actuator/refresh</code> | Refresh a single client | Unplanned runtime changes | Only permitted instance refresh identity |
| <code>POST /actuator/busrefresh</code> | Broadcast refresh over Bus | Impacts multiple instances | Bus operational role, scoped control |
| <code>POST /actuator/busenv</code> | Broadcast `Environment` changes | Alters runtime configuration | High privilege, audited, and destination-restricted |
| <code>POST /monitor</code> | Receive repository webhooks | Triggers refresh from external source | Signature verification and replay protection |
| <code>GET /actuator/env</code> | Inspect `Environment` | Exposes property sources and sensitive values | Do not expose publicly; restrict access |
| <code>GET /actuator/configprops</code> | Inspect bound configuration | Exposes application structure and values | Do not expose publicly; restrict access |
| <code>GET /actuator/health</code> | Health check | Exposes dependency details if overly broad | Can expose overall status publicly, hide details |

This table represents a baseline policy. Actual endpoints depend on dependencies and versions. Inspect the routes registered in your application instead of assuming every application exposes the same endpoints.

## 3. Actuator Exposure: Publish Only Needed Endpoints

Spring Boot Actuator manages endpoint exposure independently. You can configure an allowlist in <code>application.yml</code>:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

This minimal configuration typically suits applications needing health checks and basic info. If a Config Client requires HTTP refresh, add that endpoint only when operations actually use it:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
~~~

For applications participating in Spring Cloud Bus, add <code>busrefresh</code> or <code>busenv</code> according to explicit requirements:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
~~~

Do not expose <code>env</code>, <code>configprops</code>, <code>beans</code>, <code>conditions</code>, <code>mappings</code>, or <code>threaddump</code> simply because they exist. Diagnostic endpoints can reveal internal structure, resource names, connection details, or configuration values.

### Avoiding Wildcard Exposure

Avoid overly broad configurations such as:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
~~~

A wildcard exposes every web endpoint enabled by current configuration and dependencies. When adding a starter or upgrading dependencies, the set of published endpoints can silently expand without operators noticing.

If forced to use a wildcard temporarily for diagnostics, enforce strict authorization, network restrictions, a fixed time window, and verification that it is turned back off. Production should always prefer an explicit allowlist.

### Using Exclude for Explicit Blocking

Actuator supports declaring endpoints excluded from web exposure:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
        exclude: env,configprops
~~~

Specify endpoint IDs rather than full URLs. Include/exclude rules and endpoint access controls can vary by Spring Boot version; check the documentation for the version you run.

## 4. Non-Actuator Endpoints Must Be Protected Separately

A common misconception is thinking <code>management.endpoints.web.exposure</code> controls every Config Server administrative route.

The <code>/encrypt</code>, <code>/decrypt</code>, and <code>/monitor</code> routes are not standard Actuator endpoints. Including or excluding Actuator endpoints does not automatically protect them.

For example:

- <code>/encrypt</code> and <code>/decrypt</code> belong to Spring Cloud Config's encryption endpoints.
- <code>/monitor</code> belongs to the repository monitor notification receiver.
- <code>/actuator/refresh</code> and <code>/actuator/busrefresh</code> are administrative endpoints exposed via Actuator.

Inventory the application's actual routes, then write security rules for each group. Never use a blanket permit-all rule for <code>/</code> or <code>/actuator/**</code>.

## 5. Isolating a SecurityFilterChain for Administrative APIs

Spring Security allows defining multiple <code>SecurityFilterChain</code> beans with explicit ordering and matchers. This gives administrative APIs clear policies independent of browser UIs or configuration read endpoints.

The example below illustrates an administrative API accepting only OAuth2 bearer JWTs. Authorities map to scopes such as <code>SCOPE_config.encrypt</code> or <code>SCOPE_config.refresh</code> per the resource server setup:

~~~java
@Configuration
@EnableWebSecurity
public class SecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain configAdminApi(HttpSecurity http) throws Exception {
        http
            .securityMatcher(
                "/encrypt",
                "/decrypt",
                "/actuator/refresh",
                "/actuator/busrefresh",
                "/actuator/busrefresh/**",
                "/actuator/busenv",
                "/actuator/busenv/**"
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/encrypt")
                    .hasAuthority("SCOPE_config.encrypt")
                .requestMatchers(HttpMethod.POST, "/decrypt")
                    .hasAuthority("SCOPE_config.decrypt")
                .requestMatchers(HttpMethod.POST, "/actuator/refresh")
                    .hasAuthority("SCOPE_config.refresh")
                .requestMatchers(
                    HttpMethod.POST,
                    "/actuator/busrefresh",
                    "/actuator/busrefresh/**"
                ).hasAuthority("SCOPE_config.bus")
                .requestMatchers(
                    HttpMethod.POST,
                    "/actuator/busenv",
                    "/actuator/busenv/**"
                ).hasAuthority("SCOPE_config.environment.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(
                Customizer.withDefaults()
            ))
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            // Only safe when this chain accepts explicit bearer tokens,
            // without session cookies, HTTP Basic, or browser credentials.
            .csrf(csrf -> csrf.disable());

        return http.build();
    }
}
~~~

This example assumes routes share the default management base path. If you change <code>management.endpoints.web.base-path</code>, add a context path, or run Actuator on a separate port, adjust matchers to the actual routes. You can use Spring Boot's <code>EndpointRequest</code> to match Actuator endpoints by ID instead of hardcoding paths.

Key points to preserve:

- <code>@Order(1)</code> places the specialized chain ahead of general chains.
- <code>securityMatcher</code> confines this chain strictly to the listed administrative routes.
- <code>requestMatchers</code> authorizes by HTTP method and path.
- <code>anyRequest().denyAll()</code> blocks any route outside the declared matrix in this chain.
- Scopes separate encryption, decryption, refresh, and `Environment` mutation.
- CSRF is disabled solely because this example is a dedicated stateless API accepting bearer tokens and rejecting browser-sent ambient credentials.

Actual authority names depend on JWT claims and the resource server converter. If your system uses roles instead of scopes, map them explicitly and never grant one broad admin permission across all endpoints.

## 6. Deny-by-Default Rules and Matcher Ordering

In authorization, specific rules must be evaluated before general ones. For example:

~~~java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.POST, "/actuator/refresh")
        .hasAuthority("SCOPE_config.refresh")
    .requestMatchers(HttpMethod.GET, "/actuator/health")
        .permitAll()
    .anyRequest().denyAll()
)
~~~

Never place <code>anyRequest().permitAll()</code> ahead of specific rules. A catch-all rule at the end ensures newly added application routes do not accidentally become public endpoints.

Also distinguish:

- <code>securityMatcher(...)</code>: selects which requests belong to a given `SecurityFilterChain`.
- <code>requestMatchers(...)</code>: applies authorization rules to requests inside the selected chain.

If no chain matches, requests may fall through to another chain or default security settings. Always maintain a fallback chain protecting remaining routes.

Example fallback chain for an application with a browser UI:

~~~java
@Bean
@Order(2)
SecurityFilterChain browserAndConfigRead(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .requestMatchers(HttpMethod.GET, "/actuator/health")
                .permitAll()
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults());

    return http.build();
}
~~~

This fallback chain is purely illustrative. A Config Server application must add configuration read authorization based on client identity and application/profile scope. Do not leave <code>authenticated()</code> as the final rule if authenticated clients should not read every application.

## 7. Authorizing by Endpoint and HTTP Method

An identity authorized to read configuration does not necessarily have permission to decrypt secrets or refresh the entire system.

A sample permission matrix:

| Identity | Read Environment | Encrypt | Decrypt | Client Refresh | Bus Refresh | Webhook |
|---|---:|---:|---:|---:|---:|---:|
| Config Client | Yes, matching app/profile | No | No | No | No | No |
| Config Operator | Per operational scope | Yes | Upon approval | Yes | Upon approval | No |
| Secret Custodian | Not by default | Yes | Yes, highly restricted | No | No | No |
| Release Automation | Per deployed apps | No | No | Yes, per plan | Yes, per allowlist | No |
| Git Provider | No | No | No | No | No | Valid webhooks only |
| Read-only Auditor | May view masked metadata | No | No | No | No | No |

### Separating Encrypt and Decrypt

<code>/decrypt</code> returns plaintext and therefore carries higher risk than <code>/encrypt</code>. If everyone allowed to encrypt can also decrypt, a pipeline credential effectively becomes a secret-reading credential. Restrict decrypt permissions to a small group, require auditing, and consider requiring additional approval.

### Separating Local Refresh and Bus Refresh

<code>/actuator/refresh</code> affects only the instance receiving the request. <code>/actuator/busrefresh</code> emits an event capable of affecting many instances. Never grant Bus permissions just because a service account needs to refresh a single canary.

If the endpoint supports destination paths, restrict destinations in automation and log the patterns used. Permission to broadcast across the entire Bus requires stricter control than targeting a single instance.

### Protecting Configuration Read Endpoints Too

Config Server returns an `Environment` that can include decrypted secrets. Authenticate Config Clients and restrict which application/profile/label each client may read. Never let all clients read all paths merely because they live on an internal network.

## 8. What Does CSRF Protect?

CSRF (Cross-Site Request Forgery) occurs when a user's browser, already holding credentials, automatically attaches them to a request triggered from another origin.

Example:

1. An operator logs into Config Server's admin UI and holds a session cookie.
2. The operator opens an external webpage controlled by an attacker.
3. That page attempts to submit a POST to Config Server's refresh endpoint.
4. The browser may automatically attach the session cookie if cookie attributes and browser policies allow.
5. If the server checks only the session without requiring a CSRF token, the request executes with the operator's privileges.

The attacker does not need to read the response. The goal of CSRF is forcing the browser to execute an unintended action.

State-changing endpoints such as <code>POST /encrypt</code>, <code>POST /decrypt</code>, <code>POST /actuator/refresh</code>, <code>POST /actuator/busrefresh</code>, and <code>POST /actuator/busenv</code> must be evaluated based on how browsers send credentials.

## 9. When to Keep CSRF vs. When It Can Be Waived

CSRF policy must depend on actual authentication mechanics, not merely whether an endpoint is called an API.

| Access Pattern | Can Browser Auto-Send Credential? | Policy |
|---|---|---|
| Form login + session cookie | Yes | Keep CSRF and require token on state-changing requests |
| Cookie-based API session | Yes | Keep CSRF |
| HTTP Basic | Browser can auto-send cached credentials | Do not disable CSRF by default; treat as ambient credential |
| OAuth2 bearer token sent explicitly in `Authorization` header | Typically not auto-attached if token is held by client app and added to header | Can waive CSRF in a stateless chain accepting only bearer tokens |
| mTLS from browser | Browser may automatically present configured client certificate | Do not assume CSRF-exempt; assess browser auto-authentication risk |
| HMAC-signed webhook from Git provider | Does not use operator session cookies | Can waive CSRF solely on webhook route if signature and anti-replay are enforced |

### Bearer-Token APIs

An API that accepts only bearer tokens explicitly placed in headers by clients generally does not use browser ambient credentials. Inside a stateless chain dedicated to that API, CSRF can be disabled if:

- Session cookies and form login are not accepted.
- HTTP Basic is not accepted as a fallback.
- Tokens are not stored in auto-sent cookies.
- CORS allows only required origins if browser clients are supported.
- Authorization is still enforced on every endpoint.
- No browser-based routes share the chain.

Never disable CSRF application-wide just because some endpoints use bearer tokens.

### Session-Cookie Admin Interfaces

If operators access a web UI via form login or session cookies, keep CSRF enabled. In Spring Security, CSRF protection is enabled by default for unsafe methods such as POST, PUT, PATCH, and DELETE. Forms or JavaScript clients must submit the token according to the configured token repository/handler.

Never add a global CSRF exemption for administrative routes just to make `curl` commands convenient. `curl` can use bearer tokens against a separate API chain or supply a valid CSRF token and cookie when testing session flows.

## 10. Do Not Confuse CSRF with CORS

CORS controls whether JavaScript from another origin may read responses or perform certain cross-origin requests. CORS does not replace CSRF protection.

A simple request can be sent by a browser without a preflight check. Even when CORS prevents JavaScript from reading the response, the server-side action may already have executed if an authentication cookie was sent along.

Therefore:

- A CORS allowlist restricts which origins may interact under cross-origin rules.
- A CSRF token proves a state-changing request originated from an authorized application flow.
- Authorization determines whether the identity is permitted to perform the action.
- `SameSite` cookies add a defense-in-depth layer, not a complete replacement for CSRF policy if cookies are still relied upon.

Never combine <code>Access-Control-Allow-Origin: *</code> with credentials. Allow only specific required origins and never reflect arbitrary origins.

## 11. Protecting the /monitor Webhook with Its Own Signature

A Git provider can call <code>POST /monitor</code> to notify Config Server of repository changes. This is a machine-to-machine call from an external system, not an operator's browser action.

A dedicated webhook chain can waive CSRF for this route, provided it validates the HMAC signature or the provider's corresponding signature mechanism:

- Verify the signature against the raw request body before trusting the payload.
- Store the webhook secret outside the repository.
- Compare signatures in constant time.
- Check timestamps or delivery IDs to mitigate replay attacks.
- Reject malformed payloads or repositories outside an allowlist.
- Audit delivery ID, repository, verification outcome, and timestamp.
- Never log the signing secret or full payloads containing sensitive data.

Waiving CSRF does not make the webhook anonymous. The webhook signature is the sender-authentication mechanism. Disabling signature checks and exposing <code>/monitor</code> to the Internet lets anyone forge notifications and trigger refresh work.

If the webhook route shares a chain with session-based admin routes, waive CSRF strictly for webhook POST requests only when a mandatory signature-verification filter runs. Example matcher scoped by method and path:

~~~java
RequestMatcher monitorPost = request ->
    "POST".equals(request.getMethod())
        && "/monitor".equals(request.getServletPath());

http.csrf(csrf -> csrf.ignoringRequestMatchers(monitorPost));
~~~

The snippet above only excludes the webhook request from CSRF checks. It does **not** authenticate the webhook. A filter verifying HMAC, timestamp/delivery ID, and the repository allowlist must still run before the controller processes the payload. Without mandatory signature verification, do not waive CSRF on this route.

If the webhook uses a bearer token instead of HMAC, validate the token and audience/issuer per identity provider policy. Never reuse operator account credentials.

## 12. Restricting Endpoints via Management Port and Internal Networks

Actuator can be isolated onto a management port:

~~~yaml
management:
  server:
    port: 9001
    address: 0.0.0.0
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,info,refresh
~~~

In containers or orchestrators, the bind address must match how health probes and internal gateways reach the service. Do not bind to loopback if probes run from another container or host and connect over the network interface.

Port separation does not replace authentication and authorization. If port 9001 is still exposed to the Internet or reachable unrestricted from every pod, endpoints can still be abused.

Combine network layers:

- Publish the management port only on a private network.
- Restrict source access via firewalls or network policies.
- Require identity and TLS at internal gateways.
- Enforce authentication and authorization in `SecurityFilterChain`.
- Audit all state-changing operations.

For Config Server, consider a separate management port and administrative routes reachable only from the operations network. Configuration read endpoints for Config Clients remain protected under their own policy.

## 13. Controlling Information Returned by Diagnostic Endpoints

A non-state-changing GET endpoint can still leak sensitive data.

<code>/actuator/env</code> can reveal property sources, origins, and configuration values. <code>/actuator/configprops</code> can reveal bean names, prefixes, and bound values. Control both exposure and value display.

Example configuration restricting value display to authorized callers, if supported by your Spring Boot version:

~~~yaml
management:
  endpoint:
    env:
      show-values: when-authorized
    configprops:
      show-values: when-authorized
~~~

Where viewing values is unnecessary, prefer <code>never</code>. If shown when authorized, restrict the role to the appropriate operations group. Property names and origins can also be sensitive, so authorization remains mandatory even when values are masked.

For the health endpoint:

~~~yaml
management:
  endpoint:
    health:
      show-details: when-authorized
~~~

Expose only aggregate status publicly when external health probes need it. Never display database, broker, or downstream connection details to arbitrary callers.

Property names and display options can differ across Spring Boot versions. Check your version's metadata and documentation before applying.

## 14. Testing the Access Matrix

After configuring exposure and `SecurityFilterChain`, test using representative identities for each role.

| Request | Identity | Expected Result |
|---|---|---|
| GET aggregate health | Anonymous | 200 if policy permits |
| GET health details | Anonymous | Details hidden or denied |
| GET Environment | Config Client for matching app | 200 within granted scope |
| GET another application's Environment | Unauthorized Config Client | 403 or denied per policy |
| POST encrypt | Secret operator with encrypt scope | Succeeds |
| POST decrypt | Encrypt scope only | 403 |
| POST decrypt | Secret custodian with decrypt scope | Succeeds and is audited |
| POST refresh | Release automation with refresh scope | Succeeds |
| POST busrefresh broadcast | Account with local refresh scope only | 403 |
| POST busrefresh narrow destination | Authorized Bus operator | Succeeds per policy |
| POST refresh via session cookie, missing CSRF token | Logged-in operator | 403 |
| POST refresh via session cookie, valid CSRF token and permission | Authorized operator | Succeeds |
| POST webhook invalid signature | Spoofed Git provider | 401/403 or rejected |
| POST webhook valid signature, replayed delivery | Already processed webhook | Rejected or deduplicated |

Exact status codes may depend on authentication entry points, exception handlers, and gateways. What matters is behavior: anonymous callers cannot act, authenticated callers lacking permission are denied, requests missing a CSRF token cannot mutate state, and authorized identities operate only within their granted scope.

### Testing with curl

Example calling a bearer-token API with a placeholder token variable:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CONFIG_OPERATOR_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary "dummy-value-for-encryption-test" \
  https://config-admin.internal/encrypt
~~~

Never put real tokens into documentation, shared shell history, or CI logs. When testing, also verify a token lacking the required scope:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $READ_ONLY_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary "dummy-value" \
  https://config-admin.internal/encrypt
~~~

The second request must be denied because the identity only has read permissions.

## 15. Checklist Before Opening Administrative Endpoints

- [ ] Inventoried actual routes based on dependencies and version.
- [ ] Actuator uses an exposure allowlist, no wildcard exposure.
- [ ] <code>/encrypt</code>, <code>/decrypt</code>, and <code>/monitor</code> have dedicated rules; not confused with Actuator exposure.
- [ ] Environment read endpoints restrict Config Clients to their matching application/profile.
- [ ] <code>/decrypt</code> has separate permissions and stricter auditing than <code>/encrypt</code>.
- [ ] Local refresh and Bus refresh have separate authorities.
- [ ] Authorization checks both HTTP method and path/destination.
- [ ] Deny-by-default fallback covers undeclared administrative routes.
- [ ] `SecurityFilterChain` order and matchers do not overlap unexpectedly.
- [ ] Session/cookie-based admin keeps CSRF tokens for POST/PUT/PATCH/DELETE.
- [ ] CSRF is waived only in stateless API chains rejecting browser ambient credentials.
- [ ] HTTP Basic and mTLS are not assumed CSRF-exempt by default.
- [ ] Webhook `/monitor` verifies signatures, timestamps or delivery IDs, and prevents replay.
- [ ] CORS allowlist is not used as a substitute for CSRF.
- [ ] Management port is on the proper network and still enforces authentication/authorization.
- [ ] `env`/`configprops`/health details are masked or restricted by permissions.
- [ ] Tested anonymous, wrong scope, missing CSRF, authorized access, and out-of-scope access.
- [ ] Logs and audits contain no passwords, tokens, plaintext secrets, or keys.

Exposure, authorization, and CSRF address three distinct layers of risk. Start with the smallest endpoint allowlist, bind specific permissions by method and path, retain CSRF for cookie-authenticated flows, and waive CSRF only in a stateless API chain using explicit credentials. On Config Server, pay special attention to protecting <code>/decrypt</code>, refresh endpoints, the <code>/monitor</code> webhook, and Environment read endpoints; test your access matrix after every change to ensure no administrative route unintentionally widens permissions.
