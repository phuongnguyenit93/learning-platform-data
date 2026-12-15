# Access-Carrying Tokens and Risks When Compromised

An access token is a credential that a client presents to an API or resource server to request access to a resource. With a **bearer access token**, whoever possesses a valid token can generally use it within its granted scope and lifetime. Therefore, a stolen token can become a key for an attacker, even when the token is a properly signed, unmodified JWT.

This lesson belongs to the **Trust Fundamentals** chapter of the **Security – JSON Web Token (JWT)** module. It focuses on the nature of access tokens, how tokens are exposed and replayed, the impact of incidents, and mitigation and response measures applicable to browsers, mobile apps, backends, and APIs across all platforms.

## 1. What Is an Access Token and Why Is It Valuable?

An access token represents access rights granted to a client or principal within a specific scope. The client sends the token to a resource server to demonstrate that the request carries appropriate authorization.

For example, after a user grants an application permission to read invoices, the authorization server may issue an access token containing or representing:

- **Subject:** the represented user or application.
- **Client:** the application that requested the token.
- **Audience:** the API or resource group permitted to accept the token.
- **Scope/permission:** granted operations, such as `invoice:read`.
- **Validity period:** start and end timestamps of validity.
- **Other context:** tenant, organization, authentication level, or sender binding if supported by the token profile.

An access token can be an **opaque** string (without a structure the client needs to understand) or formatted as a **JWT**. The resource server must verify the token using the mechanism matching its type: JWTs can have signatures and claims verified; opaque tokens may require introspection or a state lookup mechanism provided by the authorization server.

### 1.1. A Token Acts Like a Presentable Access Pass

With a bearer token, the resource server generally does not require the client to prove additional possession of a private key on every request. The client only needs to present the token properly, usually in an HTTP header:

~~~http
GET /invoices/42 HTTP/1.1
Host: billing.example.org
Authorization: Bearer <access-token>
~~~

Anyone who obtains the token string can attempt to use it until it expires, is invalidated, or is blocked by another policy. A JWT signature proves the protected content was not altered and can authenticate the issuer when keys are trusted; **the signature does not prove the request sender is the legitimate user**.

That is why tokens must be protected like passwords or credentials of equivalent privilege, even though tokens may have shorter lifetimes than passwords.

### 1.2. Distinguishing Access Token, ID Token, and Refresh Token

| Type | Purpose | Where Used | If Exposed |
| --- | --- | --- | --- |
| **Access token** | Access APIs/resources within granted scope | Resource servers matching the audience | Anyone holding the token can call APIs with active privileges |
| **ID token** | Convey authentication event details to the client in OpenID Connect | Client applications with matching audience | May leak authentication info or aid session attacks if mishandled by the client; do not use as an access token |
| **Refresh token** | Request new access tokens per authorization server policy | Authorization server / token endpoint | Attackers can maintain longer access by obtaining new tokens while the refresh token remains valid |

Refresh tokens are typically high-value because they can mint new access tokens. Therefore, protecting refresh tokens and detecting reuse of rotated refresh tokens are critical parts of session management.

## 2. Token Theft and Token Replay

Two concepts often appear together yet have distinct meanings:

- **Token theft:** an attacker obtains a copy of a token from a device, browser, log, memory, storage, or transport channel.
- **Token replay:** an attacker resends a previously captured valid token to perform another request. The token can be replayed verbatim without changing a single byte.

~~~mermaid
flowchart TD
    A["Authorization Server issues access token"] --> B["Client stores and uses token"]
    B --> C["Token exposed via device, XSS, logs, or intermediaries"]
    C --> D["Attacker copies token"]
    D --> E["Sends request to API with stolen token"]
    E --> F{"Is token still accepted?"}
    F -- "Yes" --> G["API may execute request per token privileges"]
    F -- "No" --> H["Reject request"]
~~~

A stolen token does not need a forged signature. As long as the token is unexpired, has the right audience and issuer, and has not been invalidated, JWT verification can succeed. This is the difference between **token integrity** and **the security of the session/device using the token**.

### 2.1. Why Does JWT Not Inherently Prevent Replay?

JWT is a format for carrying claims. A JWS signature protects the signed data against unauthorized modification; it does not by default track whether the token was already used in a previous request.

The `jti` claim can provide a unique identifier for a token, yet merely adding `jti` **does not automatically stop replay**. The system must store state or apply a request-binding protocol to detect and reject reuse when required by security policy.

Time claims such as `exp` and `nbf` help bound the window during which a token is accepted. They do not guarantee a token is used only once within that window.

## 3. Where Can Tokens Be Exposed?

A token traverses many components throughout its lifecycle. Every place where a token is stored, processed, displayed, or logged can become a leak point.

### 3.1. Browsers and Client-Side Code

| Leak Source | How the Token Is Obtained | Risk |
| --- | --- | --- |
| XSS | Malicious script running in the same origin reads tokens from `localStorage`, `sessionStorage`, or JavaScript memory | Attacker exfiltrates token to their server or uses it directly from the browser |
| Malicious or over-privileged browser extensions | Extensions can read pages, requests, or data depending on granted permissions | Tokens and session data can be harvested |
| Shared devices | Tokens remain in storage or session is not logged out | Subsequent users can use the previous session |
| Debug tools and clipboard | Tokens are copied into tickets, screenshots, documents, or chats | Tokens spread outside authorized groups |
| URLs, history, and referrer | Tokens placed in query strings or fragments get unintentionally saved/shared | Query strings can enter history and proxy/server logs; fragments are not sent in HTTP requests yet can leak via history, scripts, extensions, or shared links |

Do not place access tokens in URLs. Query strings can appear in browser history, server/proxy logs, analytics systems, and `Referer` headers depending on navigation/policy. Fragments are not sent in HTTP requests, yet can still leak via history, scripts running on the page, extensions, or link sharing. Use the `Authorization` header or a properly designed session cookie mechanism.

### 3.2. Backends, Gateways, and Observability Systems

Tokens can accidentally be recorded in:

- Access logs recording full request headers.
- Error logs, exceptions, debug traces, or request dumps.
- Distributed tracing, APM, telemetry, and monitoring tools.
- Message queues, dead-letter queues, event payloads, or data replicas.
- Customer support systems, incident reports, and screenshots.
- Configuration files, repositories, CI/CD pipelines, or exposed environment variables.

Intermediary systems often have broad access permissions and retain data longer than token lifetimes. If logs contain bearer tokens, anyone reading the logs can use the tokens directly. Therefore, `Authorization` headers, cookies, and any sensitive fields must be **masked or stripped** before logging.

### 3.3. Networks and Devices

Attackers can capture tokens over unprotected connections, proxies, or compromised devices. TLS reduces eavesdropping/tampering risks in transit when configured and certificates are verified properly, yet does not stop malware on a legitimate endpoint, privileged extensions, or logs at either end from leaking tokens.

### 3.4. Secrets Committed or Shared by Mistake

Test tokens, production tokens, refresh tokens, or signing keys can be committed to repositories, sent in chat, attached to tickets, or included in sample scripts. Removing the string from a new commit does not necessarily remove it from Git history, clones, caches, or published artifacts. When a credential is genuinely exposed, assess and revoke/rotate it according to severity while remediating the leak source.

## 4. What Happens When a Token Is Stolen?

Impact depends on **permissions, audience, expiration, token type, how the resource server verifies it, and whether the token is sender-constrained**.

| Token Characteristic | Potential Impact |
| --- | --- |
| Read-only scope for one data type | Attacker can read data within the granted scope |
| Write or transactional scope | Can modify data, create orders, change configurations, or execute sensitive actions |
| Overly broad audience | Token can be used across more APIs than initially needed |
| Long TTL | Attacker has a longer window to exploit the token |
| Exposed refresh token | Can obtain new access tokens and prolong the incident |
| Sender-constrained via DPoP/mTLS | A standalone token copy may be insufficient without the corresponding key/certificate |
| Token lacks effective revocation state | A signed JWT may continue to be accepted until expiration if the resource server verifies only offline |

An exposed token does not necessarily lead to full system compromise. The principle of least privilege, narrow audiences, resource-level authorization, and business controls can limit the damage.

### 4.1. Example: Stolen Invoice-Read Access Token

Alice logs into an application and receives a JWT with illustrative claims:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "alice",
  "aud": "https://billing-api.example.org",
  "scope": "invoice:read",
  "exp": 2000000000,
  "jti": "token-unique-id"
}
~~~

An XSS snippet reads the token from browser storage and sends a copy to an attacker. The attacker sends a request:

~~~http
GET /invoices/42 HTTP/1.1
Host: billing.example.org
Authorization: Bearer <stolen-access-token>
~~~

If the token is unexpired and the billing API accepts that bearer token, the request passes token authentication. The API must still check whether Alice is authorized to read invoice 42. If so, the attacker can read data as Alice until the token is invalidated or no longer accepted.

The JWT signature was not broken in this example. The incident lies in **a valid credential being possessed by someone else**.

### 4.2. Example: Exposed Refresh Token

An attacker obtains a valid refresh token and sends it to the token endpoint. If the authorization server does not bind the refresh token to the client/session or does not detect reuse after rotation, the attacker can continuously obtain new access tokens. In that case, merely waiting for the current access token to expire is insufficient to end the incident.

## 5. Mitigating Token Hijacking Risks

No single measure addresses every leak source. Client/device protection, reducing token value, restricting where tokens are accepted, and revocation capabilities must be combined.

### 5.1. Reducing Token Privileges and Scope

1. **Minimal scope:** grant only the operations required for the current use case.
2. **Specific audience:** issue tokens for the exact resource server; avoid generic audiences like "all internal APIs" unless truly necessary.
3. **Tenant and object boundaries:** APIs verify tenant, ownership, and per-resource permissions.
4. **Reasonable lifetime:** access tokens should have short TTLs balanced with sensitivity and user experience; short TTLs bound the exploitation window without replacing revocation.
5. **Minimal claims:** do not place unnecessary sensitive data in the payload. JWS payloads are generally readable; signing is not encryption.
6. **Credential separation:** use separate tokens and keys for different environments, workloads, and purposes.

### 5.2. Protecting Storage and Transit

**For browser applications:**

- Consider the BFF pattern so access and refresh tokens remain server-side while the browser holds only a session cookie.
- If an SPA uses tokens directly, avoid persistent storage in `localStorage` when alternatives exist; reduce TTL, scope, and in-memory token retention time.
- Use HTTPS/TLS everywhere; never pass tokens in URLs, query strings, or fragments.
- Mitigate XSS via output encoding, safe DOM APIs, Content Security Policy, dependency control, and removing unnecessary third-party scripts.
- If using session cookies, configure `Secure`, `HttpOnly`, `SameSite` appropriately and implement CSRF defenses. `HttpOnly` prevents JavaScript from reading cookies yet does not prevent XSS from sending requests on behalf of the user.

**For native/mobile applications:**

- Do not embed client secrets or shared signing keys in installation packages.
- Use Authorization Code Flow with PKCE and an external user-agent per native app guidelines.
- Protect tokens using OS-provided secure storage where appropriate.
- Avoid writing tokens to logs, the clipboard, regular files, or unnecessary backups.

**For backends and services:**

- Store credentials in a secret manager or access-controlled secret vault; restrict read and write access by workload.
- Strip tokens from logs, traces, error reports, and data sent to analytics systems.
- Protect connections with TLS; consider mTLS between workloads.
- Do not forward tokens to services outside the audience; use token exchange/delegation when user-delegated permissions are needed.

### 5.3. Limiting Lifetimes and Managing Refresh Tokens

Short access token TTLs reduce usable time after exposure. However, overly short TTLs increase refresh frequency and authorization server load. Choose TTLs based on data sensitivity, device risk, revocation capabilities, and user experience.

For refresh tokens:

- Issue per client/session and store in controlled locations.
- Use **refresh token rotation** if supported by the authorization server: each refresh issues a new token and invalidates the old one.
- Detect reuse of superseded refresh tokens (*reuse detection*); upon detection, revoke the entire token family or related session per policy.
- Bind refresh tokens to the client or device via appropriate mechanisms where applicable.
- Revoke on logout, password change, account lockout, lost device report, or signs of compromise, per system policy.

Rotation does not help if new tokens continue to be stolen or if the system fails to detect reuse. Events, alerts, and revocation must be handled as designed.

## 6. Binding Tokens to Senders to Reduce Replay

Bearer tokens only require possession to use. **Sender-constrained tokens** add proof that the request was created by the client holding the key or certificate bound to the token.

### 6.1. DPoP

**Demonstrating Proof of Possession (DPoP)** is an OAuth application-layer mechanism. The client generates a key pair and sends a signed proof for each request. The access token is bound to the corresponding public key; the resource server verifies the proof and its binding to that key.

At a high level, the proof can bind:

- HTTP method and target URI.
- Proof issuance time and a unique identifier to support replay detection.
- Hash of the access token in contexts where the proof accompanies an access token.
- A server-provided nonce when required by protocol configuration.

An attacker who steals only the access token without the corresponding private key will find it difficult to use the copied token to call the API. However, DPoP does not completely protect against malware running directly on the device that can use the key or ask the client to sign proofs.

### 6.2. Mutual TLS (mTLS) and Certificate-Bound Tokens

With mTLS, client and server authenticate each other's certificates during TLS. The authorization server can issue access tokens bound to the client certificate. The resource server checks the mTLS connection and matches the certificate against the binding info in the token.

An attacker holding a copied token without the certificate's private key cannot simply use the token over another connection. In exchange, the system must properly manage certificate issuance, renewal, revocation, and TLS routing.

### 6.3. Comparing Bearer and Sender-Constrained Tokens

| Criterion | Bearer Token | DPoP-Bound Token | mTLS-Bound Token |
| --- | --- | --- | --- |
| Proof when calling API | Present token | Present token and proof signed with private key | Present token over connection with matching client certificate |
| Standalone copied token | Reusable while valid | Typically insufficient without private key | Typically insufficient without key/certificate |
| Components to manage | Token | Token, DPoP keys, proof and replay verification | Token, certificates, private keys, and mTLS infrastructure |
| Limitations | Easily replayed when exposed | Does not stop malware able to use keys at the endpoint | Depends on key/certificate protection and TLS configuration |

Sender constraints lower the value of a copied token, yet do not replace TTLs, minimal scopes, audience checks, device protection, or authorization.

## 7. Token Revocation and Limits of Self-Contained JWTs

A signed JWT can be verified offline by a resource server using a public key without querying the authorization server on each request. This reduces network dependencies and latency, yet creates a challenge: if a token is stolen or permissions are revoked, the resource server may continue accepting the token until expiration unless additional state checks exist.

### 7.1. Approaches

| Mechanism | How It Works | Trade-Offs |
| --- | --- | --- |
| **Short TTL** | Token expires quickly | Reduces exploitation window; does not invalidate immediately |
| **Revocation endpoint** | Client asks authorization server to revoke a token per protocol | Resource server must have a way to learn of state changes if verifying JWTs offline |
| **Token introspection** | Resource server queries authorization server for token state and metadata | Centralized state, yet increases latency and dependency on the introspection service |
| **Denylist by `jti`** | Store rejected token IDs and check before acceptance | Requires synchronization, retention duration, and checking across all relevant resource servers |
| **Signing key rotation** | Stop trusting compromised key and switch to a new key | May affect many tokens signed with that key; requires managing JWKS/cache and transition |
| **Session/refresh token revocation** | Block minting new access tokens from the session or refresh token | Already-issued access tokens may still be accepted if resource servers do not check state |

Do not confuse **revoking a refresh token** with **revoking all issued access tokens**. The two can have different effects. An already-issued JWT does not automatically vanish from a client when the authorization server revokes a refresh token.

### 7.2. When to Use Offline JWTs vs. State Checks?

- Offline JWTs fit when fast verification is needed, a short validity window is acceptable, and incident response processes are in place.
- Introspection or central state fits when near-real-time revocation is needed, tokens are opaque, or policy requires frequent state checks.
- A `jti` denylist fits when specific tokens must be blocked, provided all relevant resource servers query the list and caching does not defeat the requirement.
- In a signing-key compromise, stop trusting the leaked key, update trusted key configuration, and handle all tokens potentially forged with that key; adding a single `jti` to a denylist is insufficient.

## 8. Detecting Token Abuse

Token theft is not always identifiable from a single request. Telemetry, security events, and anomaly signals must be combined while avoiding logging the bearer token itself.

### 8.1. Signals to Observe

- The same token appearing from unusual network addresses, geographic regions, or devices within a short span.
- Sudden changes in request volume, frequency, endpoint types, or access patterns.
- Token used across multiple APIs/audiences outside normal behavior.
- Spikes in authentication failures, expired tokens, wrong issuer/audience, or missing scopes.
- An old refresh token reused after rotation.
- Unusual sensitive actions appearing immediately after login, password change, or privilege grant.
- A single token reading bulk data or executing transactions outside normal usage patterns.

IP addresses and user-agents can change legitimately due to mobile networks, VPNs, proxies, or browser updates. Do not automatically conclude a token was stolen based on a single signal alone.

### 8.2. Logging Without Exposing Tokens

Logs should capture investigative details such as:

- Timestamp, service, endpoint, action, and decision outcome.
- Issuer, audience, client ID, or subject in a form permitted by data policy.
- `jti` or internal reference ID if the token has an identifier and logging it is allowed.
- Rejection reason: invalid signature, expired, wrong audience, revoked token, missing scope, or unauthorized on resource.
- Request ID / correlation ID to link events across services.

Do not log raw access tokens, refresh tokens, authorization codes, session cookies, private keys, or secrets. If correlating a token across logs is needed, consider an HMAC-computed fingerprint using a dedicated log key and access controls; never use raw tokens as log identifiers.

## 9. Responding When Token Exposure Is Suspected

Response must quickly curb token usability, preserve necessary evidence, and remediate the leak source. Action level depends on which token was exposed and which keys were impacted.

### 9.1. Response Sequence

1. **Determine scope:** access token, refresh token, ID token, client secret, or signing key; issuer, audience, subject, scope, timeframe, devices, and related systems.
2. **Block continued usage:** revoke tokens/refresh tokens or related sessions, block `jti` if a denylist exists, disable clients/credentials when needed, and force re-authentication per policy.
3. **Remediate the leak source:** purge tokens from logs/tickets/repositories or shared stores, fix logging configurations, patch XSS, isolate compromised devices or services.
4. **Assess actions taken:** query audit logs, request IDs, scope of data read/modified, and transactions executed within the risk window.
5. **Rotate affected secrets:** if client secrets, HMAC keys, JWT signing private keys, or encryption keys were exposed, rotate keys according to plan and handle tokens/credentials dependent on old keys.
6. **Recover and monitor:** issue new sessions/tokens once safe, verify current permissions, heighten monitoring, and notify per organizational incident response procedures.

### 9.2. Differentiating Response Levels

| Incident | Actions Typically Considered |
| --- | --- |
| Single bearer access token exposed | Revoke/block specific token or related session; audit requests using the token; remediate leak source |
| Refresh token exposed or reused | Revoke token family/session per policy, force re-login, and investigate device/client |
| Client secret exposed | Disable/rotate client secret, review issued tokens and client activity |
| Shared HMAC key exposed | Replace key across all involved parties; assess tokens potentially forged with that key |
| JWT signing private key exposed | Stop trusting key, issue new key, update JWKS/trust config, handle tokens signed with old key, and investigate forgery |
| Device lost or infected with malware | Revoke sessions/refresh tokens, assess locally stored tokens, remotely wipe/lock device if mechanisms exist |

System-wide signing key rotation is unnecessary merely because a single user's access token leaked if the signing key was unaffected. Conversely, if a token signing private key leaked, revoking a single known token will not address an attacker's ability to mint new tokens.

## 10. Real-World Scenarios

### Scenario A — XSS Reads Token From localStorage

An application stores long-lived access tokens in `localStorage`. An XSS vulnerability allows malicious script to execute in the same origin and exfiltrate the token. The attacker uses the token to call the API from another device.

**Lesson:** mitigate XSS risks, avoid persistent token storage when suitable alternatives exist, consider a BFF, reduce scope/TTL, and implement revocation mechanisms.

### Scenario B — Token Exposed in Reverse Proxy Logs

A reverse proxy logs all request headers. A request containing `Authorization: Bearer ...` is saved in a log system accessible to many people. Someone reading the logs copies the token and calls the API.

**Lesson:** scrub headers/cookies at proxies, APMs, and log collectors; restrict log-reading permissions; audit historical retention and revoke exposed tokens.

### Scenario C — Stolen JWT Still Has a Valid Signature

An attacker copies a JWT with a valid signature, correct `aud`, and future `exp`. The resource server verifies only the signature and expiration, without checking revocation state.

**Lesson:** signatures protect integrity, not prove the sender owns the token; consider short TTLs, sender constraints, denylists, or introspection depending on requirements.

### Scenario D — Invoice-Read Token Used to Access Another Tenant

A token with scope `invoice:read` leaks. The API checks only scope without checking tenant and ownership. The attacker modifies the URL ID to read another organization's invoices.

**Lesson:** scope does not replace object-level authorization. Resource servers must enforce tenant, ownership, and data policies.

### Scenario E — Old Refresh Token Reused

A client exchanges refresh token R1 for R2. An attacker holds a copy of R1 and submits it later. Because the authorization server implements rotation and reuse detection, it recognizes an old token was reused and revokes the token family or related session per policy.

**Lesson:** rotation must be paired with secure storage, reuse detection, and event handling. Simply issuing R2 while still accepting R1 undermines the protection.

### Scenario F — Exposed Token Bound With DPoP

An attacker obtains an access token yet lacks the DPoP private key on the device. The resource server requires a valid proof bound to the token, method, and URI, so a standalone token copy is insufficient to call the API.

**Lesson:** sender constraints reduce replayability of copied tokens; endpoints and private keys must still be protected from malware.

## 11. Secure Access Token Design Checklist

### When Issuing Tokens

- [ ] Specify that the token is intended for a specific resource server/audience.
- [ ] Grant only minimal scopes and permissions for the task.
- [ ] Set a TTL appropriate for sensitivity and revocation capability.
- [ ] Include only necessary claims; do not treat JWS as a confidentiality mechanism.
- [ ] Choose bearer or sender-constrained tokens based on the threat model.
- [ ] Manage signing, MAC, and encryption keys with separate lifecycles.

### When Clients Store and Use Tokens

- [ ] Do not embed client secrets or issuing keys in browser/mobile apps.
- [ ] Do not place tokens in URLs, query strings, fragments, logs, or analytics.
- [ ] Protect tokens in storage; consider a BFF for browser applications.
- [ ] Use TLS; protect cookies and handle CSRF if using session cookies.
- [ ] Protect refresh tokens and apply rotation/reuse detection when supported.
- [ ] Avoid sharing tokens across different environments, clients, and purposes.

### When APIs Receive Tokens

- [ ] Verify tokens using the proper mechanism and trusted keys.
- [ ] Validate issuer, audience, expiration, token type, and required claims.
- [ ] Check scope/permission and per-resource authorization.
- [ ] Check revocation/introspection state if policy requires it.
- [ ] Verify proofs/certificates if tokens are sender-constrained.
- [ ] Do not log tokens; enforce rate limiting and anomaly monitoring.

### During an Incident

- [ ] Identify the credential type and scope of affected tokens.
- [ ] Revoke related tokens/sessions/refresh tokens or credentials.
- [ ] Remediate the leak source and preserve audit evidence.
- [ ] Assess accessed data and executed actions.
- [ ] Rotate keys if the keys themselves were affected.
- [ ] Monitor for continued attempts to use old tokens or credentials.

## 12. Self-Check

| Question | Answer |
| --- | --- |
| Can a validly signed JWT be stolen and replayed? | **Yes.** Signatures do not bind tokens to senders in the bearer model. |
| Does the `jti` claim by itself prevent a token from being used twice? | **No.** State or a replay-checking protocol using that identifier is needed. |
| Does a token expiring in 10 minutes mean an attacker cannot use it during those 10 minutes? | **No.** The token remains usable within its validity window if not blocked. |
| Does revoking a refresh token guarantee all already-issued JWT access tokens immediately become invalid? | **No.** Offline resource servers may continue accepting JWTs until expiration if they do not check state. |
| If one access token leaks, must JWT signing keys always be rotated? | **No.** Rotate signing keys only if keys leaked or there is evidence of key compromise; handle single tokens within their scope. |
| Does DPoP make a standalone copy of an access token harder to use? | **Yes**, provided the resource server verifies proofs and the token is properly key-bound; compromised endpoints remain a risk. |
| Can tokens be logged temporarily for convenient debugging and deleted later? | **No.** Logs can be copied, retained long-term, and broadly shared; mask tokens and use safe reference IDs. |
| Can a token with `invoice:read` scope read every invoice? | **Not by default.** The API must still check tenant, ownership, and object-level policies. |

## 13. Key Takeaways

An access token is a credential carrying access privileges. When stolen, an attacker can use a valid token without breaking its signature or knowing the user's password. Self-contained JWTs do not inherently resist replay or provide immediate revocation.

Secure design simultaneously requires:

- Limiting **permissions, audience, and lifetime** to reduce token value.
- Protecting **storage, transport, and logging systems** to reduce token exposure.
- Using **refresh token rotation**, revocation, introspection, or denylists according to statefulness requirements.
- Considering **DPoP/mTLS** to bind tokens to senders and reduce usability of copied tokens.
- Verifying tokens and enforcing authorization **at the resource server**, even when a gateway checked beforehand.
- Having **detection, revocation, investigation, and key rotation** processes scaled to incident scope.

### Standards and References

- [RFC 6750 – The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 – OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 – OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
