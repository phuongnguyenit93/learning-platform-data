# Public Clients vs. Confidential Clients Across Flows

Classifying a client as public or confidential describes its ability to protect its own credentials. Choosing a flow describes how the client receives authorization and tokens in a specific context. The two decisions are related, but neither replaces the other.

A public client can use Authorization Code with PKCE for user login. A confidential client can use the same flow for users or use client credentials for machine identity. You cannot look at a single client authentication toggle and conclude that the system chose the right flow or granted the right permissions.

This lesson belongs to the **OIDC Flows** chapter and distinguishes the requirements of each flow in Keycloak, including OAuth flows used on the same platform. The content applies to web apps, SPAs, native apps, and services across platforms, independent of language or security framework.

## 1. Separate Three Axes Before Choosing Configuration

### 1.1. Who is the subject being authenticated?

- **User:** a human logging in with a password, passkey, MFA, or IdP per configuration.
- **Client:** an application/workload proving it holds the appropriate credentials.

Client authentication does not prove a user has logged in. User authentication also does not automatically prove a program can hold a client secret.

### 1.2. Where does the client keep secrets?

| Component executing the protocol | Typically suitable classification |
|---|---|
| SPA in browser | Public |
| Mobile/desktop distributed to users, performing OAuth directly | Public under a model that does not rely on an embedded shared secret |
| Web backend/BFF keeping credentials on the server | Confidential if operational boundaries truly protect them |
| Server worker with separately provisioned secret/private key | Confidential |

A product can have multiple clients. You do not need to share one registration across SPA, mobile, and worker just because they share a brand.

### 1.3. Which flow fits the job?

Interactive browser users, input-constrained devices, and unattended tasks are distinct contexts. Choose the flow from that context, then configure the matching client authentication method.

## 2. Overview Matrix by Flow

| Flow | Public client | Confidential client | Key takeaway |
|---|---|---|---|
| Authorization Code | Suitable with PKCE S256 and right callback | Suitable with client auth, often combined with PKCE | PKCE and client authentication complement each other |
| Refresh token grant | Usable when issued and permitted | Used with client authentication per configuration | Do not turn refresh into a password login |
| Client credentials | Not suitable as an authenticated machine identity | Suitable if enabled and properly scoped | There is no end user in this transaction |
| Device Authorization | Can fit devices unable to keep a shared secret | Usable if device/client truly holds credentials and deployment supports it | Must enable device capability and handle polling properly |
| Direct Access Grants / password grant | Configurable in legacy compatibility systems | Configurable alongside client authentication | Do not choose as a replacement for code flow in new apps |
| Legacy implicit/hybrid | Should not be chosen merely to skip code exchange | Having a secret does not protect all front-channel data | Prefer code flow with PKCE per suitable architecture |

This table describes protocol models and usage; it does not assert that every combination is enabled by default or permitted in every Keycloak version. Client policies, authentication flows, and active features may restrict further.

## 3. Authorization Code: Both Client Types Can Use It

### 3.1. Public client

An SPA or native app performing OAuth directly can use:

```text
response_type=code
PKCE: S256
Client authentication: does not rely on an embedded shared secret
```

The authorization request carries `client_id`, callback, state, nonce per OIDC, and the code challenge. After receiving the code, the public client sends the code along with the original verifier to the token endpoint.

```text
Token request:
- grant_type=authorization_code
- client_id
- code
- transaction redirect_uri
- code_verifier
```

There is no frontend shared secret in this model. Keycloak still verifies the code, client, callback, PKCE, and remaining conditions.

### 3.2. Confidential client

The backend receives the code and exchanges it for tokens on the server:

```text
Token request:
- grant_type=authorization_code
- code
- transaction redirect_uri
- code_verifier when using PKCE
- client authentication per configured method
```

The credential may be a secret or an appropriate signature-based mechanism. It must not be sent down to the browser just so the browser can finish this step itself.

### 3.3. PKCE differs from a client secret

PKCE uses a per-transaction verifier to bind code usage. A secret/private key authenticates the client's identity per the registration mechanism.

```text
Client authentication:
Who is calling the token endpoint with the client's identity?

PKCE:
Does the party exchanging the code know the verifier of the transaction that created the code?
```

Having a secret is not a default reason to skip PKCE. Having PKCE is not a reason to skip confidential client authentication.

### 3.4. Example of two web frontend architectures

| Architecture | Who exchanges the code? | Client type |
|---|---|---|
| SPA performing OIDC directly | JavaScript in the browser | Public |
| Frontend using a BFF | Backend BFF | Confidential if it can protect credentials |

Using the same UI library does not mean the same client type. Where the token endpoint is called and the boundary keeping credentials are what decide.

## 4. Refresh Token Grant: Client Type Still Matters

A refresh token is used to request new tokens per the issued session and policy. It is not an opportunity to turn a public client into a confidential one or bypass binding to the original client.

### 4.1. Public client

The request shape can be:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&client_id=learning-mobile&refresh_token=<refresh-token>
```

The request has no shared secret embedded in every installation. The refresh token is still sensitive data and must be protected appropriately for the device environment.

### 4.2. Confidential client

With `client_secret_basic` configured:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token>
```

If the client uses a different method, follow that exact method. Do not arbitrarily copy the secret into the body or URL by trial and error until errors disappear.

### 4.3. Do not reuse PKCE as a refresh password

In a standard PKCE flow, the verifier serves the authorization code exchange step. It does not become a long-lived secret attached to every refresh call.

Refresh tokens have their own controls such as client binding, session, lifetime, and rotation/reuse policies if configured. When a new refresh token is issued, the client must update and coordinate concurrent requests per the library/actual policy.

### 4.4. Revocation and offline access are separate concerns

Public vs. confidential does not on its own determine whether offline access is granted. That capability must be explicitly granted and configured, alongside offline session governance.

Changing a client secret also does not automatically rewrite already-issued access tokens. Refresh token behavior after rotation must be tested per flow and version, not guessed from the fact that APIs still accept old tokens.

## 5. Client Credentials: Machine Identity Requires Client Authentication

### 5.1. No user login occurs

A data-sync worker requests a token using the service's own identity. Keycloak uses the client/service account configuration and corresponding permissions.

```text
catalog-sync → token endpoint → access token for course-api
```

No user enters a password or consents in this transaction. A machine token does not prove that a specific learner or administrator just approved an action.

### 5.2. Reference configuration

```text
Client authentication: enabled
Service account/client credentials: enabled
Standard flow: disabled if only machine identity is used
Unneeded flows: disabled
Service account roles: minimal for the task
Role scope mappings and audience: matching the target API
```

With `client_secret_basic`:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Base64 in Basic is not confidential encryption; the connection must be protected per architecture, typically using HTTPS at the appropriate access point.

### 5.3. Do not create a public client and ship a shared secret to every device

If a publicly distributed app uses the same secret to request machine tokens, the value can be extracted. Someone holding the secret can try to exercise the client's permissions within granted scope.

If devices need distinct identities, you must design per-device credential provisioning, protection, and revocation, or another suitable architecture. Putting the same secret into every installation does not create trustworthy device identity.

### 5.4. Authenticating does not mean having permission

The service account needs the right roles, and the token must be restricted to the right scopes/audience. Do not grant realm administration privileges just so a business job can call an API.

## 6. Device Authorization Flow: Separating the Device from Where Input Happens

Device flow fits scenarios such as devices with limited keyboards. The device obtains a code, the user opens a verification page on another device and completes the interaction.

```mermaid
sequenceDiagram
    participant D as Device/client
    participant K as Keycloak
    participant U as User on another browser
    D->>K: Device authorization request
    K-->>D: Device code, user code, and verification info
    D-->>U: Display address and user code
    U->>K: Open verification page and log in/approve
    D->>K: Poll token endpoint per interval
    K-->>D: Pending status or token issuance result
```

### 6.1. Public vs. confidential depends on device capability

A widely distributed TV app typically cannot keep a shared secret confidential. A device provisioned with and protecting its own credential may fall under a different model if the deployment supports it.

Client authentication must be performed at steps required by the protocol, client type, and Keycloak. Do not assume device flow always skips client authentication, nor assume every device must share a single secret.

### 6.2. The codes have distinct responsibilities

- `user_code` is used in the user experience to confirm the transaction.
- `device_code` is used by the client while waiting and requesting tokens; must be protected.
- Expiration and `interval` govern lifecycle and polling cadence per response.

Do not reuse Authorization Code's code verifier mechanism as if it were a standard mandatory parameter of every device flow. Each flow has its own parameter set and constraints.

### 6.3. Configuration and testing

Enable device authorization capability when version and policy allow. Test client authentication, pending state, expiration, denial, and handling requests to slow down polling.

Users must understand which device/client they are authorizing. Having a valid code is not a reason to skip checking the recipient name or product safety guidance.

## 7. Direct Access Grants / Password Grant: Recognize It in Order to Migrate

In this model, the client directly receives user login credentials and sends them to the token endpoint per the configured flow. Keycloak can provide Direct Access Grants capability for compatibility needs.

### 7.1. Client type does not fix the flow's limitations

A confidential client can authenticate with its own credentials while simultaneously sending user login credentials. The two identities are still distinct.

A public client with the corresponding flow enabled does not automatically become trustworthy just by knowing the Client ID. Embedding a client secret into an app also does not solve the fact that the client is directly handling user passwords.

### 7.2. Why not choose it as the default for new apps?

Having the app collect passwords expands credential exposure and makes it hard to support browser-based authentication experiences like broker login, passkeys, consent, or other interactive steps. Direct grant cannot be treated as a general replacement for browser flows.

Do not disable MFA or required actions just to make a password grant request work. For new web, SPA, and mobile apps, design code flow with PKCE or an appropriate flow instead of passing passwords through the app.

If legacy systems still use it, inventory consumers and migrate on a schedule, then disable the unused capability.

## 8. Implicit and Hybrid: Secrets Do Not Protect Every Path

Legacy implicit flow delivers token results via the front channel per the chosen response type. A confidential client with a secret still cannot protect all information passing through the browser if the protocol does not use the secret at that step.

Hybrid can combine code and tokens depending on the response type. You must understand precisely what travels through the browser and what is exchanged on the back channel; do not conclude that simply setting the client to confidential makes the entire flow safer.

For newly designed apps within the scope of this lesson, prefer Authorization Code with PKCE and controlled callbacks. Do not enable implicit just because an SPA lacks a secret: code flow with PKCE already solves the public client model more appropriately.

## 9. Advanced Flows Requiring Separate Support Checks

### 9.1. CIBA

CIBA separates authentication initiation from the device the user uses to confirm. This model has its own client authentication and transaction binding requirements—it is not a public client sending a few parameters and getting the same trust level.

Deploy only when version, features, policies, and client side support it. Do not copy a code flow configuration and assume you have CIBA.

### 9.2. Token exchange

Token exchange involves requesting another token from an input token/proof per policy. In Keycloak, exchange types and support levels can vary by version and feature set.

Clearly define:

- Which clients are allowed to request exchange.
- How the client must authenticate.
- Who the input and output tokens represent.
- Whether audience, scopes, and permissions are properly restricted.

Holding a subject token does not grant permission to exchange it for a token for any audience. Nor should you infer that any public client is allowed to exchange just because it received a valid access token.

## 10. Configuration Matrix by Architecture

| Architecture | Client authentication | Capabilities to enable | Points to protect |
|---|---|---|---|
| Web backend | Enabled | Standard flow and PKCE per design | Secret/key, callback transaction, application session |
| BFF | Enabled | Standard flow and PKCE | Tokens on backend, cookies, CSRF, and proxy boundaries |
| SPA direct OIDC | Disabled per public model | Standard flow, PKCE S256 | State/nonce, redirects, XSS, token lifecycle |
| Mobile direct OIDC | Disabled per public model | Standard flow, PKCE S256 | Native callbacks, verifier, and token storage |
| Sync worker | Enabled | Service account/client credentials | Least privilege, audience, credential provisioning and rotation |
| Input-constrained device | Per actual capability | Device flow if supported | Device code, polling, confirming user context |

These choices do not eliminate checks at the API. The API must still verify tokens, audiences, permissions, and resources.

Do not enable service account on an interactive client just in case. If the same application needs separate machine tasks, a separate client can establish clearer operational boundaries.

## 11. What Changes and What Stays the Same When Switching Client Type

### 11.1. From public to confidential

Enabling client authentication makes the client require an appropriate authentication method at the corresponding endpoints. If frontend code still exchanges codes directly, the app may fail or lead developers to embed secrets in the frontend.

Only switch when the architecture already has a component that holds credentials and executes the protocol on the right boundary, such as a backend/BFF.

### 11.2. From confidential to public

Disabling client authentication is not a universal fix for `invalid_client`. First check the method, secret/key, realm, and Client ID.

If genuinely shifting the architecture to a public client, re-audit enabled flows, PKCE, callbacks, and machine-identity capabilities. Do not leave service account settings or broad permissions active beyond the new requirements.

### 11.3. Permissions are not automatically redesigned

Changing client type does not automatically fix roles, client scopes, mappers, or audiences. Nor does it automatically invalidate already-issued tokens across all APIs.

Any transition must check both new tokens and existing active access per system requirements.

## 12. Choosing an Authentication Method for a Confidential Client

Confidential does not mean forcing a single shared secret. You can use secret-based or signature-based methods depending on support and operational design.

Determine:

- Which workload the credential is issued to.
- Where it is stored and read permissions.
- How it is reloaded upon replacement.
- How consumers that have not updated are detected.
- How credential compromise is handled.

Do not place management tokens or realm admin privileges into a business client to replace a broken authentication mechanism. The Admin API and token endpoint serve different responsibilities.

Public clients may still hold sensitive data such as refresh tokens or per-install keys in advanced designs. The word "public" does not mean data needs no protection; it means you must not rely on a shared secret embedded in the distribution as proof of the client's confidential identity.

## 13. Testing Behavior Across Flows

Do not test only a single successful login. You must confirm the configuration rejects disallowed combinations.

| Test | Outcome to confirm |
|---|---|
| Public code flow with S256 and right verifier | Succeeds per configuration |
| Public code flow missing verifier when required | Rejected |
| Confidential code flow missing/wrong client auth | Not issued tokens just for having Client ID |
| Confidential code flow with PKCE but wrong client credential | PKCE does not replace client authentication |
| Refresh token used with unsuitable client | Not accepted outside design bindings |
| Public client requesting client credentials | Not usable as an authenticated machine identity |
| Service account missing role | Does not automatically receive business permissions |
| Device flow before confirmation completes | Pending state is not treated as success |
| Device code expired or denied | Client stops/handles per flow, no infinite polling |
| Direct grant/implicit disabled | Does not operate outside permitted capabilities |
| Access token with right role but wrong audience | API rejects |
| Secret rotated while old tokens are still valid | Access behavior matches policy; do not assume all JWTs are revoked |

Run failure tests in test realms/clients. Keep tokens, codes, verifiers, passwords, and secrets out of unnecessary logs.

## 14. Diagnosing Common Misconceptions

**SPA reports missing secret.** Check whether the client is configured as confidential while the browser exchanges codes directly. Fix the architecture or client type; do not ship the secret via JavaScript.

**Worker authenticates but API returns 403.** Check service account roles, role scope mappings, mappers, audience, and resource conditions. Successful client authentication is not sufficient authorization.

**Refresh fails after rotation.** Check whether consumers reloaded the new credential, authentication method, and refresh token/session state. An old access token still calling APIs does not prove refresh is working.

**Device flow fails repeatedly.** Check enabled capability, client type, authentication requirement, polling cadence, expiration, and user confirmation status.

**Disabling client authentication makes the error go away.** That may just remove a misconfigured constraint. You must confirm public is genuinely the right model, not treat the error disappearing as proof of sound design.

**Enabling all flows for compatibility.** Every flow creates another way to use identity. Only enable capabilities with an identified consumer and purpose.

## 15. Practice Exercise

In a test realm, create separate clients:

```text
learning-spa: public, code flow with PKCE
learning-web: confidential, code flow with PKCE
catalog-sync: confidential, client credentials
```

Perform:

1. Log in with the two interactive clients and observe the differences in the token requests.
2. Confirm the public client does not receive a secret to place in the frontend.
3. Request a machine token with `catalog-sync` and compare the subject context against a user token.
4. Test refresh per the right client type when the flow issues a refresh token.
5. Test a forbidden combination, such as the public client requesting a token via client credentials.
6. Test the API with the right role, a missing role, and the wrong audience.
7. If the environment supports device flow, add a separate client and observe authentication/polling per configuration.

The expected outcome is identifying whether each flow authenticates a user or a client, which credentials are required, and which component can protect those credentials. Public/confidential is a trust boundary; flow selection, scopes, and API checks complete how that boundary is enforced.