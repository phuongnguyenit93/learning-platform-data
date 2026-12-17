# Why Legacy Flows Should Not Be Used as the Default for New Designs

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, we distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and then examine authorization codes, PKCE, scopes, access tokens, ID tokens, token validation, session management, consent, refresh, and revocation across web, mobile, and service applications. This lesson explains why several once-popular OAuth/OIDC flows are no longer suitable as defaults for new systems, how to choose modern flows, and how to migrate running systems.

The terminology and guidance apply to all languages, frameworks, and providers. Just because a flow is defined in a standard does not mean it remains a safe choice for every scenario. It is important to distinguish flows retained for compatibility, flows recommended against, and flows prohibited by current security guidance.

## Criteria for Evaluating an OAuth/OIDC Flow

When choosing a flow, examine where credentials and tokens travel, which components can read them, whether the client can keep secrets confidential, and whether the authorization server can enforce modern authentication policies.

A sound design should:

- Let users enter passwords and authenticate directly at a trusted authorization server or identity provider.
- Minimize passing access tokens and ID tokens through the front channel or URLs.
- Bind the authorization code to the client that initiated the transaction using PKCE.
- Bind responses to the initial request using `state`; with OIDC, verify `nonce` if sent.
- Use exact registered redirect URIs and prevent open redirects.
- Restrict scopes, audiences/resources, and token lifetimes per task.
- Enable the identity provider to enforce MFA, passkeys, SSO, federation, risk-based authentication, and centralized login policies.
- Support revocation, session termination, rotation, and incident investigation.

The OAuth 2.0 Security Best Current Practice is published in RFC 9700. This document updates security recommendations for OAuth 2.0, including avoiding several legacy grants and prioritizing Authorization Code with PKCE across many client types. The sections below explain the technical rationale behind those recommendations.

## Implicit Grant: No Longer the Default for Browser Applications

The Implicit Grant was originally designed for public clients running in browsers, where JavaScript applications receive access tokens directly from the authorization endpoint without exchanging an authorization code at the token endpoint.

A typical request uses `response_type=token`:

```http
GET /authorize?
  response_type=token&
  client_id=browser-app&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&
  scope=orders.read&
  state=<random-state>
```

After the user authenticates, the access token is returned in the redirect URI fragment, for example:

```text
https://app.example.test/callback#access_token=<token>&token_type=Bearer&state=<state>
```

Under standard URL rules, the fragment is not sent in the HTTP request to the server, but JavaScript on the callback page can read it. This places the token inside the frontend execution environment and increases the risk of token exposure via malicious scripts, browser extensions, third-party code, or URL-handling bugs. An exposed bearer token can be used by whoever possesses it within the granted permissions and lifetime.

The Implicit Grant has no code exchange step to bind with PKCE. Although `state` can be used, the flow has no proof-of-possession mechanism for an authorization code because no code is issued. Returning tokens over the front channel also complicates control, redaction, and revocation.

### Modern choice: Authorization Code with PKCE

SPAs and public clients can use Authorization Code Flow with PKCE. The browser receives an authorization code via redirect; the client sends the code and `code_verifier` to the token endpoint over HTTPS to obtain tokens. Access tokens and ID tokens do not need to be sent directly in the redirect URI.

```mermaid
sequenceDiagram
    participant B as Browser client
    participant AS as Authorization server
    participant API as Resource server
    B->>B: Generate verifier, challenge, and state
    B->>AS: Authorization request: response_type=code + challenge
    AS->>AS: Authenticate user and handle consent
    AS-->>B: Redirect to callback with code + state
    B->>B: Verify state
    B->>AS: Token request: code + code_verifier
    AS->>AS: Validate PKCE and code binding
    AS-->>B: Access token (and ID token if OIDC)
    B->>API: API request with access token
    API->>API: Verify token, audience, and scope
```

PKCE uses `code_challenge_method=S256`; the client generates a fresh random verifier for each transaction. The authorization server stores the challenge alongside the authorization code and verifies the verifier during code exchange. An attacker who intercepts only the code without the verifier cannot exchange the code for tokens.

PKCE does not prevent XSS on its own. Malicious scripts running inside the application's origin can still read the verifier or call APIs within the user's session. Therefore, combine PKCE with XSS prevention, token protection, CSP, session management, and least-privilege permissions.

## Resource Owner Password Credentials Grant: Do Not Use for New Designs

Resource Owner Password Credentials (ROPC), also called the Password Grant, allows an application to collect the user's username and password directly and send them to the token endpoint in exchange for tokens.

Example legacy request structure:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=password&
username=alice&
password=<user-password>&
client_id=legacy-app&
scope=orders.read
```

The core problem is that the application sees the user's password. This expands the trust boundary: the user must hand credentials to the application, the application must handle and transmit the password safely, and any logging, telemetry, crash report, or application compromise can expose the password. Users may also be conditioned to enter identity provider credentials into interfaces not owned by the identity provider.

ROPC undermines modern authentication deployment:

- The identity provider struggles to control login interactions, MFA, passkeys, WebAuthn, federation, and risk-based login policies.
- The application must handle password changes, login errors, account lockouts, credential policies, and authentication edge cases itself.
- SSO and federated login break down because the application collects passwords directly instead of redirecting users to the authorization server.
- Users may reuse passwords across services; entering passwords into third-party apps increases phishing and credential-reuse risk.
- Passwords typically outlive access tokens; if leaked, an attacker can keep logging in and minting new tokens.

RFC 9700 explicitly states that the Resource Owner Password Credentials grant **MUST NOT** be used. Therefore, do not keep the Password Grant as a fallback for new systems or for clients that have not integrated redirect flows.

### Replacing ROPC with an appropriate flow

For applications with interactive users, use Authorization Code Flow with PKCE. Users are directed to the authorization server to authenticate; the application never receives the password. For devices with constrained input interfaces, consider the Device Authorization Grant per RFC 8628. For userless service-to-service communication, use the Client Credentials Grant with appropriate workload authentication credentials.

Do not convert a user's password into a custom token type to avoid redirects. That merely shifts credential-collection risk onto a proprietary protocol and forfeits the benefits of the identity provider.

## OIDC Implicit and Hybrid Flows: Understanding Their Scope

OIDC defines several response types for different architectures. In the OIDC Implicit Flow, the ID token—and optionally the access token—is returned via the authorization endpoint/front channel. In the Hybrid Flow, the authorization response can include an authorization code alongside one or more tokens depending on `response_type`.

These flows are defined in OIDC Core, but should not be the default for new applications. Passing tokens over the front channel increases where tokens can appear and requires clients to implement extra validation rules, `nonce`, hash claims, and per-response-type conditions. The Hybrid Flow also introduces more variants and complexity than the Authorization Code Flow.

For most new web and native apps, the OIDC Authorization Code Flow is simpler and more appropriate: the authorization endpoint returns a code; the client exchanges the code at the token endpoint; the client validates the received ID token per OIDC. For public clients, apply PKCE. For confidential clients, PKCE is also a recommended extra layer of defense in modern security practice.

Hybrid Flow is not prohibited in all cases. A system with specific protocol requirements may need it, provided the rationale, response types, front-channel risks, validation rules, and compatibility are clearly established. Do not choose it merely because it appears to save one request or is supported by an older library.

## Embedded User-Agent and Login WebViews

A legacy pattern is opening the authorization server's login page inside a WebView controlled by the application itself. This weakens the trust boundary because the app controls the viewport, can observe navigation, or can interfere with the login interaction. Users cannot easily distinguish a genuine identity provider UI from one reconstructed by the app.

For native apps, RFC 8252 recommends using an external user-agent, typically the system browser or a platform-provided system authentication session. This allows leveraging SSO sessions, browser security protections, and an authentication UI controlled by the identity provider. Native apps receive results via an appropriate redirect URI and use PKCE.

Do not use an embedded WebView to avoid callbacks or work around an authorization server lacking redirect support. Choose app-claimed HTTPS URIs, custom URI schemes with PKCE, or loopback redirects appropriate to the application type and applicable standards.

## Legacy Practices That Must Change Alongside the Flow

Changing only the grant type while keeping weak practices still leaves the system insecure. When upgrading, also review:

| Legacy practice | Risk | Recommended practice |
|---|---|---|
| Returning access tokens in URLs or fragments | Tokens can leak via frontend, history, scripts, or observability systems. | Use Authorization Code with PKCE; exchange codes at the token endpoint. |
| Not using PKCE | Authorization codes can be intercepted and exchanged without extra binding. | Require PKCE with `S256` for public clients; consider for confidential clients. |
| Wildcard redirect URIs or open redirects | Codes/tokens can be routed to unintended destinations. | Register exact redirect URIs and eliminate open redirects. |
| Embedding client secrets in SPAs or mobile apps | Secrets can be extracted from app packages or frontend code. | Register as public client; use PKCE and appropriate constraints. |
| Accepting any JWT algorithm from the header | Can cause validation bypasses or accept insecure algorithms. | Use standard libraries and per-issuer/key algorithm allowlists. |
| Only decoding tokens and trusting claims | Unverified payloads can be forged. | Verify signature/status, issuer, audience, expiration, and permissions. |
| Sharing one access token across multiple APIs | A token leaked at one API can be used against another. | Bind audience/resource and scopes per API. |
| Long-lived tokens without rotation | Stolen tokens remain usable for extended periods. | Limit lifetimes, protect refresh tokens, rotate, and revoke. |
| Skipping `state` or OIDC `nonce` checks | Callbacks or ID tokens can be mixed across transactions. | Generate fresh values per transaction and verify per protocol. |
| Logging in via embedded WebView | App can observe or tamper with the authentication flow. | Use an external user-agent for native apps. |

## Choosing a Grant by Client Type and Purpose

| Scenario | Typically appropriate flow | Key considerations |
|---|---|---|
| SPA running in a browser | Authorization Code + PKCE | Public client; do not embed secrets. Consider BFF to keep tokens server-side. |
| Mobile/native application | Authorization Code + PKCE | Use an external user-agent and OS-appropriate redirect URIs. |
| Web application with backend | Authorization Code | Backend is a confidential client if it can protect credentials; exact redirect URI, PKCE as an extra layer. |
| API/service calling another API on behalf of a user | Token Exchange when supported by AS and required by policy | Preserve subject/actor, narrow audience and scopes for the next hop. |
| Userless service-to-service | Client Credentials | Use workload identity and least-privilege permissions; do not impersonate users. |
| Input-constrained device | Device Authorization Grant | User authenticates on another device; adhere to standard lifetimes and polling. |

No single grant fits every scenario. Choose based on client capabilities, user presence, credential storage, and target resources. Authorization Code with PKCE is the right default for most modern interactive flows; other grants serve distinct roles.

## Example: Migrating an SPA Off the Implicit Grant

A legacy SPA receives an access token in the fragment after calling the authorization endpoint with `response_type=token`. To migrate:

1. Register or update the client as a public client and declare exact redirect URIs.
2. Configure the authorization server to support Authorization Code with PKCE; require `S256`.
3. Update the app to generate a fresh verifier, challenge, and `state` for every login.
4. Switch to `response_type=code`; receive the callback and verify `state` before processing the code.
5. Send the code and verifier to the token endpoint over HTTPS; do not send a client secret from the SPA.
6. If using OIDC, validate the ID token for issuer, audience, expiration, signature, and `nonce` if sent.
7. Call APIs with the access token; resource servers validate audience, scope, and expiration.
8. Review token storage, XSS, CSP, CORS, and logging; never log tokens or authorization codes.
9. Monitor login success rates, callback errors, PKCE failures, and API behavior during transition.
10. Once the new client stabilizes, disable the Implicit Grant for that client and revoke old credentials per policy.

Do not keep both flows enabled indefinitely just to avoid updating clients. If phased migration is needed, set a cutoff date, restrict which clients/redirect URIs can use the old flow, and monitor usage.

## Example: Migrating an App Off the Password Grant

A legacy desktop application displays a username/password form and sends credentials to the token endpoint. Migration requires changing both the UX and trust boundaries:

1. Move login to an external browser so users authenticate at the identity provider.
2. Register the native app as a public client; do not embed a client secret.
3. Use Authorization Code with PKCE `S256` and a platform-appropriate redirect URI.
4. Handle MFA, passkeys, federation, consent, and login errors via the authorization server.
5. Remove password-collection code from the app and purge passwords from logs, telemetry, crash reports, and local storage.
6. Validate new tokens, audiences, scopes, lifetimes, and logout; establish revocation procedures if legacy tokens were ever exposed.
7. Disable the Password Grant only after clients have migrated and telemetry confirms transition.

If an app cannot open a browser or receive callbacks, consider the Device Authorization Grant when supported by the device type and authorization server. Do not fall back to ROPC just because integrating redirects takes extra effort.

## Plan for Assessing a System Using Legacy Flows

To upgrade safely, inventory active clients, grant types, redirect URIs, token types, audiences, scopes, client authentication methods, and application versions. For each client, identify which users, resources, and dependencies could be impacted.

Assess risk using these questions:

- Does the application directly collect user passwords?
- Do access tokens or ID tokens travel through the front channel or appear in URLs?
- Is the client a public client containing a static secret?
- Are authorization codes bound with PKCE?
- Are redirect URIs exact-matched and free of open redirects?
- Do APIs verify issuer, audience, expiration, and scopes?
- Are refresh tokens protected, rotated, and revocable?
- Can users log out and terminate sessions across devices?
- Do logs, analytics, or crash reports contain credentials or transaction data?

Roll out by client cohort with error monitoring and a deprecation timeline. If short-term coexistence is necessary, allow only specific clients, document a firm deadline, and keep tight controls. Never weaken authorization server policies globally to accommodate one legacy integration.

## Misconceptions to Avoid

- **"If a flow is in the standard, it is automatically safe."** Standards may retain flows for backward compatibility; newer security guidance may recommend against or prohibit using them.
- **"PKCE is only for mobile."** PKCE is also appropriate and recommended for browser-based public clients; it can also protect confidential clients against certain code interception scenarios.
- **"SPAs cannot use Authorization Code."** SPAs can use Authorization Code with PKCE against a CORS-configured token endpoint. BFF is an alternative architectural option, not a prerequisite for using the code flow.
- **"Implicit is safe because tokens are in the fragment."** Fragments are not sent like path/query parameters in standard HTTP requests, but page JavaScript can still read them; malicious scripts in the same origin can abuse them.
- **"ROPC is convenient so it is fine for internal apps."** Internal apps must still protect passwords and support authentication policies. Internal scope does not eliminate credential risk.
- **"Putting a client secret in a mobile app makes it a confidential client."** Secrets embedded in app packages can be extracted; they cannot be relied upon as server-side secrets.
- **"Changing the grant is enough."** If tokens are still stored insecurely, audience checks are omitted, or credentials are logged, the risk remains.

## Checklist for New Designs

- [ ] Classify clients as public or confidential based on their real ability to protect credentials.
- [ ] For interactive flows, prefer Authorization Code; use PKCE `S256` for public clients.
- [ ] Do not use Implicit Grant as the default for SPAs.
- [ ] Do not use the Resource Owner Password Credentials Grant.
- [ ] For OIDC, use Code Flow by default; choose Hybrid only with explicit requirements and risk assessment.
- [ ] For native apps, use an external user-agent instead of an embedded WebView.
- [ ] Register exact redirect URIs and verify `state` and `nonce` per protocol.
- [ ] Do not embed client secrets in SPAs or native apps.
- [ ] Validate ID tokens at OIDC clients and access tokens at resource servers according to their respective purposes.
- [ ] Bind audience/resource and scope per API; apply reasonable token lifetimes.
- [ ] Protect refresh tokens, use rotation, and implement revocation where supported.
- [ ] Review logs, telemetry, CORS, CSP, XSS, and logout workflows.
- [ ] Document any legacy grants kept for compatibility, along with their owners and retirement dates.

New designs should start from the flow suited to the client type and access purpose. Authorization Code with PKCE for most interactive flows, Client Credentials for service-to-service, and Device Authorization for interface-constrained devices each have clear roles. Moving away from legacy flows must be paired with controls over redirects, tokens, audiences, sessions, and credentials to reduce risk across the entire OAuth/OIDC lifecycle.
