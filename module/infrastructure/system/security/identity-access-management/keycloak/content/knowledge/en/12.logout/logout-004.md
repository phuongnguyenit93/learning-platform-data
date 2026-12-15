# Back-Channel Logout and Notification Verification

Keycloak terminating an SSO session does not mean every application has destroyed its own session. An application may continue accepting an old cookie and serving the user from its internal session store, even when Keycloak no longer permits continuing the central login session.

**Back-channel logout** addresses delivering session-termination signals from Keycloak to applications over direct server-to-server connections. The decisive part of this integration is not adding another URL. The application must prove the notification is valid, identify the exact session to destroy, and ensure all instances stop accepting that session.

This lesson focuses on OIDC Back-Channel Logout in the Keycloak ecosystem, applicable to backends, application portals, and web architectures across many languages. For SAML, notifications and verification rules belong to the SAML protocol; do not apply the JWT verification suite in this lesson as-is.

## 1. Who Sends the Notification, Who Destroys the Session?

In this OIDC flow:

- Keycloak is the OpenID Provider, commonly abbreviated OP.
- The application is the Relying Party, commonly abbreviated RP.
- Keycloak sends a notification to the back-channel endpoint registered for the client.
- The application verifies the notification and then terminates the corresponding local sessions.

The notification may originate from a user logging out of SSO or an administrative session-termination action. Keycloak describes back-channel as direct communication with the client without needing the user's browser to relay the notification. [Keycloak Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

```mermaid
sequenceDiagram
    actor Admin as User or Administrator
    participant KC as Keycloak
    participant RP as Application Back-Channel Endpoint
    participant Store as Shared Session Store
    participant Browser as Browser with Old Cookie
    Admin->>KC: Terminate SSO session
    KC->>RP: POST logout_token
    RP->>RP: Verify protocol and issuer
    RP->>Store: Invalidate matching local sessions
    Store-->>RP: State recorded
    RP-->>KC: HTTP 200
    Browser->>RP: New request with old cookie
    RP->>Store: Check session
    Store-->>RP: Session no longer valid
    RP-->>Browser: Treat as unauthenticated
```

On the POST from Keycloak, the application typically does not receive the user browser's login cookie. Thus, the endpoint cannot simply invoke "delete current session" based on a request cookie. It must map from identifiers inside the notification to sessions stored in the application.

## 2. Distinguishing Three Easily Confused URLs

| URL | Receiver | Purpose |
|---|---|---|
| Keycloak logout endpoint | Keycloak | Receives requests to terminate sessions at the identity provider |
| Client backchannel logout URL | Application | Receives notifications from Keycloak asking the application to destroy sessions |
| Post-logout redirect URI | Typically a public page of the application | Browser destination after the logout flow |

Example in a learning system:

```text
Keycloak issuer:
https://sso.example.test/realms/academy

Client:
learning-portal

Application back-channel receiver endpoint:
https://learn.example.test/oidc/backchannel-logout

Public post-logout page:
https://learn.example.test/signed-out
```

Do not configure the HTML `/signed-out` page as the back-channel endpoint if that page only renders UI. Do not point the client's Backchannel logout URL back to Keycloak's own logout endpoint. The two addresses serve opposite communication directions.

An application consisting solely of code running in the browser does not have a server capable of receiving POST requests from Keycloak. If the architecture requires back-channel, there must be a server-side component capable of managing or invalidating the associated authentication state. Adding a route in a UI router does not create that capability.

## 3. Minimal Protocol Contract

The OP sends an HTTP POST with content type `application/x-www-form-urlencoded`; the body contains the `logout_token` parameter. The Logout Token is a signed JWT. The verifier must enforce the following conditions:

| Component | Condition |
|---|---|
| Signature, `alg` | Valid per trusted configuration; reject `none` |
| `iss`, `aud` | Matches expected issuer and receiving client |
| `iat`, `exp` | Valid per time policy |
| `jti` | Notification identifier present |
| `events` | Contains key `http://schemas.openid.net/event/backchannel-logout` with an object value |
| `sub`, `sid` | At least one present |
| `nonce` | Must not be present |

Back-Channel Logout 1.0 **incorporating errata set 1** requires `exp`. Do not treat it as an optional field when implementing against this revision. `typ: logout+jwt` is recommended; requiring this field should align with the deployment profile. Invalid notifications are rejected with HTTP 400; successful session destruction returns HTTP 200. An already-logged-out session is also treated as success. [Back-Channel Logout Specification](https://openid.net/specs/openid-connect-backchannel-1_0.html).

This is an OIDC contract, not an HTTP command relying on an arbitrary `userId`. An endpoint like `POST /logout?userId=alice` without an equivalent notification authentication mechanism would allow any sender to disrupt another person's sessions.

### Illustrative Notification Example

The HTTP request below uses dummy data; the JWT part is truncated and cannot be sent directly to test signatures:

```http
POST /oidc/backchannel-logout HTTP/1.1
Host: learn.example.test
Content-Type: application/x-www-form-urlencoded

logout_token=eyJhbGciOiJSUzI1NiIsImtpZCI6ImtleS0yIn0.eyJpc3MiOiIuLi4ifQ.signature
```

A simulated payload for a lab environment might look like:

```json
{
  "iss": "https://sso.example.test/realms/academy",
  "aud": "learning-portal",
  "iat": 2000000000,
  "exp": 2000000120,
  "jti": "logout-notice-8c2f",
  "sub": "user-4d7e",
  "sid": "sso-session-91ab",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  }
}
```

The timestamps are illustrative numbers; tests must generate timestamps matching the test environment's clock. Readable JSON is not proof of authenticity. Anyone can construct an identical payload; the signature and remaining conditions determine whether it is processed.

Do not treat `jti` as the session identifier. It identifies the notification; `sid` identifies the session at the identity provider. Confusing these two fields often leads to an endpoint that verifies successfully yet finds no sessions to destroy.

## 4. Establishing Trust Boundaries Before Reading Claims

An endpoint receiving data from the network must start with configuration trusted by the application in advance. In the example above, configuration may specify:

```text
issuer = https://sso.example.test/realms/academy
client_id = learning-portal
allowed_signing_algorithms = agreed set of algorithms for the client
jwks_source = discovery metadata of the trusted issuer
```

Do not read `iss` from an unverified token and automatically trust whatever issuer is stated. In multi-realm systems, that value may only be used to select a configuration from an allowed set of issuers, and then must be verified against that configuration.

### A Valid Signature Alone Is Not Enough

A JWT may be validly signed yet intended for another client or another purpose. For example, Keycloak issues an ID token for client `exam-console`; the signature coming from the same realm does not allow using that token to destroy sessions for `learning-portal`.

Separate the Logout Token verifier from the access token handler used for API calls. Their acceptance rules differ. A valid access token is not automatically a valid logout request.

Relevant JWT practices include restricting allowed algorithms, binding keys to the issuer, validating audience, and avoiding fetching arbitrary key URLs from untrusted headers. In particular, never automatically fetch sender-supplied `jku` or `x5u` URLs to locate verification keys. [RFC 8725 on JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html).

### Handling Key Rotation

The verifier must continue working when Keycloak rotates signing keys:

1. Use a key cache bound to the trusted issuer.
2. When a matching key is not found, allow refreshing from the configured source with reasonable rate limits.
3. Re-verify using the appropriate key and algorithm.
4. If verification still fails, reject; never fall back to skipping signature checks.

Do not refetch JWKS unboundedly for every random `kid`. An attacker sending many invalid tokens could turn key-refresh logic into a high-volume outbound request flood. Caching, refresh rate limiting, and timeout control are application operational decisions.

If encrypted tokens were negotiated, use a library supporting the proper encryption profile and verify the inner contents. Successful decryption does not replace protocol-level message verification.

### Time and Clocks

Clock-skew tolerances must be small enough to remain meaningful yet practical for the environment. Do not accept `iat` far in the future merely because `exp` is even larger. Do not stretch acceptance windows to hours just to avoid fixing time synchronization issues.

Across different application instances, use a consistent time policy. If instance A accepts while instance B rejects the same notification due to large clock drift, logout outcomes will depend on how the load balancer picks a target.

## 5. Mapping the Right Session with `sid` and `sub`

Token verification answers "should we trust this notification?". The next step must answer "which state does this notification target?".

Upon successful login, the application should store the relationship between the local session and the verified identity. Example application-designed data model:

| local_session_id | issuer | client_id | subject | oidc_sid | status |
|---|---|---|---|---|---|
| app-101 | issuer-academy | learning-portal | user-4d7e | sso-session-91ab | ACTIVE |
| app-102 | issuer-academy | learning-portal | user-4d7e | sso-session-91ab | ACTIVE |
| app-201 | issuer-academy | learning-portal | user-4d7e | sso-session-22cc | ACTIVE |
| app-301 | issuer-other | learning-portal | user-4d7e | sso-session-91ab | ACTIVE |

Issuer values in the table are shortened for readability. In production systems, use full verified issuer identifiers.

### When the Notification Has `sid`

With issuer `issuer-academy`, client `learning-portal`, and `sid=sso-session-91ab`, the application needs to find the local sessions linked to that identity session. In the example, both `app-101` and `app-102` may need to be destroyed.

`app-201` is a different identity session. `app-301` belongs to a different issuer. Do not widen the scope just because the subject or `sid` string looks identical.

If both `sub` and `sid` are present, the application should verify they are consistent with the linked record. Do not interpret a conflicting pair as "destroy all sessions matching either value", as that unnecessarily widens the impact.

### When Only `sub` Is Present

A notification without `sid` may request terminating sessions of that subject at the RP under the relevant issuer. The application must know whether it supports this scope or requires a profile that always provides `sid`. Do not arbitrarily pick the first session from a list and consider processing complete.

Do not substitute email or username for subject. Those attributes can change, may not be unique, or may have different normalization rules across tenants. The identifier saved at login must come from the verified OIDC result.

### When No Matching Session Remains

A valid notification may arrive after the user already logged out locally or after the session expired. Having no session left to destroy is not a reason to recreate a session, search for similar users, or widen the query.

The application should record the outcome "no matching session remained" and handle it safely. This also helps distinguish a valid repeated logout from a mapping bug where the system never stored `sid`.

## 6. Designing the Endpoint in Distinct Stages

The following pseudocode describes application structure and does not replace a vetted OIDC/JWT library:

```text
receiveBackchannelLogout(request):
    require POST and enforce body size limit
    read exactly one logout_token from form data
    if structural format is invalid:
        return protocol error

    select issuer/client configuration from trusted set
    claims = logout_token_verifier.verify(token, config)
    if verification fails:
        log sanitized reason code
        return protocol error

    key = (issuer, client_id, jti)

    inside a data transaction:
        if key has already been completely processed:
            return idempotent result per endpoint policy

        determine session set from verified claims
        invalidate sessions within the exact scope
        save processing result for key
        emit internal event if other components need sync

    return HTTP 200 with Cache-Control: no-store
```

A real design must explicitly resolve details simplified in the pseudocode:

- How the library validates data types and required claims.
- How each issuer's profile is selected without trusting unverified input.
- How anti-replay records are retained for an appropriate duration.
- How invalidated sessions become visible to every instance.
- How failure responses match the integrated contract.

The endpoint must not redirect callers to a login page when a browser cookie is missing. A 302 redirect to the login screen usually means the route was mistakenly placed behind a protection layer meant only for interactive users. Server-to-server requests must reach the notification verifier while keeping full signature and scope checks intact.

Do not require a browser-form CSRF token on this OIDC endpoint itself as primary proof. The request does not rely on a browser session for authentication. Exempting CSRF checks on this dedicated route must be strictly scoped to the route and paired with notification verification; it does not permit exempting CSRF checks on other user APIs.

## 7. Replay Protection and Idempotency

Keycloak may have sent a notification without receiving a response due to a dropped connection. Additionally, a disclosed notification could be replayed. Applications must account for both scenarios rather than assuming each notification arrives exactly once.

**Idempotent** here means processing the same valid request again causes no new side effects beyond the completed outcome. For instance, an already-destroyed session remains destroyed; an old notification must not destroy a new session created after the user logged back in.

A processing key can be managed as:

```text
(issuer, client_id, jti)
```

Do not use a bare `jti` globally across a multi-tenant system. This key must be scoped to the issuer and receiving client.

### Avoiding the "Received But Unprocessed" Bug

The following sequence is buggy:

```text
mark jti as done
process terminates
session has not yet been destroyed
retry is skipped because jti is already marked
```

One option is an atomic transaction covering both session destruction and recording the processing outcome. If separate storage systems or components are used, a recoverable state model or durable queue with explicit processing guarantees is required.

Do not return success merely because the token was placed in an in-memory temporary queue. If the process dies right after responding, the session may remain active while the sender considers the notification complete.

### Avoiding Mistakenly Destroying a New Login Session

Suppose a notification for an old `sid` arrives late after the user has created a new `sid`. An application looking up by the old `sid` must leave the new session intact. If the implementation always queries by subject and destroys everything, it turns a single-session notification into a broader operation.

For profiles permitting subject-only notifications, policy for late arrival, event ordering, and new logins must be defined and tested. Do not infer that all notifications share the same breadth.

Anti-replay records must persist at least for the window during which the notification could still be accepted under time policy. This is another reason an in-memory "processed" store on a single instance is usually insufficient for multi-instance environments.

## 8. Keycloak Client Configuration and Network Path

In an OIDC client's logout configuration, the key fields are:

- **Backchannel logout URL**: the application endpoint receiving notifications.
- **Backchannel logout session required**: controls whether `sid` is included in notifications.
- **Front channel logout**: chooses browser-mediated delivery or the corresponding back-channel mechanism.

With the configuration documented by Keycloak, the Backchannel logout URL takes effect when Front channel logout is disabled. Declare the back-channel URL explicitly and verify it against the running Keycloak version instead of relying on a legacy admin URL. [Keycloak Client Logout Configuration](https://www.keycloak.org/docs/latest/server_admin/).

The deployment team needs to verify the network path from the Keycloak environment itself:

| Component | Question to Answer |
|---|---|
| DNS | Can Keycloak nodes resolve the application's hostname? |
| TLS | Are the certificate chain and hostname trusted? |
| Firewall | Is traffic from Keycloak to the endpoint permitted? |
| Reverse proxy | Does it forward POST and the form body intact? |
| Middleware | Does it turn the request into an HTML login page or require interaction? |
| Load balancer | Do all instances receiving requests share verification config and session-store access? |
| Timeout | Is the timeout sufficient for reasonable processing and error observability? |

Successfully opening the endpoint from a personal laptop only proves connectivity from that laptop. Inside Kubernetes or internal networks, Keycloak's DNS and egress policies may be completely different.

If the endpoint sits behind a gateway requiring interactive browser login, an appropriate server integration path is needed. Putting a confirmation page in front of the endpoint breaks the protocol. Additional network measures such as source restrictions or mTLS can be helpful per design, but they do not replace Logout Token verification.

## 9. Destroying Sessions in Multi-Instance Systems

A common mistake is the instance receiving the notification deleting the session only from its own memory. The user sends the next request to another instance and continues using the session.

Three layers must align:

1. **Session source of truth**: where does the active session record live?
2. **Instance caches**: after the record changes, when do caches become invalid?
3. **Access decision points**: does every request check the required session state?

For example, an application stores sessions in a shared store, but each instance caches session records for five minutes. Deleting the central record does not guarantee other instances will reject requests within seconds. Synchronize cache invalidation, reduce cache windows per requirements, or design session checks appropriately.

With self-contained signed cookies and no server-side state lookup, the endpoint cannot "delete cookies" from every browser via a server-to-server request. To invalidate early, the application must add checkable state, such as a session version or a revocation list. Operational overhead and time bounds of that option must be evaluated.

Similarly, back-channel logout does not automatically recall every issued access token. APIs validating JWTs locally only may continue accepting tokens until expiration unless another state-awareness mechanism exists. "Immediately destroy application session" and "API immediately rejects all old tokens" are two requirements that must be designed separately.

If the application runs server-side refresh jobs, session destruction must also prevent those jobs from continuing to use associated credentials. A concurrent request may have read the refresh token before logout; race conditions must be handled so it does not write a destroyed session back to ACTIVE.

## 10. Observing Outcomes Without Exposing Tokens

Useful operational data includes:

| Observable Field | Meaning |
|---|---|
| Receive timestamp and processing duration | Detects latency or timeouts |
| Verified client and issuer | Confirms the right integration configuration |
| Verification result code | Distinguishes invalid signature, wrong audience, expired, and malformed |
| Hashed or obfuscated notification ID | Correlates deliveries without logging the full JWT |
| Count of local sessions destroyed | Detects mapping errors or abnormal scope |
| Session-store transaction outcome | Confirms session destruction was actually persisted |
| Receiving instance | Detects inconsistent configuration across the cluster |

Do not log raw `logout_token` values in access logs, body logs, traces, or error-tracking tools. Even though it is not used to log in, the token contains identifiers and could be replayed within the acceptance window.

For invalid requests, do not echo back the payload or internal details like session query statements. Return concise protocol errors and keep controlled reason codes for operations. Avoid tagging metrics with every `jti` or `sid`, as high cardinality can cause issues for telemetry systems.

Useful indicators to monitor are notification rejection rate, no-matching-session rate, session-destruction latency, and session-store access errors. The count of HTTP 200 responses alone does not prove security requirements are met.

## 11. Verification and Scope Test Matrix

Tests should include both real Keycloak-sent notifications and test-library-generated tokens using lab environment keys. Never place production private keys or tokens in test suites.

| Test Case | Expected Outcome |
|---|---|
| Valid token with matching `sid` | Destroys the exact associated local sessions |
| Token with tampered signature | Rejected; session state unchanged |
| Valid signature but issuer outside trusted set | Rejected |
| Audience of another client | Rejected |
| `alg=none` | Rejected |
| Missing proper logout event type | Rejected; not treated as a logout command |
| `nonce` present, even with null value | Rejected per presence rule |
| Missing both `sid` and `sub` | Rejected |
| Expired token or missing `exp` under active profile | Rejected |
| `iat` outside allowed time policy | Rejected |
| Same `sid` but different issuer | Does not destroy the other issuer's session |
| Same subject, multiple `sid`s, notification targets one `sid` | Leaves out-of-scope sessions intact |
| Both `sub` and `sid` present but linked records conflict | Does not broadly destroy via OR logic |
| Session already ended before notification arrives | Safely handled as no remaining sessions to destroy |
| Same notification arrives at two instances concurrently | No out-of-scope effects; consistent outcome |
| New signing key after rotation | Verifier refreshes keys in a controlled manner and verifies properly |
| No trusted key found | Does not skip signature checks |
| Session store fails mid-processing | Does not falsely mark complete and remains recoverable |

Beyond token checks, test post-logout behavior:

1. Log in as the same user across two browser profiles to create two identity sessions.
2. Within one profile, create multiple local sessions if the architecture permits.
3. Terminate one selected session at Keycloak.
4. Observe the notification arriving at the endpoint and the session records changing.
5. Send requests through each application instance using the old cookie.
6. Verify out-of-scope sessions continue working as designed.
7. Perform a new login and verify old notifications do not mistakenly destroy the new session.

This is end-to-end outcome testing. It catches bugs that unit tests covering only signature verification cannot see, such as stale session caches or `sid` never being stored.

## 12. Diagnosing by Flow Breakpoint

| Symptom | Where to Check First |
|---|---|
| No request reaches the application | Did the client join the session, does it have the right back-channel URL and logout mode? |
| Keycloak reports timeout | DNS, TLS, firewall, proxy, and endpoint processing time |
| Application returns 302 or login HTML | Route is blocked by a browser session protection layer |
| All tokens fail issuer check | Does issuer config match the issued hostname and realm? |
| Fails only after key rotation | JWKS cache, `kid` selection, and trusted key source |
| Verification PASSES but no session destroyed | Are `sid`/`sub` saved and mapped to the right issuer/client? |
| Only some requests still succeed | Caches or session stores across instances are out of sync |
| Other-device sessions also unexpectedly destroyed | Did the query widen from `sid` to all sessions of the subject? |
| API still accepts access tokens | Is the API deciding based on local JWTs or session state? |

Back-channel logout fulfills its role when a verified notification causes the application to stop accepting the exact target set of sessions within the committed timeframe. URL configuration, token verification, session mapping, and state synchronization are four parts that must work together; missing one produces an endpoint that appears to receive logout yet fails to perform logout.