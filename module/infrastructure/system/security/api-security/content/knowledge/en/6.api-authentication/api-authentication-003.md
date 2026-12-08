# Bearer Tokens and the Risks of Token Theft

A bearer token is a credential that allows whoever holds the token to prove access rights to an API. In requests, clients typically send the token in the `Authorization` header as `Bearer <token>`. This usage is convenient for web apps, mobile apps, service-to-service communication, and API gateways, but it carries a core risk: **anyone who obtains a valid bearer token can use it within its scope of permissions and lifetime**.

A bearer token does not inherently prove that the sender is the original account owner. Servers typically verify only that the token is valid and still active. If a token is copied from a browser, device, log, proxy, or monitoring system, the party holding it can replay requests as the legitimate user. Therefore, API security must protect tokens across their entire lifecycle: issuance, storage, transmission, verification, renewal, revocation, and monitoring.

## 1. What Is a Bearer Token?

A bearer token is a credential following the bearer model: the right to use the token belongs to whichever party holds it. The client does not need to sign every request with a separate key to prove it owns the token. This makes integration simple, but it also makes protecting token secrecy a critical requirement.

A request typically looks like:

```http
GET /api/v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJ...<access-token>
Accept: application/json
```

The `Authorization` header carries the access token. The server verifies the token, builds an authentication context, and proceeds to check permissions for the endpoint, method, object, and business rules.

Do not send bearer tokens in query strings such as:

```http
GET /api/v1/orders?access_token=<token>
```

URLs frequently appear in browser history, access logs, proxy logs, analytics, monitoring systems, and sometimes in `Referer` headers. HTTPS protects tokens in transit between connection endpoints, but it does not stop URLs from being recorded by endpoint systems. Use the `Authorization` header per the API contract and configure all intermediary layers not to log token values.

## 2. Access Tokens and Refresh Tokens

In many OAuth 2.0 or OpenID Connect systems, a client can receive two types of tokens with different purposes:

| Type | Purpose | Protection Characteristics |
|---|---|---|
| Access token | Call resource servers/APIs | Typically short-lived, with restricted permissions and audience |
| Refresh token | Request new access tokens when an access token expires | Longer lifecycle; must be stored carefully with proper rotation/revocation mechanisms |

Access tokens are sent to APIs to access resources. Refresh tokens should typically be sent only to the authorization server/token endpoint; do not send refresh tokens to resource APIs. If a refresh token is stolen, an attacker can continuously obtain new access tokens until the token is revoked, expires, or reuse detection blocks it.

Not every system uses refresh tokens. Some applications require users to log in again after the access token expires; others use server-side sessions or a Backend-for-Frontend (BFF) to keep tokens on the server. The choice depends on client type, sensitivity, and UX requirements.

## 3. Tokens Can Be Opaque Tokens or JWTs

"Bearer" describes how a credential is used, not the token format. Two common formats are opaque tokens and JWTs.

### Opaque Tokens

An opaque token is a string that does not carry a claim structure readable directly according to a public format. Resource servers usually verify the token via an introspection endpoint or a trusted lookup mechanism. The authorization server can revoke tokens centrally, and resource servers receive updated status according to cache policies.

The advantage is that token details and state are managed server-side; clients do not need to inspect token contents. The trade-off is that introspection can add latency and depends on the availability of the authorization server or cache.

### JWT Access Tokens

JWT (JSON Web Token) is a format for representing claims. A JWT typically has three Base64URL parts separated by dots: header, payload, and signature. The payload is readable after Base64URL decoding; the signature verifies integrity and issuer according to configured algorithms and keys. A signed JWT is not the same as an encrypted JWT.

Illustrative payload example:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders.read orders.update",
  "iat": 1795000000,
  "exp": 1795000900
}
```

Common claims have the following meanings:

| Claim | Meaning | Required Verification |
|---|---|---|
| `iss` | Issuer that issued the token | Must match a trusted issuer |
| `sub` | Subject, the entity the token represents | Map to an identity per system convention |
| `aud` | Audience, intended recipient of the token | Must contain the current API/resource server |
| `exp` | Expiration time | Reject expired tokens |
| `nbf` | Not-before validity start time | Reject tokens not yet valid |
| `iat` | Issued-at timestamp | Can be used to enforce token age policies |
| `scope` or `scp` | Granted permission scopes | Translate into functional permissions per API policy |
| `jti` | Token identifier | Useful for anti-replay/revocation only when the system stores and checks it accordingly |

Never trust a payload merely because the JWT can be decoded. The resource server must verify the signature using configured keys and algorithms, check issuer, audience, timestamps, and other required conditions. Do not accept algorithms or keys arbitrarily chosen by the token. With signed JWTs, never place passwords, secrets, or sensitive personal data in the payload because signatures do not hide contents.

JWTs allow resource servers to verify tokens locally without looking them up on every request, but claims inside a token may continue to be accepted until expiration unless an additional revocation or state-check mechanism exists. Both opaque tokens and JWTs can be used as bearer tokens; format does not alter the principle that whoever obtains the token can use it.

## 4. Why Token Theft Can Lead to Account Takeover

When a server receives a valid bearer token, it generally cannot tell whether the sender is the original client or someone who just copied the token. If the token is still valid, has the right audience, and holds matching scopes, the request may be accepted.

For example, a user logs into an application and receives an access token with `orders.read`. An attacker obtains that token and sends:

```http
GET /api/v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <stolen-access-token>
Accept: application/json
```

If the token is still valid and the API lacks additional measures binding the token to a specific client or session, the server may process the request as the user's request. If the token has broad permissions such as `admin`, the impact can be far more severe.

Risk depends on permission scope, token lifetime, data accessibility, and permitted actions. An access token limited to `orders.read` with audience `orders-api` has a different impact than an administrative token valid across multiple services. Therefore, reducing the impact of token exposure requires combining secrecy protection with restricted permissions and lifetimes.

## 5. Pathways Where Tokens Can Leak

Tokens can leak at multiple layers of a system, not only during network transit.

### Client-Side Storage

- Web apps storing tokens in `localStorage` or `sessionStorage` risk leaking tokens if an XSS vulnerability allows malicious scripts to execute in that origin.
- Cookies without `HttpOnly` can be read by JavaScript. Cookies lacking `Secure` risk being sent over insecure connections in certain configurations.
- Mobile apps storing tokens in unprotected files, databases, or storage risk token theft if the device is rooted/jailbroken, compromised by malware, or backups are exposed.
- Desktop apps, extensions, or development environments may write tokens to config files, clipboards, crash dumps, or command history.

### Logs and Observability Systems

Reverse proxies, API gateways, web servers, APM agents, distributed tracing, application logs, and analytics systems can record full request headers if filtering is not configured. When `Authorization` is logged, anyone or any system with log read access inadvertently gains the ability to use the token.

Do not log raw tokens in logs, traces, metric labels, exception messages, or audit events. If event correlation is needed, use a request ID or a properly hashed token fingerprint; never use the real token value as a log identifier.

### Compromised Devices and User Sessions

Malware, shared devices, browsers with malicious extensions, compromised computers, or hijacked OS accounts can expose tokens in memory or storage. Logging out in the UI does not guarantee tokens are revoked if the server continues accepting old tokens.

### Transmission and Configuration Errors

- Sending tokens over HTTP instead of HTTPS can allow third parties on the network path to observe or modify requests.
- Misconfigured TLS, untrusted proxies, or terminating TLS across incorrect boundaries can expose tokens at intermediaries.
- Putting tokens in URLs, redirects, or shared links increases the places where tokens may appear.
- Overly broad CORS policies do not directly expose every bearer token, but they can amplify the impact of XSS or a malicious web app when combined with cookies/credentials and flawed browser policies.

### Human Copying and Operational Workflows

Tokens can be pasted into tickets, chats, emails, screenshots, documentation guides, or code examples. Long-lived shared test credentials can also become entry points. Treat tokens as secrets equivalent to authentication credentials, and never put real tokens into documentation or support channels.

## 6. Reducing the Risk of Token Theft

No single control protects every client type. Combine transport, storage, browser, device, and operational security.

### Enforce Transport Protection

Transmit access tokens only over HTTPS with properly configured TLS. Do not allow clients to downgrade to HTTP on authenticated endpoints. For web apps, use HSTS on appropriate domains so browsers prefer HTTPS. If TLS terminates at a load balancer or gateway, protect the hop from the gateway to the service according to your infrastructure trust model.

### Store Tokens According to Client Type

**Server-side apps or BFF:** keep access tokens and refresh tokens on the server; the client holds only a session cookie. Cookies should have `Secure`, `HttpOnly`, appropriate `SameSite`, and narrow `Domain`/`Path` scope. Since browsers send cookies automatically, implement CSRF protection for state-changing requests.

**Browser apps calling APIs directly:** keeping tokens in memory reduces persistence in long-term storage, though active XSS can still steal them. `localStorage` persists across reloads and is accessible from JavaScript, so an XSS flaw can read the token. No client-side storage choice replaces preventing XSS through output encoding, a proper Content Security Policy, dependency hygiene, and script controls.

**Mobile apps:** use platform secure storage such as Android Keystore or iOS Keychain, restrict access permissions, and avoid saving tokens in logs, config files, or unprotected backups. Device protections and runtime risk detection can supplement security, though they should not be treated as absolute proof that a device is clean.

**Service-to-service:** store credentials in a secret manager or key management system, grant least privilege to service accounts, and avoid embedding long-lived tokens in source code, container images, or environment variables captured in diagnostic dumps.

### Reduce Token Privileges

Access tokens should have:

- A specific audience for the target resource server.
- Minimum scopes or permissions needed for the function.
- Short lifetimes aligned with risk and user experience.
- A clear subject representing the user or service account.
- Necessary claims for access decisions, avoiding stuffing unnecessary personal data or unrelated details.

Do not issue a system-wide admin token to an application that only needs to read a single resource type. If an application must call multiple APIs, consider separate tokens per audience or token exchange so each service receives only the permissions it needs.

### Limit the Window of Token Abuse

Short-lived access tokens bound the window during which an exposed token can be used. However, short lifetimes do not immediately revoke tokens on their own and do not solve stolen refresh tokens. Balance token lifetime against API sensitivity, refresh capability, and operational requirements.

## 7. Verifying Bearer Tokens at the Resource Server

The resource server must validate tokens before executing business logic. For JWTs, the process typically includes:

1. Parse the token within supported format and size limits; reject malformed tokens.
2. Verify the signature using trusted keys and statically configured allowed algorithms.
3. Check `iss` matches the trusted authorization server.
4. Check `aud` includes the current API.
5. Check `exp`, `nbf`, and clock skew per policy.
6. Check token type and required claims per the system profile.
7. Map scopes/roles to functional permissions, then check object- and property-level permissions in the service.

For opaque tokens, the resource server typically calls an introspection endpoint over an authenticated connection to verify the token is active and retrieve metadata/permissions. If caching introspection results, set cache duration aligned with revocation requirements; caching too long allows revoked tokens to remain accepted during that interval.

Never accept a token solely because its signature is valid. A JWT issued for `billing-api` must not be accepted at `orders-api` if the audience does not match. Do not blindly treat any `role` or `admin` claim in the payload as authority if issuer, audience, schema, and claim mapping are not explicitly defined.

## 8. JWT Verification Example with Spring Security

Spring Security Resource Server supports Bearer JWT verification via `oauth2ResourceServer().jwt()`. Configuring an issuer allows the framework to retrieve metadata and public keys from the authorization server via supported mechanisms.

Basic configuration example:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.com
```

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/actuator/health").permitAll()
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
        .build();
}
```

In production, besides signature, issuer, and expiration, the resource server must verify audience. Example validator adding audience `orders-api`:

```java
@Bean
JwtDecoder jwtDecoder(
        @Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}") String issuer) {

    NimbusJwtDecoder decoder = NimbusJwtDecoder.withIssuerLocation(issuer).build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience().contains("orders-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Required audience is missing", null));

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));

    return decoder;
}
```

This is an illustrative example; appropriate Spring Security OAuth2 imports matching the project version are required. `NimbusJwtDecoder.withIssuerLocation` uses the issuer's metadata/JWK endpoint to configure the decoder; the issuer must be a trusted address. The application must also verify token type, algorithms, claims, and scope policy according to the actual authorization server.

After authentication, functional permissions must still be checked. Example:

```java
@EnableMethodSecurity
@Configuration
class MethodSecurityConfiguration {}
```

```java
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
@GetMapping("/api/v1/orders/{orderId}")
public OrderResponse getOrder(@PathVariable UUID orderId) {
    return orderService.getVisibleOrder(orderId);
}
```

`SCOPE_orders.read` is only a functional permission. `getVisibleOrder` must still verify that the user or service account is allowed to view that specific `orderId`, tenant, and returned fields. Token authentication does not replace object/property-level authorization.

## 9. Refresh Token Rotation and Token Revocation

When using refresh tokens, the authorization server can issue a new refresh token on each use and invalidate the old one. This mechanism is called refresh token rotation. If an old token is reused after rotation, the server can treat it as a sign of token theft and revoke the entire token family or require re-authentication per policy.

A refresh token design must address:

- Is the token bound to a specific client, user, device, or session?
- Does every refresh issue a new token and invalidate the old one?
- How does the server track token family state and detect reuse?
- Do logout, password change, account lock, or compromise detection revoke refresh tokens?
- How are inactivity timeouts and maximum session lifetimes defined?

Revoking JWT access tokens requires careful consideration because resource servers may verify JWTs locally without querying the authorization server. Options include short-lived access tokens, denylists by `jti` or token identifier, checking token version/session state, introspection, or centralized revocation mechanisms. Each option carries trade-offs in latency, scalability, and revocation immediacy.

Client-side logout only deletes tokens from the client's storage. If a token has already been copied, that copy can still be used until it expires or is rejected by the server. Therefore, sensitive logouts should combine refresh token/session revocation with policies limiting access token lifetime.

## 10. Sender-Constrained Tokens: Reducing the Value of Copied Tokens

Bearer tokens can be used by anyone holding them. Sender-constrained tokens add proof that the request was sent by a client possessing a key or certificate bound to the token.

Two common mechanisms:

- **Mutual TLS (mTLS):** the client authenticates to the server with a certificate; the token can be bound to the client's certificate. An attacker who copies only the token without the matching private key will find it difficult to use the token over another connection.
- **DPoP (Demonstrating Proof of Possession):** the client generates a proof signed by its private key for each request, typically bound to the method, URI, timestamp, and token. The resource server checks the proof, key, and replay protections per the DPoP profile.

These mechanisms add implementation and key-management complexity, but they reduce the impact of simple token theft. They do not fully protect against a compromised device or process holding the private key. If an attacker controls an active client, they can instruct the client to sign or send requests on their behalf.

## 11. Responding to Suspected Token Exposure

When a token is discovered in logs, tickets, chats, lost devices, or anomalous requests, treat it as a compromised credential:

1. Identify token type, issuer, subject, audience, scopes, issuance time, and remaining lifetime using secure data sources. Do not paste the token into public analysis tools or ordinary communication channels.
2. Revoke associated refresh tokens/sessions and invalidate the access token via the system's mechanisms. If the token is a self-verifying JWT, evaluate denylisting, introspection, or other emergency measures.
3. If the token was written into logs or tickets, restrict access, delete/redact data per retention procedures, and handle copies across related systems.
4. Inspect audit logs by subject, client, audience, IP, user agent, route, and timestamp; search for anomalous requests, out-of-scope object access, or sensitive actions.
5. Assess what data was read, modified, or exported; follow incident response and notification procedures per organizational policy.
6. Issue new credentials after resolving the root cause of the leak; require users or services to re-authenticate when needed.
7. Fix the leakage point such as header logging, XSS, insecure storage, misconfigured proxies, or secret sharing practices.

Do not merely remove the token from a UI and consider the incident closed. Verify the old token is actually no longer accepted at relevant resource servers and check any refresh tokens that could mint new tokens.

## 12. Monitoring Token Usage

Logs and telemetry should aid anomaly detection without storing secrets. Useful fields to record:

- Subject or service identity in an appropriate identifier format.
- Client ID, issuer, audience, and mapped scopes.
- Route template, method, authentication/authorization outcome, and status code.
- Request ID, timestamp, network source per trust policy, and appropriate device signals.
- Counts of rejected tokens, failed refreshes, refresh token reuse, or unusual activity.

Never log raw bearer tokens, refresh tokens, secrets, passwords, or full `Authorization` headers. If detecting the same token across multiple locations is required, use an HMAC fingerprint generated with a dedicated monitoring key and restrict access. Do not place sensitive fingerprints into high-cardinality metric labels.

Signals worth investigating include the same session appearing from two geographically impossible locations in a short interval, sudden spikes in request volume, repeated invalid token attempts, unusual scopes, or bulk object access. IP addresses and user agents can legitimately change due to mobile networks, VPNs, or proxies; do not automatically conclude a token is stolen from a single signal alone.

## 13. Bearer Token Protection Checklist

- [ ] Transmit tokens only over HTTPS; never place tokens in paths, queries, URLs, or shareable content.
- [ ] Reverse proxies, gateways, application logs, APMs, and tracing strip or mask `Authorization` headers and refresh tokens.
- [ ] Tokens are stored according to the client model; browsers, mobile apps, and services do not keep credentials in insecure storage or files.
- [ ] Access tokens have minimum required audience, scopes, and lifetimes.
- [ ] Resource servers verify signature/active state, issuer, audience, expiration, and token type per policy.
- [ ] Signed JWTs are not mistaken for encrypted tokens; no secrets are placed in payloads.
- [ ] Functional, object, and property permissions are checked after token authentication.
- [ ] Refresh tokens have rotation, reuse detection, lifetime limits, and proper revocation when used.
- [ ] Logout, account locking, and incident response have clear token revocation or lifetime-limiting procedures.
- [ ] Consider DPoP or mTLS when token theft/replay risk is high enough and clients can manage keys safely.
- [ ] Alerts and response procedures exist when tokens appear in logs or exhibit anomalous usage.

## Conclusion

Bearer tokens give APIs a convenient way to authenticate requests, but the right to use a token is tied to possessing it. If a token is copied, an attacker can replay requests until the token expires or is rejected by the server. Reduce risk with HTTPS, secure storage, no token logging, narrow audience/scope/lifetime, complete token verification, refresh and revocation management, and sender-constrained tokens for high-security systems. After authentication, the API must still enforce authorization by endpoint, object, property, and business state.
