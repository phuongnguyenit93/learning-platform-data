# Common Protocol Errors and Request Tracing

An OIDC login passes through the application, browser, Keycloak, reverse proxies, and potentially an external IdP. The error a user sees at the end of a flow did not necessarily originate where the error is displayed. An API `403` differs from a code-exchange error, and a callback page reporting a missing transaction may never have called the token endpoint at all.

Effective diagnosis identifies the **first failing step**, compares requests against the corresponding configuration, and preserves correlation across steps without logging credentials. Never enable all flows, open wildcard callbacks, or disable token verification just to make an error temporarily disappear.

This lesson belongs to the **OIDC Flows** chapter and guides categorizing OAuth/OIDC errors in Keycloak and tracing across components. The content applies to web apps, SPAs, native apps, and services across platforms, independent of security framework.

## 1. Draw the Request Chain Before Reading Error Codes

For Authorization Code with PKCE, the main sequence is:

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Client
    participant P as Proxy/load balancer
    participant K as Keycloak
    participant A as API
    B->>C: Start login
    C-->>B: Redirect authorization request
    B->>P: Request to authorization endpoint
    P->>K: Forward
    K-->>B: Redirect result
    B->>C: Callback
    C->>K: Token request
    K-->>C: Token response or error
    C->>C: Verify OIDC result
    C->>A: Access token and business request
    A-->>C: Allow or deny
```

If identity brokering is present, add the steps between Keycloak and the IdP. If an SPA exchanges the code directly, the token request originates from the browser. If using a BFF, that request originates from the backend.

The first question is `which step failed its condition?`, not `which extra role should we grant?`.

## 2. Distinguishing Error Layers

| Error layer | Examples | Where to look first |
|---|---|---|
| Network and infrastructure | TLS, DNS, timeout, proxy returning 502 | Network client, proxy, load balancer, and service status |
| Authorization request | Wrong callback, disallowed response type | Redirect request and client configuration |
| Authentication/interaction | Login canceled, MFA needed, consent needed | Authentication flow, events, and interaction requirements |
| Token endpoint | Wrong client auth, invalid code, wrong verifier | Token request and client/flow configuration |
| Token verification | Wrong issuer/audience, signature, or nonce | Client/API library and trust configuration |
| Resource authorization | Missing role, wrong tenant, resource state | API or policy decision/enforcement point |
| Application session | Callback lost state, cookie not sent | Application's transaction/session management |

A generic message like `Login failed` does not distinguish these layers. Products should include a support code or correlation ID so operations teams can locate concrete evidence.

## 3. Minimal Evidence for an Investigation

Record within protected tooling boundaries:

```text
Environment and realm
Client ID and client type
Flow/endpoint in use
Timestamp with explicit timezone
Internal transaction ID and request ID if available
Last successful step
First failing step
Filtered HTTP status and protocol error code
Relevant configuration version
```

For API errors, include the resource/action and relevant tenant context. With multiple instances, include handling node or deployment version.

You do not need to capture entire requests/responses containing secrets. A short, correlated log across steps is usually far more useful than megabytes of unfiltered HTTP dumps.

## 4. Common OAuth/OIDC Error Codes

An error name is a starting point to narrow down causes, not a single diagnosis.

| Error code | General meaning | Points to check |
|---|---|---|
| `invalid_request` | Request missing, malformed, or violates requirements | Required parameters, formatting, redirects, PKCE rules, and policies |
| `invalid_client` | Client authentication/identification invalid at endpoint | Client ID, realm, client state, method, and credentials |
| `unauthorized_client` | Client not allowed to use requested method/flow | Enabled capabilities, client type, and client policies |
| `invalid_grant` | Input grant/token invalid for transaction | Code, redirect, verifier, refresh token, session, or grant conditions |
| `unsupported_grant_type` | Grant type unsupported/unrecognized | `grant_type` value, endpoint, and supported features |
| `invalid_scope` | Requested scope invalid for context | Scope names, attached client scopes, and policies |
| `access_denied` | Request denied in corresponding flow | User denial, policy, or authorization conditions |
| `login_required` | Cannot complete without login | SSO session and non-interactive request |
| `consent_required` or matching interaction error | Requires user consent/interaction | Saved consent, new scopes, and prompt parameters |
| `interaction_required` | Needs interaction current request disallows | MFA, consent, required actions, or policies |
| `server_error` / `temporarily_unavailable` | Cannot process due to error or temporary unavailability | Server events, dependencies, load, and infrastructure |

Not every error at every step returns the exact same code or HTTP status across versions. A proxy may also return HTML or a network error before the request even reaches Keycloak.

## 5. Tracing the Authorization Request

### 5.1. Check the right endpoint and client

Confirm issuer/discovery from trusted configuration. Check realm, Client ID, `response_type`, and scopes. Do not confuse the token endpoint with the authorization endpoint just because both sit under the realm.

For code flow, verify Standard flow and PKCE policy. Public/confidential must match where the code is exchanged, not merely the frontend framework name.

### 5.2. Redirect URI is a common culprit

Compare the actual request against the allowlist:

```text
Registered:
https://learn.example.com/training/auth/callback

Application sends:
http://internal-web:8080/auth/callback
```

This is usually a public URL/proxy issue in the application. Adding broad wildcards or internal addresses to the allowlist is not the root fix.

Check scheme, hostname, port, path, and encoding. Home URL or Root URL does not substitute for Valid redirect URIs.

### 5.3. No callback may be proper protective behavior

If the client or redirect URI is invalid, the server may refuse to redirect errors to that address to avoid sending data to an untrusted destination.

Thus, seeing no callback is not necessarily a network error. Inspect the response at the authorization endpoint and corresponding events first.

### 5.4. Silent requests differ from interactive login

With non-interactive requests like `prompt=none`, missing sessions or needed consent/MFA can yield interaction-required errors. The client must transition to an appropriate experience per policy, not treat it as logged in or loop silent requests forever.

## 6. Tracing Callbacks and Transaction State

A callback carrying a code does not mean the client may skip state checks.

Verify:

- Does a pending transaction exist?
- Does `state` match and bind to the right browser context?
- Is the transaction still valid and not already completed?
- Is there a code or a protocol error?
- Is the callback hitting the right route and right instance/configuration?

### 6.1. Missing state is usually a client-side error

Causes can include unsent cookies, lost sessions, unshared transaction caches, wrong callback domain, or overwritten data from multiple tabs.

If the client rejects before the token request, Keycloak may have no corresponding token error event. Finding no error at the token endpoint is consistent with that path.

Do not drop state checks just to let the callback continue. Fix transaction persistence and matching.

### 6.2. Duplicate callbacks

Page reloads or double handling can cause the same code to be exchanged twice. Use a single-use mechanism per the library/transaction store.

One successful token request followed by another reporting an invalid code does not necessarily mean Keycloak issued a bad code. The application may have processed the same result twice.

## 7. Tracing the Token Endpoint

### 7.1. `invalid_client`

Check in order:

1. Right realm and Client ID?
2. Client enabled and right type?
3. Authentication method matches configuration?
4. Secret/private key right version?
5. Consumers reloaded credentials after rotation?
6. Stray newline or secret-loading bug?
7. Headers/body altered unexpectedly by proxy or library?

Do not disable client authentication just because doing so clears the error. If the client must be confidential, fix the method or provision credentials.

If it is genuinely a public SPA, do not fix it by putting a secret into the bundle. Align architectural boundaries and configuration.

### 7.2. `invalid_grant` during authorization code exchange

Causes to compare include:

- Code expired or already used.
- Code belongs to a different client/transaction.
- Redirect URI does not match the transaction.
- Verifier missing, wrong, or paired with another transaction's challenge.
- Session/user/policy conditions no longer met.

A new verifier generated at callback cannot replace the original verifier. If state is lost, handle per library and start a new transaction when needed; do not try guessing verifiers.

### 7.3. `invalid_grant` during refresh

The same error name can relate to a different set of causes:

- Refresh token expired, revoked, or no longer fits the session.
- Wrong client or grant-binding conditions.
- Token rotation/reuse and concurrent refresh requests.
- User or session state changed.

Check the grant type before choosing an investigation checklist. Do not use the authorization code checklist to explain every refresh error.

### 7.4. `unauthorized_client`

Check whether the flow capability is enabled and allowed by policy. For instance, service account/client credentials needs matching configuration; a public client cannot become a trusted machine identity just by knowing a Client ID.

Do not enable all grants to dodge individual errors. Enable only flows the architecture truly uses.

## 8. Timeouts and Unknown Result States

If a token request times out, Keycloak may have already consumed the code and issued tokens while the client missed the response. Retrying can fail because the code was already used.

Examine the timeline and request correlation rather than assuming the later failure was the first time the code was processed.

For codes, handle per library and transaction policy; if safe recovery is impossible, start a new login. Do not retry endlessly with the old code.

For refresh, control concurrency and update new tokens per rotation policy. Two instances refreshing the same session concurrently can cause hard-to-reproduce errors without proper coordination.

## 9. Verification Failures After Receiving Tokens

Getting HTTP success from the token endpoint is not enough to create a session or let an API serve requests.

| Verification failure | What to check |
|---|---|
| Invalid signature/key | Trusted issuer, metadata/JWKS, key cache, rotation, and algorithm |
| Unrecognized `kid` | Key cache and ability to fetch keys for right issuer; never fetch from arbitrary token URLs |
| Issuer mismatch | Keycloak hostname/context path and client/API configuration |
| Audience mismatch | Who the token is meant for and mappers/audience per contract |
| Expired / not-yet-valid token | System clocks, time units, and allowed skew |
| ID token nonce mismatch | Mixed-up transaction, overwritten state/nonce, or wrong ID token |
| Wrong token type used | ID token sent to API or refresh token misused |

Do not fix this by accepting all issuers, skipping audience, or skipping signature verification. A client secret is also not by default the key to verify a JWT signed with the realm's asymmetric key.

When checking timestamps, distinguish token NumericDate from millisecond values an internal time API might use. Allowed clock skew must be bounded, never turned into an indefinite extension.

## 10. UserInfo and API Access Errors

### 10.1. UserInfo

When UserInfo rejects or omits data, check the token, OIDC/scope context, mappers enabled for UserInfo, and source data. An ID token does not replace an access token in UserInfo requests.

If UserInfo returns a different `sub` than the corresponding ID token, do not merge data by email and proceed. Investigate the mixed-up token or transaction.

### 10.2. API 401 and 403

Typically these two codes hint at authentication or authorization, though usage can vary across apps/gateways. Check the decision logs of the component returning the error.

If the token was verified yet lacks roles, trace:

```text
User's effective roles
→ role scope mapping
→ applied client scopes
→ mapper emitting claims
→ API reading the right namespace
```

If roles are right yet access is still denied, check tenant, owner, resource state, and additional policies. Do not grant broad roles to bypass a working resource condition.

UserInfo succeeding does not prove the API must allow access: the two endpoints have separate duties.

## 11. Logout Errors and Post-Logout Redirects

If logout reports invalid parameters or destination, check the request per version capabilities, including client/session context, ID token hint when used, and post-logout redirect.

Home URL does not automatically allow every post-logout return address. Compare against the configured post-logout redirect allowlist.

If the browser returns to the right page yet the application still appears logged in, check separately:

- The SSO session at Keycloak.
- The application's own cookies and session.
- Logout notifications if used.
- Old tokens and caches at APIs.

Do not label this a `redirect_uri` error just because the final symptom is landing on an unexpected page.

## 12. Tracing Without Leaking Credentials

### 12.1. Use internal correlation IDs

The client can generate an internal transaction ID to link steps in logs. Proxy/backend request IDs help locate the exact call, though they are not proof of identity or permissions.

Do not log raw state or nonce in place of every correlation ID. They can hold or link transaction data and should be handled per library design.

Across multi-party redirects, do not assume every system preserves your custom header. Use managed transaction relationships and timestamps to correlate realistically.

### 12.2. Data that should never be logged raw

- Access tokens, ID tokens, and refresh tokens.
- Authorization codes and code verifiers.
- Client secrets, private keys, passwords, and OTPs.
- Session cookies.
- Full URLs containing sensitive queries or Location headers carrying codes.

Filter proxy access logs, application logs, and pipeline logs—not only Keycloak logs. Filtering one place does not protect the remaining copies.

### 12.3. `error_description` is also data that must be handled carefully

Error descriptions can contain configuration info or input data. When displaying, escape by context and never render as trusted HTML. When logging, filter and limit content rather than copying everything verbatim.

## 13. Correlating Keycloak Events with Multi-Party Logs

Depending on configuration and version, events can provide details such as client, involved user, source address, operation type, error, and extra details.

Configure event retention as needed. Do not assume full history exists for every error type unless the corresponding feature is enabled.

When correlating:

1. Normalize timestamps and timezones across sources.
2. Filter to a narrow realm/client and time window.
3. Determine whether the request actually reached Keycloak.
4. Match against transaction step and handling node.
5. Check whether a successful request preceded a duplicate failing request.
6. If an IdP is involved, extend the chain upstream within permitted bounds.

Do not send entire profiles or tokens to a support party just so they can look up by email. Use minimal data over controlled channels.

## 14. Three Complete Tracing Scenarios

### 14.1. Fails only after adding a load balancer

Evidence:

```text
Login starts on instance A
Callback hits instance B
Client reports transaction not found
No corresponding token request at Keycloak
```

Remediation direction: inspect the application's transaction/session store, cookies, and topology. Do not alter PKCE policies or roles because the failure occurred before code exchange.

### 14.2. Token endpoint returns an error after one success

Evidence:

```text
One callback processed twice
First token request succeeds
Second token request reuses the same transaction and fails
```

Remediation direction: fix single-use handling, duplicate callbacks, and retries. Do not increase code lifetimes or drop single-use enforcement.

### 14.3. Login succeeds yet API still denies

Evidence:

```text
OIDC client verifies ID token successfully
API receives access token with right issuer/audience
Token lacks course.edit
User holds effective role in Keycloak
Client restricts scope and has not permitted that role
```

Remediation direction: update the exact role scope mapping per approved permissions and issue a new token. Do not assign realm admin privileges or enable Full Scope Allowed across all clients.

If the token already has the role yet the resource belongs to another tenant, the fix is checking tenant relationships and resource policies, not widening scopes.

## 15. Infrastructure Errors That Look Like Protocol Errors

Also check for:

- Wrong certificates or DNS.
- Proxy altering scheme/host so public URLs mismatch.
- Large tokens/headers exceeding infrastructure limits.
- CORS preventing the browser from reading responses.
- Cookies blocked by domain, path, or browser policies.
- A region or node running stale configuration.
- Clock skew causing tokens to look expired/not yet valid.

Distinguish a JSON OAuth response from a proxy HTML error page. If the request never reached Keycloak, changing client scopes will not fix the cause.

Increasing log verbosity can help within a bounded scope and duration, provided sensitive data is filtered and log levels return to normal operational state afterward.

## 16. Short Incident Runbook

1. Record support ID, timestamp, client, realm, and action.
2. Identify the last successful step and first rejection point.
3. Classify as network, protocol, transaction, verification, or authorization error.
4. Compare filtered requests against the configuration at the right layer.
5. Find correlated evidence across client, proxy, Keycloak, and API.
6. Form a testable hypothesis without weakening protections.
7. Reproduce in an appropriate environment and apply a scoped fix.
8. Verify both valid cases and cases that must be rejected.
9. Confirm new tokens/sessions, caches, and all relevant instances.
10. Document root cause, changes, and evidence without storing real credentials.

When information is incomplete, conclusions should clearly state what was confirmed and which steps remain unobserved. Never turn a generic error into a certain cause just to produce a quick answer.

## 17. Practice Exercise

In a test realm, sequentially create these scenarios:

```text
Callback outside allowlist
Wrong verifier
State with no matching transaction
Confidential client using wrong credential
Code processed twice
Token with wrong audience at API
Role excluded by client scope
UserInfo missing mapper for test claim
```

For each scenario, record a table with endpoint, request metadata, first failing step, observed error code, and verification approach. After fixing, test both one valid request and one invalid request to confirm protections remain active.

The key skill is linking the evidence chain from application to Keycloak and resources without turning logs into a secrets dump. Once you know the exact layer an error belongs to, the fix can be small, targeted, and avoid granting permissions beyond requirements.