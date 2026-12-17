# Preparing response_type=code, client_id, redirect_uri, and scope

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, the Authorization Code flow begins with an authorization request from the client to the authorization server. This request indicates which application is requesting permissions, what type of response it wants to receive, at which address it will receive the response, and which scopes it needs. Configuring these parameters accurately helps the authorization server enforce the right policies, helps the user understand the requested permissions, and ensures the client receives the authorization code at the right destination.

OAuth 2.0 is an authorization framework; OpenID Connect (OIDC) adds an identity authentication layer on top of OAuth 2.0. Therefore, a request may solely ask for API access permissions via OAuth or simultaneously request user authentication via OIDC. This lesson focuses on preparing the authorization request with response_type=code, client_id, redirect_uri, and scope, along with transaction-protection parameters such as state, PKCE, and nonce. The scope covers general application and service security for web, SPA, mobile, and workloads; it is independent of Java or Spring Security.

## 1. Where Does the Authorization Request Fit in the Flow?

The Authorization Code Flow separates the user's interaction with the authorization server from the client's exchange of the authorization code for tokens. The client redirects the browser or user agent to the authorization endpoint. The user authenticates at the authorization server, reviews consent if required, and decides whether to grant permissions. If the request is approved, the authorization server redirects the user agent back to the registered redirect URI, accompanied by the authorization code and state if the client sent state.

~~~mermaid
sequenceDiagram
    participant U as User / User Agent
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    U->>C: Start sign-in or connect account
    C->>C: Generate state, PKCE verifier and challenge
    C->>U: Redirect to authorization endpoint
    U->>AS: Authorization request
    AS->>U: Authenticate and show consent when needed
    AS->>U: Redirect to redirect_uri with code and state
    U->>C: Callback containing authorization response
    C->>C: Verify state and transaction
    C->>AS: Exchange code and PKCE verifier at token endpoint
    AS->>C: Access token and possibly ID/refresh token
    C->>API: Call API using access token
~~~

The authorization request travels over the front-channel, typically the browser. Because URL parameters can appear in history, logs, and intermediaries, you must never place a client secret, access token, or refresh token into this request. The authorization code returned via redirect is only a code used to exchange for tokens; the client must handle it as sensitive data and not write it to logs.

The authorization endpoint must be obtained from trusted configuration or metadata discovery of the selected issuer. A client should not accept an arbitrary authorization endpoint from a user-controlled parameter, as doing so could send requests or transaction details to a malicious server.

## 2. The Four Core Parameters

An authorization request using Authorization Code typically includes the following core parameters:

| Parameter | Role | How to Prepare |
|---|---|---|
| response_type | Selects the desired response type | Set to code for the Authorization Code Flow |
| client_id | Identifies the registered client | Use the exact ID issued by the authorization server for the application and environment |
| redirect_uri | Specifies the address to receive the authorization response | Use a registered URI with exact matching |
| scope | Lists requested permissions or claims | Request only needed scopes; for OIDC, openid must be included |

For example, a calendar application that wants the user to sign in with OIDC and grant calendar read access might send:

~~~text
response_type=code
client_id=calendar-web-prod
redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback
scope=openid%20profile%20calendar.read
~~~

The values above are illustrative. Actual domain names, client IDs, and scopes must be registered and governed by the deployed system. In URLs, values containing special characters or spaces must be properly percent-encoded.

The four parameters relate to one another but do not substitute for one another. response_type determines the response format; client_id identifies the application; redirect_uri specifies where to send the result; scope describes the requested permissions or information. A valid request still requires additional transaction-protection controls such as state and PKCE.

## 3. response_type=code: Selecting Authorization Code

response_type tells the authorization server what kind of response the client expects to receive. For the Authorization Code Flow, the value is **code**. If a client sends a response_type that is not registered or not supported by the server, the authorization server must reject the request according to its rules.

Example:

~~~text
response_type=code
~~~

The authorization server returns an authorization code via the redirect URI after the user and policies permit it. The code is short-lived, bound to the client and redirect URI according to the issuance workflow, and single-use only. The client sends the code to the token endpoint to exchange for tokens; the code is not an access token and must not be sent to a resource server as a bearer credential.

The Authorization Code Flow is widely used for web backends, SPAs, and mobile apps. Public clients such as SPAs or mobile apps require PKCE because they cannot protect a client secret in a user-controlled environment. Confidential clients such as backends can authenticate at the token endpoint using their registered method; PKCE should still be used to strengthen authorization code protection.

The Implicit Flow should not be chosen for new applications. Returning access tokens directly in the front-channel increases the risk of token exposure. Authorization Code combined with PKCE is the modern choice for interactive clients.

## 4. client_id: Identifying the Right Application

client_id is the public identifier of a client registration. It tells the authorization server which registration the request comes from so it can look up redirect URIs, grant types, allowed scopes, client authentication methods, and related policies.

client_id is not a password. It may appear in application code, frontend configuration, or authorization URLs. Knowing the client_id is not sufficient to obtain tokens. For confidential clients, the client must also authenticate at the token endpoint via its registered method. For public clients, the server cannot rely on a secret embedded in the app; PKCE and appropriate controls must be used.

A system may have multiple client registrations:

| Client | Type | Environment | Purpose |
|---|---|---|---|
| calendar-web-dev | Confidential | Development | Web backend testing |
| calendar-web-prod | Confidential | Production | End-user access to the live application |
| calendar-spa-prod | Public | Production | Application running in the browser |
| calendar-mobile-prod | Public | Production | Application on mobile devices |

The client must use the client_id corresponding to the proper registration. Do not take a staging ID and send a production redirect URI, or share a single ID across applications with different trust models. Separating registrations helps scope permissions and enables independent revocation during incidents.

client_id is also not a user identifier. The user is identified in OIDC via the subject claim of the ID token after the client verifies the token. Do not use client_id to conclude who is signed in or what business permissions a user holds.

## 5. redirect_uri: Where the Authorization Response Is Received

redirect_uri is the address to which the authorization server redirects the user agent after processing the authorization request. Because the authorization response can contain an authorization code, this URI is a critical part of the trust boundary.

Clients must pre-register valid redirect URIs. When sending a request, redirect_uri must exactly match a registered URI per the authorization server's rules. Avoid wildcards, prefix matching, or building callbacks from user-supplied input. The redirect URI must be an absolute URI and must not contain a fragment. For web callbacks in real deployments, use HTTPS.

Example:

~~~text
https://app.example.com/oidc/callback
~~~

If the registration has the URI above, other values like those below must not be assumed equivalent:

~~~text
https://app.example.com/callback
https://app.example.com/oidc/callback/
https://app.example.com/oidc/callback?next=https://other.example
~~~

Differences in path, trailing slash, or query parameters can cause the URI to fail matching. The client should send the exact configured URI string and avoid altering the URI between initiating the request and exchanging the code at the token endpoint.

OAuth 2.0 allows omitting redirect_uri in certain cases when only one URI is registered, yet modern clients should explicitly send redirect_uri in the authorization request and pass the same value when exchanging the code. The authorization server must validate the received value against the registration and bind the code to the URI used.

### Redirect URIs by Application Type

- **Web backend:** use an HTTPS callback on an organization-controlled domain. The backend receives the code via the callback, verifies state, and then exchanges the code at the token endpoint.
- **SPA:** use a specific callback on the application's origin. CORS origins and redirect URIs are separate configurations; enabling CORS does not replace redirect URI validation.
- **Mobile:** use a redirect URI supported by the platform and authorization server, such as a claimed HTTPS link or a URI scheme associated with the app. Prefer the system browser and PKCE.
- **Service-to-service:** client_credentials generally does not require a redirect URI because there is no user-agent redirect. Do not add a redirect URI just to make a registration look like an interactive client.

An open redirect on the application's domain can weaken redirect protection even when the URI is strictly registered. The callback and any post-callback forwarding points must avoid redirecting to arbitrary destinations.

## 6. scope: Requesting Least-Privilege Permissions

scope is a list of strings representing permissions or groups of information the client wants to be granted. In an OAuth 2.0 authorization request, scopes are represented as space-delimited values; when placed in a URL, spaces must be encoded.

Example:

~~~text
scope=openid%20profile%20calendar.read
~~~

Where:

- **openid** requests an OIDC authentication transaction. This is a mandatory scope for a request to be considered an OIDC Authentication Request.
- **profile** requests the OIDC profile claim set, if supported by the provider and allowed by policy.
- **calendar.read** is an example API-defined scope for reading a calendar.

Scopes are case-sensitive, and the meaning of API scopes is agreed upon between the authorization server and the resource server. You should not assume every provider uses the same scope names or maps scopes to permissions identically. The client must read and handle the actual granted scopes in the token response or via the provider's supported mechanism.

It is important to distinguish:

- **Requested scope:** the scopes the client sends in the authorization request.
- **Granted scope:** the scopes the authorization server issues after applying policies and consent.
- **Effective permission:** the actual permissions the API allows after checking the token, resource, and business rules.

If a client requests calendar.read and calendar.write, but the user only approves read access, the client must handle the read-only state. The resource server must also verify scopes and permissions on the specific calendar; a calendar-read scope does not mean the user is allowed to read every account's calendar.

### Requesting Scopes as Needed

Practical principles:

- Request only scopes needed for the feature the user is currently performing.
- Avoid requesting write, delete, or administrative permissions if the feature only needs read access.
- Clearly explain to the user why the application needs those permissions.
- Never assume that scopes present in the request are guaranteed to be granted.
- Handle cases where the user denies consent or grants only partial permissions.
- Review scopes when features change and revoke permissions that are no longer needed.

Scopes do not replace audience. Scopes describe the type of permission, while audience identifies the resource server or intended token recipient. A token with the calendar.read scope must still be issued for the calendar API with the correct audience; another API should not accept that token merely because the scope name looks plausible.

## 7. Transaction-Protection Parameters: state, PKCE, and nonce

Beyond the four core parameters, an authorization request needs transaction-protection parameters.

### state

state is a value generated by the client to bind the authorization response to the initiated transaction. The client generates an unpredictable state, stores it alongside transaction state, and compares the value received in the callback. If state does not match or the transaction has expired, the client must reject the response.

state helps defend against CSRF and response swapping across transactions. Do not use a static state for all logins. Bind state to the appropriate session or browser context and consume it only once.

### PKCE

PKCE (Proof Key for Code Exchange) binds the authorization code to the client that initiated the transaction. The client generates a random code_verifier, computes code_challenge, and sends the challenge in the authorization request. When exchanging the code, the client sends the original verifier for the authorization server to validate.

Parameter example:

~~~text
code_challenge=BASE64URL_SHA256_CODE_VERIFIER
code_challenge_method=S256
~~~

S256 should be used. The client must keep code_verifier secret throughout the transaction and must not put the verifier in the URL. If the code is intercepted or copied, an attacker without the verifier cannot exchange the code for tokens. PKCE does not replace state; the two mechanisms address different risks.

### nonce in OIDC

nonce is a value generated by the client and sent in an OIDC Authentication Request. The provider includes the corresponding nonce in the ID token. After receiving the token, the client checks the nonce claim after verifying the ID token's signature and claims to bind the token to the initial authentication request, reducing the risk of ID token replay or substitution.

nonce is not a required parameter for pure OAuth authorization requests. It belongs to the OIDC authentication process. The client must store nonce per transaction and reject the ID token if nonce mismatches when a nonce was sent in the request.

## 8. OIDC vs. Pure OAuth Authorization Requests

OAuth 2.0 and OIDC can both use the Authorization Code Flow, yet the request intents differ.

| Aspect | OAuth 2.0 Authorization | OIDC Authentication |
|---|---|---|
| Purpose | Grant access permissions to resources | Authenticate the user and optionally grant access permissions |
| Scope | API scopes or system-defined permissions | Must include openid; may add profile, email, or API scopes |
| Key Outcome | Authorization code then access token | Authorization code then ID token and optionally access/refresh tokens |
| User Identity | Not standardized from access tokens alone | ID token carries identity claims per OIDC |
| nonce | Not a core OAuth parameter | Used to bind the authentication result to the request |

Example of a pure OAuth request to read a calendar:

~~~text
response_type=code
client_id=calendar-api-client
redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
scope=calendar.read
state=RANDOM_TRANSACTION_STATE
code_challenge=CHALLENGE_VALUE
code_challenge_method=S256
~~~

Example of an OIDC request to sign in and read a calendar:

~~~text
response_type=code
client_id=calendar-web-prod
redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback
scope=openid%20profile%20calendar.read
state=RANDOM_TRANSACTION_STATE
nonce=RANDOM_OIDC_NONCE
code_challenge=CHALLENGE_VALUE
code_challenge_method=S256
~~~

The state, nonce, and challenge values in the examples are placeholders only. The client must generate suitable random values for each transaction and store binding metadata securely. With OIDC, the provider can return an ID token in the token response once the code is successfully exchanged.

## 9. Complete Authorization URL Example

Assume the authorization endpoint retrieved from a trusted issuer is:

~~~text
https://identity.example.com/oauth2/authorize
~~~

An illustrative URL might look like:

~~~text
https://identity.example.com/oauth2/authorize?response_type=code&client_id=calendar-web-prod&redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback&scope=openid%20profile%20calendar.read&state=st_7F4k_example&nonce=n_2P9m_example&code_challenge=Z2VuZXJhdGVkLWNoYWxsZW5nZQ&code_challenge_method=S256
~~~

This URL illustrates structure, not a production request to copy and use. State, nonce, and challenge must be generated using a cryptographic random number generator; code_challenge must actually be computed from the corresponding code_verifier. Domain names, client IDs, redirect URIs, and scopes must match the actual configuration.

The browser redirects the user to the authorization endpoint. The authorization server verifies the client and redirect URI, checks grants and scopes, prompts the user to authenticate, and displays consent when required by policy. If the request is invalid, the server returns an error via the authorization response or displays an appropriate error without sending a code to an unverified redirect URI.

## 10. Handling the Authorization Response at the Callback

When the user completes or denies the request, the authorization server redirects the user agent back to the redirect URI. A successful response typically contains code and state; an error response may contain error, error_description, and state.

Example of a successful response:

~~~text
https://app.example.com/oidc/callback?code=AUTHORIZATION_CODE&state=st_7F4k_example
~~~

The client must perform these steps:

1. Look up the pending transaction matching state and verify the received state matches exactly.
2. Check that the transaction has not expired, has not already been processed, and belongs to the same session or context that initiated it.
3. If the response contains error, handle the error and do not attempt to exchange a code.
4. If the response has a code, send the code to the configured token endpoint, accompanied by redirect_uri and code_verifier if using PKCE.
5. For confidential clients, authenticate the client at the token endpoint using its registered method.
6. Process the token response and verify the ID token if the request was OIDC.

Do not reuse an authorization code after it has been successfully exchanged. Do not log the code or full callback URL. The callback should avoid loading unnecessary third-party scripts or content before stripping sensitive data from the URL. After processing, the application can redirect the user to a clean page without code and state.

If the application supports multiple authorization servers, the client must bind the transaction to the expected issuer and verify responses against that issuer to mitigate mix-up risk. Do not let a shared callback dynamically pick a token endpoint based on untrusted query data.

## 11. Optional Parameters and Provider Policies

An authorization request may include optional parameters or extensions. Use them only when the provider supports them and the client clearly understands their effects:

- **response_mode:** specifies how the authorization response is returned, such as query or form_post if supported. Do not arbitrarily select a mode incompatible with the callback.
- **prompt (OIDC):** hints at login interaction behavior, such as requiring re-authentication or suppressing login screens if a suitable session exists. The provider decides according to OIDC rules and policy.
- **login_hint (OIDC):** hints at the login identifier to improve user experience; not proof of authentication.
- **max_age (OIDC):** requests a maximum elapsed time since the last user authentication; the client must check the auth_time claim in the ID token when applicable.
- **acr_values (OIDC):** requests specific authentication assurance levels or contexts if supported by the provider; the client must understand how the provider maps values.
- **resource or audience extensions:** some systems use extension parameters to specify the target resource server. These parameters cannot be assumed identical across all providers.

Do not add parameters merely because you saw them in an online example. The client must confirm which standard a parameter belongs to, whether the provider supports it, what policy requirements apply, and how the response is verified. Optional parameters do not replace response_type, client_id, redirect_uri, scope, state, or PKCE.

## 12. Common Mistakes When Preparing Requests

| Mistake | Consequence | Prevention |
|---|---|---|
| Using an inappropriate response_type | Server rejects the request or client receives an unexpected response | Use code for the Authorization Code Flow |
| Using the wrong client_id | Wrong registration, scopes, or redirect URIs are applied | Select the ID matching the right application and environment |
| Mismatched redirect_uri | Request is rejected or risks misrouting responses if the server is loosely configured | Match registered URIs strictly |
| Using wildcard redirects | Authorization code could be sent to unintended callbacks | Register specific callbacks only |
| Overly broad scopes | User grants excessive permissions, increasing blast radius if tokens leak | Apply least privilege and clear consent |
| Forgetting openid when wanting OIDC login | Request is not a valid OIDC Authentication Request | Include the openid scope |
| Missing or reused state | Increases risk of CSRF and response swapping | Use random, transaction-bound, single-use state |
| Omitting PKCE in public clients | Intercepted authorization codes can be exchanged for tokens | Mandate PKCE S256 for public clients |
| Sending client secret in authorization URL | Secret may leak via browser history and logs | Authenticate confidential clients at the token endpoint |
| Using nonce as state | Fails to properly control both risks | Generate and verify state and nonce independently |
| Not handling granted scopes | Client may invoke functionality not actually authorized | Read the token response and enforce actual granted permissions |

## 13. Checklist Before Redirecting the User Agent to the Authorization Endpoint

Before redirecting the user, the client should confirm:

- [ ] The authorization endpoint belongs to a configured and trusted issuer.
- [ ] response_type is set to code.
- [ ] client_id matches the correct registration, environment, and application type.
- [ ] redirect_uri is an absolute URI, strictly registered, and uses HTTPS for web production.
- [ ] scope includes only necessary permissions; includes openid if OIDC is requested.
- [ ] state is randomly generated, stored per transaction, and verifiable at the callback.
- [ ] Public clients use PKCE S256; code_verifier is kept secret.
- [ ] If using OIDC, nonce is generated, stored, and verified in the ID token.
- [ ] No client secret, access token, or refresh token appears in the authorization URL.
- [ ] The client can handle denied consent, partially granted scopes, callback errors, and expired transactions.
- [ ] Mechanisms exist to prevent replay processing of authorization responses and avoid logging codes.

## 14. Key Takeaways

- An authorization request starts the Authorization Code Flow at the authorization endpoint.
- response_type=code requests an authorization code; the client exchanges the code at the token endpoint to receive tokens.
- client_id identifies the registration, not a secret and not a user identity.
- redirect_uri specifies where to receive the response and must match a registered URI; avoid wildcards and open redirects.
- scope describes requested permissions or claims; requested scope can differ from granted scope and effective permission.
- An OIDC Authentication Request must include the openid scope; nonce binds the ID token to the request.
- state binds the callback to the client-initiated transaction; PKCE binds the authorization code to code_verifier.
- The authorization URL is front-channel; do not place secrets or tokens in the URL.
- The client must verify the callback, handle errors, and exchange the code at the right token endpoint before using tokens.

When preparing an authorization request, simultaneously verify client identity, response destination, required permissions, and transaction-binding data. Proper configuration of these components establishes the foundation for the Authorization Code Flow to operate securely across web, mobile, and user-interactive service applications.
