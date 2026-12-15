# Public Clients, Confidential Clients, and Secret-Keeping Capability

When registering a client with Keycloak, the first decision should not be what technology the application is written in, but **which component executes the protocol and whether that component can keep credentials away from the end user**.

An application running entirely in a browser or distributed to user devices usually cannot keep a shared client secret. A backend controlled by the organization can keep a secret or private key in a server environment and use it to authenticate with Keycloak. This difference is the basis for classifying public clients and confidential clients.

This lesson belongs to the **Client Registration** chapter and applies to Keycloak as a centralized identity platform. The content focuses on OAuth 2.0 and OpenID Connect, independent of the application's programming language or security framework.

## 1. A Client Is a Protocol-Participating Component

In OAuth and OIDC, a client is the component that requests or uses the token issuance process according to a registered configuration. A client can be:

- A web application running in a browser.
- A mobile or desktop application.
- A web application's backend.
- A dedicated backend serving a frontend, commonly called a BFF.
- A background service calling APIs using a machine identity.

A product may contain multiple components with different credential protection capabilities. It is not necessary to use a single client registration for the entire product.

For example:

```text
Online learning platform
├── SPA in browser
├── Mobile application
├── Session-managing backend
└── Nightly data sync job
```

The SPA and mobile app are usually public clients when they directly execute OAuth flows. The backend and background job can be confidential clients if operated in an environment capable of keeping credentials.

## 2. What Do Public and Confidential Mean?

| Criterion | Public Client | Confidential Client |
|---|---|---|
| Keep shared credentials away from end users | Cannot rely on this capability | Possible within an appropriate architecture and operating environment |
| Authenticate client with secret or private key to Keycloak | Does not rely on a shared secret embedded in the distribution | Has a configured client authentication mechanism |
| Common examples | SPA, mobile, or desktop app performing OAuth directly | Web backend, BFF, machine-to-machine service |
| Common interactive flow | Authorization Code with PKCE | Authorization Code, often combined with PKCE, or client credentials if appropriate for purpose |
| Can it receive tokens? | Yes | Yes |
| Does it mean anonymous access? | No | No |

The word `public` refers to the client's limitation in protecting credentials. It does not mean users do not need to log in, tokens are not validated, or APIs must be open publicly.

The word `confidential` also does not mean tokens are encrypted or the application inherently has all permissions. It is simply the basis for using a client authentication mechanism consistent with the capability to protect credentials.

## 3. Client ID Is an Identifier, Not a Secret

`client_id` helps Keycloak identify the client registration and configuration to apply. This value typically appears in browser redirect requests, so it must not be used as the sole proof that the caller is a trusted client.

For example:

```text
client_id=learning-spa
```

Someone else knowing that value does not mean they know the client secret or have a user's permissions. However, Keycloak must still validate the redirect URI, allowed flows, PKCE, and corresponding protocol conditions.

Conversely, a `client_secret` or private key used to authenticate a client is data that must be protected. Sending both `client_id` and a string named `secret` from JavaScript does not make the application confidential if anyone can read that string.

## 4. Why Cannot SPAs and Distributed Apps Keep a Shared Secret?

### 4.1. Code Running in the Browser Is Observable by the User

If a secret appears in a JavaScript bundle, page source, downloaded configuration file, or browser-sent request, users can extract it.

The following approaches do not create secret-keeping capability:

- Minifying or obfuscating JavaScript code.
- Renaming the variable holding the secret.
- Encrypting the secret while placing the decryption key inside the application.
- Putting the secret into a frontend build-time environment variable and bundling it.
- Simply hiding the value from the user interface.

A build-time environment variable does not mean that variable exists only on the server. If the result is included in code sent to the browser, the value has become part of the distribution data.

### 4.2. Mobile and Desktop Installers Are Also Distributed Externally

A static secret embedded into every installer can be extracted by analyzing the application, memory, or runtime behavior. On-device secure storage is useful for protecting data specific to one installation, but it does not turn a shared secret distributed to everyone into a secret known only to the developer.

Some advanced architectures may use per-device private keys or other authentication mechanisms. These require dedicated key design, provisioning, and management; they are not a reason to embed the same client secret into every installation and call it a confidential client.

### 4.3. A Backend Is a Different Boundary

If the browser only talks to a backend, and the backend holds the credentials and performs the token exchange with Keycloak, the backend can be a confidential client. The secret must stay on the backend; it must not be returned to the browser via a configuration endpoint.

Merely having a backend in the product is not enough to call every component confidential. You must determine exactly who receives the authorization code, who calls the token endpoint, and where credentials pass through.

## 5. Corresponding Configuration in Keycloak

For OIDC clients, the current Keycloak UI typically uses the **Client authentication** option:

- Off: suitable for a public client that does not authenticate using client secrets.
- On: the client requires an appropriate authentication method, typically used for a confidential client.

In older versions or documentation, the presentation may use an access type option such as `public` or `confidential`. Read it according to the meaning of the client's authentication capability, not merely by the position of a toggle in the UI.

### 5.1. Do Not Confuse Different Toggles

| Setting or Capability | Primary Meaning |
|---|---|
| Client authentication | Whether the client authenticates with Keycloak using a configured method |
| Standard flow | Enables the corresponding Authorization Code flow |
| Service account or client credentials capability | Allows the client to use a machine identity per configuration |
| Direct access grants | Relates to sending user login credentials directly; does not make a client confidential |
| Authorization Services | Capability to manage resources, scopes, and policies for a resource server when configured |

Enabling `Authorization` does not mean client authentication is enabled. Enabling client authentication also does not automatically grant realm administration permissions.

### 5.2. Confidential Does Not Require Using Only a Shared Secret

Depending on configuration and supported capabilities, a client can authenticate using a secret or a signature-based mechanism, such as a JWT signed with a private key. Choose the method based on operational and key management requirements.

Not every confidential client should take one secret string and copy it across multiple services. A system with multiple workloads should consider separate identities, separate scopes, and appropriate rotation methods.

## 6. Authorization Code with PKCE for Public Clients

### 6.1. Purpose of PKCE

A public client has no reliable shared secret to authenticate at the token endpoint. PKCE binds the authorization code to a random value generated by the client specifically for that request.

Overview of the process:

1. The client generates a high-entropy `code_verifier`.
2. The client computes `code_challenge` from the verifier using the `S256` method.
3. The client sends the challenge in the authorization code request.
4. After receiving the code, the client sends the code along with the verifier to the token endpoint.
5. Keycloak verifies that the verifier matches the challenge before issuing tokens.

```text
code_challenge = BASE64URL(SHA256(code_verifier))
```

The encoding, character set, and length must follow the library/protocol used. Do not reuse a fixed verifier across all users or all sessions.

### 6.2. Example Redirect Request

The values below are illustrative placeholders, not a request runnable as-is:

```http
GET /realms/learning/protocol/openid-connect/auth?response_type=code&client_id=learning-spa&redirect_uri=https%3A%2F%2Flearn.example.com%2Fcallback&scope=openid%20profile&state=<random-state>&nonce=<random-nonce>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: sso.example.com
```

The client must manage and verify correlation values according to the library and OIDC flow. PKCE, `state`, and `nonce` have different responsibilities; do not skip the library's checks just because PKCE is enabled.

### 6.3. Exchanging the Code for Tokens

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=learning-spa&code=<authorization-code>&redirect_uri=https%3A%2F%2Flearn.example.com%2Fcallback&code_verifier=<original-verifier>
```

There is no client secret in this public client's request. Keycloak still checks the code, client, redirect URI, PKCE, and other flow conditions.

### 6.4. PKCE Does Not Replace Every Protection Mechanism

PKCE protects the binding of the code to the original request. It does not handle:

- Malicious code or XSS running inside the application itself.
- Tokens exposed after issuance.
- Overly broad redirect URIs.
- APIs not verifying audience or roles.
- Insecurely designed application sessions.

Public clients need PKCE together with strict redirect configuration, an appropriate OIDC library, and token management suited to the runtime environment.

## 7. Confidential Clients in Backend Web Applications

### 7.1. Code Is Exchanged on the Server

In the web backend model, the browser is redirected to Keycloak to authenticate, and then the code returns to the backend's callback. The backend uses its credentials to exchange the code for tokens.

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Web Backend
    participant K as Keycloak
    B->>W: Start login
    W-->>B: Redirect to Keycloak
    B->>K: Authentication request
    K-->>B: Redirect to callback with code
    B->>W: Send code to callback
    W->>K: Code, PKCE verifier, and client authentication
    K-->>W: Tokens
    W-->>B: Application session per design
```

Client credentials and tokens can be kept on the backend. The browser may only hold an application session cookie according to the chosen architecture.

### 7.2. Example Using Client Secret

With the `client_secret_basic` method configured, the request shape may look like:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback&code_verifier=<original-verifier>
```

The OAuth/OIDC library must format the credentials according to the selected method. Base64 in HTTP Basic is not security encryption; HTTPS remains a foundational requirement.

If the client uses a different method, such as a JWT signed with a private key, the request will carry the corresponding authentication. Do not arbitrarily add a secret to the request when the client is configured to use another method.

### 7.3. Confidential Clients Still Benefit from PKCE

Client authentication and PKCE solve different parts of the problem:

- Client authentication proves that the caller to the token endpoint holds the client's valid credentials.
- PKCE binds the code to the authorization transaction initiated by the client.

Therefore, having a secret is not a default reason to drop PKCE. Configure the library and Keycloak to enforce an appropriate method, typically `S256` for the code flow.

## 8. Direct SPA vs. the BFF Pattern

Both architectures can serve a browser-based interface, but the OAuth client sits in different places.

| Criterion | SPA Directly Performing OAuth | Frontend Using BFF |
|---|---|---|
| Component acting as OAuth client | Code running in the browser | BFF backend |
| Typical classification | Public | Confidential if the backend can keep credentials |
| Where code is exchanged | Browser | BFF |
| Where client secret/private key is kept | No reliable shared secret on frontend | Backend |
| Can access tokens reside in the browser? | Yes, per architecture | Can be kept entirely in the BFF |
| Additional protections to watch | XSS, token lifecycle, redirects, CORS | Session cookies, CSRF, XSS, session lifecycle, and BFF permissions |

A BFF does not automatically make a system secure merely by moving the secret off the frontend. The backend still needs to verify sessions, restrict proxied operations, protect against CSRF when using cookies, and prevent leaking tokens in logs or responses.

If the frontend still calls the token endpoint directly with a secret fetched from the BFF, the secret has been moved back into a public environment and the design boundary is broken.

## 9. Native Apps: Choosing Public Based on the Distribution Model

Mobile or desktop apps performing login directly should generally use Authorization Code with PKCE configured for native clients.

Points to consider:

- Use the system browser mechanism or an appropriate authentication agent instead of collecting user passwords inside the app itself.
- Choose platform-appropriate redirect URIs and control which app can receive the callback.
- For loopback or URI scheme mechanisms, apply the rules of the platform and authorization server.
- Generate a separate verifier for each login attempt.
- Protect tokens stored on the device according to OS capabilities.

Do not copy an SPA's redirect configuration to a native client without considering callback differences. Also, do not conclude an app is confidential just because it is published on a moderated app store.

If a native app calls a dedicated backend and the backend performs OAuth, document that boundary clearly. The backend can be a confidential client, but the backend's credentials must remain on the backend.

## 10. Machine-to-Machine and Client Credentials

A background job with no interactive user can use client credentials to obtain a token under the client/service account identity, when this capability is enabled and granted appropriate permissions.

Client credentials require client authentication. Do not design a public client using an embedded secret in the distribution to pretend to be a trusted service.

Context example:

```text
Client: nightly-course-sync
Runtime environment: organization-operated worker
Authentication method: secret or signature per configuration
Required permission: sync course catalog
End user: none in this transaction
```

You must restrict:

- Service account roles.
- The scope of roles included in the token.
- Target API audience.
- Token issuance flows actually needed.
- People or systems authorized to read and rotate credentials.

A machine token does not prove that a specific student or administrator approved an action. If actions must be taken on behalf of a user, choose an appropriate protocol design rather than putting a username into an arbitrary attribute of client credentials.

## 11. Redirect URI, Origin, and Access Permissions Are Separate Layers

### 11.1. Redirect URIs Must Still Be Strict for Both Client Types

A confidential client with a secret should not use an arbitrarily broad redirect URI for that reason. The authorization response still passes through the browser and must return to a controlled address.

Prefer registering specific callbacks per environment. Avoid allowing broad wildcards or accepting arbitrary callback addresses from user requests and using them without validation.

### 11.2. CORS Is Not Client Authentication

Web origins and CORS control browser access behavior under browser rules. They do not enable an SPA to keep a secret and are not an authentication barrier for non-browser HTTP clients.

An allowed origin does not automatically grant any roles. Conversely, misconfigured CORS can cause browser flows to fail even when tokens and permissions are configured correctly.

### 11.3. Public Does Not Mean APIs Skip Token Verification

APIs receiving tokens from a public client must still verify signature, issuer, audience, expiration, and permissions on the resource.

The ability to verify a JWT using Keycloak's public key does not require sharing the client secret with every API. The client secret used for client authentication is not the realm's JWT signing key and is not by default a key to decrypt access tokens.

### 11.4. Confidential Does Not Mean Having Business Permissions

Successful client authentication only satisfies one condition for issuing a token or calling the corresponding endpoint. User/service account roles, scopes, mappers, and API policies still determine actual permissions.

Similarly, client authentication is not user MFA. The two mechanisms protect different subjects.

## 12. Managing Secrets and Private Keys for Confidential Clients

A confidential client only holds true to its design assumptions when the operating environment actually protects credentials.

Required practices:

- Store secrets or private keys in a secrets management mechanism suited to the infrastructure.
- Grant read access only to the necessary workloads and operators.
- Do not put credentials into repositories, frontends, public container images, or logs.
- Have a rotation process and coordinate updates across instances.
- Separate clients between environments and workloads with different permissions.
- Monitor authentication failures and handle credential exposure incidents.

A secret shared across multiple services makes auditing difficult and increases blast radius upon exposure. Separating clients by operational identity typically enables more precise permissioning and rotation.

When using a private key to sign client assertions, protect the private key, manage the public key trusted by Keycloak, and construct assertions with appropriate expiration, audience, and replay-prevention constraints. The public key can be published per the chosen mechanism; the private key must stay within the client's control.

## 13. When a Secret Is Found Embedded in the Frontend

Do not treat variable renaming or bundle obfuscation as a fix. Both the exposed credential and the client design must be addressed.

Reference procedure:

1. Identify the client, environment, and enabled flows.
2. Assess the permissions usable with the exposed credentials, especially the service account if client credentials are enabled.
3. Rotate or revoke the credentials according to deployment capabilities.
4. Remove the secret from the distribution and configuration response paths.
5. Switch the direct frontend to a public client with PKCE, or move protocol execution to a proper confidential backend.
6. Re-verify redirects, scopes, audiences, and assigned permissions.
7. Review logs, tokens, and sessions requiring action based on the identified impact.

Exposing a client secret does not automatically mean knowing every user's password or possessing all their tokens. Impact depends on enabled flows and client permissions. However, a publicly distributed secret can no longer be treated as proof known only to the legitimate client.

If the old secret was committed to repository history or build artifacts, simply removing it from the current version does not make it secret again. Replace the credentials and handle existing distributions according to system procedures.

## 14. Choosing a Client Type Using Specific Questions

Use the following decision tree before registering:

```text
Who calls the token endpoint?
├── Code running on the user's device
│   └── Do not rely on an embedded shared secret → public + code/PKCE is appropriate
└── Backend/workload operated by the organization
    ├── Can protect secret/private key → consider confidential
    └── Cannot protect yet → fix boundaries and secrets management first
```

Then determine further:

1. Is there an interactive user or is it a machine identity?
2. Is the callback received by a frontend, native app, or backend?
3. Which flows are required and which can be disabled?
4. Where are credentials stored, provisioned, and rotated?
5. Where are tokens kept and sent to which resources?
6. How do APIs verify and restrict permissions?

Do not choose confidential just because it sounds more secure. If the environment cannot hold credentials, that configuration rests on a false assumption. A properly designed public client with PKCE and appropriate constraints accurately reflects the application's boundaries.

## 15. Example for a Training Platform

| Component | Reference Client Registration | Reason |
|---|---|---|
| SPA directly doing OIDC | Public, Authorization Code + PKCE | Code running in the browser cannot keep a shared secret |
| Mobile app directly doing OIDC | Public, Authorization Code + PKCE | Installer is distributed to users |
| Web backend managing sessions | Confidential, code flow and appropriate client auth | Code is exchanged and credentials are held on the server |
| BFF for admin portal | Confidential if keys/secrets can be kept | Browser can just use an application session |
| Catalog sync worker | Confidential, client credentials if appropriate | Machine identity and credentials belong to the workload |
| API verifying incoming JWTs | Resource server configuration per architecture | Verifying tokens is different from initiating login or holding a client secret |

The API registration may participate in role, audience, or Authorization Services models depending on design. Do not infer that every API must exchange codes or share a secret with the frontend.

If the same product has multiple components, separating clients allows distinct redirects, flows, and permissions. Do not use a worker's secret to make a frontend look authenticated.

## 16. Pre-Production Verification

| Test Scenario | Result to Confirm |
|---|---|
| Search frontend bundle and configuration responses | No client secret or private key of a confidential client |
| Public client exchanges code with valid verifier | Succeeds per configured flow |
| Public client uses wrong or missing verifier when PKCE is required | Rejected |
| Code is exchanged a second time | Not treated as a new valid token issuance transaction |
| Callback outside allowed list | Rejected per redirect configuration |
| Confidential client missing or using wrong credentials | Not issued tokens merely for knowing the client ID |
| Client uses an authentication method different from configuration | Rejected or handled per confirmed policy |
| Public client requests client credentials | Not usable as an authenticated machine identity |
| Service account has minimal roles | Token does not inherently gain permissions beyond granted mappings and scopes |
| API receives token with wrong audience | Rejected |
| Secret/key rotation | Workload updates cleanly and old credential is handled per policy |
| BFF uses session cookies | Has appropriate session controls and CSRF protection |

Tests should use test accounts and test clients; do not submit production tokens or credentials to external tools.

The key takeaway is to classify based on **the ability to protect credentials at the component executing the protocol**. From there, select the Keycloak configuration, token issuance flow, and appropriate protections. Client authentication, PKCE, user authentication, and API permission checks complement one another; each mechanism must be placed in the right position in the architecture.