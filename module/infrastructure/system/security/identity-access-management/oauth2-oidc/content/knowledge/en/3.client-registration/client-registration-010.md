# Limitations of Embedding Client Secrets in User-Distributed Applications

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Clients and Registration** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication; explore authorization codes, PKCE, scopes, access tokens and ID tokens; verify tokens, manage sessions, consent, refresh and revocation; and defend against attacks in web, mobile, and service applications.

This is protocol-level security knowledge applicable across many platforms. The lesson is not tied specifically to Java, Spring, or Spring Security.

When registering an OAuth client, the authorization server can issue a `client_id` and, for certain client types, an additional `client_secret`. These two values have different roles. `client_id` identifies the application in OAuth requests and is generally treated as public information. `client_secret` is an authentication credential used to prove the client to the token endpoint or within a registered client authentication method. A secret is only effective if the recipient party can keep it out of reach of unauthorized individuals.

For applications distributed directly to users such as SPAs, mobile apps, or desktop apps, code and resources must run on the user's device. The user controls the device and can inspect the installation package, memory, configuration, or runtime behavior. Therefore, a shared secret value embedded inside the application cannot be reliably kept secret. Under the OAuth model, such applications are **public clients**.

After this lesson, learners can:

- Distinguish public clients from confidential clients based on confidentiality capability, not merely platform names.
- Explain how a client secret in a distributed application can be extracted and why obfuscation does not solve the underlying problem.
- Assess the impact of an exposed secret based on grants, client permissions, and authorization server configuration.
- Choose appropriate registrations and flows such as Authorization Code + PKCE, Backend-for-Frontend (BFF), or workload identity.

## What Does Client Secret Do?

An OAuth client is an application requesting access to resources. When registering a client, the authorization provider (authorization server) creates a configuration record to know which application is allowed to use which endpoints, redirect URIs, grant types, scopes, and authentication methods.

A registration record may contain:

| Attribute | Purpose |
|---|---|
| `client_id` | Identifies the client in authorization and token requests. This value frequently appears in redirect URLs or app configs and is therefore not a secret. |
| `client_secret` | Secret used in the client authentication method at the token endpoint, if the client is registered as a confidential client and that method requires a secret. |
| Redirect URI | Callback address to which the authorization server is allowed to return the browser after processing a request. |
| Grant types | Grant flow types the client is permitted to use, such as Authorization Code or Client Credentials. |
| Allowed scopes/permissions | Limits the scope the client can request per provider policy. |
| Token endpoint authentication method | How the client proves identity at the token endpoint, such as `client_secret_basic`, `client_secret_post`, `private_key_jwt`, mTLS, or `none` depending on client type and provider support. |

Client secret is not a user's password, not an access token, and not an ID token signing key. It is the credential of the client itself. A client having a secret does not automatically prove a user has logged in or consented to a specific permission.

For example, a confidential client can send a request to the token endpoint using HTTP Basic:

```http
POST /token HTTP/1.1
Host: identity.example
Authorization: Basic {base64(client_id:client_secret)}
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code={authorization_code}&
redirect_uri=https%3A%2F%2Fapp.example%2Fcallback
```

The example illustrates only the `client_secret_basic` method. Not every client must or is allowed to use this approach. The client must use the exact registered method supported by the provider. Base64 is not security encryption; the secret remains data requiring protection.

## Public Clients and Confidential Clients

The key distinction is whether the client can reliably keep credentials secret.

| Client type | Characteristics | Common examples | Can it rely on a shared client secret? |
|---|---|---|---|
| Confidential client | Has an execution environment controlled by the organization, able to keep credentials server-side or in protected infrastructure. | Web app with backend; backend service calling token endpoint. | Yes, if the secret is stored and operated properly; stronger authentication methods such as `private_key_jwt` or mTLS can also be used. |
| Public client | Code runs in a user-controlled environment; embedded credentials can be read or reused. | SPA running in browser; native app on mobile; desktop app distributed to users. | No. A shared secret embedded in a distribution cannot be considered secret. |

Classification is based on credential protection capability, not merely on whether an app has a UI or is installed on a server. A web application with a dedicated backend typically has its backend as the confidential client; the JavaScript sent to the browser remains a public environment. An internal desktop application does not automatically become a confidential client just because only a group of employees uses it.

`client_id` can be placed in a public client application. It helps the provider identify the client registration, but is not proof of authentication. Public clients are typically registered with token endpoint authentication method `none`, and then use appropriate measures like PKCE to protect the Authorization Code flow.

## Why Can Embedded Secrets Be Extracted?

Distributed applications must contain enough code and configuration to function. If the same `client_secret` is packaged in every installation, anyone holding an installation can attempt to retrieve that value. They do not need to cross a server boundary; they merely analyze assets already delivered to their device.

Common exposure paths:

- **SPA:** secrets may appear in built JavaScript, bundles, source maps, config files, build-time substituted variables, or requests sent by the browser. Any user who downloads the code can save and inspect it.
- **Mobile:** secrets may appear in the app package, resources, config files, constants inside binaries, or memory while running. Package inspection, reverse engineering, and instrumentation tools aid extraction.
- **Desktop:** secrets may reside in executables, libraries, config files, or process memory. Packaging, compression, or code obfuscation does not remove the ability to observe the value when the app needs to use it.
- **Compromised or controlled devices:** users with admin rights, rooted/jailbroken devices, or malware can inspect files, memory, logs, or network calls.
- **Source repositories and release workflows:** secrets can inadvertently enter repositories, build artifacts, CI/CD logs, crash reports, or installer distribution systems.

Even if the application does not display the secret in the UI, it still must read or use the secret to send requests. Attackers can observe usage sites, hook runtime behavior, or extract values from artifacts. A single extraction of a shared secret can impact every installation containing that value.

```mermaid
flowchart TD
    S[Shared client secret] --> B[Packaged into application]
    B --> D[Distributed to many users]
    D --> E[User or attacker inspects install package]
    D --> R[App runs on device]
    R --> M[Observe memory, files, or requests]
    E --> X[Extract secret]
    M --> X
    X --> A[Use secret to impersonate client per provider config]
```

Obfuscating code, encrypting strings, or putting the secret in another config file only changes the difficulty of extraction. If the app must decrypt or read the secret on the device itself, whoever controls the device can still find ways to retrieve the value or observe it when used. These techniques must not be treated as ways to turn a public client into a confidential client.

## Consequences When Client Secret Is Exposed

When a secret is exposed, others can try using that credential to authenticate as the client at the token endpoint or in protocols accepted by the provider. The extent of impact depends on client configuration and authorization server policies, such as:

- Whether the client is permitted to use the Client Credentials grant; if so, an exposed secret can let an attacker obtain access tokens representing the client itself within granted permissions.
- Whether the token endpoint requires the secret for exchanging authorization codes or refresh tokens; an attacker can spoof client authentication if they also hold or obtain other required data.
- Which scopes, audiences, grant types, and permissions the client holds; broader permissions mean larger potential consequences.
- Whether the provider binds tokens to senders, restricts call sources, detects anomalies, or revokes credentials rapidly.

Do not assume that an exposed client secret alone is always enough to log in as an arbitrary user or steal every token. With the Authorization Code flow, an attacker usually still needs a valid authorization code and must satisfy constraints like redirect URI and PKCE if enforced. With refresh tokens, usability depends on whether the token is bound to a specific client and authentication method. However, if the provider trusts the embedded secret as proof of client authentication, that secret has lost its security value and must be handled as a compromised credential.

A single secret shared across millions of installations creates a wide blast radius: you cannot revoke only the analyzed installation if all share the same value. Changing the secret may also require re-releasing the app or maintaining a transition period while old versions remain installed.

## Approaches That Do Not Solve the Problem

| Approach | Why it is insufficient |
|---|---|
| Renaming variables or putting the secret in another config file | The value is still distributed to devices and can be found in artifacts or at runtime. |
| Obfuscation, minification, or string encryption | Only increases analysis effort; the app still has to recover and use the secret. |
| Putting the secret in build-time env vars for an SPA | For SPAs, the value is typically baked into the final bundle or observable from the browser; build env vars do not create a client-side secret zone. |
| Using a different secret per app version but embedding it in every install | Each secret can still be extracted. Attackers can target popular versions or older versions not yet retired. |
| Relying solely on CORS limits or User-Agent checks | CORS does not authenticate clients at the token endpoint; client-sent User-Agents can be spoofed. |
| Using a longer or harder-to-guess client secret | Length helps resist guessing, but does not prevent someone with the install package from reading the embedded value. |
| Asking users not to inspect the application | Not an enforceable technical boundary; users control their devices and installations. |

These measures may be useful for other purposes, but they do not make a shared credential inside a public client secret.

## Appropriate Designs by Application Type

### SPA Running in the Browser

An SPA is a public client because JavaScript and configuration are downloaded to the user's machine. Do not embed a client secret in bundles, `.env` files built into the app, or runtime variables readable from the browser.

If the SPA executes OIDC/OAuth directly, register it as a public client and use Authorization Code + PKCE with `S256`. `client_id` is sent in the authorization request; when exchanging the code, the SPA sends `code_verifier` to the token endpoint per public client configuration. PKCE is not a client secret and does not prove the SPA is a confidential client. It protects the authorization code from being exchanged by another party lacking the verifier.

For applications needing to reduce token exposure in the browser, the **Backend-for-Frontend (BFF)** pattern can be used. The browser communicates with the application's own backend via session cookies; the backend holds client credentials and tokens, executes the code exchange, and calls APIs on behalf of the authenticated session. In that case, the backend is a confidential client. The BFF must protect cookies, CSRF, session fixation, and proxy endpoints; moving tokens to the backend does not automatically eliminate other web risks.

### Mobile / Native Applications

Native applications distributed via app stores or private installers remain public clients. Do not embed shared client secrets, even if binaries are signed or obfuscated.

The standard flow is Authorization Code + PKCE via the system browser or an external user-agent outside the app. Redirect URIs must be registered and bound to the app using platform-supported mechanisms, such as Universal Links/App Links or carefully configured custom URI schemes. The app retains `code_verifier` for the transaction duration and verifies responses using a trusted OIDC library. Do not use embedded WebViews to collect provider passwords.

Per-installation credentials or private keys, if present, must be designed under a separate model. Storing keys in secure hardware or OS keystores can improve extraction resistance and support proof-of-possession, but does not turn a shared secret embedded in every install into a secret. Device attestation also does not replace PKCE or token verification; use it only when the provider and system have clear protocols and policies for it.

### Desktop Applications

Desktop applications installed on user machines are also public clients. Binaries, libraries, config files, and process memory reside in an environment users can inspect. Do not embed shared client secrets.

For user sign-in, desktop apps can use Authorization Code + PKCE and launch the system browser. Redirects can use loopback URIs or redirect URI mechanisms supported by the platform/provider; register and verify exact URIs, limit pending transactions, and validate state. If the application needs to access APIs with organizational privileges without a user, design a managed backend or workload identity instead of putting service credentials inside the installer.

### Web Apps with Backends and Service-to-Service

A backend running in organization-controlled infrastructure can be a confidential client. Secrets must be stored in a secret manager or protected credential vault, provisioned only to required workloads, read-restricted, and never written to logs or repositories. Rotation, revocation, access monitoring, and separation across development, staging, and production environments are required.

For confidential clients, consider client authentication methods such as `private_key_jwt` or mutual TLS (mTLS) if supported by the provider. These methods also require protecting private keys and certificate lifecycles; they do not remove credential management requirements.

For service-to-service calls without an end user, the Client Credentials grant is typically appropriate. Each workload should have its own identity and credential, minimal audience and scopes, and managed provisioning/revocation mechanisms. Avoid using a shared secret embedded in container images or publicly downloadable artifacts. Prefer workload identity or short-lived credential issuance from the deployment environment when supported by infrastructure.

## Authorization Code + PKCE for Public Clients

PKCE (Proof Key for Code Exchange) adds a binding to the Authorization Code flow. The client generates a random `code_verifier` for each transaction, computes `code_challenge`, and sends the challenge to the authorization endpoint. When exchanging the authorization code, the client sends the verifier. The provider recomputes the challenge and accepts only if the two values match.

```mermaid
sequenceDiagram
    participant App as Public client
    participant Browser as System browser
    participant AS as Authorization server
    App->>App: Generate random code_verifier
    App->>App: Compute code_challenge = BASE64URL(SHA256(verifier))
    App->>Browser: Open authorization request + challenge + state
    Browser->>AS: Authorization request
    AS->>Browser: Sign in / consent
    AS->>Browser: Redirect with authorization code
    Browser->>App: Deliver code to redirect URI
    App->>App: Verify state
    App->>AS: Token request: code + code_verifier
    AS->>AS: Recompute challenge and compare
    AS->>App: Token response if valid
```

For example, an authorization request might contain:

```text
response_type=code
client_id=public-app-456
redirect_uri={registered_redirect_uri}
scope=openid profile
state={random_state}
nonce={random_nonce}
code_challenge={BASE64URL(SHA256(code_verifier))}
code_challenge_method=S256
```

When exchanging the code, the public client sends `grant_type=authorization_code`, `code`, `redirect_uri`, `client_id` if required by the provider, and `code_verifier`. It does not send a client secret embedded in the application. The provider validates the code, redirect URI, client, and PKCE challenge before returning tokens.

PKCE addresses the risk of an authorization code being intercepted or captured by a party lacking the verifier. PKCE does not encrypt access tokens, does not replace TLS, does not replace `state` or `nonce`, and does not protect tokens after they are extracted from the device. The application still needs to protect its tokens, sessions, and endpoints.

## Secure Client Registration

When creating a client registration, select the client type and configuration matching how the application actually runs:

1. **Choose the right client type.** SPAs, mobile, and desktop apps distributed to users are public clients. Backends controlled by the organization can be confidential clients.
2. **Declare specific redirect URIs.** Register exact allowed callbacks; avoid broad wildcards or open redirects. Each environment should have separate configuration to prevent accidentally using production callbacks in test environments.
3. **Restrict grant types.** Enable only grants the app actually needs. Never enable Client Credentials for a public client just to utilize an embedded secret.
4. **Choose an appropriate token endpoint authentication method.** Public clients use `none` per provider configuration and PKCE for Authorization Code. Confidential clients use a supported method with credentials stored server-side.
5. **Limit scopes and audiences.** Grant least privilege required, distinguishing OIDC scopes like `openid`, `profile`, `email` from API scopes like `orders.read`.
6. **Manage credentials.** Create separate secrets or keys per confidential client and per environment; set lifetimes, rotate, revoke, and monitor usage.
7. **Review lifecycle.** When an application is retired, delete or disable its registration and revoke associated credentials and tokens per provider capabilities.

An abbreviated registration metadata example for an SPA might be represented as follows:

```json
{
  "client_name": "Project Dashboard SPA",
  "application_type": "web",
  "redirect_uris": [
    "https://app.example/callback"
  ],
  "grant_types": [
    "authorization_code"
  ],
  "response_types": [
    "code"
  ],
  "token_endpoint_auth_method": "none"
}
```

This is a conceptual example; accepted metadata and values depend on the provider's registration rules. Do not add `client_secret` to public client configuration. With OIDC, login requests still require the `openid` scope; PKCE is sent in each transaction's authorization request rather than as a static secret in metadata.

## If a Secret Has Already Been Embedded or Exposed

If a shared secret is discovered in a distributed application, treat that credential as compromised. Remediation steps typically include:

- Identify the affected client registration, environment, grant types, scopes, and audiences.
- Inspect token endpoint logs, token issuance events, and unusual activity within observable scope; do not record or share the full secret in reports.
- Revoke or rotate the credential per provider capabilities. If the provider does not allow immediate removal of the old secret, schedule a time-bounded transition plan and monitor usage of the old credential.
- Revoke refresh tokens or related tokens if evidence of exposure exists or policy requires it. Effectiveness of access token revocation depends on how resource servers check token state.
- Release a new version of the application with the embedded secret removed and migrate to public client + PKCE or an appropriate backend model.
- Audit repositories, build artifacts, source maps, logs, crash reports, and release workflows to remove retained copies; prevent new secrets from entering bundles.

Deleting the secret from current source code does not make already-distributed secrets disappear from old installations, copies, or repository history. Credentials must be revoked on the provider side and issued tokens handled according to system capabilities.

## Integrated Scenario

A company releases a task management application for employees on browsers and phones. In the first version, the development team placed the same `client_secret` into the JavaScript bundle and mobile installer to call the token endpoint.

A user can download the bundle or installer to their machine, analyze the files, and find the secret. Once the secret is extracted, anyone with that value can attempt to authenticate as the client per provider configuration. If the client has Client Credentials enabled or broad permissions, the blast radius can be larger. If only Authorization Code is used, an attacker still needs to satisfy other constraints like a valid code, redirect URI, and PKCE if implemented; an exposed secret does not automatically yield every user's tokens.

Appropriate redesign:

1. Register the SPA and mobile app as public clients, using public `client_id` values and Authorization Code + PKCE with `S256`.
2. If keeping tokens out of the browser is desired, deploy a BFF as a confidential client; the BFF holds credentials in a secret manager and the browser uses protected session cookies.
3. Use separate registrations per application and environment, specific redirect URIs, minimal grant types, and necessary scopes.
4. Revoke the old secret, evaluate issued tokens, and monitor credential usage after migration.

The mobile app continues to use PKCE and the system browser. Do not ship the BFF's secret down to mobile to “share” authentication. The backend only accepts requests from valid application sessions and enforces access policies before calling APIs.

## Principles to Remember

- `client_id` is a client identifier and can be public; `client_secret` is a confidential client credential that must be kept outside user-controlled environments.
- SPAs, mobile apps, and desktop apps distributed to users are public clients. A shared secret embedded in an application can be extracted; obfuscation or string encryption does not turn it into a secret.
- An exposed secret enables client impersonation within the scope of authentication methods and permissions configured at the provider; impact also depends on grants, scopes, audiences, and other constraints.
- Public clients use Authorization Code + PKCE rather than relying on embedded client secrets. PKCE binds the authorization code to a verifier and does not replace state, nonce, TLS, or token protection.
- If credentials must be kept, place OAuth functions in a controlled backend/BFF. Service-to-service calls should use workload identity or dedicated, short-lived, managed credentials.
- When a secret has been distributed, consider it compromised: revoke or rotate on the provider side, evaluate related tokens, and ship an appropriate client design.
