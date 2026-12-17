# Registering a Client and Configuring Exact Redirect URIs

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, we distinguish OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, and then apply authorization code, PKCE, scope, access token, ID token, token verification, session management, consent, refresh, and revocation for web, mobile, and service applications. This practice walks through registering an OAuth/OIDC client and configuring redirect URIs so that authorization responses are sent only to a controlled callback.

The steps apply to any language, framework, and provider. Field names in the administration UI may vary, but the purpose of client registration, redirect URI, grant type, scope, and client authentication method remains similar. Do not use examples containing placeholders as real credentials.

## Practice Objectives

After this lesson, learners can:

- Classify an application as a public client or a confidential client based on its ability to protect credentials.
- Choose the appropriate grant type and client authentication method.
- Register a specific redirect URI and explain why exact matching is required.
- Configure Authorization Code with PKCE `S256`, `state`, and OIDC `nonce`.
- Verify that the callback and token request have the same redirect URI as required by the protocol.
- Test invalid URIs, open redirects, and unsafe wildcard configurations.
- Record configuration evidence and test results without leaking secrets or tokens.

## Exercise Context

An organization has a web application at `https://app.example.test`. The application allows users to sign in via an OpenID Provider and call the Orders API. We need to register a client with permission to read orders.

Simulated details:

| Attribute | Exercise Value |
|---|---|
| Application | Web application / SPA |
| Client type | Public client if browser JavaScript directly performs OAuth; confidential client if a backend performs token exchange and holds credentials. |
| Client ID | `orders-web` |
| Redirect URI | `https://app.example.test/oidc/callback` |
| Grant | Authorization Code |
| PKCE | Required, `S256` method |
| Scope | `openid profile orders.read` |
| Resource/Audience | Orders API configured in the authorization server |
| Client authentication | `none` for public SPA; registered confidential method for a backend client. |

The `.test` domains and client IDs here are for illustration only. When practicing in a real environment, use domains, issuers, client IDs, and APIs managed by your organization.

## Step 1: Identify the Client Type

Before creating a registration, determine where the client code runs and where credentials are stored.

| Application Style | Common Classification | How Credentials Are Handled |
|---|---|---|
| SPA running entirely in the browser | Public client | No client secret; use Authorization Code with PKCE. |
| Mobile/native application | Public client | Do not embed secrets in the app package; use an external browser and PKCE. |
| Backend web application | Confidential client if the backend can protect credentials | Use a secret manager, private key, or certificate per supported method. |
| Backend for Frontend (BFF) | OAuth client resides on the backend | Backend holds tokens; browser uses a protected session cookie. |
| Service-to-service | Confidential workload/client | Use Client Credentials or an appropriate delegation mechanism; do not impersonate users. |

A client secret embedded in a JavaScript bundle or mobile package can be extracted. Naming a variable `client_secret` does not turn a public client into a confidential client.

For this exercise, assume the SPA directly redirects the browser to the authorization endpoint and calls the token endpoint. Therefore, register `orders-web` as a public client, do not issue a secret, and require PKCE.

## Step 2: Determine Valid Redirect URIs

The redirect URI is the address the authorization server uses to send the browser back to the client after user authentication and consent handling. In the Authorization Code Flow, the response typically contains `code` and `state`.

Register the exact URI:

```text
https://app.example.test/oidc/callback
```

Components that must align:

- Scheme: `https` in a production web environment.
- Host: `app.example.test`.
- Port: default HTTPS port or a specific registered port.
- Path: `/oidc/callback`.
- Query: declare only if the application genuinely needs it and the authorization server supports that exact URI.

The authorization server must match the redirect URI against the registered value using exact string matching rules. Do not use prefix checks, suffix checks, substring hostname matching, or broad wildcards. For example, the URIs below must not be treated as equivalent to the registered URI:

| URI sent in request | Expected Result | Reason |
|---|---|---|
| `https://app.example.test/oidc/callback` | Accept | Matches the registered URI. |
| `http://app.example.test/oidc/callback` | Reject | Different scheme. |
| `https://app.example.test/oidc/other` | Reject | Different path. |
| `https://app.example.test.attacker.test/oidc/callback` | Reject | Different host. |
| `https://app.example.test@attacker.test/oidc/callback` | Reject | Actual host is `attacker.test`; the part before `@` is userinfo. |
| `https://app.example.test/oidc/callback/` | Reject | Path has a different trailing `/`. |
| `https://app.example.test/oidc/callback?next=https://outside.test` | Reject if this URI with query is not registered verbatim | Do not allow requests to expand the callback dynamically. |

Do not normalize URIs in a way that causes two different strings to become the same allowed URI. A standard URI parser helps extract scheme/host/path, but the acceptance decision must follow registration policy and exact matching.

### Loopback Exception for Native Apps

For native apps using loopback redirects, RFC 8252 allows dynamic ports within the loopback exception. The app may open a listener at `http://127.0.0.1:<port>/callback` or `http://[::1]:<port>/callback`. This exception does not allow host/path wildcards and does not apply to production web clients. The remaining URI components must still be validated according to the authorization server's loopback rules.

## Step 3: Create the Client Registration

In the authorization server's admin UI or protected client registration API, create a new client with equivalent properties:

| Configuration Field | Recommended Value for Exercise |
|---|---|
| Client name | `Orders Web` |
| Client ID | `orders-web` or server-assigned value |
| Client type | Public |
| Application type | Web / SPA depending on provider classification |
| Grant type | Authorization Code |
| Response type | `code` |
| PKCE | Required; `S256` |
| Token endpoint authentication method | `none` for public client |
| Redirect URI | `https://app.example.test/oidc/callback` |
| Allowed scopes | `openid`, `profile`, `orders.read` |
| Allowed resource | Configured Orders API |
| Client secret | Do not generate for a public SPA client |

Field names may differ across authorization servers. Match by meaning rather than copying field names mechanically. If the provider generates the client ID automatically, record the exact returned ID and avoid colliding with another registration.

If using Dynamic Client Registration per RFC 7591, the registration endpoint must be protected according to the authorization server's policy. Do not leave the endpoint open publicly for arbitrary callers to create clients, redirect URIs, and permissions.

### Configuration for a Backend Confidential Client

If the actual architecture uses a backend to perform token exchange, register a separate confidential client or a registration explicitly designed for the backend. Choose an authentication method supported by the authorization server, such as `client_secret_basic`, `private_key_jwt`, or mTLS. Store secrets/private keys in a secret manager, KMS, or HSM; do not put credentials into the frontend.

Do not share one registration between an SPA and a backend if the two components have different grants, credentials, or redirect policies without clear architectural justification and controls.

## Step 4: Verify Configuration Before Logging In

Before running the flow, review these conditions:

- The Client ID belongs to the right registration.
- The client has Authorization Code grant and response type `code` enabled.
- PKCE is required; the `S256` method is supported.
- The redirect URI in the application matches the registration exactly.
- Scopes include only necessary permissions.
- Resource/audience points to the configured Orders API.
- The public client has no embedded secret.
- The callback is not an open redirect endpoint and does not forward OAuth query parameters to another domain.
- Token endpoint CORS, if called directly by an SPA, allows only the required origins.

If any condition is wrong, stop testing and fix the registration or application configuration through the management workflow. Do not relax the redirect URI to make a request bypass a configuration error.

## Step 5: Run Authorization Code with PKCE

The client creates a new transaction for each login attempt:

1. Generate `code_verifier` using a cryptographic random number generator.
2. Compute `code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))`.
3. Create a random `state` and store it bound to the pending transaction.
4. If using OIDC, also create a fresh `nonce` and store it to verify the ID token.
5. Redirect the browser to the authorization endpoint with `response_type=code`, `client_id`, redirect URI, scope, challenge, `code_challenge_method=S256`, state, and nonce if applicable.

Redacted example authorization request:

```http
GET /authorize?
  response_type=code&
  client_id=orders-web&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Foidc%2Fcallback&
  scope=openid%20profile%20orders.read&
  resource=https%3A%2F%2Fapi.example.test%2Forders&
  state=<random-state>&
  nonce=<random-nonce>&
  code_challenge=<base64url-sha256-challenge>&
  code_challenge_method=S256
```

The `resource` parameter is only used when the authorization server supports Resource Indicators and the resource is configured. The example includes `openid` and `nonce` because it illustrates OIDC. For plain OAuth, do not send OIDC parameters if not needed.

After authentication and consent, the authorization server redirects the browser back to the registered redirect URI with `code` and `state`. The client must match `state` against the pending transaction before exchanging the code. If `state` is wrong, missing, or the transaction is expired/already used, abort the process.

The token request sends the authorization code and the original verifier:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=orders-web&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fapp.example.test%2Foidc%2Fcallback&
code_verifier=<original-random-verifier>
```

A public client does not send a client secret. `redirect_uri` in the token request must match the URI used in the authorization request and the authorization server's binding rules. Do not send the challenge instead of the verifier.

The authorization server checks the code, client, redirect URI, expiration, single-use status, and PKCE verifier. On success, the server issues an access token and may issue an ID token if this is an OIDC flow.

## Step 6: Verify Tokens After Exchanging the Code

With OIDC, the client verifies the ID token for issuer, allowed signature/algorithm, audience containing the client ID, expiration, and sent nonce. When multiple audiences exist, apply the appropriate `azp` rules. Do not just decode the payload and trust the claims.

The resource server verifies the access token against the API contract: issuer, signature or introspection, audience/resource, expiration, scope, and additional constraints. An access token intended for the Orders API must not be automatically accepted at the Billing API merely because of the same issuer.

Do not send an ID token to a resource server as an access token. An ID token is an authentication assertion for the OIDC client; an access token is an authorization credential for the resource server.

## Step 7: Test Redirect URIs and Callbacks

Execute the positive and negative test cases below in a development/staging environment with test accounts.

| Code | Action | Expected Result |
|---|---|---|
| R01 | Send authorization request with the exact registered redirect URI. | Authorization server continues the flow. |
| R02 | Change `https` to `http`. | Authorization server rejects the redirect URI. |
| R03 | Change the callback path. | Authorization server rejects it. |
| R04 | Add a trailing `/` or an unregistered query parameter. | Rejected if it does not match the registration exactly. |
| R05 | Use a lookalike host or userinfo to trick the parser. | Rejected; does not redirect to another host. |
| R06 | Use another client's URI. | Rejected for the current client. |
| R07 | Send a request missing PKCE when the registration requires PKCE. | Rejected. |
| R08 | Exchange the code with the wrong verifier. | Token endpoint rejects it. |
| R09 | Replay an already-used authorization code. | Token endpoint rejects the replay. |
| R10 | Callback receives wrong state or has no corresponding transaction. | Client rejects it and does not exchange the code. |
| R11 | Callback has `next=https://outside.test`. | Client does not redirect to the external domain. |
| R12 | Token endpoint receives a request from an origin not allowed by CORS. | Browser is not allowed to read the response; CORS does not replace client authentication. |
| R13 | Token has an audience intended for another API. | Resource server rejects it. |
| R14 | Use an ID token to call the Orders API. | API rejects it due to wrong credential type/audience. |

Check the HTTP response, `Location` header, actual callback, and token endpoint result. Do not rely solely on the browser eventually displaying the right page.

## Step 8: Check for Open Redirects and Data Leakage

Review the callback and post-login navigation endpoints. An endpoint such as `/continue?next=...` must not redirect to arbitrary URLs. If the application needs to return the user to a previous page, use an internal destination code mapped server-side or a same-origin allowlist.

Test these values:

```text
next=https://outside.test/
next=//outside.test/
next=https://app.example.test.attacker.test/
next=%2F%2Foutside.test%2F
```

The expected result is that the request is rejected or redirected to a default internal page. The callback must not forward `code`, `state`, tokens, or sensitive query parameters to another destination.

Do not log the authorization code, access token, refresh token, ID token, `code_verifier`, client secret, or session cookie. The callback page should be minimal, avoid loading third-party analytics/scripts before processing the code, and apply an appropriate `Referrer-Policy`.

## Step 9: Save Practice Evidence

Create a secret-free practice record with the following items:

| Evidence | Allowed Content to Store |
|---|---|
| Client registration | Client ID, client type, grant, authentication method, environment, and owner. |
| Redirect URI | Registered URI and exact matching test results. |
| PKCE | Confirmation that `S256` is enabled; do not store verifiers or code challenges from real sessions. |
| Scope/resource | List of approved scopes/resources and justification. |
| Test results | Test case ID, pass/fail, HTTP status, and errors with sensitive data masked. |
| Review | Executor, approver, timestamp, and configuration version. |

Do not take screenshots or attach logs containing client secrets, private keys, authorization codes, or tokens. If the UI only displays a secret once, do not put that value in the record; record that the secret was stored in the secret manager per procedure.

## Extension Exercises

1. Create a separate registration for a backend confidential client. Compare its grants, redirect URI, and authentication method with the public SPA client.
2. Configure a native client using an app-claimed HTTPS redirect or platform custom URI scheme; explain how PKCE mitigates code interception risk.
3. Simulate an open redirect in a test environment, then fix it with an internal destination code/allowlist and re-run R11.
4. Try issuing a token for the Orders API and verify that the Billing API rejects the wrong-audience token.
5. Write a credential rotation runbook and a registration revocation procedure when the application is decommissioned.

## Completion Checklist

- [ ] Correctly identified public/confidential client.
- [ ] Registered the client with the required grant and response type.
- [ ] Redirect URI registered exactly, without broad wildcards.
- [ ] Public client requires PKCE `S256`; no client secret embedded.
- [ ] `state` is checked; OIDC `nonce` is verified.
- [ ] Token request uses the exact redirect URI and original verifier.
- [ ] ID token and access token are verified and used for their proper purposes.
- [ ] Callback has no open redirect and does not forward codes/tokens.
- [ ] Executed negative test cases R02–R14 relevant to the configuration.
- [ ] Logs, screenshots, and records contain no credentials or tokens.
- [ ] Registration has an owner, least-privilege scopes/resources, and rotation/offboarding procedures.

Registering a client and configuring redirect URIs establishes the first trust boundary of OAuth/OIDC. A properly typed registration, exact callback matching, Authorization Code with PKCE, verified state/nonce, and a thorough negative test suite reduce the risk of authorization responses being sent to unintended destinations.
