# Handling Compromised Tokens

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, we distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and apply authorization code, PKCE, scopes, access tokens, and ID tokens across web, mobile, and service applications. This lesson focuses on responding when a token is compromised: identifying what information was affected, blocking token usage, revoking related credentials, auditing access scope, and restoring safe operations.

The principles below apply across all languages and platforms. Exact API calls for revocation or session management depend on the authorization server, identity provider, and libraries used by your system.

## Why Must a Compromised Token Be Treated as a Security Incident?

A bearer access token allows any party holding the token to exercise its granted permissions, as long as the token remains valid and verification conditions pass. An attacker does not necessarily need to know the user's password. If the token carries broad scopes, a long lifetime, or an audience spanning multiple services, the impact can extend beyond the application where the leak occurred.

Tokens can leak through many paths: written to logs or error-tracking systems, placed in URLs, stored in browser storage readable by malicious code, sent accidentally in tickets or messages, exposed in screenshots, extracted from lost devices, or accessed by untrusted processes and extensions. Refresh tokens are typically high-value targets because they can be used to obtain new access tokens. Leaked session cookies can also allow session hijacking even without direct OAuth tokens.

Not all credential types carry the same impact:

| Compromised Artifact | Primary Risk | Action to Consider |
|---|---|---|
| Access token | API access within the token's audience, scope, and lifetime. | Revoke token if possible; invalidate at resource servers or await expiration per risk policy; audit API activity. |
| Refresh token | Obtaining new access tokens and potentially maintaining long-term access. | Revoke refresh token or the entire related token group; end grant/session per policy; require re-authentication. |
| ID token | Exposure of authentication info or claims; potential misuse if an app treats the ID token as replayable login proof. | Evaluate OIDC client session, end app session, and revoke related access/refresh tokens. Never use an ID token as an access token. |
| Application session cookie | Hijacking a logged-in session without repeating authentication. | Invalidate server-side session, cookie, and related refresh info; require re-login. |
| Client secret or app credentials | Attackers can act under the client's identity or request tokens per client permissions. | Invalidate and rotate credentials; audit grants and tokens issued to the client. |
| Token-signing private key | Attackers can forge tokens carrying signatures trusted by resource servers. | Handle as a signing-key incident: remove compromised key from trust store, rotate keys, and evaluate tokens signed by that key. |

A token may stop working at one API while still being accepted at another if services have differing verification policies, caches, or revocation mechanisms. Therefore, identify every consumer that trusts the token before closing the incident.

## Incident Response Workflow When a Compromised Token Is Detected

### 1. Confirm and Scope the Incident

Record detection time, detection source, involved applications or devices, user or client, issuer, audience, scope, and issuance and expiration times if available. If the token has a `jti` or `kid`, record those identifiers. Never copy the intact token into tickets, chats, logs, or reports. For correlation, use event IDs or a one-way fingerprint designed for investigation; restrict who has access to incident data.

Identify which environment the token belongs to, who issued it, which components accept it, and whether it is still usable. Search for copies in logs, analytics systems, repositories, browser history, pipelines, or support tools. Deleting copies from the leak location is necessary but does not replace revocation: another party may already have copied the token.

Triage severity based on the permissions the token carries, remaining lifetime, audience, accessible data types, ability to mint new tokens, and indicators of unauthorized usage. If scope is not yet confirmed, operate under the assumption that the token may have been copied and prioritize blocking access.

### 2. Stop the Leak Source and Protect Related Accounts

Remediate the root cause of the leak: purge tokens from logs or shared stores per sensitive-data handling procedures, fix logging configs, remove builds or artifacts containing secrets, secure lost devices, terminate suspicious device sessions, or isolate compromised hosts. If the token came from a compromised application or process, revoking the token without fixing the intrusion allows new tokens to be stolen again.

If a user account shows signs of takeover, apply appropriate account protection workflows: end suspicious sessions, inspect authentication methods, revoke untrusted grants, and require re-authentication. Password resets may be needed if passwords were also exposed, though changing a password does not automatically invalidate all existing access tokens, refresh tokens, or application sessions.

### 3. Revoke Tokens at the Authorization Server

OAuth 2.0 Token Revocation (RFC 7009) defines an endpoint for clients to request that the authorization server revoke tokens. The client sends a request over HTTPS, authenticates as required by the server, and specifies the token to revoke; some implementations support an optional `token_type_hint`. Never send tokens in URLs or query strings.

Protocol-level illustrative example:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<url-encoded-token>&token_type_hint=refresh_token
```

This is a structural example, not a universal endpoint or authentication mechanism for all providers. Obtain the endpoint address and client authentication method from trusted metadata or authorization server configuration. Tokens must travel in the request body over TLS; protect logs on both client and server so this value is never recorded.

Per RFC 7009, a successful response does not inform the client whether the token existed or was already revoked. Therefore, do not interpret a success response as proof that the token was definitely used, or that all resource servers immediately stopped accepting it. Behavior for revoking related tokens, grants, and sessions may depend on authorization server policy.

When a refresh token is compromised, revoking it is usually top priority because it can generate new access tokens. If the system supports refresh token rotation, revoke the entire related group/family when reuse of an old refresh token is detected per replay-detection policy. Verify how the provider handles access tokens issued from that refresh token; do not assume all child tokens are automatically invalidated.

### 4. Invalidate Access Tokens at Resource Servers

Immediate revocation capability depends on the access token type and how resource servers verify it:

- **Opaque/reference tokens:** resource servers usually query the authorization server via introspection to see if the token is still `active`. Once the authorization server marks the token inactive, subsequent introspection calls can reject it. Cached introspection results can still introduce a delay.
- **Self-verifying JWTs:** resource servers usually check signatures and claims locally using public keys. If a JWT still has a valid signature and is unexpired, it may continue to be accepted even though the authorization server recorded the revocation request. Additional checks are required if invalidation before `exp` is needed.

Ways to implement additional checks include:

| Mechanism | How It Works | Considerations |
|---|---|---|
| Per-token denylist | Resource server checks whether `jti` has been revoked. | Use only when the issuer guarantees unique `jti` in the appropriate scope; lookup keys should pair with issuer and be retained until token expiration. The `jti` claim is not present by default in every JWT. |
| Introspection or centralized status lookup | API queries the authorization server or state service before accepting tokens. | Enhances centralized revocation but introduces latency, load, and dependency on the state service; requires clear caching and failure policies. |
| Distributed revocation events | Authorization server emits events so API gateways and resource servers update block state. | Confirm events are authenticated, reliably delivered, deduplicated, and not dropped. |
| Short access token lifetime | Limits how long a leaked token can be used. | Shrinks risk window but does not immediately revoke already-issued tokens. |

If using a denylist, store an identifier such as `(iss, jti)` rather than raw tokens. Set record retention to at least token expiration plus allowed clock skew. If tokens lack a stable identifier, choose another mechanism; do not invent custom token parsers or ad-hoc identification rules.

For systems requiring rapid response, clearly define maximum latency from revocation until all resource servers reject the token. Account for caches at API gateways, service meshes, verification libraries, and background workers. When the status-check service is unavailable, fail-open vs. fail-closed policies must align with resource sensitivity; access to sensitive data usually warrants denying requests when status cannot be verified.

### 5. Terminate Application Sessions and OIDC Sessions

OAuth token revocation and application logout are related but distinct operations. An application may keep its own session cookie after access tokens are revoked; conversely, UI logout might only delete local cookies while server-side refresh tokens remain valid.

During incident response, end server-side sessions, invalidate cookies or session identifiers, revoke refresh tokens and grants per policy, and require re-login on suspicious devices. If using OIDC, check which logout mechanisms the identity provider and relying parties support, including notifying related session terminations when appropriate. Logout does not automatically replace access token revocation.

An ID token is an authentication assertion intended for the OIDC client. It is not an access token and must not be sent to resource servers to call APIs. When an ID token leaks, evaluate replay risk in the client's login flow, inspect how the client manages `nonce` and sessions, end application sessions if necessary, and handle associated access and refresh tokens via their respective revocation mechanisms. Do not assume an ID token revocation endpoint exists equivalent to the access token revocation endpoint.

### 6. Rotate Credentials or Handle Signing Key Compromises

If a client secret, client private key, or server credential leaks, invalidate the old credential and issue a new one per secret management procedures. Audit which tokens the client requested, which grants remain valid, and which permissions must be revoked. Roll out changes safely so there is no overlap window where both old and new credentials hold excessive privileges.

If a **JWT-signing private key** is compromised, the incident is far more severe than a single leaked access token: attackers can forge arbitrary tokens carrying valid signatures under that key. Immediately stop trusting the compromised key, issue a new key, update JWKS and verifier configurations, and handle key caches across all resource servers. Simply removing the key from JWKS is insufficient if services still hold the old public key in cache or have fallback configs that still trust it.

Signing key rotation can broadly invalidate valid tokens signed with the old key, so coordinate with the issuer and token-receiving services. In a private-key compromise scenario, prioritize stripping trust from the compromised key even if it forces users or clients to re-authenticate. Do not use signing-key rotation as a routine mechanism to revoke an individual leaked access token; use token-, grant-, or session-level revocation while signing keys remain secure.

## Example: Refresh Token Leaked from a Device

Suppose the operations team discovers a user's refresh token appearing in diagnostic logs. The team should act in the following sequence:

1. Restrict access to the logs, stop the logging pipeline from writing new tokens, and identify the environment, issuer, client, user, and leak time. Never copy the token value into reports.
2. Identify the device or session that generated the log. If the device shows signs of compromise, isolate or revoke device access before issuing new credentials.
3. Use a legitimate client to call the revocation endpoint to revoke the refresh token. If the provider supports revoking the token family or grant, apply it per incident policy.
4. End the related application session and require the user to re-authenticate on a trusted device. Inspect access tokens issued from that refresh token and identify how APIs will reject them.
5. Review access logs for anomalous refreshes or API calls during the window the token could have been exposed. Correlate `sub`, `client_id`, audience, scope, `jti` if present, timestamps, and source addresses per privacy policy.
6. Fix logging configuration so tokens are not recorded, purge or restrict copies per retention procedures, and verify through testing that the old token cannot create new sessions or access.

Merely deleting the log line without revoking the refresh token leaves anyone who copied the token able to use it. Revoking the refresh token while leaving a compromised device active allows newly issued tokens to be stolen again on the next login.

## Monitoring and Confirming Containment

After applying revocation controls, verify from the perspective of every component receiving tokens. Test the old token in a controlled test environment and confirm APIs reject it properly. Check access tokens, refresh tokens, application sessions, and dependent services; never paste real tokens into test commands or shared tools.

Monitor for signals such as refresh token reuse attempts, logins from unusual devices or locations, API requests outside normal behavior, spikes in verification errors, and continued access after revocation time. Record when each resource server received the revocation update to measure real latency. If any service failed to receive the update, treat it as an open part of the incident.

Close the incident only once the leak source is controlled, affected credentials have been revoked or replaced, token-receiving services enforce the new state, related sessions have been handled, and suspicious activity has been assessed. Preserve investigation evidence per security and data-retention policies; do not retain raw tokens as evidence.

## Prevention to Reduce Token Exposure Risk

- Keep access tokens in memory where appropriate; avoid storing long-lived tokens in JavaScript-readable areas when the architecture supports safer alternatives. For native apps, use the OS secure storage.
- For session cookies, set `Secure`, `HttpOnly`, and appropriate `SameSite` attributes; protect state-changing operations against CSRF. Cookie attributes do not protect access tokens stored elsewhere.
- Never place tokens in URLs, query strings, analytics, crash reports, telemetry, or logs. Mask sensitive data across client, gateway, and server layers.
- Use authorization code with PKCE where appropriate; restrict scopes, audiences, and token lifetimes to actual need. Do not issue refresh tokens if the application does not require extended access.
- Enable refresh token rotation and reuse detection if supported by the authorization server; protect refresh tokens even more strictly than access tokens due to their ability to mint new tokens.
- Consider sender-constrained access tokens such as mTLS or DPoP when supported by the ecosystem. This reduces the risk of standalone stolen-token replay, though it does not replace revocation if the device or binding key is compromised.
- Build and rehearse revocation playbooks: know the endpoints, caller permissions, owners, cache latencies, session termination steps, and fallback behavior when the authorization server is unavailable.
- Grant least privilege to clients and users; separate audiences across APIs so a token leaked in one place does not implicitly grant access to every service.

Effective response to token compromise requires coordination across the authorization server, OIDC client, API gateway, resource servers, and session management systems. Clearly identify which tokens are affected, revoke at the right level, confirm every token consumer rejects the old credentials, and eliminate the leak root cause before restoring access.
