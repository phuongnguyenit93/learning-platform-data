# Public Clients and Confidential Clients Based on Confidentiality Capability

When registering an application with an authorization server in OAuth 2.0 or OpenID Connect (OIDC), it is necessary to determine whether the application is a **public client** or a **confidential client**. This classification is based on the ability to protect the client's own credentials within the environment where it runs. An application is only considered confidential when it can keep credentials secret from end users and unauthorized parties. If the application code or runtime environment is under the user's control, you cannot rely on a shared secret embedded in the application.

This distinction directly affects how clients are registered, authenticated at the token endpoint, how credentials are stored, and which authorization flow is selected. OAuth 2.0 is an authorization protocol; OIDC adds user authentication. Regardless of whether the application uses OAuth or OIDC, the client classification rule is still based on the trust boundary of the runtime environment, not on the programming language, framework name, or whether the application has been packaged.

## 1. Two Client Types and Classification Criteria

OAuth 2.0 defines two fundamental client types:

- **Confidential client:** capable of keeping client credentials confidential. Typically an application running on a server or infrastructure controlled by the organization.
- **Public client:** incapable of reliably keeping client credentials confidential. Typically an application running in a browser or distributed to users' devices.

Ask the question: *Who can inspect the code, read memory, extract configuration, or control the runtime environment of the application?* If end users can extract a shared secret value from the installation package, JavaScript code, browser-side configuration, or their device, that value cannot serve as a reliable client secret.

| Criterion | Confidential client | Public client |
|---|---|---|
| Runtime environment | Controlled by the operator, such as a backend or service in private infrastructure. | Resides in a browser or on a device controlled by the user. |
| Protecting shared secrets | Can store credentials and restrict access to them. | Cannot protect a shared secret distributed with the application. |
| Authentication at token endpoint | Can authenticate the client using the registered method. | Cannot prove identity using a client secret embedded in the application. |
| Key measures | Protect, rotate, and revoke credentials; restrict server access. | Use Authorization Code Flow with PKCE; do not embed a client secret. |
| Examples | Website backend, background service, integration application running on a server. | SPA running directly in the browser, mobile or desktop application distributed to users. |

This classification is about **the capability to keep secrets**, not whether the application is trustworthy. A public client can still be a legitimate application, published by the vendor and officially registered. A confidential client can also be compromised if the server is misconfigured or credentials are leaked.

## 2. Confidential Client: Applications That Can Protect Credentials

A confidential client typically has a server-side component within the organization's administrative boundary. For example, a user accesses a website via a browser, while the website's backend is the OAuth client: the backend creates the authorization request, receives the callback, exchanges the authorization code, and holds tokens to call APIs. The user does not download the backend code or the backend's credentials to their device.

A confidential client can use one or more authentication methods supported by the authorization server:

- **Client secret:** a secret value issued specifically for the client. The server must store it in a secret manager or protected credential store, restrict read permissions, and maintain a rotation process.
- **`private_key_jwt`:** the client uses a private key to sign an authentication assertion; the authorization server verifies it using the registered public key. The private key must be protected and replaced in a controlled manner.
- **Mutual TLS (mTLS):** the client proves possession of a certificate during the TLS connection. Certificates and private keys must be managed throughout their lifecycle, including issuance, renewal, and revocation.

Method names and levels of support depend on the authorization server. Do not choose a method solely because it sounds stronger; you must register the exact method, configure both sides consistently, and be able to operate the credential lifecycle.

Conceptual configuration example:

```yaml
client:
  client_id: orders-backend
  client_type: confidential
  token_endpoint_auth_method: private_key_jwt
  redirect_uris:
    - https://orders.example.com/oidc/callback
  allowed_scopes:
    - openid
    - profile
    - orders.read
```

This is an example describing metadata, not a standard configuration that can be applied directly to every provider. The corresponding private key is not placed in a public configuration file; the application retrieves the key from an appropriate key management system.

The ability to keep secrets must be maintained in operations. If credentials appear in logs, source code, public container images, unprotected backups, or deployment pipelines with overly broad access permissions, the confidential boundary has been weakened. When credential exposure is suspected, revoke or rotate them, inspect usage trails, and evaluate issued tokens according to system policy.

## 3. Public Client: Applications That Cannot Keep Shared Secrets

A public client typically runs where the user has control. Code bundling, string encryption, code obfuscation, or application signing does not create a secret region that the user cannot inspect. Those techniques may increase the cost of analysis, but they do not turn a credential distributed to every installation into a secret.

Common cases:

- **Single-page application (SPA):** JavaScript code runs in the browser and can be downloaded, inspected, or modified by the user. If the SPA calls the authorization server directly, it is a public client.
- **Mobile application:** the installation package is distributed to the user's device. The user can analyze the application package, observe memory, or control the device, so a shared client secret cannot be kept.
- **Desktop application:** a program installed on the user's machine is also outside the developer's absolute control boundary. A secret embedded in an executable file can be extracted.

A public client still has a `client_id` so the authorization server recognizes which registration is sending the request. `client_id` is an identifier, not a password, and does not need to be kept secret. Do not confuse sending a `client_id` with strongly authenticating the client's identity.

Public clients use the Authorization Code Flow with **Proof Key for Code Exchange (PKCE)**. The application generates a random `code_verifier`, sends the corresponding `code_challenge` in the authorization request, and uses the verifier when exchanging the authorization code. The authorization server exchanges the code only if the PKCE check succeeds. For native applications, sign-in should be performed through the system browser or an external user-agent following OAuth guidelines for native apps, rather than embedding the login page in a webview controlled by the application itself.

Abbreviated authorization request example:

```http
GET /authorize?
  response_type=code&
  client_id=mobile-app&
  redirect_uri=com.example.app%3A%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  code_challenge=BASE64URL_SHA256_VERIFIER&
  code_challenge_method=S256
```

This example illustrates a public client using PKCE with the `S256` method; the actual URL must be encoded and sent according to the authorization server's specifications. The application must keep `code_verifier` bound to the pending transaction and must not put the verifier in the URL.

PKCE is not a client secret. It is proof that the party exchanging the authorization code holds the verifier of the initiated transaction. This mechanism reduces the risk of another party intercepting the code and exchanging it for tokens, but it does not replace `state` validation, redirect URI protection, XSS defense, or protecting tokens after receipt. Use `S256`; do not use `plain` when `S256` is available.

## 4. Classification by Deployment Architecture

Product names can be misleading because an application often consists of multiple components. Classify the exact component that actually communicates with the authorization server.

| Architecture | Component acting as OAuth/OIDC client | Common classification | Reason |
|---|---|---|---|
| Website with backend | Backend receiving callback and exchanging code | Confidential | The backend runs in infrastructure controlled by the organization and protects credentials. |
| SPA calling authorization server directly | JavaScript code in the browser | Public | Code and runtime data can be inspected by the user. |
| Mobile or desktop installed on user device | Application on the device | Public | The installation package and runtime environment cannot keep a shared secret. |
| Background service calling API with its own identity | Service process on the server | Confidential | The service can hold credentials or private keys in controlled infrastructure. |
| SPA using Backend for Frontend (BFF) | Server-side BFF | Confidential for the BFF | The BFF holds tokens and credentials; the browser communicates with the BFF via an application session. |

With the BFF model, the browser remains the user-agent and may contain UI code, while the backend is the OAuth client component if it executes the flow with the authorization server. The BFF must protect session cookies, defend against CSRF, validate request origins, and restrict which APIs the browser is allowed to call. Access tokens or refresh tokens should not be passed back to the browser merely to simplify communication.

A system may have multiple registered clients: one client for the website backend, one client for the SPA, one client for the mobile app, and separate clients for individual services. Do not share a single registration or credential across environments with different trust boundaries, as that makes it difficult to restrict permissions, rotate credentials, and investigate incidents.

## 5. Client Authentication Differs from User Authentication

These two concepts answer two different questions:

- **Client authentication:** can the component calling the token endpoint prove it is the registered client? A confidential client can use a client secret, a private key signature, or mTLS. A public client cannot use an embedded secret to prove possession of a secret.
- **User authentication:** who is the person using the application? The authorization server performs this step according to login policy. OIDC provides an ID token for the client to receive and verify the authentication result.

A user logging in successfully does not automatically prove that the backend calling the token endpoint is a legitimate client. Conversely, a confidential client authenticating successfully does not prove that a user has logged in or consented to grant permissions. The authorization server handles these two verification layers according to their respective roles and flows.

After tokens are issued, the resource server must still verify the access token and access permissions. The fact that a client has been registered or authenticated at the token endpoint does not allow the resource server to skip checking the token, audience, expiration, and scopes.

## 6. Registering a Client with the Authorization Server

When creating a client registration, declare information appropriate to the actual client type and architecture. Depending on the provider, fields may be named differently, but the main decisions usually include:

1. **Client ID and client type:** unique identifier and public/confidential type.
2. **Redirect URI:** register only the callback addresses that need to be used. For a web backend, use HTTPS and exact URI matching. For a native app, choose a platform-appropriate redirect mechanism, such as claimed HTTPS links or a private-use URI scheme following platform guidance.
3. **Grant type and response type:** enable only the flows the application needs. Interactive applications typically use the Authorization Code Flow; a service calling an API under its own identity may use the Client Credentials Grant if it is a confidential client.
4. **Token endpoint authentication method:** a confidential client declares the actual authentication method it will use. A public client does not configure an embedded secret as an authentication method; metadata typically uses the value `none` if supported by the authorization server.
5. **Allowed scopes and APIs:** limit the permissions that can be requested and the resources the client needs to access.
6. **Key or certificate information:** if using `private_key_jwt` or mTLS, register the public key/certificate according to the authorization server's mechanism.
7. **Operational information:** application name, owner, environment, support URI, and incident contact policy if required by the system.

Do not enable all grant types or scopes by default. For example, a mobile app interacting with users typically does not need the Client Credentials Grant; a background service does not need to request `openid` just to call an API under its own identity. Required permissions depend on the client's purpose and resource policy.

## 7. Confidential Client Credential Lifecycle

Confidential client credentials must be managed as security assets:

- **Dedicated issuance:** each client and each environment (development, staging, production) has its own credential. Avoid sharing the same secret across multiple applications or environments.
- **Secure storage:** use a secret manager, key management system, or credential store with access control. Do not commit secrets to repositories, do not write secrets to logs, and do not include them in public deployment documentation.
- **Least privilege:** only necessary workloads and operators should be able to read or use credentials. Monitor access and alert on anomalous activity.
- **Rotation:** support replacing credentials without unexpected service disruption. When possible, implement a grace period accepting both old and new keys briefly, then revoke the old key.
- **Revocation on incident:** disable compromised credentials, evaluate related tokens and sessions, inspect logs to determine scope of impact, and then issue new credentials.
- **Recovery testing:** ensure procedures for key replacement, certificate expiration, and secret manager outages can be operated safely.

There is no single fixed rotation period suitable for every system. Frequency should be based on organizational policy, sensitivity level, exposure detection capability, and automation capability. Asymmetric keys or mTLS can reduce some risks compared to shared secrets, but they still require protecting private keys and managing certificate lifecycles.

## 8. Misconceptions to Avoid

- **“The application is signed, so the secret inside it is safe.”** Signatures verify the origin and integrity of the installation package; they do not prevent the device owner from analyzing the application's contents.
- **“Client ID is a secret credential.”** Client ID is a public identifier. Protecting the client ID does not replace client authentication.
- **“A single client secret can be shared across all mobile installations.”** One user who extracts the secret can share it with others. Public clients must not rely on shared secrets.
- **“Encrypting or obfuscating the secret is enough.”** The application needs to decrypt or use that value at runtime, so whoever controls the device can still find a way to obtain it.
- **“Every web application is a confidential client.”** An SPA running directly in the browser is a public client. A website's backend can be a confidential client.
- **“PKCE turns a public client into a confidential client.”** PKCE protects the authorization code; it does not create the ability to keep long-term credentials secret.
- **“Confidential clients do not need PKCE.”** PKCE remains a useful defense layer for the Authorization Code Flow, even when the client authenticates at the token endpoint.
- **“Registering a client grants all permissions.”** Client registration defines identity and request limits; the authorization server still evaluates scopes, consent, user identity, and authorization policies.

## 9. Checklist for Selecting Client Type and Registration

Before completing registration, confirm:

1. Which component actually communicates with the authorization server, and in what environment does it run?
2. Can end users extract the code, memory, or configuration containing that component's credentials?
3. If it is a public client, has the application removed embedded client secrets and used Authorization Code Flow with PKCE `S256`?
4. If it is a confidential client, is the token endpoint authentication method appropriate, and are credentials stored, access-restricted, rotated, and revoked securely?
5. Are redirect URIs, grant types, response types, scopes, and audiences restricted to actual needs?
6. Does each application and environment have its own client registration where needed?
7. Does the system distinguish between client authentication, user authentication, and permission checks at the resource server?

Choosing properly between a public or confidential client starts from the control boundary of the runtime environment. When classified accurately, development teams can select the appropriate client authentication method, protect credentials in the right place, and design consistent OAuth 2.0/OIDC registrations for websites, SPAs, mobile apps, desktop apps, and background services.
