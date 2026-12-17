# Authorization Server Mix-Up

An OAuth 2.0 client may support login through multiple authorization servers (ASes), such as enterprise identity providers, external identity providers, or multiple tenants. Each AS has its own issuer, authorization endpoint, token endpoint, signing keys, and policies. If the client fails to preserve the association between the initial login transaction and the AS that initiated it, the client may send an authorization code or tokens to the wrong server. This is **authorization server mix-up**.

Mix-up is a trust boundary flaw on the client side. An attacker exploits a client that supports multiple ASes and lacks proper callback binding to trick the client into confusing one AS's response with another's. Consequences can include sending the authorization code, PKCE verifier, or client credentials to an untrusted token endpoint; the client may also accept tokens issued by an issuer other than the one the user selected.

The core defense is binding every step of an authorization transaction to **a pre-trusted issuer**: discovery metadata, authorization endpoint, redirect URI, response issuer, token endpoint, and token issuer. The client must determine the right AS before sending the authorization code to the token endpoint. Checking the issuer inside the ID token after code exchange is too late to stop the code from being sent to the wrong server.

Within the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, this lesson examines the threat model for multi-issuer OAuth 2.0 and OpenID Connect (OIDC) clients. The content applies broadly to web, mobile, desktop, and service applications; it does not depend on Java, Spring, or Spring Security.

## Components and Trust Boundaries

A multi-issuer client can connect to multiple ASes. Each AS may serve a distinct group of users or tenants.

| Component | Role | Data Requiring Binding |
| --- | --- | --- |
| OAuth/OIDC client | Initiates authorization requests, receives callbacks, exchanges codes, and verifies tokens. | Selected issuer, client ID, redirect URI, `state`, PKCE verifier, and token endpoint. |
| Honest AS | Legitimate authorization server the client is authorized to use. | Issuer, authorization endpoint, token endpoint, JWKS URI, and policies. |
| Malicious AS | Attacker-controlled AS or an AS not trusted by the client. | Must never become a valid token/key source simply because a response reaches the client's callback. |
| Browser/user-agent | Transitions the user between client and AS, returning authorization responses to the redirect URI. | Callback must be correlated to the right transaction and issuer. |
| Resource server | Receives access tokens and protects APIs. | Issuer, audience, signature/introspection, expiration, and scopes. |
| Metadata/JWKS endpoint | Provides endpoint information and public keys for an issuer. | URLs must come from an onboarded and verified issuer. |

The critical boundary lies between issuers. A client may trust AS A and AS B, yet that does not mean every response hitting the same callback can be handled identically. Tokens from AS A must not be sent to AS B's token endpoint; AS A's JWKS must not verify AS B's tokens; client IDs and redirect URIs may also differ per issuer.

## How Does Authorization Server Mix-Up Happen?

Suppose an application supports two issuers:

- AS A is the organization's legitimate identity provider.
- AS M is a malicious AS controlled by an attacker or used by an attacker to manipulate the login flow.

The client initiates an authorization request for one issuer, yet when the callback returns, the client cannot reliably determine which issuer the response belongs to. If the client selects the token endpoint based on global state, an untrusted parameter, or an overwritten issuer choice, it may send the code to the wrong token endpoint.

A generalized scenario:

1. The client supports both AS A and AS M.
2. The user starts logging in via AS A.
3. The attacker manipulates the browser flow or exploits callback configuration to confuse the client about which issuer is active.
4. The callback carrying the authorization code is processed by the client as if it belonged to AS M.
5. The client sends the code to AS M's token endpoint.
6. AS M receives the code because the client lacked strong enough issuer binding to stop misdelivery.

Depending on configuration and client type, impacts may include leaking the authorization code, PKCE verifier, or client authentication material; or the client receiving tokens from the wrong issuer and treating them as a valid login outcome. The exact scenario depends on how the client chooses endpoints and how the AS handles codes.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Multi-issuer Client
    participant A as Honest AS A
    participant M as Malicious AS M
    U->>C: Choose login
    C->>A: Authorization request intended for AS A
    Note over C: Client fails to bind response to transaction issuer
    A-->>U: Authorization response / code
    U-->>C: Callback returns to client
    Note over C: Client confuses issuer or uses wrong endpoint
    C->>M: Send code to AS M's token endpoint
    M-->>C: Response controlled by AS M
~~~

The diagram illustrates the risk at a high level. The point of failure is that the client sends the authorization code to a token endpoint before verifying the response belongs to the intended issuer. It is not necessary to assume every malicious AS can redeem another AS's code; merely sending credentials or verifiers to an untrusted endpoint is already a security incident.

## Why Is This a Serious Flaw?

An authorization code is short-lived, single-use, and bound to a client/redirect URI. However, if the client itself sends the code along with the PKCE verifier to an attacker-controlled token endpoint, the client hands over both the code and the proof needed to exchange it to an untrusted party. For confidential clients, sending a client secret or assertion to the wrong token endpoint can also leak client authentication credentials.

Potential impacts include:

- **Code disclosure:** the authorization code is sent to the wrong AS.
- **Verifier disclosure:** the PKCE verifier is sent alongside the code to a malicious endpoint.
- **Client credential disclosure:** a confidential client may send secrets or client assertions to the wrong token endpoint.
- **Issuer confusion:** the client establishes a local session based on an identity from an unexpected issuer.
- **Account mix-up:** the wrong account or tenant is attached to the application session.
- **Token substitution:** the client or backend uses a token from an inappropriate issuer/resource context.
- **Audit ambiguity:** login events record the wrong issuer, tenant, or identity.

Severity depends on client privileges, issued tokens, and the data the application accesses. For multi-tenant enterprise apps, issuer mix-up can lead to cross-tenant data access or binding an external identity to an internal account.

## Why PKCE, `state`, and `nonce` Alone Are Insufficient

PKCE, `state`, and `nonce` are critical controls, but they address different risks.

| Control | Primary Protection | Does Not Alone Solve |
| --- | --- | --- |
| PKCE | Binds the authorization code to the initial transaction's verifier; mitigates code interception. | Does not identify which issuer the client is talking to if the client sends the code and verifier to the wrong token endpoint. |
| `state` | Links the callback to a pending transaction and mitigates CSRF/unsolicited responses. | Does not prove the response came from the selected issuer unless the client stores and validates issuer binding. |
| OIDC `nonce` | Links the ID token to the authentication request and mitigates ID token replay. | Verified after token exchange; does not prevent the client from sending the code to the wrong token endpoint. |
| Exact redirect URI | Restricts where the AS is permitted to return the authorization response. | A callback shared across multiple issuers still requires determining which issuer the response belongs to. |
| Client authentication | Authenticates a confidential client to the token endpoint. | Does not protect if the client sends credentials to a malicious or misselected endpoint. |
| ID token issuer check | Verifies the issuer that issued the ID token after receiving tokens. | Can be too late if the code/verifier/client credentials were already sent to the wrong token endpoint. |

PKCE must still be enabled for public clients and should use `S256`. However, PKCE must not be treated as the sole defense against mix-up. The client must verify the issuer of the authorization response or use distinct per-issuer redirect URIs before sending the code to the bound token endpoint.

## Binding the Issuer Across the Entire Authorization Transaction

Each login attempt needs an independent transaction record. As soon as the user selects an issuer, the client must store that issuer along with its verified metadata and endpoints.

An illustrative record:

~~~json
{
  "transaction_id": "opaque-random-id",
  "issuer": "https://login.example.org/",
  "client_id": "web-client-a",
  "authorization_endpoint": "https://login.example.org/authorize",
  "token_endpoint": "https://login.example.org/token",
  "jwks_uri": "https://login.example.org/jwks",
  "redirect_uri": "https://app.example.org/callback/issuer-a",
  "state": "random-state-value",
  "code_verifier": "high-entropy-verifier",
  "nonce": "random-oidc-nonce",
  "created_at": "2026-12-04T10:00:00Z",
  "expires_at": "2026-12-04T10:10:00Z",
  "status": "pending"
}
~~~

This is an illustrative structure. Not all endpoints need to be duplicated in every record if the client maintains immutable per-issuer configuration; however, the token endpoint used for code exchange must be determined from trusted transaction configuration/metadata, never from the callback or an unverified token.

Bindings to maintain:

- The chosen issuer must be in the onboarded or policy-approved issuer list.
- The authorization endpoint and token endpoint must come from that exact issuer's metadata or trusted administrative configuration.
- Client ID and redirect URI must match the registration for that issuer.
- `state`, PKCE verifier, and `nonce` must be generated fresh for each transaction.
- The callback must look up the exact transaction, verify the issuer, and consume it once.
- The token response and ID token must be verified against the stored issuer.
- When a transaction expires or fails, delete temporary data and never reuse the verifier.

Never use a global variable like `currentIssuer`/`currentTokenEndpoint` across logins. Two concurrent transactions may belong to two different issuers; their state must remain independent.

## Verifying the Issuer in the Authorization Response per RFC 9207

RFC 9207 defines authorization response issuer identification. An AS can include an `iss` parameter in the authorization response so the client knows which issuer generated the response.

Example response:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.org/callback?
  code=AUTHORIZATION_CODE&
  state=RANDOM_STATE&
  iss=https%3A%2F%2Flogin.example.org%2F
~~~

The client must compare the `iss` value in the response against the issuer stored in the transaction. Comparison must be exact according to issuer rules, including scheme, host, path, and trailing slashes if present; do not normalize in ways that make two distinct issuers appear identical.

Procedure:

1. The client creates a transaction with the chosen issuer.
2. The client retrieves the authorization endpoint from that issuer's verified metadata.
3. The client sends the authorization request with `state` and PKCE challenge.
4. The AS returns a callback with `code`/`error`, `state`, and the `iss` parameter if supporting RFC 9207.
5. The client looks up the transaction using `state`.
6. The client verifies that response `iss` matches the stored issuer exactly.
7. Only when checks pass does the client use the token endpoint stored in the transaction to exchange the code.
8. After token exchange, the client continues verifying token signatures and claims, including issuer and audience.

Checking `iss` must occur prior to the token request. If the issuer mismatches or is missing when the client requires RFC 9207, the client rejects the callback and never sends the code/verifier to any token endpoint.

An authorization response can be either a success or an error. If the response includes `iss`, the client must verify it before handling the outcome. Do not treat error callbacks as exempt from `state`/issuer checks.

## Using Dedicated Redirect URIs per Issuer

Another mitigation is registering a distinct redirect URI for each AS. For example:

| Issuer | Registered Redirect URI |
| --- | --- |
| AS A | https://app.example.org/callback/issuer-a |
| AS B | https://app.example.org/callback/issuer-b |

When a callback arrives at the path dedicated to AS A, the client only looks up transactions belonging to AS A and only uses AS A's token endpoint. Do not share the same callback path across all issuers unless a reliable issuer identification mechanism is in place.

Per-issuer redirect URIs must be validated strictly:

- Scheme must be correct, preferring HTTPS for web redirects.
- Host and port must match registration.
- Path must match the issuer/transaction route.
- Do not permit broad wildcards or arbitrary redirects.
- Reject callbacks containing userinfo or URI structures outside the profile.
- Do not infer the issuer purely from a user-modifiable path; the path must be tied to registration and the pending transaction.

RFC 9207 issuer responses and per-issuer redirect URIs are two established defenses for distinguishing ASes. Clients should implement them according to profile and provider requirements, and may combine both when stronger assurance is desired.

## Discovery Metadata and Trusted Endpoint Sources

OIDC Discovery and OAuth Authorization Server Metadata allow clients to retrieve an issuer's endpoints. However, discovery does not create trust on its own. The client must know which issuers are permitted before fetching metadata.

Safe procedure:

1. Obtain the issuer from administrative configuration, tenant onboarding, or an approved provider list.
2. Check that the issuer is in the allowlist/policy and properly formatted.
3. Fetch the issuer's metadata over HTTPS according to the relevant discovery specification.
4. Verify that the `issuer` field inside the metadata matches the chosen issuer exactly.
5. Extract `authorization_endpoint`, `token_endpoint`, `jwks_uri`, and required endpoints from the verified metadata.
6. Confirm endpoints use HTTPS and satisfy host/network policies.
7. Cache or store metadata/endpoint configuration bound to the issuer.
8. Initiate new transactions using only the stored endpoints.

Never accept metadata, JWKS, or token endpoint URLs from an authorization response or JWT header. Do not allow a user to enter an arbitrary issuer and have the backend fetch metadata from any host without onboarding, allowlisting, and SSRF protection. If dynamic issuers are supported, enforce domain checks, tenant ownership verification, TLS validation, redirect controls, and blocking of private/internal IP addresses.

### Do Not Use an Unverified `iss` to Dynamically Pick a Token Endpoint

In a callback, the client receives `iss` or `code`. The client must only use `iss` to **compare** against the issuer bound to the transaction; never use it to dynamically discover a new issuer and send the code to the newly discovered token endpoint. If the response declares an issuer different from the transaction, reject it.

Similarly, do not decode an unverified ID token and use its `iss` claim to decide endpoints. Issuer and token endpoint selection must happen prior to the callback, based on trusted configuration.

## Handling Callbacks and Exchanging Codes in the Right Order

Verification order is decisive. The client must never send the code out first and check which issuer the response belonged to afterward.

~~~mermaid
flowchart TD
    A[User selects trusted issuer] --> B[Fetch and verify discovery metadata]
    B --> C[Create transaction: issuer, state, verifier, nonce]
    C --> D[Send authorization request to issuer endpoint]
    D --> E[Receive callback]
    E --> F[Look up transaction by state]
    F --> G{Transaction valid and unused?}
    G -- No --> X[Reject callback]
    G -- Yes --> H{Response iss matches issuer?}
    H -- No --> X
    H -- Yes --> I[Verify per-issuer redirect URI]
    I --> J[Consume transaction once]
    J --> K[Send code to stored token endpoint]
    K --> L[Verify token and issuer]
    L --> M[Create application session]
~~~

If using dedicated redirect URIs, the route verification step must confirm the callback matches the URI bound to the transaction. If using RFC 9207, verify the `iss` parameter. A client must never omit both mechanisms in a multi-issuer application.

The token endpoint must come from the trusted transaction/configuration. Never take it from `iss`, `jku`, `x5u`, query URLs, or unvalidated callback parameters.

## PKCE, Client Authentication, and the Token Endpoint

In the Authorization Code Flow, PKCE protects the code from being intercepted and redeemed by another app lacking the verifier. Yet in mix-up, the client itself can send both the code and the verifier to the wrong token endpoint. Therefore:

- Always use PKCE for public clients and prefer it for all clients per current best practices.
- Use `S256`; do not fall back to `plain` just because one issuer does not support it.
- Bind the verifier to the exact transaction and issuer.
- Send the verifier only after the callback passes `state`, issuer, and redirect URI checks.
- Select the token endpoint from the verified metadata/configuration of the issuer that initiated the transaction.
- Confidential clients must send client authentication only to the verified token endpoint; never send secrets/assertions to an endpoint obtained from the callback.
- If the token endpoint changes outside verified metadata, halt the flow and treat it as a configuration/issuer compromise.

Client authentication proves the client's identity to the AS. It does not replace issuer binding and does not make a malicious endpoint safe.

## Validating Tokens After Token Exchange

After exchanging the code at the right token endpoint, the client still needs to verify the tokens. For OIDC ID tokens, key checks include:

- Valid signature using allowed algorithms and the stored issuer's JWKS.
- `iss` matches the transaction's issuer.
- `aud` contains the expected client ID.
- `azp` is verified where applicable, especially when multiple audiences exist.
- `exp`, `iat`, and `nbf` are checked per profile.
- `nonce` matches the value stored in the transaction if a `nonce` was sent.
- Any other required OIDC flow claims are satisfied.

For OAuth access tokens, the resource server validates the token by audience/resource, issuer, signature or introspection, expiration, and scope. Never use an ID token as an access token to call APIs.

Checking `iss` in the ID token is mandatory, but it does not replace checking the issuer in the authorization response before token exchange. If the code has already been sent to a malicious AS, subsequent ID token validation cannot undo the exposure to that endpoint.

## Multi-Issuer and Multi-Tenant: Isolating State

Clients supporting multiple tenants must partition transactions, token caches, and metadata by issuer. Never use an email domain or display name as proof of issuer. Governed and verified tenant/provider mappings are required.

An illustrative cache key:

~~~text
(trusted_issuer, client_id, tenant_id, resource, configuration_version)
~~~

An illustrative transaction key:

~~~text
(state) -> {
  issuer,
  client_id,
  redirect_uri,
  token_endpoint,
  code_verifier,
  nonce,
  expires_at,
  status
}
~~~

Principles:

- Each transaction belongs to exactly one issuer.
- `state` is random and never reused.
- Token caches are partitioned by issuer, subject, tenant, and resource.
- Never use one issuer's JWKS to verify another issuer's tokens.
- Callbacks for completed or expired transactions must be rejected.
- An error or disabled state on one issuer must never cause the client to route the code to another issuer.
- If a tenant switches identity providers, terminate pending transactions per policy and start a fresh flow.

## Dynamic Issuers and SSRF Risk

Some applications allow users to enter an organization domain to locate their identity provider. While convenient, this feature expands the attack surface: an attacker can supply internal hosts, loopback addresses, cloud metadata endpoints, or URLs redirecting into private networks.

If dynamic issuers are supported:

- Accept only HTTPS schemes and policy-compliant hosts.
- Enforce domain allowlists, domain verification, or admin approval workflows.
- Block loopback, link-local, private IPs, and internal addresses via network policy.
- Guard against DNS rebinding and redirects when fetching metadata/JWKS.
- Enforce response size limits, timeouts, redirect counts, and content types.
- Never send client secrets, authorization codes, or tokens to endpoints before the issuer is verified.
- Never automatically trust an issuer merely because a domain contains an organization name or matches an email domain.

A safer alternative is tenant-level issuer onboarding by administrators, verifying metadata and storing trusted configuration. User login then selects only from an approved list.

## Error Handling and Fail Closed

If the client cannot identify the callback's issuer, finds no matching transaction, or detects a metadata mismatch, it must reject the flow. Never guess an issuer or send the code to a fallback endpoint.

| Situation | Appropriate Behavior |
| --- | --- |
| Response `iss` matches stored issuer | Proceed after `state`/redirect URI and transaction checks succeed. |
| Response `iss` differs from transaction issuer | Reject; do not send code or verifier to any token endpoint. |
| Response missing `iss` while client requires RFC 9207 | Reject callback. |
| Using dedicated redirect URIs, callback hits another issuer's route | Reject and log a suspected mix-up event. |
| `state` does not exist or already used | Reject; do not exchange code. |
| Metadata issuer mismatches configuration | Reject onboarding/flow; do not use those metadata endpoints. |
| Token endpoint changes outside verified configuration | Halt flow and require configuration re-verification. |
| JWKS endpoint unreachable and no matching cached key | Do not accept unverified tokens; return a temporary error. |
| ID token `iss` differs from transaction issuer | Reject authentication response. |
| Token request times out | Do not blindly retry the code against another endpoint; handle uncertain state per policy. |
| Authorization server returns an error callback | Validate `state` and issuer before handling the error. |

Fail closed does not mean technical details must be shown to the user on every error. Display a generic login failure while recording credential-free audit events for operations teams to investigate.

## Logging and Detecting Mix-Up

Logs must contain enough context to determine which issuer and endpoint a transaction used, without storing credentials.

Recommended fields:

- Transaction correlation ID.
- Configured issuer alias or issuer URL.
- Client ID and tenant ID as needed.
- Redirect URI route/identifier.
- Result of response issuer comparison.
- Endpoint configuration version.
- Rejection reason such as `state mismatch`, `issuer mismatch`, `unknown issuer`, or `metadata mismatch`.
- Timestamp and status-level result of token exchange, without payload contents.

Never log authorization codes, PKCE verifiers, access tokens, refresh tokens, ID tokens, client secrets, client assertions, or cookies. Do not log full callback URLs if they contain codes/`state` or sensitive data.

Signals to monitor:

- Spikes in issuer mismatches.
- Callbacks arriving at the wrong redirect route.
- Multiple callbacks or `state` replays for a single transaction.
- Unexpected changes to metadata issuers.
- Token endpoint hosts mismatching stored configurations.
- Repeated discovery requests targeting new hosts or private IPs.
- Token responses whose issuer/audience mismatches the transaction.

When mix-up indicators appear, halt affected transactions and never try alternative endpoints to finish login. Investigate issuer configuration, redirect registrations, and callback routing before allowing users to retry.

## Safe Configuration Example for Two Issuers

A client supporting two providers can store governed configuration:

| Attribute | Provider A | Provider B |
| --- | --- | --- |
| Trusted issuer | https://login.a.example/ | https://identity.b.example/ |
| Authorization endpoint | Verified Metadata A | Verified Metadata B |
| Token endpoint | Verified Metadata A | Verified Metadata B |
| JWKS URI | Verified Metadata A | Verified Metadata B |
| Redirect URI | https://app.example.org/cb/a | https://app.example.org/cb/b |
| Client registration | Client ID A | Client ID B |

When the user picks Provider A, the client creates a transaction bound to issuer A and redirect URI A. When the callback arrives, the client verifies `state`, the route/response issuer, and exchanges the code at token endpoint A. Simultaneously, a Provider B transaction can exist independently with its own `state` and verifier.

Never use a single shared callback path and infer the issuer from user email, unverified tenant name, or an unchecked browser-supplied parameter. Never fall back to token endpoint B if endpoint A times out.

## Mix-Up Validation Pseudocode

The pseudocode below illustrates validation order, not the API of a specific library:

~~~text
function begin_authorization(trusted_issuer):
    config = load_verified_issuer_config(trusted_issuer)
    require(config.enabled)
    require(config.issuer == trusted_issuer)

    transaction = {
        issuer: config.issuer,
        authorization_endpoint: config.authorization_endpoint,
        token_endpoint: config.token_endpoint,
        client_id: config.client_id,
        redirect_uri: config.redirect_uri,
        state: secure_random_state(),
        code_verifier: secure_random_verifier(),
        nonce: secure_random_nonce(),
        status: "pending"
    }

    save_transaction(transaction)

    redirect_to_authorization_endpoint(
        transaction.authorization_endpoint,
        client_id = transaction.client_id,
        redirect_uri = transaction.redirect_uri,
        state = transaction.state,
        code_challenge = S256(transaction.code_verifier),
        code_challenge_method = "S256",
        nonce = transaction.nonce
    )


function handle_authorization_response(response):
    transaction = find_pending_transaction(response.state)
    require(transaction exists and not expired(transaction))
    require(consume_once(transaction.state))

    require_exact_redirect_uri(
        response.callback_uri,
        transaction.redirect_uri
    )

    if issuer_parameter_required:
        require(response.iss exists)
        require_exact_issuer(response.iss, transaction.issuer)

    if response.error exists:
        finish_with_authorization_error(response.error)
        cleanup(transaction)
        return

    token_response = post_to(
        transaction.token_endpoint,
        code = response.code,
        client_id = transaction.client_id,
        redirect_uri = transaction.redirect_uri,
        code_verifier = transaction.code_verifier
    )

    verify_id_token(
        token_response.id_token,
        trusted_issuer = transaction.issuer,
        expected_audience = transaction.client_id,
        expected_nonce = transaction.nonce
    )

    create_application_session()
    cleanup(transaction)
~~~

In real implementations, verify the issuer and redirect route before sending the code. Transaction consumption must be atomic so callbacks cannot be processed repeatedly. If a callback is invalid, never forward the code to another endpoint to retry.

## Security Test Scenarios

Tests must confirm the client rejects callbacks from the wrong issuer before making a token request.

| Scenario | Expected Result |
| --- | --- |
| Two valid issuers; callback A carries A's `iss` | Transaction A proceeds and code is sent only to token endpoint A. |
| Callback A carries B's `iss` | Rejected before token request; neither code nor verifier is sent to B. |
| Callback missing `iss` when RFC 9207 is required | Rejected prior to token request. |
| Callback arrives at another issuer's redirect route | Rejected. |
| `state` mismatches transaction | Rejected; token endpoint not called. |
| `state` already used | Repeated callback rejected. |
| Metadata issuer mismatches configured issuer | Issuer configuration rejected. |
| Token endpoint in callback modified | Untrusted endpoint ignored; stored endpoint used or rejected. |
| JWKS URI supplied via JWT header | URL never accessed; verified issuer's JWKS used. |
| OIDC ID token has different issuer | Authentication response rejected. |
| Two transactions for two issuers run concurrently | Each callback uses its own `state`, verifier, endpoint, and redirect URI. |
| Attacker submits numerous unknown issuers | Rate limiting/onboarding policy blocks arbitrary discovery and SSRF. |
| Right issuer's token endpoint times out | No fallback to another issuer's token endpoint. |
| Error callback from AS | `state` and issuer still verified before handling error. |
| Logs inspected | Contain no code, verifier, token, secret, or sensitive callback URL. |

A crucial test is observing outbound requests: on an issuer mismatch, the client must not generate any token request whatsoever. Checking only that the UI displays an error is insufficient; network behavior and audit events must be verified.

## Implementation Checklist

| Area | Question to Confirm |
| --- | --- |
| Issuer onboarding | Is the issuer pre-configured or approved prior to discovery? |
| Metadata | Is metadata fetched over HTTPS and does the `issuer` field match exactly? |
| Endpoint binding | Are authorization/token/JWKS endpoints bound to the exact transaction issuer? |
| Transaction | Does every flow have its own issuer, `state`, verifier, `nonce`, and redirect URI? |
| Response issuer | Is `iss` verified per RFC 9207 prior to the token request? |
| Redirect URI | Are per-issuer redirect URIs or equivalent issuer identification used? |
| Token endpoint | Is obtaining endpoints from callbacks/JWT headers strictly prohibited? |
| PKCE | Is `S256` used and the verifier sent only after issuer/callback validation? |
| Client authentication | Are secrets/assertions sent only to verified token endpoints? |
| OIDC | Does ID token verification check issuer, audience, signature, expiration, and `nonce`? |
| Multi-tenant | Are transactions/caches isolated by issuer and tenant? |
| Dynamic issuer | Are allowlists/domain verification and SSRF/DNS rebinding defenses enforced? |
| Error handling | Do issuer mismatches/missing `state` fail closed prior to token exchange? |
| Observability | Are correlation IDs and issuer mismatches logged without credentials? |
| Testing | Do tests confirm zero outbound token requests occur on issuer mismatch? |

## Common Design Mistakes

- **Using a shared callback without issuer identification.** Use RFC 9207 issuer responses or per-issuer redirect URIs.
- **Selecting the token endpoint from callback parameters.** Use only the endpoint bound to the issuer in the transaction and verified metadata.
- **Checking the issuer only inside the ID token.** Validate the authorization response prior to token exchange; ID token checking is a subsequent layer.
- **Assuming PKCE alone prevents all mix-ups.** PKCE does not help if the client itself sends the code and verifier to a malicious endpoint.
- **Using `state` as a substitute for issuer binding.** `state` links the transaction; response issuer or redirect route comparison is still required.
- **Using a single `currentIssuer` variable across logins.** Every transaction must have an independent record.
- **Auto-discovering user-entered issuers.** Onboard/allowlist and protect against SSRF before fetching metadata.
- **Falling back to another issuer's JWKS when `kid` is not found.** Never cross key sources between issuers.
- **Falling back to another token endpoint on timeout.** Halt the flow; never send the code to an alternate endpoint.
- **Sending client secrets to unverified endpoints.** Authenticate confidential clients only with trusted token endpoints.
- **Skipping issuer checks on error responses.** Validate `state` and issuer before handling both successes and errors.
- **Logging full callback URLs.** Strip codes, `state`, and sensitive data from logs.

Authorization server mix-up happens when a multi-issuer client fails to maintain boundaries between authorization servers during an authorization transaction. The defense is onboarding trusted issuers, verifying metadata, binding endpoints to transactions, validating `iss` in the authorization response per RFC 9207 or using per-issuer redirect URIs, and only then sending the code to the token endpoint. PKCE, `state`, `nonce`, and ID token checks remain necessary, each addressing a distinct piece of the flow. Clients should only create a session after both the response and tokens are verified against the exact selected issuer.
