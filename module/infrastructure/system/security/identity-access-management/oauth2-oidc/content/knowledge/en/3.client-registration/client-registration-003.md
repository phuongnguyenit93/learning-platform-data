# Client ID Differs from Client Secret

## Lesson Objectives

After this lesson, learners can explain the roles of `client_id` and `client_secret` in OAuth 2.0/OpenID Connect (OIDC), distinguish a client identifier from client authentication credentials, identify public clients and confidential clients, choose an appropriate authentication method when registering an application, and properly protect or rotate client secrets.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps learners distinguish OAuth 2.0 for authorization from OIDC for authentication, and explores authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, as well as defenses for web, mobile, and service applications. The concepts in this lesson apply at the general protocol and security architecture level, independent of programming language or framework.

## Two Values with Different Purposes

When registering an application with an authorization server or OpenID Provider (OP), the application typically receives a client identifier and may also receive client authentication credentials. Two common values are:

- **Client ID (`client_id`):** an identifier name used by the authorization server to recognize the registered application. This value typically appears in authorization requests and can be seen in the browser or in application configuration.
- **Client secret (`client_secret`):** a secret used to authenticate the client in cases where the client is capable of keeping secrets. Anyone who obtains the secret can impersonate the client in transactions where the authorization server accepts that secret.

You can think of `client_id` like an account username saying “which application I am,” while `client_secret` is like an authentication credential proving the client controls the issued secret. Knowing the identifier name does not prove the sender is a legitimate application. Client ID is not a password, does not need to be kept secret, and does not by itself grant access to resources.

| Attribute | Client ID | Client secret |
|---|---|---|
| Role | Identifies the registered client. | Authenticates the client when the registration method requires it. |
| Can it be public? | Usually yes. | No; must be kept secret. |
| Where does it appear? | Typically in authorization requests and client metadata. | Typically sent in client authentication communications to the token endpoint or other endpoints requiring authentication. |
| Who can use it? | Can be known by users and components observing the request. | Only trusted components permitted to manage secrets of a confidential client. |
| If exposed | An attacker knows the application identifier, though this value alone is usually insufficient to prove control of the client. | An attacker can impersonate the client wherever the server accepts that secret; must be assessed and handled as a credential exposure incident. |

Example of an authorization request that may contain `client_id`:

```http
GET /authorize?response_type=code
    &client_id=calendar-web-client
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
    &scope=openid%20profile%20calendar.read
    &state=RANDOM_STATE
    &code_challenge=PKCE_CHALLENGE
    &code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

This is an illustrative request: `client_id` tells the authorization server which client configuration is being used. Never put `client_secret` in URLs or authorization requests passing through the browser.

## Why Can't Client ID Be Used Instead of Client Secret?

Client ID is typically distributed to many places: SPA JavaScript code, mobile apps, redirect URLs, public configurations, or request logs. If an authorization server treated Client ID as a secret, anyone observing a sign-in request could obtain that identifier. Therefore, Client ID only identifies the client; it does not prove the sender has the right to control the client.

Client secret is an authentication credential. When a confidential client sends a request to the token endpoint, the authorization server can require the client to prove its identity using the secret or a stronger registered method. This check helps distinguish a legitimate backend from a party that only knows `client_id`.

However, a client secret is not a protection mechanism for every OAuth flow. It is only appropriate if the client has a trusted environment to store secrets. If a secret is placed inside an application that users can download or analyze, the secret can eventually be extracted.

## Public Clients and Confidential Clients

OAuth 2.0 distinguishes clients based on their ability to keep authentication credentials secret in the deployment environment:

### Confidential Client

A confidential client has a server-side environment or controlled environment sufficient to keep client authentication credentials out of reach of end users. Common examples are web applications with a backend or services running in infrastructure managed by the organization.

A confidential client can be issued a `client_id` and `client_secret`. The backend stores the secret in a secret manager or suitable secret vault, then uses it when authenticating with the token endpoint according to the registered method. The mere fact that a secret resides in a configuration file on a server does not automatically make the client secure; file read permissions, server access rights, deployment pipelines, logs, and backups must all be controlled.

### Public Client

A public client runs in an environment where the application cannot keep long-term secrets from users or parties with control over the device. Examples:

- Single-Page Applications (SPAs), where JavaScript code is downloaded to the browser.
- Mobile applications installed on user devices.
- Desktop applications distributed to many personal computers.

A public client has a `client_id` to identify the application, but cannot rely on a `client_secret` embedded in code or installation packages. Users can inspect JavaScript bundles, unpack application archives, analyze binaries, monitor memory, or extract configurations. Obfuscation, encrypting the secret inside the app, or renaming variables does not turn a distributable secret into a secure secret.

Public clients should use the Authorization Code Flow with PKCE. PKCE protects the authorization code by binding the code exchange to a `code_verifier` generated by the client at the start of the flow. PKCE does not turn a public client into a confidential client and does not replace all other protections, but it reduces the risk of an authorization code being stolen and exchanged for tokens.

| Client type | Examples | Can keep client secret? | Appropriate approach |
|---|---|---|---|
| Confidential | Web with backend, service operated by organization | Yes, if infrastructure and storage procedures are protected. | Authenticate client per registered method; use Authorization Code Flow with PKCE when appropriate. |
| Public | SPA, mobile app, desktop app distributed to users | Cannot keep a static secret safely. | Use Authorization Code Flow with PKCE; do not embed secrets in the application. |

## What Information Does Client Registration Store?

Client registration creates a configuration relationship between the application and the authorization server/OP. Besides `client_id` and authentication credentials if applicable, the configuration typically includes:

- **Client type:** public or confidential, reflecting the runtime environment's ability to keep secrets.
- **Redirect URI:** callback addresses permitted to receive responses from the authorization server. The server must match according to registration rules, not accept arbitrary URLs sent by the client or user.
- **Allowed grant types / response types:** flows and response types the client is permitted to use.
- **Authentication method:** how a confidential client authenticates with the token endpoint, such as `client_secret_basic`, `private_key_jwt`, or mutual TLS (mTLS), depending on server capabilities.
- **Allowed scopes and resource/audience:** permission scopes and resources the client can request per provider policy.
- **Display information:** application name, logo, website, contact details, and description used in consent or administrative interfaces.

Registration can be performed manually through the provider's admin portal or via Dynamic Client Registration if supported and permitted by the server. Either way, register only the redirect URIs, grant types, scopes, and authentication methods actually needed. Client configuration is part of the security boundary: wrong redirect URIs or allowing too many flows can create attack opportunities.

## Where Is Client Secret Used?

For confidential clients using a shared secret, the client typically authenticates at the token endpoint when exchanging an authorization code or executing a grant requiring client authentication. A common method is `client_secret_basic`, in which the client sends credentials using HTTP Basic Authentication over HTTPS:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTHORIZATION_CODE&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&code_verifier=PKCE_VERIFIER
```

The values in the example are placeholders only. In `client_secret_basic`, the credential part is formed from Client ID and Client Secret according to HTTP Basic rules. Base64 is only a representation encoding, not security encryption; HTTPS remains mandatory to protect data in transit. Some providers support `client_secret_post`, sending credentials in the request body, though the client must follow the registered method and the provider's security guidance.

Other client authentication options may be better suited for systems with high security requirements:

- **`private_key_jwt`:** the client signs a JWT with its private key and sends the assertion to prove control of the key. The authorization server verifies using the registered public key.
- **Mutual TLS (mTLS):** the client proves identity with a digital certificate during TLS connection establishment; it can be used for client authentication and/or binding tokens to the certificate depending on configuration.

These methods still require key and certificate management, expiration, rotation, and revocation. They do not eliminate the need to protect client credentials.

## Client ID and Client Secret Across Flows

| Scenario | Client ID | Client secret or other authentication method |
|---|---|---|
| Authorization Code Flow via browser | Present in the authorization request so the server identifies the client. | Not sent via the browser. Confidential clients authenticate when exchanging the code at the token endpoint; public clients use PKCE and have no secret. |
| Refreshing an access token | Client ID identifies the client per protocol and endpoint configuration. | Confidential clients may need to authenticate again. Public clients cannot prove identity with an embedded secret. |
| Client Credentials Grant | Client ID identifies the application/service requesting the token. | Client must authenticate using a server-supported method; this grant is intended for confidential clients. |
| Calling a resource API | The API checks the access token and permissions; client ID does not by itself grant API access. | Client secret is generally not sent to resource APIs. APIs verify the access token according to their policies. |

In the Client Credentials Grant, the client requests a token for the application or service itself, not representing an interactive user. For example, a reporting service needs to call an internal API to retrieve metrics under workload permissions. Client ID identifies the service; client secret or key/certificate is used to authenticate the service with the authorization server. This grant should not be used to replace user login flows.

## Protecting Client Secret Throughout the Application Lifecycle

Client secrets must be managed like service passwords or privileged access keys. Key practices include:

1. **Generate strong secrets.** Use high-entropy random values generated by the provider or secret management system. Do not pick predictable secrets, share user passwords, or reuse secrets across environments.
2. **Store in an appropriate secret vault.** Use a secret manager, vault, or platform secret protection mechanism. Restrict read permissions under least privilege and log access activity. Do not commit secrets to Git, and do not embed them in source code, images/containers, frontend bundles, or mobile installation packages.
3. **Transmit over secure channels.** Send secrets only to the correct authorization server endpoint over HTTPS. Do not place secrets in URLs, query strings, error messages, traces, or logs. Avoid sending secrets via chat channels or unprotected documents.
4. **Separate environments.** Use separate client registrations and secrets for development, staging, and production. If a test environment is compromised, an attacker cannot use the same secret to impersonate the production client.
5. **Rotate on schedule.** Generate a new secret, deploy configuration so the client uses the new secret, verify operation, and then revoke the old secret. If the provider allows only one active secret at a time, coordinate the cutover window to avoid disruption.
6. **Revoke on incident.** When a secret is leaked or shows signs of unauthorized use, revoke or replace it immediately per incident procedures, review related tokens and grants, check logs, restrict access, and assess the scope of impact.
7. **Monitor without logging secret values.** Log which client failed authentication, timestamp, and access source per policy; never log the secret or the entire Authorization header.

Changing the client secret does not necessarily revoke all previously issued access tokens automatically. Behavior depends on the authorization server and how tokens are verified. If token theft is suspected, separately evaluate revoking tokens, refresh tokens, grants, and application sessions.

## Examples: A Calendar App and a Background Service

### Calendar App with Backend

A web calendar app with a backend registers with an identity provider. The provider issues `client_id=calendar-web` and a client secret. The user's browser only receives the sign-in URL containing `client_id`; the secret is stored in a backend secret vault. After the user signs in and consents, the backend receives the authorization code at the callback, exchanges the code at the token endpoint using the PKCE verifier and the registered client authentication method. The backend holds the tokens and uses the access token to call the calendar API.

If someone inspects the HTML code or sign-in URL, they can see `calendar-web`, but cannot deduce the secret from it. If the secret appears in JavaScript sent down to the browser, the design has exposed authentication credentials and must be handled as an incident.

### Mobile Application

A mobile application also registers a `client_id`, but it is a public client. Application code is distributed to user devices, so a shared secret cannot be kept securely. The app uses Authorization Code Flow with PKCE via the system browser. The authorization server identifies the app by Client ID and verifies PKCE when the app exchanges the code.

### Background Service

A data aggregation service running in organizational infrastructure needs to call a reporting API without a direct user. The service is registered as a confidential client and uses the Client Credentials Grant. Client ID identifies the service; the secret or private key is protected in infrastructure. The access token is restricted in audience and scope to the reporting API. When the service no longer needs access, the organization revokes the credentials or permissions granted to the client via provider-supported mechanisms.

## Common Misconceptions

**“Client ID is secret because it is in the OAuth configuration.”** Incorrect. Client ID is an identifier and frequently appears publicly in authorization requests. It must be protected from unauthorized configuration changes, but should not be treated like a password.

**“Having Client ID and Client Secret grants the app permission to access all APIs.”** Incorrect. Client authentication only proves the client according to the registration method. The authorization server still applies grants, scopes, audiences, consent, and authorization policies; resource servers must still verify access tokens.

**“Client secrets can be embedded in SPAs or mobile apps if obfuscated.”** Incorrect. Users who control the device or downloaded code can extract the secret. These apps are public clients and should use PKCE.

**“Client secret and access token are the same kind of secret.”** Incorrect. Client secret authenticates a confidential client with the authorization server. An access token represents resource access rights and is sent to the resource server. Each has its own purpose, usage location, and lifecycle.

**“Changing the client secret immediately invalidates all old tokens.”** This cannot be assumed by default. Tokens may be verified independently of the client secret; token/grant revocation mechanisms and session management must be used according to system capabilities.

## Self-Check

1. Why can Client ID appear in the authorize URL while Client Secret must not be sent through the browser?
2. Can an SPA keep a client secret secure? Which step in the Authorization Code flow does PKCE protect?
3. What condition makes an application qualify as a confidential client?
4. Where is the client secret used when a confidential client exchanges an authorization code?
5. Why does successful client authentication not mean the client is allowed to call every API?
6. When client secret exposure is suspected, what needs to be addressed besides rotating the secret?

When designing an OAuth/OIDC registration, first determine where the code runs and who can access that environment. Then select the appropriate client type, authentication method, and flow; verify redirect URIs, scopes, and audiences; and finally determine how credentials are stored, rotated, and revoked. Clearly distinguishing identifiers from secrets helps avoid a common mistake: trying to protect a public value while leaking actual authentication credentials.
