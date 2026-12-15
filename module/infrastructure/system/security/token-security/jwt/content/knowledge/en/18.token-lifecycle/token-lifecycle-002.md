# Short-Lived Access Tokens and Separate Refresh Mechanisms

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Token Lifecycle. This article applies to authentication and authorization systems in general, independent of programming language, platform, or framework.

## 1. Why Separate Access Tokens and Refresh Tokens?

An access token is a credential sent by a client to a resource server to access authorized APIs or resources. A refresh token is a credential sent by a client to an authorization server to obtain a new access token when the current access token is about to expire or has already expired.

The two tokens serve distinct roles:

- **Access token:** used frequently at resource servers, so it requires a short lifetime, a specific audience, and least-privilege permissions.
- **Refresh token:** used less frequently and only at the authorization server, so it can have a longer lifecycle, provided it is strictly protected, bound to the client/grant, and revocable.

This model limits how long a stolen access token can be used without forcing users to re-authenticate every time an access token expires. However, the refresh token becomes a high-value credential: if stolen, an attacker can repeatedly mint new access tokens until the refresh token or grant is revoked or expires.

Therefore, separating the two tokens is only effective when the lifecycle of both is properly managed. Issuing short-lived access tokens while leaving refresh tokens non-expiring, unrotated, unbound to the client, and unrevocable simply creates a different weak point.

## 2. Distinguishing Access Tokens and Refresh Tokens

| Attribute | Access token | Refresh token |
| --- | --- | --- |
| Purpose | Access resources/APIs | Request new access tokens |
| Destination | Target resource server | Authorization server / token endpoint |
| Usage frequency | Frequent, per API request | Less frequent, when renewal is needed |
| Lifetime | Typically short | Typically longer, but bounded |
| Audience | Resource server or allowed resource group | Authorization server per protocol |
| Permissions | Scopes/permissions needed for the API | Represents a grant able to issue access tokens within authorized bounds |
| Format | May be a JWT or an opaque token | Should typically be an opaque random credential; not required to be a JWT |
| State | JWTs can be verified locally; immediate revocation needs extra mechanisms | Usually requires server-side state for rotation, reuse detection, and revocation |
| Exposure impact | Holder can use it until expiration or block | Holder can mint new tokens, so impact can be prolonged |
| Storage | Depends on client architecture and risk level | More strictly protected storage |

Never send a refresh token to a resource server. A resource server only needs an access token targeted to its audience. If an API accepts a refresh token as an access token, the boundary between the two credentials has been broken.

A refresh token does not have to be a JWT. An unpredictable, high-entropy random string managed statefully on the authorization server is usually easier to rotate and revoke. If a JWT is used as a refresh token, its signature and time claims do not replace tracking the grant, usage state, rotation, and revocation.

## 3. Designing Short-Lived Access Tokens

### 3.1. Benefits and Limitations

A short access-token lifetime shrinks the window during which a stolen token can be used. Once the access token expires, the resource server rejects it based on its time claims, even if the signature remains valid.

However, a short TTL does not automatically solve every problem:

- A stolen token can still be used while it remains valid.
- A stolen refresh token can still mint new access tokens.
- A resource server may accept a revoked token if it only checks signatures and timestamps.
- Clock skew, caching, processing time, and retries can affect effective expiration timing.
- An overly short TTL increases refresh volume, load on the authorization server, and error-handling complexity.

Choose TTLs based on risk, client type, data sensitivity, audience, revocation capabilities, and UX requirements. There is no universal lifetime figure suitable for every system.

### 3.2. Factors That Determine TTL

When selecting a TTL, evaluate:

1. **Resource sensitivity:** an API reading public information has a different risk profile from a funds-transfer or admin API.
2. **Permission scope:** broadly privileged tokens need tighter controls than read-only tokens for a single resource.
3. **Detection and revocation capability:** does the system have introspection, a denylist, grant versioning, or sender constraints?
4. **Client type:** browsers, native apps, desktop apps, and workload or service-to-service clients differ in how well they protect credentials.
5. **Usage frequency:** a token sent across thousands of requests per minute carries different risks and costs than a one-time token.
6. **Latency and availability:** can the refresh endpoint sustain the expected renewal rate?
7. **Business requirements:** do sensitive operations require re-authentication or step-up authentication?

TTL should be configured per token profile or resource policy. Avoid setting a very long TTL across all token types just to cut down refresh calls.

### 3.3. Validating `exp` and Time Claims

JWT access tokens typically use `iat` to represent issuance time and `exp` to represent expiration time. The resource server must validate time claims per policy, with a small clock skew tolerance to handle reasonable clock drift.

- `exp` must be a valid `NumericDate`.
- The token must not be accepted after expiration, except within an explicitly configured small leeway.
- `iat` should not lie in the future beyond the allowed clock skew.
- Effective TTL can be checked via `exp - iat` and bounded by a profile maximum TTL.
- Do not extend validity by adding extra time once a token has expired.
- Do not use `nbf` or `iat` in place of `exp`.

If a resource server accepts excessive clock skew, the effective lifetime of tokens will exceed what the issuer intended. Components should synchronize clocks and agree on leeway bounds.

### 3.4. Access Tokens Must Be Scoped by Audience and Permissions

A short TTL does not replace least privilege. An access token should:

- carry a specific `aud` for the target resource server;
- contain only the required scopes/permissions;
- restrict tenant and access context when required by the profile;
- omit administrative privileges or unnecessary personal data;
- declare a clear token type/profile;
- be signed with a trusted key and configured algorithm.

A token with a 5-minute lifetime that grants system-wide access can still cause severe damage within those 5 minutes. Lifetime and privilege scope must be designed together.

## 4. Refresh Tokens Are Separate Credentials

### 4.1. A Refresh Token Is Not a Second Access Token

A refresh token is only sent to the authorization server at the token endpoint per the protocol. It is not an API-calling credential and should never be accepted by a resource server.

A valid refresh token only permits continuing an already granted authorization within boundaries such as:

- the client bound to the refresh token;
- the subject and grant still being active;
- allowed audiences/resources;
- scopes not exceeding what was originally granted;
- valid refresh token lifetime and status;
- sender constraints or proof-of-possession requirements if configured.

A refresh token is not proof of perpetual login. Account lockout, consent withdrawal, grant expiration, or changed risk policies can all cause refresh requests to be rejected.

### 4.2. Prefer Random, Unpredictable Refresh Tokens

If the refresh token is an opaque credential, generate it using a CSPRNG with high entropy. The token must be long enough to resist practical guessing and contain no usernames, emails, timestamps, or inferable data.

The authorization server can store a hash or HMAC of the refresh token instead of the raw value:

- upon receiving a token, recompute the digest/fingerprint using the chosen mechanism;
- look up the corresponding state record;
- verify client, grant, status, expiration, and rotation state;
- never write the raw token into logs or telemetry;
- protect the HMAC key if using a keyed fingerprint.

Storing a digest does not replace encryption of sensitive data, datastore permissions, or access controls. Choose an appropriate algorithm and ensure the token has sufficient entropy.

### 4.3. Refresh Tokens Should Be Bound to Grants and Clients

A refresh token record should link to the metadata needed for policy enforcement, for example:

| State field | Purpose |
| --- | --- |
| Token reference / digest | Look up and verify the credential |
| Grant/session ID | Identify the originating authorization grant or session |
| Client ID | Restrict which client is allowed to use it |
| Subject ID | Principal represented by the grant, if applicable |
| Authorized scope | Maximum permitted scope granted |
| Resource/audience | Resources permitted to receive access tokens |
| Issued/expiry time | Track lifetime bounds |
| Last used time | Support idle timeout and anomaly detection |
| Family ID / generation | Track rotation and reuse |
| Status | Active, used, revoked, expired, or compromised |
| Sender constraint | Bound key/certificate if enforced by the profile |

Not every system needs the exact same schema, but it must maintain enough state to know which grant a token belongs to, which client may use it, and whether it has been revoked.

## 5. Overall Lifecycle

A typical model:

~~~text
Authentication / Authorization
          |
          v
Authorization Server
          |
          +----> Short-lived Access Token
          |
          +----> Protected Refresh Token
                       |
                       v
                  Client stores
                       |
             Access token expires
                       |
                       v
              Refresh Token Grant
                       |
             Validate client/grant
                       |
             Recalculate permissions
                       |
             Rotate refresh token
                       |
             +---------+---------+
             |                   |
             v                   v
       New Access Token    New Refresh Token
~~~

Stages:

1. **Issuance:** the authorization server verifies authentication/grant, computes permissions, and issues an access token along with a refresh token if allowed by the flow.
2. **Usage:** the client sends the access token to the appropriate resource server.
3. **Refresh:** when the access token is about to expire or has expired, the client sends the refresh token to the token endpoint.
4. **Verification:** the authorization server checks client, token, grant, status, scope/resource, and risk signals.
5. **Rotation:** if enabled, the old refresh token is invalidated and a new one is issued.
6. **Revocation:** logout, reuse detection, consent changes, or incidents can invalidate the refresh token/grant.
7. **Termination:** the access token expires; the refresh token expires, is revoked, or is purged according to retention policy.

Refresh tokens and access tokens have distinct lifecycles. Revoking a refresh token blocks future refreshes, but does not automatically invalidate already issued JWT access tokens immediately.

## 6. Secure Refresh Workflow

### 6.1. Verification Steps

When receiving a refresh request, the authorization server should:

1. Authenticate the client according to its client type and protocol requirements.
2. Identify the refresh token and verify its state.
3. Confirm the token is not expired, not revoked, and not used in violation of rotation rules.
4. Verify the refresh token belongs to the right client/grant.
5. Verify the grant, subject, consent, and session are still active.
6. Verify the requested resource/audience and scopes fall within permitted bounds.
7. Recompute permissions under current policy, including tenant membership and account status.
8. Verify sender constraints if the token is bound to a key/certificate.
9. Issue a new access token per TTL and profile rules.
10. Rotate the refresh token if required by policy; persist state and emit an audit event.

Do not issue a new token solely because a refresh token has a valid signature or has not yet reached `exp`. Grant status and current policy must still be checked.

### 6.2. Scope During Refresh

Per OAuth 2.0, if the client omits the `scope` parameter in a refresh request, the scope is treated as originally granted by the resource owner. If the client specifies scopes, the requested scope must not exceed what was originally granted.

The system should:

- preserve permissions if the grant remains valid and policy has not changed;
- downscope when permissions have decreased or resource policy requires it;
- reject requests that ask for scopes beyond the grant;
- never expand scopes simply because a refresh token is still valid;
- require new authorization/consent when additional permissions are needed.

If a user's permissions were revoked after the previous access token was issued, refreshing must recompute permissions rather than re-issuing stale privileges from an outdated snapshot.

### 6.3. Resource/Audience During Refresh

Never assume a refresh token is valid across all APIs. The authorization server must verify that the requested resource belongs to the grant/client scope. If the system uses resource indicators or explicit audiences, each refresh must adhere to the corresponding policy and profile.

A token for the Orders API cannot automatically be exchanged for a token for the Payments API merely because the client holds a refresh token. Access to another resource must follow an appropriate authorization decision.

## 7. Refresh Token Rotation and Reuse Detection

### 7.1. What Is Rotation?

Refresh token rotation means that after a successful refresh, the authorization server issues a new refresh token and invalidates the old one. The client must safely replace the old token with the new one.

Family example:

~~~text
RT-1 --refresh--> RT-2 --refresh--> RT-3
  |                 |                 |
used/revoked      used/revoked       active
~~~

Rotation lowers the value of an older copy of a refresh token: once a token has been used and replaced, any subsequent use may indicate the credential was cloned.

### 7.2. Reuse Detection

If the authorization server receives a refresh token already marked used/revoked while its family has moved forward, this can indicate replay or token theft.

A common response:

- identify the associated family/grant;
- record the reuse event;
- revoke the active refresh token in the family or the entire grant per policy;
- require the user/client to re-authorize;
- log an audit event and raise an alert;
- investigate the device, client, timing, and request origin.

Do not simply reject the old token while continuing to accept the newer token without risk evaluation. An attacker may be holding the latest token copy.

### 7.3. Rotation Must Handle Concurrency

Two concurrent refresh requests may submit the same refresh token. Without atomic operations, the system could mint two successor tokens or misclassify a legitimate request as reuse.

Design requirements:

- transition token state from active to used atomically;
- allow only one request to win consumption of the token;
- record parent/child or generation relationships within the family;
- clearly define retries and lost-response handling;
- avoid wide grace periods that allow old tokens to be accepted loosely.

If a client issues parallel refresh requests, the client should coordinate so that only one refresh is in flight for a given grant. The authorization server must still enforce server-side protection because clients cannot be blindly trusted.

### 7.4. Lost Response After Rotation

A tricky edge case: the authorization server consumes RT-1 and issues RT-2, but the response is lost in transit. The client still only has RT-1; if it retries, the server might detect reuse and revoke the family.

This is a trade-off between replay protection and recoverability. Implementation options must be explicitly designed:

- use appropriate idempotency/transaction mechanisms to handle retries of the same operation;
- bind retries to the verified client/session and request context;
- use a very narrow grace window only if the threat model and sender constraints permit;
- if safe recovery is not possible, require re-authorization.

Never return a new refresh token based solely on a request carrying an old RT without verifying sufficient context; doing so could allow a token thief to obtain the successor token.

## 8. Binding Refresh Tokens to Clients and Senders

Refresh tokens should be bound to the client to which they were issued. For confidential clients, the authorization server authenticates the client per protocol requirements. For public clients, no embedded client secret can reliably prove application identity the way a confidential client does, so additional safeguards are needed.

Sender-constrained mechanisms can reduce the risk of a stolen token string being used by an unauthorized party:

- **DPoP:** the client proves control of a key using an application-layer proof; tokens can be bound to that key.
- **Mutual TLS certificate-bound tokens:** tokens are bound to a client certificate; the caller must prove possession of the corresponding private key.
- **Other device/key binding mechanisms:** use only when the profile and ecosystem clearly define how proofs are generated, stored, rotated, and verified.

Sender constraints do not make tokens impossible to steal or misuse in all scenarios. If an attacker compromises both the token and the ability to sign with the key, risk remains. Therefore, TTLs, rotation, revocation, anomaly detection, and endpoint hardening are still necessary.

Do not treat IP addresses or User-Agent strings as strong sender constraints. They can change, be shared, or be spoofed.

## 9. Securely Storing Refresh Tokens on the Client

Refresh tokens are typically higher value than access tokens because they can mint new tokens repeatedly. Storage depends on the client type:

### 9.1. Web Applications With an Intermediary Backend

A generally safer pattern is keeping refresh tokens in a Backend-for-Frontend (BFF) or server-side session store. The browser only holds a session cookie configured with appropriate attributes such as `Secure`, `HttpOnly`, and `SameSite` per the architecture.

Benefits:

- refresh tokens never need to appear in browser JavaScript;
- the backend can manage rotation and revocation centrally;
- the browser only holds an application session credential;
- reduces the likelihood of XSS directly exfiltrating the refresh token.

Cookie-based sessions still require CSRF protection, proper domain/path scoping, HTTPS, and XSS defenses. `HttpOnly` prevents JavaScript from reading the cookie, but does not stop a malicious script on a compromised page from issuing authenticated requests.

### 9.2. Single-Page Applications / Public Browser Clients

If a browser client holds refresh tokens directly, treat them as credentials exposed to XSS theft. Local storage persists across sessions and is readable by same-origin JavaScript; it should not be treated as a secret vault.

Risk mitigations:

- prefer architectures that keep refresh tokens out of JavaScript whenever feasible;
- when using a public client, enforce refresh token rotation or sender constraints per RFC 9700;
- enforce strict CSP, dependency controls, and XSS surface reduction;
- avoid long-term refresh token persistence in local storage;
- enforce idle/absolute lifetimes and revocation support;
- ensure tokens never appear in URLs, consoles, analytics, or error reports.

Storing tokens in memory limits persistence across page reloads, but does not prevent active XSS scripts from reading or using them. Evaluate the full threat model rather than relying on a single storage choice.

### 9.3. Native/Mobile/Desktop Clients

For native or desktop applications, prefer OS-provided secure credential storage bound to app permissions and device lock mechanisms. Never hardcode refresh tokens or secrets in binaries, config files, logs, or unprotected backups.

If the device is rooted/jailbroken or the environment is compromised, local token protection can degrade. Combine storage protection with device/session risk assessment, rotation, revocation, and re-authentication when risk increases.

### 9.4. Never Log or Share Refresh Tokens

Never place refresh tokens into:

- URLs or query strings;
- logs, traces, crash reports, or analytics;
- clipboards or notifications;
- telemetry payloads;
- support tickets or screenshots;
- message queues lacking credential controls.

When correlation is needed, use a grant ID, token reference, or protected fingerprint instead of the raw token value.

## 10. Refresh Token Lifetime and Session Lifetime

Refresh tokens can outlive access tokens, but should not be non-expiring by default. Enforce at least two bounds:

- **Absolute lifetime:** the maximum point in time a grant/refresh token may exist since issuance.
- **Idle lifetime:** the maximum period of inactivity before a refresh token/grant becomes invalid.

Some systems also limit refresh count, time since last authentication, or require risk-based step-up.

Illustrative example:

| Component | Hypothetical policy |
| --- | --- |
| Access token | Short TTL, e.g., 5 minutes |
| Refresh token absolute lifetime | e.g., 30 days from issuance |
| Refresh token idle timeout | e.g., 7 days of inactivity |
| Reauthentication | Required for sensitive actions or when auth age exceeds limit |

These numbers illustrate how limits combine; they are not universal defaults. Actual TTLs must reflect the threat model, client type, data sensitivity, and operational needs.

A successful refresh may update the last-used timestamp, but should not automatically reset the absolute lifetime. If each refresh extends lifetime indefinitely, a stolen credential can retain access without bound.

Distinguish clearly between:

- access token expiration;
- refresh token expiration;
- grant/session expiration;
- authentication age (`auth_time`);
- idle timeout and absolute timeout.

A session may remain active yet have an authentication age too old for a sensitive action. In that case, refreshing the access token does not replace reauthentication/step-up.

## 11. When Clients Should Refresh

Clients can refresh upon access token expiration or proactively slightly before expiry to avoid failing in-flight API requests. If refreshing proactively:

- compute the refresh time from `exp` plus a clock-skew buffer;
- avoid refreshing too early, which increases load and wastes useful token lifetime;
- prevent multiple concurrent requests from triggering parallel refreshes;
- share the newly acquired access token across waiting requests in the same session;
- coordinate rotation so only one refresh token is consumed per generation.

A conceptual strategy:

~~~text
if accessToken.expiresAt <= now + refreshSafetyWindow:
    acquireRefreshLock(grantId)

    if accessToken is still valid beyond refreshSafetyWindow:
        releaseRefreshLock(grantId)
        return accessToken

    response = refreshOnce(currentRefreshToken)
    atomicallyReplaceStoredTokens(response)
    releaseRefreshLock(grantId)
    return response.accessToken
else:
    return accessToken
~~~

This is pseudocode, not a rigid rule. Clients must handle lock timeouts, process crashes, lost responses, and token rotation. Never hold locks indefinitely or persist partial token updates that leave the access token and refresh token on mismatched generations.

Do not blindly trigger a refresh on every HTTP 401. A 401 may stem from an invalid signature, mismatched issuer/audience, revoked token, or invalid credential. Clients should attempt refresh only when the error is confirmed per the API contract to indicate an expired access token, avoiding infinite refresh loops.

## 12. Revocation and Logout

### 12.1. Revoking Refresh Tokens

On logout, detected refresh token reuse, device loss, client compromise, or grant revocation, the authorization server must invalidate the refresh token and associated state.

Revocation can target:

- a single refresh token;
- an entire refresh token family;
- a client's grant/session;
- all sessions of a subject;
- a specific credential or client during an incident.

The revocation scope should match business intent and the threat model. Logging out on one device does not necessarily log out all devices unless policy requires it.

### 12.2. Issued JWT Access Tokens May Still Be Valid

Revoking a refresh token does not automatically invalidate previously issued JWT access tokens. If resource servers only validate signatures, issuer, audience, and `exp`, existing tokens may still be accepted until expiration.

To invalidate access tokens sooner, a system can use:

- short access token TTLs to bound the window;
- a denylist by `jti` or token reference;
- introspection or grant-status lookups;
- grant/session versions checked by resource servers;
- sender-constrained tokens with updated policies;
- revocation event distribution to resource servers.

Each option introduces trade-offs in latency, availability, caching, and consistency. Determine how immediate revocation actually needs to be.

### 12.3. Client-Side Logout Alone Is Insufficient

Deleting tokens from client-side storage only stops that specific client instance from sending them. A copy stolen elsewhere can still be used.

A complete logout workflow may require:

1. Calling the protocol revocation or session-termination endpoint.
2. Having the authorization server mark the refresh token/grant revoked.
3. Deleting tokens and session state on the client.
4. Propagating revocation state to resource servers if early access-token invalidation is needed.
5. Logging an audit event without storing raw tokens.

## 13. Refresh Error Handling and Resilience

Not all refresh errors are retryable:

| Error | Handling |
| --- | --- |
| Access token expired, refresh token valid | Perform refresh per policy |
| Refresh token expired | Prompt for re-authorization / re-login |
| Refresh token revoked | Do not retry; terminate grant/session |
| Client authentication failed | Do not retry infinitely with bad credentials; fix client/config |
| Requested scope/resource exceeds grant | Downscope or request new authorization |
| Refresh token reuse detected | Revoke family/grant per policy and investigate |
| Network timeout before server processing | Controlled retry if confirmed unconsumed |
| Timeout with unknown rotation outcome | Use idempotency/coordination; do not resend old token blindly |
| Authorization server temporarily unavailable | Apply backoff, preserve valid session state, avoid refresh storms |

Clients should apply exponential backoff with jitter for transient errors, but never retry permanent authentication/authorization failures. If the access token is expired and refresh fails, transition the user cleanly to the appropriate authentication flow.

Never keep calling APIs with an expired access token simply because the refresh endpoint is failing. Resource servers must still enforce expiration, and clients must handle unauthenticated states explicitly.

## 14. Detecting Refresh Token Abuse

Because refresh tokens are used less frequently than access tokens, anomalous patterns can be strong indicators of compromise:

- the same refresh token appearing from unusual devices or origins;
- reuse of an already rotated token;
- refresh frequency significantly above baseline;
- a single grant repeatedly requesting tokens for varying audiences or scopes;
- refresh attempts continuing after a subject is locked or consent is withdrawn;
- client identity mismatches against the grant;
- sender constraint verification failures;
- refreshes originating from high-risk environments or locations.

Events can be logged with grant ID, client ID, pseudonymized subject reference, token family/generation, timestamp, outcome, and reason code. Never log raw refresh tokens, access tokens, or secrets.

When compromise indicators appear, consider revoking the family/grant, requiring re-authentication, notifying the user, and investigating previously issued access tokens. Simply rotating the token without addressing the compromised session may allow the attacker to continue.

## 15. Reference Architectures

### 15.1. Access Tokens to Resource Servers, Refresh Tokens to Authorization Server

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server

    C->>AS: Authorization / token request
    AS->>C: Short-lived access token + refresh token
    C->>API: API request with access token
    API->>API: Verify signature, iss, aud, exp, scope
    API->>C: Protected resource response

    Note over C: Access token nearing expiration
    C->>AS: Refresh grant with refresh token
    AS->>AS: Verify client, grant, status, scope
    AS->>AS: Rotate refresh token if applicable
    AS->>C: New access token + new refresh token
    C->>C: Atomically replace token state
~~~

### 15.2. Refresh Token Family States

~~~mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Used: Successful refresh and rotation
    Used --> Active: Next generation created
    Used --> Compromised: Reuse detected
    Active --> Revoked: Logout / revoke / grant revoked
    Active --> Expired: Absolute or idle lifetime exceeded
    Compromised --> Revoked: Family revoked
    Revoked --> [*]
    Expired --> [*]
~~~

This diagram is a conceptual model. Implementations must persist family/generation state and apply atomic updates, rather than relying solely on a JWT claim.

## 16. Authorization Server Pseudocode

~~~text
function refreshAccessToken(request):
    client = authenticateClientAccordingToType(request.client)
    require client is valid

    tokenRecord = refreshStore.findBySecureFingerprint(
        request.refreshToken
    )
    require tokenRecord exists

    transaction = refreshStore.beginAtomicTransaction(
        tokenRecord.familyId
    )

    require tokenRecord.clientId == client.id
    require tokenRecord.status == ACTIVE
    require tokenRecord.absoluteExpiry > now
    require tokenRecord.idleExpiry > now

    grant = grantStore.load(tokenRecord.grantId)
    require grant.status == ACTIVE
    require grant.clientId == client.id
    require grant.subjectIsEligible

    if tokenRecord.isSenderConstrained:
        verifyProofOfPossession(request, tokenRecord.binding)

    require tokenRecord.generation is currentGeneration

    currentPermissions = policyEngine.recalculate(
        grant.subject,
        client,
        grant.resources,
        grant.tenant
    )

    grantedScopes = intersect(
        tokenRecord.authorizedScopes,
        request.requestedScopesOrOriginal,
        currentPermissions
    )
    require grantedScopes satisfy request policy

    markRefreshTokenUsedAtomically(tokenRecord)

    newAccessToken = issueShortLivedAccessToken(
        subject = grant.subject,
        audience = selectAllowedAudience(request, grant),
        scopes = grantedScopes,
        expiration = accessTokenPolicy.expiration
    )

    newRefreshToken = generateHighEntropyRefreshToken()
    storeNextGeneration(
        family = tokenRecord.familyId,
        parent = tokenRecord.id,
        client = client.id,
        grant = grant.id,
        token = secureFingerprint(newRefreshToken),
        scopes = grantedScopes
    )

    commit(transaction)
    return newAccessToken, newRefreshToken
~~~

This pseudocode illustrates the checks and transaction boundaries. Production systems must handle transaction rollbacks, signing service errors, lost responses, client retries, and audit events. Never mark an old token as used and leave state half-updated without a consistent recovery mechanism.

## 17. Required Tests

| Category | Scenario | Expected Result |
| --- | --- | --- |
| Access expiry | Access token expired | Resource server rejects |
| Refresh validity | Valid refresh token, active grant | New access token issued per policy |
| Refresh expiry | Refresh token past absolute/idle lifetime | Rejected; re-authorization required |
| Client binding | Different client presents refresh token | Rejected |
| Scope | Requested scope exceeds grant | Downscoped or rejected |
| Permission change | Subject permissions revoked before refresh | New token omits revoked permissions |
| Audience | Requested resource outside grant | Rejected |
| Rotation | Successful refresh | Old token used/revoked, new token active |
| Reuse | Previously rotated refresh token reused | Reuse detected and family handled |
| Concurrency | Two requests refresh same token concurrently | Only one request consumes token |
| Lost response | Server rotates but response is lost | Retry follows designed recovery without creating invalid family fork |
| Logout | Refresh token/grant revoked | Further refreshes fail |
| Access revoke | Refresh revoked while old access JWT unexpired | Behavior matches chosen access-token revocation mechanism |
| Sender constraint | Invalid proof/key | Rejected |
| Storage | Token exposure via logs/URLs/analytics | Controls verify no credentials logged |
| Failure | Authorization server or state store transient error | Backoff, fail-safe per policy, no fallback privilege grant |

Also test that the client maintains at most one active refresh request per grant, replaces access/refresh tokens atomically, and stops using previous refresh token generations after rotation.

## 18. Mistakes to Avoid

- Using long-lived access tokens just to reduce refresh frequency.
- Using a refresh token as a bearer token to call APIs.
- Assuming refresh tokens must be JWTs.
- Treating an unexpired refresh token as sufficient to issue new access tokens without checking the grant.
- Leaving refresh tokens without an absolute lifetime or idle timeout.
- Failing to bind refresh tokens to a client/grant.
- Omitting rotation or sender-constraining for public clients under current security guidance.
- Omitting refresh token reuse detection.
- Performing non-atomic rotation that forks a family under concurrent requests.
- Failing to handle lost responses after the server has consumed a token.
- Assuming revoking a refresh token immediately invalidates old JWT access tokens.
- Storing refresh tokens in script-accessible storage without evaluating XSS risks.
- Logging refresh tokens or access tokens in logs, URLs, or analytics.
- Expanding scope/audience during a refresh.
- Using refresh to bypass reauthentication or step-up authentication when required by policy.

## 19. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant and scope rules during refresh.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token protection, rotation, sender constraints, and public clients.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint and semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): inspecting token status at the authorization server.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens to keys and proof of possession.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication and certificate-bound tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): time claims and JWT structure.

**Key takeaway:** Access tokens should be short-lived and scoped by audience and permissions; refresh tokens are separate credentials sent only to the authorization server and must be bound to the client/grant. Protect client storage, enforce absolute/idle lifetimes, apply rotation or sender constraints appropriately, detect reuse, and recognize that revoking a refresh token does not automatically invalidate already issued JWT access tokens.
