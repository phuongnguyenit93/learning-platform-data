# Client secret basic and client secret post

## Lesson objectives

After this lesson, learners can distinguish the two shared-secret client authentication methods in OAuth 2.0: `client_secret_basic` and `client_secret_post`; know how to send credentials in the proper format at the token endpoint; understand the security requirements of each method; choose the appropriate method for a confidential client; and securely handle storing, rotating, and revoking client secrets.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content applies at the protocol and general security architecture level, independent of Java, Spring, or any specific framework.

## Client authentication in OAuth 2.0

OAuth 2.0 distinguishes the client from the resource owner. The client is the application requesting access to resources; the authorization server issues tokens after checking the grant, the client, and related conditions. For a **confidential client**, the authorization server may require the client to authenticate itself at the token endpoint using dedicated credentials.

A common approach is client authentication using a shared secret. The authorization server issues a `client_id` to identify the client and a `client_secret` as the secret credential. The client must keep the secret where end users or untrusted applications cannot read it.

Two ways of transmitting the secret are defined by OAuth 2.0:

- `client_secret_basic`: sends `client_id` and `client_secret` in the HTTP Basic `Authorization` header.
- `client_secret_post`: sends `client_id` and `client_secret` in the `application/x-www-form-urlencoded` request body.

Both methods use the same type of credential; the main difference is the location and encoding of the credentials within the HTTP request. This is a method for authenticating the client to the authorization server, not a way to authenticate users and not an access token.

## Confidential clients and public clients

Before choosing a method, you need to determine whether the client can genuinely keep a secret.

| Client type | Characteristics | Can it keep `client_secret` secure? |
|---|---|---|
| Confidential client | Has a controlled execution environment, such as a web backend, server-to-server service, or workload with a protected secret store. | Yes, if stored and operated properly. |
| Public client | Code runs on a device or environment controlled by the user, such as native mobile apps, desktop apps, or browser-only SPAs. | Cannot protect a long-lived shared secret from users or attackers who control the device/browser. |

Do not embed `client_secret` in a mobile app, desktop app, or JavaScript running in the browser and treat it as a secret. Users can extract the secret from binaries, memory, bundles, or network traces. A secret shared across every installation quickly loses confidentiality once a single installation is analyzed.

Public clients typically use the Authorization Code Flow with PKCE and do not authenticate with a shared secret. PKCE protects the authorization code from interception and unauthorized use; it does not turn a public client into a confidential client.

## How does `client_secret_basic` work?

With `client_secret_basic`, the client sends credentials in the header:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTHORIZATION_CODE&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
```

The value after `Basic` is constructed according to the HTTP Basic Authentication rules specified by OAuth 2.0:

1. Encode `client_id` using `application/x-www-form-urlencoded` rules.
2. Encode `client_secret` using the same rules.
3. Join the two encoded values with a single colon `:`.
4. Base64-encode the resulting string.
5. Send the result in the `Authorization: Basic ...` header.

Illustrative example with fictional credentials:

```text
client_id     = billing-service
client_secret = s3cr3t-value

form-encode each value:
  billing-service:s3cr3t-value

Basic credential:
  Base64("billing-service:s3cr3t-value")
```

This example is not a complete Base64 value to copy directly. In implementations, use a reliable HTTP/OAuth library to handle form encoding and the Basic header rather than manually concatenating strings in violation of the rules. If credentials contain special characters such as colons, spaces, or Unicode characters, the step of form-encoding each value before joining is critical.

### Characteristics of Basic

- Credentials are in the `Authorization` header, not in the token request body.
- HTTP Basic is only Base64 encoding, not cryptographic encryption. Anyone who captures the header can recover the credentials.
- Therefore, protecting the request with TLS and avoiding writing this header to logs or traces is mandatory.
- Proxies, API gateways, APM agents, and logging systems must mask or strip the `Authorization` header.

## How does `client_secret_post` work?

With `client_secret_post`, the client sends credentials in the token request body as form URL-encoded parameters:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=billing-service&client_secret=s3cr3t-value&scope=invoices.read
```

In the example, `client_id` and `client_secret` are body parameters alongside the grant parameters. The body must be encoded as `application/x-www-form-urlencoded`; the illustrative values above are simplified for readability.

### Characteristics of Post

- Credentials are in the request body instead of the Basic header.
- The body is also not encrypted merely because it is inside a POST. TLS is still required to protect credentials in transit.
- Web servers, reverse proxies, API gateways, WAFs, or APMs may log request bodies for diagnostics; therefore, `client_secret` must be redacted at every observability layer.
- Do not place the secret in the query string. URLs are easily recorded in access logs, browser history, proxy logs, and monitoring systems.

OAuth 2.0 defines `client_secret_post` to support clients that cannot use HTTP Basic in certain environments. However, if a client can use `client_secret_basic`, Basic should be preferred; `client_secret_post` is not the default choice merely because a body looks more discreet.

## Comparing `client_secret_basic` and `client_secret_post`

| Criterion | `client_secret_basic` | `client_secret_post` |
|---|---|---|
| Credential location | `Authorization` header. | Form URL-encoded body. |
| Format | HTTP Basic with Base64 after form-encoding each credential. | `client_id` and `client_secret` parameters in the body. |
| Content-Type | Token requests typically use `application/x-www-form-urlencoded` for grant parameters. | `application/x-www-form-urlencoded` for both grant and client credentials. |
| TLS | Mandatory to protect credentials. | Mandatory to protect credentials. |
| Log exposure risk | Header can be logged at proxies/APMs. | Body can be logged at web servers/APMs. |
| Common choice | Preferred method when using shared secrets. | Used when there is a specific compatibility reason and the authorization server supports it. |

Neither method is safe if the secret is stored in source code, sent over unencrypted HTTP, written to logs, or shared in an uncontrolled environment. The header-versus-body difference does not change the requirements for protecting credentials.

## Proper usage at the token endpoint

Client authentication via `client_secret_basic` or `client_secret_post` is usually performed at the token endpoint when a client exchanges an authorization code, uses a refresh token, or requests a token via the client credentials grant.

Client credentials grant example with Basic:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
```

Authorization code grant example with Post:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=ONE_TIME_CODE&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&client_id=portal-backend&client_secret=EXAMPLE_SECRET
```

These requests only illustrate credential placement. Clients must follow the authentication method registered with the authorization server. If a client authenticates using Basic, it must not simultaneously send `client_secret` in the body. Do not send the same credential using multiple methods in one request, because the server may reject the request or interpret it inconsistently.

Client authentication does not replace other token endpoint checks:

- The authorization code must belong to the right client, remain valid, and be unused.
- `redirect_uri` must match the URI bound in the authorization request according to OAuth rules.
- With PKCE, the client sends the corresponding `code_verifier`.
- The refresh token must belong to an authorized client/grant.
- The grant type, scope, and resource must be permitted by the authorization server.

## Never send client secrets at the authorization endpoint

The authorization endpoint is typically invoked via the user's browser. Do not put `client_secret` in the query string, fragment, form, or any parameter of an authorization request. Browsers, history, extensions, proxies, and `Referer` headers can leak this information.

In the Authorization Code Flow, the confidential client authenticates with the authorization server at the token endpoint when exchanging the code. The browser only carries the necessary authorization request/response parameters; the shared secret remains in the client's server environment.

## Managing client secrets securely

A shared secret is a long-lived or semi-long-lived credential of the client. If compromised, an attacker can impersonate the client at the token endpoint within the client's granted permissions. Key measures:

### Storage

- Store secrets in a secret manager or access-controlled secret vault.
- Never commit secrets into Git, public configuration files, container images, deployment scripts, or documentation.
- Restrict secret read access under the principle of least privilege; only workloads that need it should have access.
- Separate secrets across development, staging, and production environments; do not share a single secret across applications or environments.
- Prefer issuing dedicated secrets per client instance/workload when the architecture permits.

### Transmission and observability

- Call the token endpoint only over TLS with server certificate verification.
- Mask the `Authorization` header if using Basic.
- Mask the `client_secret` field in the body if using Post.
- Do not log full token endpoint requests or responses.
- Do not include secrets in exceptions, metric labels, trace attributes, or support tickets.
- Control redirects and do not forward credentials to other hosts.

### Rotation and revocation

- Maintain a rotation schedule or process aligned with risk policy.
- During rotation, create a new secret, update the workload, verify operation, and then revoke the old secret under a controlled process.
- If secret compromise is suspected, revoke it immediately and issue a new credential; review logs to determine the scope of impact.
- You may support a transition period with two active secrets if the authorization server permits it, but enforce a clear end deadline.
- Track usage, client, environment, and credential change timestamps without logging secret values.

## Handling client authentication errors

If the authorization server cannot authenticate the client, the token endpoint may return an OAuth error such as `invalid_client`. Depending on the protocol and server implementation, the response may use HTTP 400 or 401. Clients should not rely on a single status code to determine the root cause.

Common causes:

- Incorrect `client_id` or `client_secret`.
- The secret has expired, been revoked, or has not been activated yet.
- The client sends Basic while the server is registered for Post, or vice versa.
- Incorrect form encoding, especially with special characters.
- Sending credentials in both the header and the body.
- The client is calling the wrong token endpoint or wrong environment.
- A proxy strips the `Authorization` header or alters the body.
- Clock, TLS, or client/server trust configuration issues.

Troubleshooting workflow:

1. Verify `client_id`, the registered authentication method, and the correct environment endpoint.
2. Verify the secret is retrieved from the right secret manager/version without printing the secret value to the console.
3. Check that the request is properly formatted and uses only one authentication method.
4. Check whether proxies/gateways forward headers or bodies as configured.
5. Check credential status at the authorization server and the most recent rotation.
6. Log the error code, client reference, and correlation ID safely; do not log the secret or Basic header.

Do not repeatedly try multiple secrets or brute-force credentials to "find" the right configuration. After an abnormal number of failures, apply rate limiting and operational alerting.

## Selection examples by application type

| Application | Appropriate choice | Reason |
|---|---|---|
| Employee portal backend | `client_secret_basic` if using shared secrets and supported by the provider. | The backend can store the secret in a secret manager; Basic is the standard choice. |
| Invoice processing service calling the token endpoint | `client_secret_basic` or a stronger client authentication method per policy. | Server workloads can manage credentials. |
| Legacy integration that only supports sending credentials in the form body | `client_secret_post` if registered and permitted by the authorization server. | Protocol compatibility; requires masking the body in logs. |
| Native mobile app | Do not embed `client_secret_basic` or `client_secret_post`. | The app is a public client and cannot protect a shared secret. Use Authorization Code Flow with PKCE. |
| Browser-only SPA | Do not embed a client secret in JavaScript or bundles. | Code and runtime are controlled by the user; use PKCE and mechanisms suited for public clients. |

For workloads with high security requirements or a need for authentication not based on shared secrets, consider methods such as `private_key_jwt` or mutual TLS if the authorization server supports them. These methods have different key and operational models and are not variants of `client_secret_basic`/`post`.

## Implementation checklist

- Has the client been classified as confidential or public?
- Does the client truly control where the secret is stored?
- Has the authorization server registered the right `token_endpoint_auth_method`?
- Does the request use exactly one client authentication method?
- With Basic, is each credential form-encoded before joining and Base64-encoding?
- With Post, is the body `application/x-www-form-urlencoded` and is the secret encoded properly?
- Is the token endpoint called over HTTPS with certificate verification?
- Is the secret stored in a secret manager with least-privilege permissions and separated by environment?
- Are headers/bodies masked in logs, traces, APMs, and proxies?
- Are processes in place for rotation, revocation, and handling leaked secrets?
- Do mobile apps/SPAs avoid embedding shared secrets?
- Are code, redirect URI, PKCE, grant type, and scope checks still enforced independently of client authentication?

## Self-check

1. How do `client_secret_basic` and `client_secret_post` differ in where credentials are transmitted?
2. Why does Base64 in the Basic header not mean the credentials are cryptographically encrypted?
3. Why does OAuth 2.0 require individually form-encoding `client_id` and `client_secret` before constructing the Basic credential?
4. When should `client_secret_post` be used and why is Basic usually preferred?
5. Why can public clients such as mobile apps or SPAs not protect a shared secret?
6. How does client authentication at the token endpoint differ from user authentication via OIDC?
7. Why must a secret not be sent simultaneously in the Basic header and the body?
8. Describe the rotation and revocation workflow when a credential compromise is suspected.

When configuring shared-secret client authentication, determine whether the client can keep a secret, register the right method with the authorization server, send credentials properly formatted at the token endpoint over TLS, and protect the secret from source code, logs, proxies, and observability systems. `client_secret_basic` is the standard choice; use `client_secret_post` only when there is an explicit compatibility requirement, and never use shared secrets for public clients.
