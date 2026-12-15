# Purpose of the Refresh Token

An order management application may issue an **access token** valid for only 15 minutes to limit how long an attacker can use a stolen token. However, if users had to log in again every 15 minutes, the experience would be very inconvenient. A **refresh token** solves this tension: it allows the client to **request a new access token from the Authorization Server** while the granted permissions and authorization session remain valid, without forcing the user to repeat the entire authentication process every time the access token expires.

A refresh token is not a "longer-lived access token" or a key allowed to be presented to every API. It is a **credential issued conditionally to renew access**. Precisely because it can be used over a longer period than an access token, a refresh token typically needs strict protection, client binding, limited permissions, and revocability.

This lesson belongs to the **Refresh token** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The content places refresh tokens within the OAuth 2.0/OpenID Connect (OIDC) trust model, distinguishes JWTs, opaque tokens, access tokens, and refresh tokens; and connects issuance, claims, scopes, audience, storage, revocation, and the risks of theft or replay.

After this lesson, you will be able to explain **why refresh tokens are needed**, when they should not be issued, what happens during access token refresh, why refresh tokens must be protected differently from access tokens, and how a client/Authorization Server handles revoked, stolen, or reused tokens.

## 1. What problem does a refresh token exist to solve?

An access token is a credential that a **client** sends to a **Resource Server** to call protected resources. With a bearer access token, any party that obtains the token value can generally use it according to its audience, scope, and expiration, unless sender-constraining measures are in place. Therefore, access tokens are typically designed to be **relatively short-lived** according to risk level.

Without a mechanism to maintain authorization, an expired access token forces the client to ask the user to go through the login/authorization flow again, or use another appropriate method to request a token.

A **refresh token** creates a dedicated mechanism:

1. The client receives an access token and **may** receive a refresh token after a valid authorization flow.
2. The client uses the access token to call the Resource Server while the access token remains valid.
3. When continued access is needed, the client sends the refresh token to the **Authorization Server's token endpoint**.
4. The Authorization Server validates the refresh token, client, authorization grant, revocation status, and policy, and **may issue a new access token**.
5. If a rotation policy is applied, the Authorization Server may also issue a **replacement refresh token**, rendering the old refresh token unusable.

Thus, a refresh token helps **decouple the short lifetime of an access token from the duration a client is allowed to maintain access**. However, that is a conditional privilege, **not a guarantee that a login session will persist forever**.

### Three commonly confused token types

| Aspect | Access token | Refresh token | OIDC ID token |
|---|---|---|---|
| **Purpose** | Access protected APIs/resources | Request a new access token from the Authorization Server | Convey identity authentication results to the client |
| **Recipient** | Resource Server, per the granted audience | Token endpoint of the Authorization Server | Client/Relying Party |
| **Who uses it?** | Client calling APIs | Client executing the refresh grant | Client verifying login under OIDC |
| **Typical lifetime** | Relatively short per policy | Can be longer, but must be bounded and revocable | Per OIDC policy; not used as an access token |
| **Format** | JWT or opaque | Typically an opaque string to the client; internal implementations may vary | Typically a JWT |
| **If exposed** | Can be used to call APIs until expiration/revocation | Can be used to **continue requesting access tokens**, prolonging the damage | Can expose identity claims and create risks in certain contexts |

**Do not send a refresh token in the Bearer header to call a Resource Server.** A Resource Server should only accept access tokens matching its own profile and audience. The difference between *access* and *refresh* is **security function**, not "which string is longer" or "which string looks like a JWT."

## 2. Where does a refresh token sit in the OAuth 2.0 model?

In OAuth 2.0, three main parties are involved:

- **Authorization Server (AS):** manages grants, verifies clients, issues and revokes tokens; the token endpoint decides whether to issue a new access token.
- **Client:** holds the refresh token when issued, sends it to the AS over a secure channel, and updates token state after refreshing.
- **Resource Server (RS):** protects APIs, verifies access tokens, audience/scopes, and resource permissions; **does not need and should not receive refresh tokens**.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Log in / start authorization flow
    C->>AS: Authorization Code + PKCE / appropriate flow
    AS-->>C: Access token AT1 and possibly refresh token RT1
    C->>RS: GET /orders with AT1
    RS-->>C: 200 if token and permissions are valid
    Note over C: AT1 expires or is about to expire
    C->>AS: grant_type=refresh_token + RT1
    AS->>AS: Validate RT1, client, permissions, and policy
    AS-->>C: Access token AT2 and possibly RT2
    C->>RS: GET /orders with AT2
    RS-->>C: Result per policy
~~~

The diagram uses **Authorization Code + PKCE** as a common example for user-facing applications; it does not mean every flow has a refresh token. Whether a refresh token is issued depends on the client type, granted permissions, security level, Authorization Server policy, and applicable profile.

### Not every flow needs a refresh token

With the **Client Credentials grant**, the client typically can authenticate directly with the AS to request a new access token; under OAuth 2.0, a refresh token **should normally not be issued** in this flow. Issuing an additional long-lived credential can increase the attack surface without commensurate benefit.

For applications that only require short-term access, restarting the authorization flow or using a secure server-side session may be more appropriate than issuing a long-lived refresh token to the client. **Do not issue a refresh token just so the client has both `access_token` and `refresh_token` fields.**

In **OpenID Connect**, the **offline_access** scope is how a client requests access when the user is no longer directly present. However, requesting this scope **does not automatically guarantee receiving a refresh token**: the OpenID Provider still enforces conditions on flow, consent, and issuance policy. **Offline access** also does not mean the refresh token is allowed to live indefinitely or bypass revocation mechanisms.

## 3. Why must access tokens and refresh tokens be separated?

If a single access token usable for months were issued to avoid re-login, **a single access token exposure** could grant continuous API access for a long time. Separating the two tokens changes how risk is managed:

| Objective | Access token | Refresh token |
|---|---|---|
| **Limit where it is used** | Audience restricts Resource Server; scope restricts granted permissions | Used only at the token endpoint; bound to client/grant per policy |
| **Limit API permission exposure window** | Short lifetime per risk | Does not call APIs directly; continuing requires passing AS checks |
| **Revoke ability to obtain new tokens** | May require denylist/introspection or waiting for expiration | AS can reject refresh immediately once state is revoked |
| **Detect credential reuse** | Bearer access tokens are normally used multiple times | Rotation allows detecting reuse of an old refresh token |
| **Protect sensitive material** | Avoid exposure since it is sent to APIs frequently | Requires strict protection because it can request new tokens over a long period |

Refresh tokens **do not eliminate** the risk of theft; they shift most of the ability to sustain long-term access to a **state- and policy-checking token endpoint**. Therefore, the quality of refresh token verification, storage protection, and revocation mechanisms is decisive.

A **self-contained JWT access token** may remain valid until `exp` at the RS even after the refresh token has been revoked, if the RS has no additional revocation-state check. Conversely, an **opaque access token** introspected against current state can be invalidated earlier, though introspection caching still introduces latency. This is the difference between **stopping the issuance of new tokens** and **stopping acceptance of already-issued tokens**.

## 4. Step-by-step access token refresh flow

Suppose the client has received a valid refresh token after an authorization grant. When a new access token is needed, the client sends a `grant_type=refresh_token` request to the token endpoint.

HTTP example (credentials are placeholders only):

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token-value>&client_id=shop-web
~~~

This example illustrates a **public client**. For a **confidential client**, the token endpoint also requires client authentication using the registered method (e.g., client secret over a secure channel, `private_key_jwt`, or mTLS). The `client_id` value in the request **does not by itself prove the identity of a public client**. Refresh token protection methods must match the client type and applicable security profile.

The Authorization Server needs to check:

1. **Correct token endpoint and grant:** the request is validly formatted; the client is permitted to use the refresh token grant.
2. **Existing credential:** the refresh token is recognized, still valid, not revoked, and has not exceeded its absolute lifetime or inactivity limit if applicable.
3. **Client binding:** the token was issued to the exact client requesting the refresh; a confidential client must authenticate successfully.
4. **Authorization status:** the original grant, consent if required, and account permissions still permit issuing a new token.
5. **Scope and audience:** do not allow expansion beyond the original grant and current policy; if the client requests a narrower scope, issue according to permitted conditions.
6. **Rotation/sender-constraining:** enforce binding and reuse detection mechanisms according to client type and policy.
7. **Consistency:** update token state and generate new tokens safely when concurrent requests occur.

A successful response may look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<new-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read",
  "refresh_token": "<new-refresh-token-if-rotated>"
}
~~~

This is an example; **not every response includes a new `refresh_token`**; when rotation is performed, the client must replace the old refresh token with the new value. `expires_in` in the example is 900 seconds for the access token, **which does not prove the refresh token has the same lifetime**.

### Scope narrowing on refresh

Suppose the original grant issued `orders:read`, but later the user is removed from the tenant. The Authorization Server may deny the refresh or issue only the permissions still allowed depending on policy. **A refresh token must not be used to request additional `payments:charge`** if that permission was not part of the grant and was not validly authorized.

Even if the AS returns a new access token with `scope=orders:read` and `aud=orders-api`, the **Orders API** must still check authorization for the specific order itself. Refreshing does not turn a scope into unrestricted access to every resource.

## 5. What is refresh token rotation and what does it help with?

**Refresh token rotation** is the strategy of replacing the refresh token after each successful refresh:

1. The client holds **RT1**.
2. The client sends RT1 to the AS to request a new access token.
3. The AS verifies RT1 and renders **RT1 no longer usable**, then returns **AT2** and **RT2**.
4. The client stores RT2 and stops using RT1.
5. If RT1 reappears, the AS treats this as a sign of **reuse** to be handled per policy.

~~~mermaid
flowchart TD
    A["RT1 is valid"] --> B["Client sends RT1 to refresh"]
    B --> C{"AS checks client, grant, state"}
    C -->|Failed| X["Reject"]
    C -->|Passed| D["Atomic: RT1 invalidated, issue RT2 + AT2"]
    D --> E["Client stores RT2 securely"]
    E --> F{"Request reusing RT1?"}
    F -->|Yes| G["Detect reuse, apply risk policy"]
    F -->|No| H["Continue valid lifecycle"]
    G --> I["May revoke token family, require re-authentication"]
~~~

**Rotation does not make theft disappear.** If an attacker obtains RT1, one party may refresh first; when the other party uses the invalidated RT1, the server detects reuse. The system **cannot necessarily determine which party is legitimate solely from the reuse event**; it typically must treat the entire related token chain as potentially compromised and apply a policy such as revoking the **token family**.

Because the same refresh token can be sent in two closely spaced requests due to retries or multiple application tabs, the system must explicitly design handling for **concurrency, timeouts, and retries**. Changing RT1's state and issuing RT2 must be consistently protected so that both requests are not accepted as the first. Do not arbitrarily create a "grace period" for old refresh tokens if doing so defeats the goal of reuse detection.

### Example state transitions at the Authorization Server

| Point in time | RT1 state | RT2 state | Outcome |
|---|---|---|---|
| Before refresh | Active | Does not exist yet | Client is allowed to use RT1 |
| After valid refresh | Used/Invalid | Active | Client uses RT2 from this point on |
| Another request with RT1 | Used/Invalid | May be revoked due to risk | Rejected; reuse handling triggered |
| User logs out / grant revoked | Invalid | Revoked | No new tokens issued from the revoked family |

These state names are only an illustrative model; actual storage and detection mechanisms depend on the Authorization Server. A system may also use **sender-constrained refresh tokens** (e.g., an appropriate proof-of-possession mechanism) to reduce the chance that a thief with only the raw token string can use it.

## 6. Refresh tokens must be protected as high-value secrets

Because a refresh token can allow requesting access tokens **multiple times**, the consequences of exposure can last longer than a short-lived access token. Protect at least the following layers:

### 6.1. Transport and receiving endpoints

- Send refresh tokens only over **HTTPS/TLS** to the **correct AS token endpoint**. Do not pass them to Resource Servers, third-party APIs, or via query strings.
- Do not log refresh tokens in HTTP access logs, APM/tracing, crash reports, URLs/history, emails, support tickets, or public token-decoding tools.
- The token endpoint must check **client binding**; for confidential clients, it must authenticate the client using the proper method.
- Prevent endpoint abuse with monitoring, appropriate rate limiting, and error controls; do not reveal to unauthorized callers whether an arbitrary token exists.

### 6.2. Storage by client type

| Client | Approaches to consider | Remaining risks |
|---|---|---|
| **Backend/confidential client** | Store refresh tokens server-side with strict access control, encryption/secret manager where appropriate, tenant/user isolation | Server, log, backup, or insider access exposure |
| **Web app with BFF** | BFF holds tokens server-side; browser holds session cookie with appropriate `HttpOnly`, `Secure`, `SameSite` | XSS can still send requests; cookies need CSRF protection depending on usage |
| **SPA/public browser client** | Minimize JavaScript access to tokens when possible; use rotation or sender-constraining and appropriate short-lived policies | XSS or third-party scripts can read tokens stored in JS-accessible storage |
| **Mobile/native client** | Use OS secure storage/keychain/keystore where appropriate, protect redirect flows and the device | Compromised device, backups, malware, or hooking |

No token storage method eliminates every risk. For example, an **HttpOnly cookie** prevents JavaScript from reading the cookie directly, but does not eliminate XSS impact; a malicious script can still invoke APIs within the user's session. When cookies are sent automatically by the browser, **CSRF** protection and proper domain/path scoping are required.

At the Authorization Server, random opaque refresh tokens should be generated using a **CSPRNG** with sufficient entropy; a one-way derived value can be stored for lookup instead of plaintext if the architecture permits. Token state, metadata, backups, and administrative access must be protected. **Opaque format does not mean the token does not need to be kept secret.**

## 7. How do refresh tokens relate to JWTs, opaque tokens, and claims?

**Access/refresh** is a classification by **intended use**; **JWT/opaque** describes the **format and how the recipient verifies it**.

| Combination | Meaning and conditions |
|---|---|
| **Self-contained JWT access token** | Resource Server can verify signature, issuer, audience, timestamps, and scope locally; refresh token can have its state managed separately at the AS. |
| **Opaque access token** | Resource Server typically introspects via the AS or a trusted source; `active` status can reflect early revocation if caches are sufficiently fresh. |
| **Opaque refresh token** | Client only sees a secret string; AS looks up state, client binding, grant, expiration, and revocation before refreshing. |
| **Structured internal refresh token** | AS may use another format, but the **client must not interpret it** or send it to APIs; AS must still enforce revocation/binding state. |
| **OIDC ID token** | Used by the client to verify login results; not used as a refresh token or API access token. |

An illustrative JWT access token payload:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1899999000,
  "exp": 1900000800,
  "jti": "sample-token-101"
}
~~~

These are **dummy claims**, not a signed JWT. This token is intended for **orders-api**. When the access token expires, the client must not modify `exp` itself and treat the token as valid. It must perform a **refresh grant at the AS**, which has the authority to decide whether to issue a new token.

### Why not embed a refresh token inside an access token?

A standard JWS-signed JWT has a **Base64url-readable payload**; the signature protects integrity, not confidentiality. If a refresh token is placed in an access token claim, every party that receives the access token (client, gateway, API, logs) can see the refresh credential. When the access token leaks, **the refresh token leaks too**, defeating the goal of separating short-lived API access from the long-lived credential.

**Do not embed refresh tokens inside access token claims, ID tokens, or URLs.** Keep the two credentials separate and send each only to its intended recipient.

## 8. Distinguishing session extension, logout, and refresh token revocation

A user may say "log out," but a real system has multiple layers of state:

1. **Application session:** BFF/session cookie or logged-in state at the client.
2. **Authorization Server/Identity Provider authentication session:** may allow SSO login in other applications.
3. **Refresh token or token family:** the client's ability to request new access tokens.
4. **Issued access tokens:** credentials currently being checked by Resource Servers.

Deleting tokens from client memory stops the client from using them, **but does not guarantee that a stolen copy of the refresh token disappears**. When refresh capability must be terminated, **revocation** or invalidation of the corresponding grant/session at the AS must be used.

**OAuth 2.0 Token Revocation (RFC 7009)** defines how a client requests token revocation. Simplified HTTP example:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <encoded-client-credentials>

token=<refresh-token-value>&token_type_hint=refresh_token
~~~

`token_type_hint` is only a **lookup hint for token type**, not self-proof of validity. Client authentication and authorization to revoke according to client type/profile must be enforced; do not let an arbitrary caller revoke someone else's credential.

Revoking a refresh token can block future access token requests, but **does not by default immediately invalidate already-issued access tokens**. For self-contained JWTs, an RS may still accept the token until `exp` if no additional revocation check is performed; for opaque tokens/cached introspection, latency depends on TTL and invalidation.

**Logging out of an app, logging out of SSO, and revoking all tokens are not always the same operation.** Product design must clearly state the scope of logout: current device only, all sessions of the client, or the account across multiple applications.

## 9. Do refresh tokens inherently resist theft or replay?

No. If a refresh token is a **bearer** credential and an attacker has the exact valid string, they can attempt to use it at the token endpoint. Unlike an access token, a legitimate client does not normally reuse the same refresh token repeatedly in the same way; therefore **rotation/reuse detection** can help detect signs of copying.

Complementary risk-reduction measures:

- **Rotation + reuse detection:** replace the refresh token after each exchange, and handle reappearance of old tokens.
- **Sender-constraining:** bind the refresh token to key material/proof that the client must demonstrate upon use, when supported by the system.
- **Client binding and client authentication:** refresh tokens may only be used under the authorization relationship for which they were issued.
- **Expiration, inactivity timeout, and revocation:** do not maintain refresh capability indefinitely if the user has stopped using the app or withdrawn authorization.
- **Storage and transport protection:** prevent token leakage via XSS, logs, storage, backups, or request URLs.
- **Least privilege:** a compromised refresh token must not be usable to escalate scope or audience beyond the grant.

For **public clients**, modern OAuth security guidance requires appropriate replay detection mechanisms, typically **refresh token rotation or sender-constrained refresh tokens**. Confidential clients must also protect their credentials and ensure tokens are bound to the proper client.

Do not confuse **refresh token reuse** with access token reuse: a bearer access token may be sent across many requests during its validity period; reusing an access token is not inherently abnormal. Rotation applies to the **refresh** credential, not swapping access tokens on every GET request.

## 10. How should the client react when a refresh fails?

Not every error can be solved by retrying repeatedly. Common causes:

| Situation | Meaning | Client-side handling |
|---|---|---|
| Access token expired, refresh token valid | Can request a new token | Refresh once per flow, then call API with the new access token |
| Refresh token revoked/expired/unrecognized | AS no longer accepts the grant/token | Clear stale credentials, prompt for re-authentication/re-authorization as needed |
| Old refresh token reused after rotation | Possible replay or synchronization bug | Do not keep retrying the old token; follow re-authentication/recovery procedure |
| Client authentication failed | Invalid client or credential | Do not bypass authentication; check configuration and credential security |
| Temporary AS network/5xx error | Unknown whether the grant was processed | Controlled retry; avoid blindly resending the old token if rotation may have occurred |
| API returns **403** due to scope/policy | Token may be valid but lacks permissions | Do not refresh endlessly seeking broader permissions; handle insufficient permissions appropriately |

At the token endpoint, an invalid refresh token is typically reported with the OAuth **`invalid_grant`** error where applicable. The client should not treat `invalid_grant` as a cue to invent another refresh token or keep looping requests indefinitely.

### Concurrent requests are a tricky case

Suppose an SPA has three API requests that simultaneously receive **401 invalid_token** because the access token just expired. If all three send the same **RT1** concurrently and the AS uses rotation, only one request can refresh successfully; the other two may be treated as reuse.

Clients should implement **single-flight refresh**: requests wait on **a single in-flight refresh operation**, then use the new access token; do not let every request independently refresh the same refresh token. Across multiple tabs or multiple processes, a synchronization strategy suited to the platform and security policy is required.

Retries must not be assumed safe to loop infinitely: if the AS has already consumed RT1 and the response was lost, resending RT1 may trigger reuse detection. This is why protocol and client design must account for **lost responses, consistency, and recovery via re-login**, rather than "quick-fixing" by allowing unlimited reuse of RT1.

### Client-side flow, conceptually

~~~text
callProtectedApi():
    accessToken = currentValidAccessToken()
    response = apiRequest(accessToken)

    if response indicates expired/invalid access token:
        newToken = singleFlightRefresh()
        if refresh succeeds:
            atomicallyStoreReplacements(newToken)
            return retryOriginalRequestOnceIfSafe(newToken.accessToken)
        else:
            clearInvalidLocalCredentials()
            requireReauthorizationWhenAppropriate()
    return response
~~~

This is **pseudocode**, not a directly deployable library. Safely retryable requests must be distinguished from requests with side effects; do not automatically resend a payment or refund command solely because a new access token was obtained without checking business idempotency.

## 11. Practical example: long shopping session, short-lived access tokens

Suppose the system has:

- **Authorization Server:** `https://auth.example.org`.
- **Orders API:** audience `orders-api`, scope `orders:read`.
- **Web application:** executes Authorization Code + PKCE.
- **Access token:** illustrative 15-minute lifetime.
- **Refresh token:** issued by the AS **if client and policy allow**, with state management and rotation.

Sequence of events:

| Illustrative time | Event | Security decision |
|---|---|---|
| 09:00 | User authenticates and authorizes reading orders | AS issues AT1 and, if appropriate, RT1 |
| 09:07 | Client calls Orders API with AT1 | RS validates issuer, audience, exp, scope, and order permissions |
| 09:16 | AT1 has expired, client needs to continue viewing orders | Client sends RT1 to AS; **does not** send RT1 to Orders API |
| 09:16 | AS validates RT1 and grant conditions | AS issues AT2, possibly RT2, and invalidates RT1 |
| 09:20 | Administrator revokes session/refresh token | AS stops issuing new access tokens from the revoked grant |
| After revocation | Valid-looking AT2 is sent to Orders API | RS applies designed revocation/introspection/TTL mechanism; do not assume AT2 expires instantaneously |

Timestamps and TTLs are illustrative only; they are not OAuth defaults. A client may proactively refresh near expiration instead of waiting for a 401, depending on clock skew and policy; however, it must still handle early token revocation.

**Scenario A – RT1 is stolen before refresh:** an attacker may try to request a new token. Client binding, sender-constraining, and rotation/reuse detection help reduce misuse or detect duplication.

**Scenario B – user loses order-reading permission:** the AS must evaluate grant status at refresh time; the RS still checks current membership/ownership so stale permissions are not accepted on sensitive resources.

**Scenario C – client sends RT1 in the Authorization header to Orders API:** Orders API must reject **wrong token type/purpose**, even if the token was validly created by the AS.

**Scenario D – a JWT access token leaks while the refresh token remains protected:** an attacker can only use the leaked credential within its remaining lifetime and permissions, rather than silently obtaining new long-lived access tokens. That is the core purpose of separating the two credentials.

## 12. Common mistakes

1. **Treating a refresh token as a long-lived access token:** sending it to APIs or attaching `aud`/scopes like an access token instead of validating at the token endpoint.
2. **Issuing refresh tokens to every client and every grant:** creating long-lived credentials when not truly needed, especially with client credentials.
3. **Not binding refresh tokens to clients:** client A's token could be exchanged by client B if checks are wrong.
4. **Allowing refresh to expand scope/audience:** turning an old credential into privilege escalation beyond the initial grant.
5. **Storing refresh tokens where untrusted JavaScript can read them:** increasing XSS theft and persistent access risk.
6. **Logging raw tokens in logs/analytics/tickets:** turning operational observability into a credential leak source.
7. **Rotating without checking used tokens:** multiple copies of old tokens continue exchanging, losing reuse detection.
8. **Handling concurrent refreshes inconsistently:** RT1 simultaneously produces multiple valid RT2/RT3 tokens.
9. **Revoking a refresh token and claiming all access tokens are immediately invalid:** overlooking self-contained JWTs and introspection caches.
10. **Refreshing endlessly when an API returns 403:** missing scopes/permissions cannot be fixed by re-issuing access tokens.
11. **Having no expiration/session-termination policy:** refresh tokens remain usable even after the user withdraws access or stays inactive for a long time.
12. **Confusing an OIDC ID token with an API access token:** ID tokens prove authentication results to the client; they are not Resource Server credentials.

## 13. Refresh token lifecycle test matrix

| Test case | Expected result |
|---|---|
| Valid client uses a valid refresh token with an active grant | Issue new access token within permitted scope |
| Client submits another client's refresh token | **Reject** |
| Revoked or expired refresh token | **Reject** |
| Requesting scope broader than original grant | **Reject / do not grant beyond original grant**, per policy |
| Requesting token for unapproved audience | **Reject** |
| Client not permitted to use refresh grant | **Reject** |
| Confidential client fails authentication | **Reject** |
| Rotated RT1 is submitted again | **Reject**, trigger reuse handling per policy |
| Two concurrent requests using RT1 | Must not issue multiple valid branches against policy; atomic control |
| Refresh response lost and client retries RT1 | Must not issue new RT against policy; client handles recovery safely |
| After RT revocation, old unexpired JWT access token | RS behavior must match published revocation/TTL policy |
| Client attempts to use refresh token as Bearer at Orders API | **Reject wrong token type** |
| User removed from tenant while still holding RT | AS does not issue permissions beyond current valid state; RS denies unauthorized access |
| Introspection or AS temporarily unavailable | **Do not fail open**, return appropriate error |

For security tests, verify both that **no new token is issued** in failure cases—not just the HTTP status code—and check secure token storage and absence of real bearer tokens in logs. Tests use dummy credentials in an authorized environment.

## 14. Refresh token policy design checklist

1. **Is a refresh token actually needed?** Do not issue one just because the application can store it.
2. **Which clients receive it?** Public or confidential, which grant types, how is the client identified/authenticated?
3. **Which grant is maintained?** How are user/service, consent, and current permissions re-evaluated?
4. **How is replay prevented?** Which rotation, reuse detection, or sender-constraining mechanism fits?
5. **How are scope/audience constrained?** Refresh must not escalate privileges beyond the original grant/current policy.
6. **What lifetimes apply?** Absolute TTL, inactivity timeout, revocation status, and session limits?
7. **How is it stored and transmitted?** Secure storage, HTTPS, no tokens in URLs/logs/unprotected backups?
8. **Is token exchange concurrent-safe?** Does the AS update state atomically; does the client do single-flight refresh?
9. **How are errors handled?** `invalid_grant`, network errors, lost responses, API 401/403, retry loops?
10. **What does logout do?** Clear local credentials, revoke refresh token/session per policy, account for existing access tokens?
11. **Does the Resource Server understand the boundary?** Accepts only access tokens, validates issuer, audience, scope, and object permissions?
12. **Is incident recovery possible?** Revoke token families, monitor reuse, force re-authentication upon token exposure?

## 15. Self-assessment questions

**1. What is the main purpose of a refresh token?** To allow a client to request a new access token from the Authorization Server without repeating full user authentication/authorization every time a short-lived access token expires, **while the grant remains permitted**.

**2. Should a client send a refresh token to the Orders API?** No. A refresh token is used at the Authorization Server's token endpoint, not as a Resource Server access credential.

**3. Is a refresh token always issued alongside an access token?** No. It depends on the flow, client type, and policy. Client Credentials typically do not need a refresh token.

**4. Why does a refresh token require stricter protection than a short-lived access token?** Because a compromised refresh token can be used to obtain multiple new access tokens over a longer period, unless bound or revoked.

**5. What can rotation help detect?** That an already-used and invalidated refresh token has reappeared. This may indicate token duplication or a synchronization bug; safe handling policies must be applied.

**6. Does revoking a refresh token immediately invalidate all old JWT access tokens?** Not by default. Issued access tokens may remain valid at a Resource Server until `exp` if there is no additional revocation mechanism.

**7. Can a refresh token be exchanged for a broader scope or a token for any arbitrary API?** No. The AS must restrict scopes/resources to the valid grant and current policy.

**8. If 3 API requests simultaneously detect an expired access token, what should the client do?** Coordinate to perform **a single refresh operation**, avoiding concurrent reuse of the same rotated refresh token.

**9. If a refresh token is rejected due to expiration/revocation, what must the client do?** Stop using that credential, clear invalid state, and initiate the appropriate re-authentication/re-authorization step rather than retrying indefinitely.

**Remember:** **A refresh token is a controlled bridge between a short-lived access token and the ability to sustain authorization longer.** It is used only with the Authorization Server and does not directly grant API access. Refresh token security relies on **client binding, non-escalating scope/audience, lifetime limits, secure storage, rotation or sender-constraining, replay detection, and revocation**. When the AS issues a new access token, the Resource Server must still validate the token and permissions for specific resources.
