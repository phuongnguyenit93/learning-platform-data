# Implicit Flow and Why Legacy Systems Must Be Re-Evaluated

Implicit Flow appears in many legacy web applications because it allows receiving tokens directly from the authorization response without an authorization code exchange step at the token endpoint. When a system continues running stably, operations teams easily leave this flow in place without revisiting its initial security assumptions.

What must be evaluated is **that tokens travel through the browser front channel, who can observe or process them, and how the application verifies response binding**. The fact that Keycloak still supports a configuration option does not on its own prove that option fits the current architecture.

For browser applications that can be upgraded, the design direction to prioritize is Authorization Code with PKCE S256, combined with client authentication when the client can hold credentials. The decision must also account for token storage, XSS, application sessions, and legacy consumers needing migration.

## 1. Identifying the Actual Flow Type

Do not merely read the library name or project name. Inspect the actual `response_type` of the authorization request and the type of data returning to the callback.

| Response type | Classification | Notable data in authorization response |
|---|---|---|
| `code` | Authorization Code | Code to exchange for tokens in a subsequent step |
| `id_token` | OIDC Implicit | ID token directly |
| `id_token token` | OIDC Implicit | ID token and access token directly |
| `token` | OAuth implicit | Access token directly; does not establish an OIDC login contract on its own |
| Combinations of `code` with tokens | Hybrid | Has a code yet still passes token data via front channel per combination |

Do not assume a flow containing `code` automatically behaves like pure code flow. A hybrid response can still send an access token or ID token through the browser right at the authorization step.

Flow names in the Keycloak UI or in libraries may vary across versions. Actual request and response values are the key evidence for classification.

## 2. How Does Implicit Flow Deliver Tokens to the Application?

Example OIDC implicit request parameters:

```text
response_type=id_token token
client_id=legacy-portal
scope=openid
state=<transaction-value>
nonce=<transaction-nonce>
```

These are illustrative parameters only, not a complete authorization request.

With the common fragment response mode, the callback may look like:

```text
https://legacy.example.test/callback
  #access_token=<token>
  &id_token=<token>
  &token_type=Bearer
  &expires_in=<lifetime>
  &state=<value>
```

JavaScript on the callback reads the fragment, processes the tokens, and puts the application into a logged-in state per implementation.

```mermaid
sequenceDiagram
    participant B as Browser
    participant L as Legacy App
    participant K as Keycloak
    participant A as API
    B->>K: Authorization request asking for direct tokens
    K->>K: Authenticate user and check authorization conditions
    K-->>B: Authorization response carrying tokens via front channel
    B->>L: Load callback and process returned data
    L->>L: Verify response, manage tokens
    L->>A: Call API with access token
    A->>A: Verify token and authorize
```

There is no intermediate code-exchange step as in pure code flow. Therefore, you cannot simply add a PKCE parameter to an implicit request and consider the architecture migrated.

## 3. Why Was This Flow Used Previously?

Applications running entirely in the browser cannot safely hold a static shared secret. In earlier designs, receiving tokens directly avoided requiring the browser to perform a token-exchange step that the ecosystem and libraries did not yet support cleanly as desired.

Those assumptions must be revisited when:

- Libraries and servers support code flow with PKCE properly.
- The system now has a backend/BFF able to keep tokens on the server.
- The application has added more APIs or sensitive data.
- Tokens carry broader roles or scopes than before.
- Silent renew relying on cookies/iframes is no longer reliable.
- The frontend loads more third-party scripts or has a history of XSS.

You do not need proof that the system was already exploited before starting a review. A choice that made sense in an older architecture may no longer be a good choice for current needs.

## 4. Core Risk: Tokens Over the Front Channel

An access token is an access proof. When sending it directly through the browser, you must evaluate every component capable of reading, storing, or processing that data.

Surfaces to examine include:

- Callback JavaScript and co-hosted scripts on the same page.
- Navigation history/state and client-side observability tools.
- Error-tracking code that captures full URLs.
- Extensions or components permitted to observe the browser under the environment model.
- How the application stores tokens after receiving them.
- The callback domain and content served from the same origin.

### Fragments are not sent like queries in normal HTTP

Be accurate here: a fragment after `#` is not sent by the browser as part of a normal HTTP request to the callback server, and does not become a fragment in normal Referer headers.

Therefore, do not claim that every implicit token in a fragment automatically lands in web server access logs. It can leak via JavaScript, telemetry capturing full URLs, or custom application handling.

If a legacy/custom system places tokens in query parameters, URL logging and forwarding risks are different. Do not move tokens into query strings as a "fix" for fragments.

Another response mode such as form post, when supported and used properly, can reduce some URL exposure. It does not create a code exchange step with PKCE or eliminate all risks of tokens passing through the browser.

## 5. Risks of Response Injection and Context Confusion

An application needs more than knowing a token has a valid signature. It must know the response belongs to the login transaction it started and was intended for the right client.

If this binding is skipped, another response can be injected into the callback, causing identity confusion or mixing tokens across contexts.

With OIDC implicit, full handling per appropriate protocol and library is required, including:

- State and transaction binding per design.
- Mandatory nonce of the implicit flow matched to the exact transaction.
- ID token signature/algorithm using a trusted key source.
- Issuer, audience, expiration, and related conditions.
- Access token to ID token binding via hash checks such as `at_hash` when required by the flow.
- Correct token type and intended usage.

Do not hand-write a parser that extracts `sub` and treats the user as logged in. Do not accept an ID token meant for another client just because the same Keycloak signed it.

### An OAuth access token is not a login contract on its own

An OAuth `token` response does not carry the same semantics as a verified OIDC ID token. If a legacy application uses any decodable access token to create a login session, re-evaluate how identity and recipients are determined.

APIs still check access tokens for issuer, audience, expiration, permissions, and resources. The frontend considering a user logged in does not override the API's authorization decision.

## 6. What Does PKCE Improve When Moving to Code Flow?

In code flow with PKCE, the browser receives a short-lived code. The party exchanging the code must prove possession of the verifier matching the transaction's challenge.

```text
Authorization Code + PKCE:
  front channel receives code
  token endpoint verifies code, client, and verifier

Implicit:
  front channel receives tokens per response type
  no corresponding code-exchange step for a verifier to protect
```

PKCE helps defend against cases where a party lacking the verifier tries to exchange an intercepted or captured code. It does not make an access token unstealable after it arrives at the application.

Two limits to understand:

1. Code flow with PKCE still requires state/nonce and flow-appropriate token verification.
2. If an SPA receives tokens and keeps them in the JavaScript environment, XSS can still affect tokens or perform actions within the session.

Do not promote changing `response_type` as a cure-all for every frontend threat. It is a major flow improvement that goes hand in hand with other controls.

## 7. Public Clients Do Not Need to Be Turned into Confidential Clients

An SPA can use Authorization Code with PKCE without any static shared secret in the browser.

A common mistake is thinking that dropping implicit requires putting a client secret into the frontend. A secret in a bundle, distributed config file, or obfuscated code is still not kept secret from users.

If a backend/BFF performs the token exchange, the backend can use server credentials per configuration. In that case, clearly define:

```text
who holds the PKCE verifier?
who calls the token endpoint?
who holds access/refresh tokens?
does the browser receive tokens or an application session cookie?
which APIs receive tokens from which component?
```

Code flow does not automatically keep tokens out of the browser in every architecture. That depends on whether the token request and token storage live in the SPA or a backend.

A BFF can reduce distributing bearer tokens to JavaScript, but it requires protecting cookies, CSRF, sessions, and corresponding APIs. XSS can still trigger actions within the session up to the application's capabilities.

## 8. Token Storage and Permission Scope Must Be Reviewed Together

Migrating the flow while keeping broad, long-lived tokens can leave most of the incident impact intact.

Review:

| Component | Question |
|---|---|
| Roles/scopes | Does the client receive permissions beyond its job? |
| Audience | Is the token targeted to the right API? |
| Lifetime | How long can stale permissions survive if a token is taken or permissions revoked? |
| Storage | Are tokens in memory, browser storage, or backend? |
| XSS | How are same-origin code and third-party libraries governed? |
| Logout/revocation | What effect does ending the session have on issued tokens? |
| Telemetry | Are URLs, fragments, or tokens being collected? |

Both `localStorage` and `sessionStorage` can be read by JavaScript in the same context; differing persistence durations do not make them XSS-proof. Keeping tokens in memory reduces some persistence, yet does not stop all malicious code running in the page.

No single storage option solves security on its own. Choose the architecture to fit requirements and verify actual boundaries.

## 9. Silent Renew and SSO Sessions

Implicit applications often need a way to obtain fresh tokens because they do not rely on refresh tokens like a suitably configured code flow. An older approach is calling the authorization endpoint non-interactively, sometimes through an iframe with `prompt=none`.

This approach depends on:

- An active SSO session.
- Cookies being sent in that browser context.
- Frame policy allowing that embedded architecture.
- The authentication flow not requiring fresh interaction.
- The library's error-handling logic.

Third-party cookie policies or browser restrictions can cause non-interactive flows to fail even when Keycloak and credentials are valid.

Do not fix this by opening Web Origins to a wildcard. CORS, frame policy, and cookies are separate layers. Do not disable required actions or MFA just so silent renew always succeeds.

When migrating to code flow, verify the new token/session refresh strategy instead of preserving legacy assumptions. Refresh tokens, when issued, are sensitive evidence requiring protection and a dedicated lifecycle.

## 10. Inventorying Legacy Systems with Real Evidence

A review should collect filtered data without copying real tokens into documentation.

### Login path

- Client ID, realm, and owner.
- Actual `response_type`, `response_mode`, and scopes.
- Redirect URIs and how the callback is served.
- Library/version and flow configuration.
- State, nonce, and existing verification checks.

### Token data

- Which tokens pass through the browser.
- Audience and issued permissions.
- Lifetimes, refresh method, and logout mechanism.
- Token storage locations, proxies/gateways, and related observability tools.

### Consumers

- Web apps, mobile apps, or older versions sharing the same client.
- Which token types APIs accept.
- Whether any consumer confuses ID tokens with access tokens.
- Whether domains/callbacks are still under active ownership or decommissioned.

Do not rely solely on server access logs to conclude no tokens are in fragments, since fragments are not sent on normal HTTP requests. Inspect the browser and callback handler while protecting sensitive data.

## 11. Plan for Migrating to Authorization Code with PKCE

### Step 1: Define the target architecture

Choose direct SPA exchange or backend/BFF based on requirements. Define where the verifier, credentials, tokens, and application session live.

### Step 2: Prepare the client and library

Configure the right code flow / Standard Flow, PKCE S256 per profile, and client authentication matching client type. Restrict redirect URIs and scopes to what is needed.

If the SPA calls the token endpoint cross-origin, configure Web Origins properly. A backend calling the token endpoint is not subject to browser CORS.

### Step 3: Update transaction and callback handling

The callback must receive the code, verify state/transaction, and exchange the code with the right verifier. Then verify the ID token and establish the session per design.

Do not leave the old implicit parser accepting tokens from fragments as an ungoverned fallback login path.

### Step 4: Verify tokens and APIs

Compare claims/roles/audiences against the application contract, handling schema and flow differences. Test cases that must be rejected too.

### Step 5: Roll out with scope and a transition deadline

You can use a new client or update the existing client's configuration per plan. Each option affects Client ID, role namespaces, scopes, audiences, sessions, and consumers.

If both flows must coexist temporarily, document which consumers still use implicit, the deadline, and the migration owner. Do not let "temporary" become the permanent default.

### Step 6: Disable the old path and verify

Once consumers have migrated, disable the corresponding implicit capability in Keycloak and related config. Send an old implicit request to confirm it is rejected as planned.

Having the new app send `response_type=code` is not enough if the client still allows unexpected implicit requests. Clean up both server capabilities and old parsers/consumers.

## 12. Details to Watch in Keycloak Configuration

A client may expose options for Standard Flow, Implicit Flow, and other capabilities depending on UI version.

Check:

- Standard Flow serving the new code architecture is enabled and verified.
- Which clients still have Implicit Flow enabled and why.
- Which requirements Client Policies can enforce in the active version.
- PKCE S256 is required by profile, not merely sent voluntarily by the frontend.
- Client authentication matches public/confidential client.
- Default/optional client scopes do not expand permissions beyond plan.
- Valid Redirect URIs and Web Origins match each configuration's own scope.

Do not enable Direct Access Grants or assign a frontend secret instead of fixing code flow. Do not open wildcard callbacks just to keep an old library version running without risk evaluation.

If a policy covers multiple clients, test per group before rollout. A requirement meant for browsers may not suit workers or SAML clients.

## 13. Controls While Migration Is Still Incomplete

If implicit cannot be removed immediately, time-box it and maintain feasible controls:

- Fully verify OIDC responses per flow, including nonce and relevant hashes.
- Narrow redirect URIs, scopes, roles, and audiences.
- Protect the callback from unnecessary scripts and handle URL data safely.
- Never record full tokens/fragments in telemetry.
- Control XSS and frontend code sources.
- Understand token lifetimes, refresh strategy, and revocation.
- Track remaining consumers on the old path and upgrade schedules.

Stripping the fragment from browser history after processing can reduce later exposure. It does not protect data from code already able to read the fragment before cleanup runs.

These measures help govern the transition period; they do not turn implicit into code flow with PKCE. Exceptions need accountability, scope, and concrete exit criteria.

## 14. Old Tokens and Logout After Migration

Disabling a response type primarily blocks new issuances along that path. It does not automatically alter already-issued tokens or all existing application sessions.

Evaluate separately:

```text
stop issuance via implicit
end client/Keycloak sessions as needed
validity of old access tokens at APIs
refresh/session/caches held by consumers
```

APIs verifying JWTs locally can keep accepting unexpired old tokens unless additional appropriate revocation mechanisms exist. Therefore, the plan to retire implicit must account for the remaining lifetime of old proofs.

If token exposure is discovered, do not just flip the response type and declare the incident contained. Investigate permission scope, related tokens/sessions, and API activity.

## 15. Applied Scenario

A legacy portal uses `response_type=id_token token`, stores tokens in the browser, and uses an iframe for silent renew. Recently, the app added invoice export and telemetry began collecting full URLs client-side.

A review uncovers three independent issues:

1. Access tokens pass through the browser callback and can be processed by telemetry code.
2. Tokens contain export permissions even though most users only need read access in that session.
3. Silent renew relies on cookies/iframes, causing inconsistent failures across browser environments.

A sound plan must migrate the flow with the library, restrict roles/scopes, fix data collection, and verify the token refresh mechanism. Changing `response_type` alone does not automatically fix telemetry or broad export permissions.

Post-deployment, the platform team must confirm codes are exchanged with the right verifier, tokens meet the contract, APIs reject out-of-privilege actions, and old implicit requests are no longer accepted outside approved exceptions.

## 16. Legacy Re-Evaluation Verification Matrix

| Case | What to confirm |
|---|---|
| Observe actual authorization request | Correctly classified as implicit, code, or hybrid |
| Token in fragment | Do not assume it appears in HTTP logs; check JavaScript/telemetry |
| Response with wrong or mismatched transaction nonce | Does not create a valid login session |
| ID token with wrong issuer/audience | Rejected even if signature could be valid elsewhere |
| Access token / ID token not properly bound per flow | Mandatory hash checks are not skipped |
| API receives ID token | Not accepted in place of proper access token |
| New code flow missing/wrong verifier | Rejected when PKCE is required |
| SPA after migration | Contains no static client secret |
| Backend/BFF after migration | Credentials/tokens and session cookies protected per design |
| New token has too many roles or wrong audience | Flow migration is not considered complete |
| Client still has implicit enabled | Has justification, scope, and deadline, or is disabled |
| Old implicit request after shutoff | Rejected per plan |
| Un-upgraded old browsers/consumers | Have clear handling behavior and sunset date |
| Old tokens after disabling implicit | Validity evaluated separately |
| Silent renew/refresh/logout | Verified under the new architecture |
| Audit and telemetry | Contain no raw tokens or sensitive callback data |

Re-evaluating implicit means reviewing the entire lifecycle of how the application receives, verifies, holds, and uses login evidence. The new flow delivers value when it genuinely mitigates the old path's risks and is paired with least privilege, frontend protection, and API verification.