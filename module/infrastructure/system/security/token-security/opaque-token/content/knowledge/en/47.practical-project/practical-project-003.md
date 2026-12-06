# Storing Tokens Securely

## 1. The Project Problem

An access token is a credential representing API access permissions. With an **opaque access token**, the token string does not expose claims for the Resource Server to read directly; the Resource Server sends the token to the Authorization Server via introspection to receive its status and permitted metadata. Being opaque does not make the token less sensitive: anyone who obtains a valid Bearer token can use it within the scope the token permits.

**Storing tokens securely** means designing the entire lifecycle of storing, transmitting, using, expiring, revoking, and deleting tokens across each component. At least three storage locations must be distinguished:

1. **Authorization Server (AS):** stores token state for introspection and revocation.
2. **OAuth client/BFF application:** stores access tokens or refresh tokens to call APIs on behalf of the user.
3. **Resource Server (RS):** typically only receives the token in a request, verifies it via introspection, and may cache the result for a limited time.

These locations have different purposes and trust levels. A single storage rule should not be applied to all three.

The project builds a Backend for Frontend (BFF) web application that calls the Orders API using opaque tokens. The browser only holds a session cookie; the BFF keeps OAuth credentials on the server side; the AS stores secure token lookup records; the RS receives the Bearer token over HTTPS and introspects it with the AS.

### 1.1. Learning Objectives

After the project, learners can:

- Explain why an opaque token remains a valuable secret as a Bearer credential.
- Choose appropriate token storage locations for browser, mobile, backend, AS, and RS.
- Design random tokens with sufficient entropy and store a lookup digest instead of the raw token at the AS.
- Protect tokens that must be stored at the BFF using encryption at rest and key management.
- Use HttpOnly/Secure cookies for the BFF session, along with CSRF protection.
- Avoid putting tokens into URLs, logs, traces, analytics, crash reports, or support tickets.
- Design expiry, refresh rotation, revocation, cache TTL, and leak incident handling.
- Verify that tokens do not appear in unauthorized storage or telemetry.

### 1.2. Lab Deliverables

A prototype implementation needs to include:

| Component | Expected Outcome |
| --- | --- |
| Web browser | Holds only a session cookie; JavaScript cannot read the cookie |
| BFF | Manages OAuth login and calls the Orders API server-side |
| Session store | Stores sessions under controlled configuration; session ID is rotated after login |
| Authorized-client store | Tokens are encrypted at rest; only the required service is allowed to decrypt |
| Authorization Server | Generates random tokens; stores digest and metadata for introspection |
| Resource Server | Receives token via Authorization header, introspects, and enforces audience/scope |
| Telemetry | Does not log raw tokens, refresh tokens, cookies, or Authorization headers |
| Tests | Includes positive, negative, expiry, revocation, CSRF, and secret-leakage checks |

## 2. Threat Model: Where Can Tokens Leak?

A token is a secret that can be copied. An attacker does not need to decode an opaque token or know its internal structure; they only need to obtain the token string and send it to the corresponding resource while the token is still valid.

### 2.1. Assets to Protect

| Asset | Impact When Compromised |
| --- | --- |
| Access token | Unauthorized API calls until expired, revoked, or blocked by sender constraint |
| Refresh token | Can request new access tokens; impact usually lasts longer than an access token |
| BFF session cookie | Hijacks the user session while the cookie/session remains valid |
| Client secret/private key | Impersonates the OAuth client or calls privileged endpoints |
| Encryption key/KMS permission | Mass decryption of stored tokens |
| Introspection response/cache | Corrupts authentication decisions if tampered with or used stale |
| Backup/database dump | Exposes tokens, metadata, subjects, or client-user relationships |

### 2.2. Common Leak Vectors

- XSS reading tokens from `localStorage`, `sessionStorage`, or JavaScript memory.
- Malicious browser extensions, developer console, source maps, or debug output.
- URL query strings stored in browser history, proxy logs, analytics, and Referer headers.
- Reverse proxies, API gateways, APM agents, or HTTP clients logging full headers.
- Exception messages containing request headers or introspection form bodies.
- Database dumps, snapshots, backups, cache dumps, or crash dumps.
- Container environments, process arguments, heap dumps, and CI artifacts.
- Support tickets/chats containing real tokens copied to reproduce bugs.
- Session fixation, cookie theft, CSRF, or compromised endpoint devices.
- Overly broad secret store/KMS read permissions or keys shared across multiple applications.

Do not assume that an unpredictable token equals secure storage. Entropy protects against token guessing; it does not protect a token that has already been stolen.

### 2.3. Protection Principles

1. **Minimize copies:** store tokens only in components that genuinely need to use them.
2. **Minimize lifetime:** short-lived access tokens; refresh tokens with rotation and inactivity limits.
3. **Limit privileges:** scope, audience, client, and tenant only as broad as required by the use case.
4. **Protect in transit:** HTTPS/TLS and never put tokens in URLs.
5. **Protect at rest:** hash tokens at the AS; encrypt tokens that need recovery at the BFF/client store.
6. **Minimize access rights:** service identity, database roles, KMS permissions, and secret access following least privilege.
7. **Do not leak through telemetry:** redact before logging, tracing, or sending analytics.
8. **Make revocation possible:** know which tokens/grants/sessions need revoking and measure propagation time.

## 3. Choosing Storage by Client Type

Not every application needs to hold access tokens in the same place.

| Application Type | Recommended Storage | What to Avoid |
| --- | --- | --- |
| Browser with BFF | Tokens server-side; browser holds an opaque HttpOnly/Secure session cookie | Putting access/refresh tokens in localStorage |
| SPA without BFF | Prefer tokens in memory; Authorization Code + PKCE; minimize persistence | Long-term token storage in localStorage/sessionStorage |
| Native mobile | OS-protected Keychain/Keystore or secure storage | Unencrypted SharedPreferences/plain files/databases |
| Desktop native | OS credential vault/keychain | Config files or logs containing tokens |
| Backend service | Secret manager or encrypted authorized-client store; prefer workload identity where appropriate | Hard-coding tokens/secrets in source or images |
| Authorization Server | Store token lookup digest and necessary metadata | Storing raw opaque tokens if only lookup is needed |
| Resource Server | Process token in memory for request duration; cache metadata with TTL if needed | Persisting raw tokens or logging Authorization headers |

### 3.1. Browser: Prefer BFF

In the BFF model:

- The browser logs in with the BFF.
- The BFF performs the OAuth Authorization Code flow and keeps access/refresh tokens server-side.
- The browser only receives a session cookie with protective attributes.
- The browser calls BFF endpoints; the BFF calls the Resource Server using the access token.
- The BFF does not return access tokens or refresh tokens to JavaScript.

The session cookie is the BFF session credential, not the OAuth access token. If the cookie is stolen, the session can still be hijacked, so TLS, cookie flags, session rotation, idle timeout, absolute timeout, and CSRF defense are required.

### 3.2. SPA Without BFF

If architecture forces an SPA to call resources directly:

- Use Authorization Code + PKCE and exact redirect URIs.
- Keep access tokens in memory as briefly as possible.
- Do not persist refresh tokens in Web Storage if safer alternatives exist.
- Use refresh token rotation/sender-constraining and inactivity expiry as supported by the AS.
- Apply Content Security Policy, output encoding, dependency hygiene, and XSS controls.
- Do not treat memory storage as immune to XSS: malicious scripts running in the origin can still read in-use tokens.

### 3.3. Mobile and Desktop

Use OS-managed secret stores:

- iOS: Keychain with an accessibility class appropriate to the device/app lifecycle.
- Android: Android Keystore to protect keys; store ciphertext/token references in app storage per design.
- Desktop: Windows Credential Manager/DPAPI or macOS Keychain/Linux secret service depending on platform.

Check backup, device migration, rooted/jailbroken devices, app reinstall, screen lock, and logout behavior. Do not roll custom encryption algorithms or bundle a static key inside the app; a key embedded in the binary can be extracted.

## 4. Project Architecture: BFF + Opaque Token

### 4.1. Overall Flow

```mermaid
flowchart LR
    B[Browser] -->|HTTPS + session cookie| F[BFF]
    F -->|OAuth access token over TLS| R[Orders Resource Server]
    R -->|RFC 7662 introspection over TLS| A[Authorization Server]
    A --> D[(Token digest + metadata)]
    F --> S[(Encrypted session / authorized-client store)]
    K[KMS / Secret Manager] --> F
    K --> A
```

The browser does not see the access token. The BFF needs to retrieve the token to call the Orders API; the AS needs to look up the token to answer introspection requests. The AS and BFF therefore use two different storage mechanisms.

### 4.2. Roles and Trust Boundaries

| Component | Responsibility | Sensitive Data Permitted to Process |
| --- | --- | --- |
| Browser | Render UI and hold session cookie | Session cookie |
| BFF | OAuth client, session management, API proxy | Access/refresh tokens when calling APIs |
| AS | Issue, introspect, revoke tokens | Raw token at issuance/introspection time; digest and metadata stored long-term |
| RS | Enforce authentication/authorization | Bearer token in request and principal metadata |
| KMS | Manage encryption keys | Key material per policy; applications should not export master keys |
| Secret manager | Supply credentials to workloads | Client secret, private key reference, certificate |

Each service must have its own identity. The RS caller credential used to authenticate the BFF/RS to the AS is not a user access token. Do not use the BFF client secret as a user token.

### 4.3. Design Decisions

- The logical audience of the Orders API is configured at the AS/client/RS; do not infer it from the request hostname.
- Tokens have minimal scopes, such as `orders.read` and `orders.write`.
- Access tokens have short expiry aligned with risk and operational capacity.
- The BFF stores authorized-client tokens as ciphertext, with a key version to support rotation.
- The AS stores an HMAC digest of random tokens for lookup.
- The RS does not store raw tokens; caching (if used) uses a keyed fingerprint and hard TTL.
- Logout invalidates the BFF session and performs grant/token revocation per policy.
- When the AS is unavailable and cache misses, the RS does not create successful authentication.

## 5. Generating Opaque Tokens and Storing at the Authorization Server

### 5.1. Tokens Must Have High Entropy

Opaque tokens should be generated using a cryptographically secure random number generator (CSPRNG). A common choice is 32 random bytes, equivalent to 256 bits of entropy, then encoded with URL-safe Base64 without padding.

Java example:

```java
private static final SecureRandom SECURE_RANDOM = new SecureRandom();

static String newOpaqueToken() {
    byte[] random = new byte[32];
    SECURE_RANDOM.nextBytes(random);
    return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(random);
}
```

The generated string is a bearer credential. Return it only over a TLS channel to authorized clients. Do not use timestamps, predictable UUIDs, user IDs, emails, database sequences, or standard PRNGs as tokens.

### 5.2. Store Digest Instead of Raw Token

The AS needs to look up tokens when the RS calls introspection. For high-entropy random tokens, the AS can store a SHA-256 digest or HMAC-SHA-256 lookup value instead of the raw token.

Illustrative HMAC lookup example:

```java
byte[] lookupValue = hmacSha256(
        tokenLookupKey,
        token.getBytes(StandardCharsets.US_ASCII)
);
```

- `tokenLookupKey` is a secret key managed in KMS/secret manager.
- The DB stores the lookup value, key version, and metadata.
- When introspection receives a raw token over TLS, the AS recomputes the lookup value and finds the record.
- Do not store raw tokens in the DB just to enable introspection.
- Do not use the token lookup HMAC key for encryption or session signing.

For low-entropy tokens, a digest cannot rescue a weak design; the entropy source must be fixed. Slow password hashing such as bcrypt/Argon2 is usually unnecessary for 256-bit random tokens and increases lookup cost; tokens are not user-chosen passwords.

### 5.3. Metadata to Store

Illustrative schema:

| Field | Purpose |
| --- | --- |
| `token_lookup_value` | Digest/HMAC used to look up the token |
| `lookup_key_version` | HMAC key version to support rotation |
| `issuer_id` | Issuer owning the token |
| `subject_ref` | Subject reference, not necessarily direct PII |
| `client_id` | OAuth client issued the token |
| `audience` | Intended resource for the token |
| `scope` | Granted permissions |
| `issued_at`, `expires_at` | Issuance and expiration timestamps |
| `revoked_at` | Revocation timestamp if any |
| `grant_ref` | Link to the authorization grant/session |
| `status_version` | Version for cache invalidation/audit |

It is unnecessary to store every claim if the AS can construct the introspection response from minimal metadata. Limit PII; use internal subject references and restrict table read permissions.

### 5.4. Indexing, Lookup, and Key Rotation

- Create a unique index on `token_lookup_value` within the appropriate issuer/key version scope.
- Do not use raw tokens as primary keys or put them into query logs.
- When rotating the HMAC key, store the version of the lookup value. During transition, the AS can compute lookups across active key versions; do not arbitrarily break introspection for live tokens.
- Since raw opaque tokens do not necessarily expose a key version, the AS needs a bounded way to choose a key: use a non-secret version marker in the token or try the configured set of active key versions. The marker only selects a candidate key; the HMAC lookup must still match before the token is recognized.
- Retain old keys only as long as needed to process already-issued tokens; once tokens expire/are revoked and migration completes, retire old keys per procedure.
- Records can be re-indexed via a controlled migration if the AS has enough information to recompute; if only digests are stored, new digests cannot be computed without the raw token. Therefore, design the rotation plan before issuing tokens.
- Do not store key material in the same DB alongside digests.

### 5.5. Introspection and Revocation

When receiving an introspection request, the AS:

1. Authenticates the RS caller per client authentication/mTLS policy.
2. Validates the request schema and token input.
3. Computes the lookup digest by key version.
4. Finds the token record and checks issuer, expiry, revocation, and grant status.
5. Returns `active: true` with permitted metadata, or `active: false`.
6. Records an audit event without the raw token.

Upon revocation, the AS updates authoritative state. The RS cache may still hold positive entries until hard TTL or an invalidation event; therefore short expiry, bounded cache TTL, and revocation propagation must be part of the security contract.

## 6. Storing Access Tokens at the BFF

The AS stores digests for lookup; the BFF needs the original token to send in the Authorization header. Therefore the BFF must be able to recover the token, but only when calling resources.

### 6.1. Do Not Store Plaintext Tokens in the Database

If the BFF uses a persistent database/session store, store ciphertext instead of plaintext tokens. An authorized-client record may contain:

| Field | Content |
| --- | --- |
| `principal_ref` | User/session reference |
| `registration_id` | OAuth client registration |
| `access_token_ciphertext` | Encrypted access token |
| `access_token_nonce` | Nonce/IV per AEAD algorithm |
| `access_token_key_version` | Key version or KMS key reference |
| `access_token_expires_at` | Expiry |
| `refresh_token_ciphertext` | Encrypted refresh token, if issued |
| `refresh_token_nonce` | Separate nonce/IV |
| `refresh_token_key_version` | Separate key version |
| `updated_at` | Audit/rotation support |

Do not reuse nonces with the same key for algorithms requiring nonce uniqueness. Use standard cryptography libraries and AEAD such as AES-GCM or ChaCha20-Poly1305 per platform/policy. Do not invent custom algorithms.

### 6.2. Envelope Encryption

A commonly used pattern:

1. KMS manages the key-encryption key (KEK).
2. The application requests or generates a data-encryption key (DEK).
3. The DEK encrypts the token using AEAD.
4. KMS wraps the DEK with the KEK.
5. The DB stores the ciphertext, nonce, wrapped DEK, key reference/version, and required metadata.
6. When an API call is needed, the BFF is authorized to unwrap the DEK, decrypt in memory, and send the request over TLS.
7. Clear plaintext from the usage scope as soon as possible; do not write to temporary files or logs.

Disk/database encryption is an additional defense layer, but it does not replace field-level encryption when the threat model requires protecting snapshots/dumps or limiting DBA access. The running application must still be permitted to decrypt, so a runtime or KMS permission compromise can still expose tokens.

### 6.3. Decryption Access Control

- Only the BFF workload identity is permitted to decrypt BFF tokens.
- The RS does not need permission to read the BFF authorized-client store.
- Operations staff must not be able to read raw tokens via dashboards or SQL consoles.
- KMS key policies are separated by environment and service.
- Audit all anomalous decrypt calls; do not log plaintext.
- Do not share keys across dev, staging, and production.
- Back up ciphertext and wrapped keys per policy; test restore without exporting key material.

### 6.4. Tokens Exist Only in Memory During API Calls

Processing flow:

```text
Load authorized-client record
  -> Check token expiry / refresh policy
  -> Decrypt token into process memory
  -> Send Authorization: Bearer <token> over TLS
  -> Discard request-local plaintext reference
```

Do not pass tokens via query parameters, paths, redirect URLs, or undefined custom headers. Do not return tokens to the browser in JSON responses. Do not cache plaintext tokens in singleton/global variables without explicit justification, bounds, and clearing mechanisms.

## 7. Protecting the BFF Session Cookie

The browser still needs a credential to bind requests to the BFF session. The session cookie must be configured as a secret.

### 7.1. Cookie Flags

| Attribute | Goal |
| --- | --- |
| `HttpOnly` | JavaScript cannot read the cookie via `document.cookie` |
| `Secure` | Cookie is sent only over HTTPS |
| `SameSite=Lax` or `Strict` | Reduces cross-site CSRF; choose based on login/redirect flow |
| Host-only cookie | Do not set a broad `Domain` unless subdomain sharing is required |
| `Path=/` | Use only the path appropriate for the application |
| Lifetime | Idle timeout and absolute timeout aligned with risk |

Do not put access tokens or refresh tokens directly inside cookies readable by JavaScript. The session cookie should contain a random session identifier; state and OAuth tokens remain server-side.

### 7.2. CSRF and CORS

Cookies are automatically sent by the browser with requests, so the BFF requires CSRF protection for state-changing operations.

- Keep Spring Security's CSRF protection for browser sessions.
- Use a CSRF token pattern suited to the UI (e.g., synchronizer token or properly designed cookie/header pattern).
- Validate Origin/Referer as defense-in-depth, not as a replacement for CSRF tokens.
- Do not enable wildcard CORS with credentials.
- Allowlist only necessary origins.
- GET/HEAD must not perform mutations.
- `SameSite` is not a standalone control; OAuth redirect flows may affect the Lax/None choice.

### 7.3. Session Lifecycle

- Rotate the session ID after login and after privilege elevation to prevent session fixation.
- Logout must invalidate the server-side session and delete the cookie.
- Enforce idle timeout and absolute timeout.
- Limit concurrent sessions if required by the business.
- Upon detecting compromise, revoke the session and associated grants/refresh tokens per policy.
- Do not allow session IDs to appear in URLs or access logs.

## 8. Spring Boot Configuration for BFF

The following examples are a skeleton for a Servlet application with Spring Security OAuth2 Client. Adjust endpoints, registrations, redirect URIs, and API clients to match your actual AS.

### 8.1. Session Cookie Properties

```yaml
server:
  servlet:
    session:
      cookie:
        http-only: true
        secure: true
        same-site: lax
        path: /
```

In production, serve the entire application over HTTPS and enable HSTS at the ingress/application per architecture. If the app runs behind a reverse proxy, trust forwarded headers only from authenticated/configured proxies; do not let clients spoof scheme/host.

### 8.2. OAuth Client Registration

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          orders-bff:
            provider: company-as
            client-id: orders-bff
            client-secret: ${ORDERS_BFF_CLIENT_SECRET}
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - orders.read
        provider:
          company-as:
            issuer-uri: https://auth.example.com
```

This is an illustrative configuration. Request only genuinely needed scopes. Obtain secrets from a secret manager/deployment environment injection; do not commit real secrets. Public clients use PKCE without a client secret; a BFF confidential client must authenticate per AS registration.

### 8.3. SecurityFilterChain

```java
@Bean
SecurityFilterChain bffSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/", "/assets/**", "/login/**",
                             "/oauth2/**").permitAll()
            .anyRequest().authenticated()
        )
        .oauth2Login(Customizer.withDefaults())
        .oauth2Client(Customizer.withDefaults())
        // Keep CSRF protection for browser-cookie authenticated requests.
        .csrf(Customizer.withDefaults())
        .build();
}
```

Do not disable CSRF merely to make API testing convenient. If a machine-to-machine endpoint does not use cookies/sessions, split security chains by matcher and explicit contract instead of disabling CSRF application-wide.

### 8.4. Authorized-Client Persistence

Spring OAuth2 Client requires an `OAuth2AuthorizedClientRepository` or `OAuth2AuthorizedClientService` to store authorized clients. The in-memory service suits simple local/test setups but is not HA persistence for production.

When using a JDBC/session store:

- Verify the schema/version used by your Spring Security version.
- Do not assume token columns are automatically field-encrypted.
- Use a custom persistence adapter or database encryption design to store ciphertext.
- Only the BFF has permissions to read records and call KMS decrypt.
- Handle concurrent refreshes to avoid two requests rotating a refresh token simultaneously.
- Delete the authorized client on logout/revocation.
- Ensure token responses and exceptions are not logged.

Do not enable plaintext persistence and rely solely on the database residing in a private subnet.

### 8.5. BFF Calling the Resource Server

The BFF retrieves the authorized client for the authenticated principal, then uses the access token in memory for server-to-server requests. Pseudocode:

```java
OAuth2AuthorizeRequest authorizeRequest =
    OAuth2AuthorizeRequest
        .withClientRegistrationId("orders-bff")
        .principal(authentication)
        .build();

OAuth2AuthorizedClient client =
    authorizedClientManager.authorize(authorizeRequest);

if (client == null) {
    throw new IllegalStateException("OAuth authorization unavailable");
}

String accessToken = client.getAccessToken().getTokenValue();

return webClient.get()
    .uri(ordersApiBaseUrl + "/orders")
    .headers(headers ->
        headers.setBearerAuth(accessToken))
    .retrieve()
    .bodyToMono(OrderPage.class);
```

This snippet illustrates the flow, not a complete persistence adapter. `ordersApiBaseUrl` must come from trusted configuration; do not take the host from user input. Do not log `accessToken`, request headers, or the full client object. For mutating API calls, add timeouts, idempotency keys, and retry policies with proper semantics.

## 9. Resource Server Receiving and Processing Tokens

The RS receives the token from the header:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

The RS should:

- Accept only HTTPS at the trusted boundary.
- Parse the Bearer scheme strictly and reject malformed/duplicate headers per policy.
- Call the configured fixed introspection endpoint, authenticating the RS caller separately.
- Verify `active` is Boolean and enforce issuer, audience, expiry, scope, and tenant/object ACLs.
- Not decode opaque tokens like JWTs.
- Not persist raw tokens in the database.
- Redact the Authorization header in reverse proxies, application logs, traces, and exceptions.
- Return errors with clear semantics: invalid token differs from introspection dependency unavailable.

### 9.1. Bounded Introspection Caching

If caching is needed to reduce AS load:

- Use an HMAC fingerprint of the token as the cache key instead of the raw token.
- Distinguish issuer/resource/RS caller/policy context when responses depend on those factors.
- Positive TTL must not exceed token expiry and must satisfy the revocation freshness SLO.
- Do not use sliding TTL to extend positive decisions indefinitely.
- Provide an invalidation path or explicitly accept bounded revocation delay.
- Cache miss when the AS is unavailable must fail closed.
- Do not share positive entries across RS instances with different resource/caller contexts.

### 9.2. Do Not Log Tokens

A safe log entry can record:

```text
event=oauth_introspection
issuer=company-as
resource=orders-api
result=active
reason=none
request_id=...
latency_ms=...
token_fingerprint=HMAC-truncated-value
```

The fingerprint serves only for correlation, not as a token substitute. Use a dedicated HMAC key, truncate length, and control access and retention. Do not log subject/email if unnecessary. Do not use fingerprints or token IDs as high-cardinality metric labels.

## 10. Refresh, Expiry, Logout, and Revocation

### 10.1. Access Token

- Access tokens have expiry aligned with risk and introspection capacity.
- The BFF checks expiry before calling resources and requests refresh from the authorized-client manager per policy.
- Do not extend token lifetime by altering expiry or cache metadata.
- If a token expires, the AS must issue a new token under a valid grant.

### 10.2. Refresh Token

Refresh tokens carry higher value because they can obtain new access tokens.

- Store refresh tokens in secure storage/encrypted server-side stores.
- Enable rotation if supported by the AS; each refresh uses a new token.
- Detect reuse of rotated refresh tokens and revoke the token family/grant per policy.
- Enforce absolute lifetime and inactivity limits.
- Bind refresh tokens to the appropriate client/session/consent.
- Do not send refresh tokens to the Resource Server.
- Do not log token endpoint requests/responses.

### 10.3. Logout

BFF logout must at minimum:

1. Invalidate the server-side session.
2. Delete the session cookie in the browser with matching Path/Domain attributes.
3. Delete or revoke the authorized client per policy.
4. Call the AS revocation endpoint for refresh/access tokens when supported by the flow and AS.
5. Handle revocation errors per policy: the local session must still be closed; audit pending revocation state if safe retry is needed.

Deleting the browser cookie while leaving the server-side session intact still leaves a stolen session usable. Conversely, deleting only the DB record without invalidating a distributed cache can leave the session active on another node.

### 10.4. When a Token Is Compromised

- Revoke the token or related grant/session at the AS.
- Revoke the refresh token family if theft is suspected.
- Invalidate the BFF session and positive caches at the RS/gateway where possible.
- Determine scope: issuer, client, subject, audience, tenant, timestamp, and accessed resources.
- Rotate client secrets/private keys if workload credentials were exposed.
- Scrub tokens from tickets/logs/traces/artifacts per retention and incident policy; preserve needed evidence without continuing to spread secrets.
- Inspect access/audit logs for unauthorized usage.
- Re-issue tokens through a valid flow; do not "unrevoke" old tokens.

## 11. Managing Encryption Keys and Secrets

### 11.1. Key Separation

| Key | Purpose | Do Not Use For |
| --- | --- | --- |
| KMS KEK | Wrap/unwrap DEK | HMAC lookup or arbitrary signing |
| DEK | Encrypt authorized-client token records | Sharing across unrelated services |
| HMAC lookup key | Compute token lookup digest/fingerprint | Encrypting tokens |
| Session signing key | Sign sessions/assertions if required by architecture | Token HMAC lookup |
| OAuth client private key | Client authentication such as private_key_jwt/mTLS key | Database token encryption |

Key separation reduces blast radius if a key is compromised or needs rotation.

### 11.2. Rotation

- Include a key version on ciphertext/lookup records.
- Define an overlap window and how data encrypted with old keys is read.
- Prefer re-encrypting data to the new key via an audited, rate-limited job.
- Do not delete old keys before ciphertext depending on them is migrated or past retention.
- If token lookup uses an HMAC key, rotation must account for active tokens; old digests cannot be converted to the new key without the raw token.
- Test backup restores after rotation.
- Alert when applications use deprecated key versions or decryption failures spike anomalously.

### 11.3. Secret Delivery

- Use workload identity to obtain secrets/key permissions when supported by the platform.
- Do not bake secrets into Docker images, source code, public Helm values, or CI artifacts.
- Limit environment variables holding long-lived secrets if the runtime/platform supports secret mounts/agents; avoid printing environment variables in diagnostics.
- Do not pass secrets via command-line arguments.
- Rotate and audit client credentials; each BFF/RS has its own registration.
- Separate credentials across dev, test, staging, and production.

## 12. Phased Hands-On Lab

Use a staging/test AS realm, a dedicated browser profile, synthetic users, and dummy data. Do not use production access tokens, refresh tokens, cookies, or PII.

### Phase 0 — Preparation

1. Set up the BFF, AS test realm, and Orders RS in a local/staging environment.
2. Register a confidential OAuth client for the BFF.
3. Configure the Authorization Code flow and exact redirect URI.
4. Create the `orders.read` scope; add `orders.write` only for mutation test cases.
5. Create a synthetic user and a token with the Orders audience.
6. Enable TLS for test endpoints where the environment allows; do not use trust-all TLS in the lab.

**Pass:** login completes, BFF has an authenticated principal, browser does not receive access tokens in response bodies.

### Phase 1 — Protect the Browser Session

1. Configure `HttpOnly`, `Secure`, and `SameSite` cookie attributes.
2. Verify the cookie has `Secure` when accessed over HTTPS.
3. Confirm JavaScript cannot read the cookie via `document.cookie`.
4. Verify the session ID changes after login.
5. Send a state-changing request without a CSRF token and confirm rejection.
6. Attempt a request from a non-allowlisted origin.
7. Log out and confirm the server-side session is invalidated.

**Pass:** browser holds only the session cookie; no OAuth token appears in Web Storage, URLs, or HTML/JS bootstrap payloads.

### Phase 2 — Protect the AS Token Store

1. Generate an opaque token from a CSPRNG.
2. Compute the lookup digest/HMAC.
3. Store the digest with issuer/client/subject/audience/scope/expiry.
4. Confirm the raw token does not appear in DB records.
5. Call introspection with the raw token over TLS; AS returns active accurately.
6. Revoke the token and confirm introspection returns inactive after state commit.
7. Test non-existent and expired tokens.

**Pass:** AS lookup works without raw tokens in the persistent database.

### Phase 3 — Protect the BFF Authorized-Client Store

1. Configure authorized-client persistence.
2. Encrypt access/refresh tokens before storing.
3. Store the required nonce, wrapped DEK, and key version.
4. Confirm DB queries do not return plaintext tokens.
5. Run the BFF to call the Orders API; tokens are decrypted only during the API call flow.
6. Verify the BFF workload's KMS decrypt permission.
7. Attempt to access records using the RS identity and confirm access is denied.
8. Test encryption key rotation in the test environment and verify reading/writing records.

**Pass:** BFF operates with ciphertext at rest; identities outside the BFF cannot decrypt.

### Phase 4 — Inspect Logs, Traces, and Proxies

1. Send successful requests and invalid-token requests.
2. Inspect BFF, RS, AS, gateway, reverse proxy, APM, and trace collectors.
3. Search for synthetic token strings in logs/test artifacts.
4. Search for `Authorization: Bearer`, `access_token`, `refresh_token`, cookie values, and token endpoint form bodies.
5. Check exception paths and timeout paths.
6. Add redaction rules at every boundary, not just in the application logger.

**Pass:** synthetic raw tokens and refresh tokens do not appear in telemetry, including on error paths.

### Phase 5 — Expiry, Refresh, Logout, and Revocation

1. Use short token lifetimes in the test realm.
2. Verify the BFF stops using an expired access token.
3. Refresh under the valid grant and rotation policy.
4. Reuse an old refresh token; verify reuse detection per AS policy.
5. Log out a session; verify the session cookie is no longer accepted.
6. Revoke a grant/token; test the RS past the cache freshness boundary.
7. Simulate an AS outage during a cache miss; confirm the RS does not fail open.

**Pass:** no path causes an expired/revoked token to become active again.

### Phase 6 — Backup and Incident Drill

1. Create test backups of the token store and authorized-client store.
2. Confirm backups contain no raw tokens.
3. Restore in an isolated environment with proper key access.
4. Simulate KMS unavailable and verify the BFF does not send requests with undecryptable tokens.
5. Simulate a token leak using a synthetic token.
6. Revoke the grant, invalidate sessions/caches, and confirm the token is rejected.
7. Record the time from revocation commit until every relevant RS first rejects the token.

**Pass:** restore succeeds per procedure; the incident drill revokes credentials within the freshness SLO.

## 13. Security Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| ST01 | Token generated with CSPRNG | Length/entropy meets policy |
| ST02 | Guessed token | Introspection inactive |
| ST03 | AS DB dump | Contains only digest and metadata, no raw token |
| ST04 | BFF DB dump | Tokens are ciphertext; keys are not in the same DB |
| ST05 | Unauthorized service reads authorized client | Access denied |
| ST06 | Browser reads `document.cookie` | Cannot read HttpOnly session cookie |
| ST07 | HTTP request with Secure cookie | Cookie is not sent over HTTP |
| ST08 | CSRF request missing token | Rejected |
| ST09 | XSS test fixture | No OAuth token in Web Storage/DOM |
| ST10 | Token in URL | No endpoint accepts tokens via query |
| ST11 | Raw token in app logs | Redaction test fails if found |
| ST12 | Raw token in proxy/APM logs | Redaction test fails if found |
| ST13 | Expired token | RS rejects |
| ST14 | Revoked token | RS rejects after freshness boundary |
| ST15 | Missing scope | 403/deny per API contract |
| ST16 | Wrong audience | RS rejects |
| ST17 | AS outage + cache miss | Fail closed |
| ST18 | Positive cache TTL longer than expiry | Test fails |
| ST19 | Refresh token reuse | AS detects and handles token family per policy |
| ST20 | Logout | Session invalidated; cookie deleted |
| ST21 | KMS decrypt denied | BFF does not call API with unrecoverable token |
| ST22 | Key rotation | Old ciphertext readable during overlap and re-encrypted |
| ST23 | Backup restore | Restores only with valid key access; no plaintext tokens |
| ST24 | Token leak drill | Revocation, cache/session invalidation, and audit complete |
| ST25 | Concurrent refresh | No refresh race losing the new token |
| ST26 | Duplicate Authorization header | Rejected per parser/proxy policy |
| ST27 | Redirect to another host | Does not forward Bearer token |
| ST28 | Browser CORS credential wildcard | Configuration rejected in review/test |

## 14. Runbook When Token Compromise Is Suspected

### 14.1. Quick Triage

| Indicator | First Action |
| --- | --- |
| Access token in logs | Restrict log access, determine scope, and revoke affected tokens |
| Refresh token in ticket/chat | Revoke token family/grant; handle copies per incident policy |
| Session cookie exposed | Invalidate session and inspect session activity |
| Client secret/private key exposed | Rotate credential, inspect token/client activity |
| Overly broad KMS key permission | Narrow policy, audit decrypt events, assess token records potentially decrypted |
| Unauthorized backup access | Determine ciphertext/key exposure; rotate/revoke per blast radius |
| Token still active after revocation | Check AS commit, cache TTL, invalidation events, RS coverage, and in-flight policy |

### 14.2. Response Sequence

1. Freeze the source spreading the secret (log sink, dashboard, ticket, artifact) and restrict access.
2. Do not copy raw tokens into chat or incident notes.
3. Use safe audit/references to identify issuer, client, grant, subject, audience, and time window.
4. Revoke tokens/grants/refresh families according to impact scope.
5. Invalidate related BFF sessions and positive caches.
6. Rotate client credentials or encryption keys if keys/secrets were also exposed.
7. Inspect request/audit history to identify accessed resources and actions taken.
8. Verify every relevant RS rejects the token past the freshness boundary.
9. Re-issue credentials via a valid flow; require reauthentication/reauthorization when needed.
10. Write the incident report using HMAC token references, never raw credentials.

### 14.3. Incident Closure Evidence

- Affected tokens/grants/sessions have been revoked or expired.
- Refresh token families have been handled per policy.
- RS/gateway/BFF session stores have updated state.
- No positive cache entries remain outside the freshness contract.
- Client secrets/keys rotated if needed.
- Telemetry scrubbed or access restricted per retention/legal hold.
- No continued unauthorized usage detected during the observation window.
- Root cause, blast radius, owner, and remediation deadline documented.

## 15. Project Acceptance Criteria

The project passes when evidence exists for the following areas:

| Area | Acceptance Criterion |
| --- | --- |
| Token generation | Random token, high entropy, unpredictable from identity |
| AS storage | Digest lookup, minimal metadata, accurate revocation/expiry |
| BFF storage | Ciphertext at rest, keys separated from DB, restricted decrypt permission |
| Browser | Session cookie with proper flags, no OAuth token exposed to JavaScript |
| CSRF/session | CSRF active, session rotation and logout verified |
| Transport | TLS, Bearer header, no tokens in URLs |
| Resource Server | Introspection, audience/scope/expiry, and fail-closed accurate |
| Cache | Accurate key context, hard TTL, revocation freshness meets SLO |
| Telemetry | No raw tokens/cookies/secrets in logs/traces/metrics |
| Operations | Runbooks exist for key rotation, backup/restore, and leak response |
| Tests | Positive/negative controls run in synthetic environment |

### 15.1. Maturity Levels

| Level | Evidence |
| --- | --- |
| Not met | Tokens stored in plaintext in browser/server or appearing in logs |
| Basic | Browser holds no OAuth tokens; AS stores digests; TLS and expiry enforced |
| Proficient | BFF encrypts authorized-client store, separate KMS permissions, CSRF and revocation tested |
| Advanced | Key rotation, cache freshness, telemetry redaction, backup/restore, and incident drill evidenced |
| Production-ready | Owner, SLOs, audits, alerts, periodic access reviews, and rehearsed revocation procedures in place |

## 16. Design Mistakes to Avoid

- **Opaque does not mean insensitive:** a token with unreadable claims can still be used as a bearer credential.
- **Base64 is not encryption:** encoding a token does not protect the secret.
- **Hashing tokens at the BFF does not replace encryption:** the BFF needs the raw token to call resources; ciphertext must be stored if persistence is needed.
- **Encryption at rest does not replace access control:** the running application can still decrypt; limit workload/KMS permissions.
- **HttpOnly does not block all XSS:** it prevents JavaScript from reading cookies, but XSS can still send requests using the session from the compromised origin.
- **SameSite does not replace CSRF design:** flows must be checked and appropriate CSRF protection applied.
- **Short TTL does not replace revocation:** refresh tokens/sessions can still be abused; revocation and propagation are required.
- **Cache hit does not mean freshly verified by AS:** hard TTL and freshness must be explicit.
- **Do not log tokens for debugging:** use synthetic fixtures or HMAC fingerprints.
- **Do not use one key for all purposes:** separate lookup, encryption, signing, and client authentication.
- **Do not leave plaintext tokens in backups:** backups, dumps, and snapshots also store credentials.
- **Do not copy tokens to another issuer:** opaque tokens are bound to the authoritative AS; migration requires a separate contract.

## 17. Self-Assessment Questions

1. Why can an opaque token not be decoded yet still must be protected like a password/session credential?
2. Why can the AS store a digest while the BFF needs to store ciphertext?
3. For 256-bit random tokens, why is SHA-256/HMAC lookup usually more appropriate than slow password hashing?
4. How does a BFF session cookie differ from an OAuth access token?
5. What does HttpOnly protect against and what does it not protect against under XSS?
6. Why does browser localStorage increase token theft risk?
7. When should a mobile app use Keychain/Keystore?
8. Why does database encryption not protect tokens when the application runtime is compromised?
9. How does key rotation affect digest lookup of active tokens?
10. Why should the same key not be used for token lookup and encryption?
11. How must introspection cache TTL be bounded by expiry and revocation freshness?
12. When a refresh token is reused, how should the AS handle the token family per policy?
13. Why must logout invalidate the server-side session rather than only deleting the cookie?
14. If KMS is unavailable, how should the BFF handle requests requiring token decryption?
15. How can you prove tokens do not appear in proxy/APM logs?

## 18. Conclusion

Storing tokens securely means controlling where tokens exist, who can read or decrypt them, where they are transmitted, how long they live, and how they are revoked during an incident. With opaque access tokens, the AS can store digests for introspection; the BFF must store ciphertext if it needs to recover tokens to call APIs; the browser typically needs only an HttpOnly/Secure session cookie; the RS should process tokens only per request and cache introspection results with strict bounds.

A solid implementation checks databases, session stores, browsers, proxies, logs, traces, backups, secret managers, and KMS. If only the database is encrypted while tokens still appear in JavaScript, URLs, or APM, credentials can still be stolen.

Verifiable execution flow:

```text
Generate high-entropy opaque token
  -> Store lookup digest at Authorization Server
  -> Keep OAuth token server-side at BFF
  -> Encrypt authorized-client persistence with managed keys
  -> Give browser only a protected BFF session cookie
  -> Send Bearer token over TLS to the intended Resource Server
  -> Introspect, authorize and cache only within a hard freshness bound
  -> Revoke token/session and verify propagation when needed
  -> Audit without recording raw credentials
```

## Standards and References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access tokens, refresh tokens and authorization grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transport and security requirements.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection request, response and active state.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and token revocation behavior.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations, refresh token protection and threat mitigation.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): authorization code interception mitigation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens and proof of possession.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session identifier protection, cookie attributes and lifecycle.
- [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): browser storage risks and sensitive data handling.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle, access control and rotation.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): encryption at rest and key management.
- [Spring Security — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): OAuth client and authorized-client management.
- [Spring Security — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF protection for browser applications.
- [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): server session cookie configuration.

