# Choosing an Authentication Mechanism by Client Type and Trust Level

A warehouse API receives calls from four sources: an employee web portal, a delivery driver mobile app, a sales service running in a data center, and a partner system sending webhooks. All four must **prove who or which system is sending the request**, yet **the same authentication mechanism should not be forced onto every client type**.

If you embed a `client_secret` inside a mobile app, anyone receiving the install package can extract it. If an overnight job reuses an employee's login token, the job breaks when the employee logs out or the token expires. If a webhook relies solely on an IP range, the API struggles to tell a genuine event from a forged request sent from another network or proxy. **The right choice depends on the execution environment, ability to keep secrets, identity being proven, and blast radius if credentials leak.**

This lesson belongs to the **Identity, Authentication, and Secrets** chapter of the **INTEGRATION_API_FUNDAMENTALS** module. The module's goal is designing APIs as **communication contracts between systems**, from request–response, data, and HTTP to errors, security, reliability, performance, and compatibility. Here we establish a structured process for selecting, explaining, implementing, and testing authentication mechanisms rather than defaulting blindly to "every API uses Bearer tokens."

> **Scope:** This lesson focuses on API-architecture mechanisms and trust models. Domains, endpoints, permissions, lifetimes, and configurations below are **illustrative examples**. No single mechanism fits every system; always align with organizational security policies and platform specifications.

## 1. First, identify what the client actually is

In API communication, **client** refers to any component originating a request—a user-device app, backend service, automated script, hardware device, or partner platform. The word "client" alone **tells you nothing about how much you can trust it**.

| Client type | Where does it run? | Can it reliably hold long-lived secrets? | Identity typically needing authentication |
| --- | --- | --- | --- |
| **Single-page application (SPA)** | JavaScript inside the user's browser | **No**, code and runtime can be inspected/controlled by users | End user via login flow; app is a public client |
| **Web app with backend/BFF** | Browser + organization-operated server | **Backend can**, with proper protection and secret management | User session and, where needed, backend identity |
| **Native/mobile/desktop app** | User's device | **Not by default**; packaged secrets can be extracted | User and public client application |
| **CLI on a personal laptop** | Developer/operator workstation | **Cannot guarantee** protecting a shared client secret | Operating user or device via suitable flow |
| **Smart TV / input-constrained device** | Device with limited keyboard/screen | Usually **no** | Authorizing user, or workload via device mechanism |
| **Backend service-to-service** | Managed servers/containers | **Yes**, given vaults, identities, and access controls | Workload/service identity |
| **Batch worker / scheduler** | Job platform, container, VM | **Yes**, though lifecycle and permissions must be user-independent | Service/job identity |
| **External partner** | Infrastructure operated by another organization | Outside our direct control; may need strong authentication | Provisioned organization/client identity with contracted authorization |
| **Webhook sender** | System pushing events to our receiver endpoint | Depends on sender's secret/key storage | Event source identity and message integrity |
| **IoT device** | Physical hardware, potentially physically accessible | Depends on secure elements, keystores, provisioning | Unique identity per individual device |

### 1.1. Public clients vs. confidential clients

In OAuth, the **public/confidential** distinction hinges on whether a client can **securely keep credentials confidential to authenticate itself to the authorization server**:

- **Public client**: cannot be trusted to hold a long-lived `client_secret`. Browser SPAs and distributed native apps are classic examples.
- **Confidential client**: component in a controlled runtime able to guard client-authentication credentials, such as a managed backend server or service.

This classification **does not mean public clients are "unsafe" or confidential clients are "guaranteed safe."** A compromised backend can still leak private keys; a mobile app with a hardware keystore still cannot turn a shared embedded `client_secret` across all installs into a genuine secret.

**One product can combine both component types.** A web app's browser frontend is a public runtime, while its backend-for-frontend (BFF) is a confidential component. Never equate browser trust with backend trust merely because both belong to the same application.

### 1.2. Client authentication does not equal user authentication

Example:

```text
client_id = "sales-service"  => identifies application
sub = "user-102"             => identifies user in verified context
tenant_id = "tenant-A"       => organization boundary requiring permission check
scope = "reservations:read"  => granted access scope
```

A service can authenticate cleanly via mTLS with **no end user** involved. Conversely, a user can log in via OIDC while the browser lacks credentials to act as a confidential client. APIs must distinguish **application identity**, **user identity**, and **per-resource permissions**.

## 2. Trust is evaluated by boundaries, not labels

A client trusted for one concern may be untrusted for another. Evaluate:

| Question | Why does it matter? |
| --- | --- |
| **Who controls the machine running the client?** | If users or partners control it, assume shipped code/secrets can be inspected. |
| **Can the client protect a private key/secret?** | Determines whether secret, private-key, or workload-credential client auth works. |
| **Is an interactive user present?** | Determines interactive login, authorization code, or machine-only flows. |
| **To whom will the credential be sent?** | Requires binding issuer, audience, and scope to prevent cross-API misuse. |
| **Can the device/process be compromised?** | Shapes token-theft risk, storage choices, and compensating controls. |
| **Can credentials be rotated and revoked?** | Bounds blast radius and recovery speed on leaks. |
| **What privilege and failure impact apply?** | Reading a public catalog differs vastly from confirming payments, exporting PII, or purging data. |
| **Must we know which user a service acts on behalf of?** | Requires trustworthy delegation, not self-declared `userId` fields. |
| **Are anti-replay or message-origin proofs needed?** | May require request/webhook signatures, nonces, timestamps, or sender-constrained tokens. |

### 2.1. Never treat network location as identity proof

"The request came from the internal network," "it was forwarded by the gateway," "its IP is allowlisted," or "it arrived over HTTPS" **does not prove application identity**. TLS protects the channel and authenticates the server; authenticating a TLS client requires **mTLS** or an explicit mechanism. IP allowlists shrink exposure yet break across NAT, proxies, and infrastructure shifts, serving only as **one defense layer** rather than client authentication.

Likewise, headers like `X-User-Id: admin` or `X-Client-Name: trusted-service` sent by callers carry zero trust unless rebuilt by a verified component at a protected network boundary.

### 2.2. Map threats before picking a mechanism

For every client, assess at least:

1. **Credential theft:** tokens/secrets stolen from source code, logs, devices, CI/CD, or servers.
2. **Client impersonation:** callers forging `client_id` or application-name headers.
3. **User session hijacking:** XSS, session fixation/hijacking, or token theft on user devices.
4. **Replay:** valid requests or webhooks replayed outside original intent.
5. **Wrong-target token misuse:** access tokens minted for API A presented to API B.
6. **Privilege abuse:** valid identities accessing out-of-scope resources, tenants, or actions.
7. **Availability loss:** authorization server, JWKS, introspection, or secret store outages.
8. **Loss of traceability:** missing actor/client provenance blocking accurate forensics and revocation.

No authentication method eliminates all these threats alone. Pair your choice with authorization checks, input validation, monitoring, and secret management.

## 3. Mechanism selection table by client type

| Scenario | Typically appropriate approach | What to avoid |
| --- | --- | --- |
| User-authenticated SPA | **Authorization Code + PKCE** with safe redirects; consider BFF to keep tokens out of browsers | Legacy Implicit flow, embedding `client_secret` in JavaScript |
| Web app with server | **OIDC/OAuth Authorization Code** with session protection and PKCE; backend holds confidential credentials; session cookies for browser where suitable | Leaking access/refresh tokens in HTML, URLs, or logs |
| Native/mobile app | **Authorization Code + PKCE** via system browser and registered redirects; public client | Embedding shared secrets; collecting passwords in discouraged embedded webviews |
| CLI with browser available | **Authorization Code + PKCE** via localhost redirect or supported flow | Embedding shared client secrets or asking users to hand passwords to the CLI |
| Input-constrained device / headless CLI | **OAuth Device Authorization Grant** when supported by provider and product | Treating device codes as permissions or skipping second-device confirmation |
| Backend service calling another API | **Client Credentials** with proper client auth: workload identity, mTLS, `private_key_jwt`, or tightly managed secrets | Borrowing an operator's personal access token for background jobs |
| B2B partner | OAuth client credentials, mTLS, or request signatures per agreed profile; dedicated per-partner permissions | One shared API key across all partners and operations |
| Inbound webhooks | **Message signatures** (e.g., HMAC or asymmetric) with anti-replay; or mTLS when supported by both sides | Trusting payloads based only on hard-to-guess callback URLs or IP allowlists |
| IoT device | **Per-device** keys/credentials, provisioning, and rotation; mTLS/hardware keys where feasible | Baking one shared secret key into all devices |
| Simple, limited-access API | Scoped, quota-limited, rotated API keys can suffice in suitable environments | Treating API keys as automatic proxies for user identity and object permissions |

Use this table as a starting point. Final selection depends on existing identity platforms, compliance rules, credential-loss models, resource permissions, SDKs, operational readiness, and failure behavior.

## 4. Decision flow: is a user present, and can secrets be kept?

```mermaid
flowchart TD
    A["Client needs to call API"]
    U{"Is an end user actively<br/>authorizing / logging in?"}
    D{"Can the runtime keep<br/>client credentials secret?"}
    B{"Does browser app have<br/>a managed backend?"}
    C["Authorization Code + PKCE<br/>public client, proper token handling"]
    E["OIDC/OAuth Authorization Code<br/>BFF/session, backend guards credentials"]
    F{"Device unable to open<br/>a convenient browser?"}
    G["Device Authorization Grant<br/>if provider supports"]
    R["Redesign trust boundary:<br/>short-lived tokens, user flow, or per-device identity"]
    M{"Is it a webhook/event push<br/>from an external system?"}
    W["Signature or mTLS<br/>verify sender + anti-replay"]
    S["Machine identity<br/>client credentials / workload identity"]
    A --> U
    U -->|"Yes"| B
    B -->|"Yes"| E
    B -->|"No"| F
    F -->|"Yes"| G
    F -->|"No"| C
    U -->|"No"| M
    M -->|"Yes"| W
    M -->|"No"| D
    D -->|"Yes"| S
    D -->|"No"| R
```

This is a **conceptual selection guide**, not a normative OAuth algorithm. The branch where secrets cannot be kept **has no default machine-authentication workaround**: redesign the trust boundary using server-brokered short-lived tokens, interactive user login, per-device identities, or reduced privileges. **API keys are also secrets when used for authentication**; consider them only when keys can be protected to match the threat model, never as an escape hatch for clients unable to keep secrets.

## 5. SPAs and web apps: choose browser-safe login flows

An SPA shipped to browsers must never contain:

```javascript
// DO NOT DO THIS: secret embedded in user-distributed JavaScript.
const clientSecret = "shared-secret-for-all-users";
```

Anyone receiving the app can inspect bundles and network traffic. Minification and obfuscation never turn a shared secret into a real secret.

### 5.1. Authorization Code + PKCE for public clients

When supported by OAuth/OIDC, **Authorization Code + Proof Key for Code Exchange (PKCE)** is the baseline choice for SPAs and native apps with user login. Conceptual flow:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser SPA
    participant AS as Authorization Server
    participant API as Warehouse API
    B->>B: Generate code_verifier + code_challenge, state
    B->>AS: Redirect /authorize with PKCE and redirect_uri
    AS->>U: Authenticate/consent per policy
    U-->>AS: Complete
    AS-->>B: Redirect with authorization code and state
    B->>B: Verify state and redirect
    B->>AS: Exchange code + code_verifier at token endpoint
    AS-->>B: Access token per granted permissions
    B->>API: GET /reservations with Bearer access token
    API->>API: Validate token + resource authorization
    API-->>B: 200 or published error
```

**PKCE** mitigates authorization code interception: the party exchanging the code must prove knowledge of `code_verifier` matching the initial challenge. It **does not replace** redirect URI checks, `state` against CSRF/response mix-ups, `nonce` when OIDC requires it, browser XSS defenses, or API permission checks.

Never use **Implicit Grant** merely because "the client runs in a browser." Avoid having an SPA collect raw usernames/passwords and trade them directly via legacy password grants. Prefer standard login flows supported by your authorization server and current policies.

### 5.2. PKCE does not turn an SPA into a confidential client

Common misunderstandings:

- Publicly known `client_id` **is not a secret credential**.
- A per-session `code_verifier` needs protection during the **active exchange**, not as a global `client_secret`.
- Having PKCE does not stop malicious same-origin scripts from reading tokens held by an SPA.
- Having HTTPS does not protect tokens from XSS or malicious browser extensions.

When browsers must hold access tokens, shorten lifetimes and scopes, harden against XSS, keep tokens out of URLs and logs, and design reload/logout lifecycles carefully. No browser token storage is "100% immune": `localStorage` is exposed to same-origin XSS JavaScript, while in-memory storage trades off reload/refresh behavior.

### 5.3. BFF: keep tokens on the server, keep sessions in the browser

With a **Backend-for-Frontend (BFF)**, the browser interacts with its backend using a session cookie; the backend executes OAuth/OIDC and calls resource APIs using server-protected access tokens.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant F as Sales App BFF
    participant AS as Authorization Server
    participant API as Warehouse API
    U->>B: Open app
    B->>F: Initiate login
    F->>AS: Authorization Code flow / PKCE per config
    AS-->>F: Code delivered via redirect
    F->>AS: Exchange code and receive tokens
    F-->>B: Set protected session cookie
    B->>F: GET /app/reservations (with session cookie)
    F->>F: Verify session and app permissions
    F->>API: GET /v1/reservations + access token
    API-->>F: Response per contract
    F-->>B: Permitted data
```

Benefits: access/refresh tokens stay out of browser JavaScript, and the backend manages secrets and token rotation. Trade-offs: the BFF must defend **session cookies, CSRF, CORS, context-appropriate SameSite/Secure/HttpOnly flags**, prevent session fixation, and handle logout/timeouts. Evaluate backend scaling, availability, and trust boundaries.

**HttpOnly** limits JavaScript cookie reads, yet **does not stop CSRF** or neutralize every XSS impact. `SameSite` helps, without acting as an authorization mechanism.

### 5.4. Distinguish OIDC login from calling resource APIs

- OIDC **ID tokens** let clients verify user login details under OIDC rules.
- OAuth **access tokens** target **resource APIs** and must be validated by resource servers for issuer, audience, scope, and profile.
- Never put an ID token minted for `sales-web` into `Authorization: Bearer` for `warehouse-api` just because both are JWTs.

When a web app logs in users and its backend calls downstream services, clarify which token proves **user identity**, which grants **resource API access**, and which belongs strictly to the backend.

## 6. Native apps, desktop apps, and CLIs: public clients despite installation

Mobile and desktop applications ship as distributed binaries. Encrypting or obfuscating a `client_secret` inside binaries only slows extraction; it **never provides confidential-client security**.

### 6.1. Native Authorization Code + PKCE

Sound design:

1. App generates fresh `code_verifier` and `code_challenge` per session.
2. Launches the **system browser / OS authentication flow** so users sign in directly with the identity provider; avoid arbitrary embedded webviews that expose passwords or violate platform guidelines.
3. Authorization server redirects strictly to registered, controlled URIs.
4. App validates `state` and preconditions, exchanging the authorization code with `code_verifier`.
5. APIs accept only access tokens matching audience/scope, then enforce object-level authorization.

Redirect URIs may use custom schemes, claimed HTTPS/app links, or loopback addresses per app type and platform guidance. Each carries specific risks: rogue apps might hijack custom schemes; loopback ports need careful handling; claimed HTTPS requires domain ownership and association configs.

PKCE protects redirects from code interception, yet never replaces redirect validation, client configuration, on-device token protection, or step-up authentication for sensitive actions.

### 6.2. Storing tokens on devices

Depending on platform, use **OS-provided credential storage** instead of plaintext files in app directories. Because tokens can still be extracted if a device or process is compromised:

- Minimize lifetimes and scopes; consider refresh token revocation and rotation.
- Never store raw user passwords inside the app just to call APIs.
- Keep tokens out of crash reports, logs, clipboards, and share links.
- Handle logout, account switching, and lost devices.
- Treat device attestation or integrity signals strictly as **supplementary signals**, never replacing authentication/authorization.

### 6.3. Browser-capable CLIs vs. headless CLIs

If a developer workstation CLI can launch the system browser, Authorization Code with PKCE and loopback redirects works cleanly. For browserless environments or input-constrained devices, evaluate **Device Authorization Grant** when supported by the provider.

Device flow experience example:

```text
CLI displays:
  Open https://login.example.test/activate
  Enter user code: WXYZ-ABCD

User opens URL on a trusted device, signs in,
reviews requested permissions, and approves the right app.

CLI receives tokens only after the authorization server confirms approval.
```

**Device codes are not access tokens.** Clients must respect lifetimes, polling intervals, `authorization_pending`, `slow_down`, and terminal errors per specification. Warn users against entering device codes sent from untrusted prompts, as device flows can be abused in phishing attacks.

When a CLI runs non-interactively such as in a CI pipeline, **device flow is the wrong automation choice**. Use workload identity and machine-to-machine authentication instead.

## 7. Backends and schedulers: use workload identity, do not borrow user tokens

A `sales-service` needs to call `warehouse-api` hourly to sync reservations. This is **machine-to-machine (M2M)**: no user signs in per request.

### 7.1. Client Credentials Grant

OAuth **Client Credentials** fits when a confidential client receives permissions under an application identity. Example token request using safely managed credentials:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64-client-credential>

grant_type=client_credentials&scope=reservations%3Aread
```

The header **illustrates one client authentication method**; the placeholder is not a real credential. HTTP Basic carries Base64-encoded credentials (**not encrypted**), requiring TLS and zero secret logging. Authorization servers may support `private_key_jwt`, mTLS, or other alternatives to shared client secrets.

Illustrative token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reservations:read"
}
```

The client calls `warehouse-api` with this access token within its granted scope. `expires_in: 900` is an example, not a universal TTL. The API **must not** assume the caller is a specific user just because a client credentials token carries `client_id`.

### 7.2. Workload identities avoid long-lived static secrets

Where supported by infrastructure, workloads can obtain short-lived identities/credentials from the runtime platform instead of storing fixed shared secrets in configs. Common options include:

- Runtime-issued identities trusted by the authorization server.
- Exchanging short-lived, issuer/audience-bound assertions for API access tokens.
- mTLS with per-workload certificates and keys.
- `private_key_jwt` client authentication with private keys guarded in keystores/HSMs or secret managers.

**There is no magic in "managed identity."** APIs must still validate token/identity audience, expiry, permissions, and tenant. Operations must bind workloads accurately to deployments, private keys, rotation, revocation, and audits.

### 7.3. mTLS: authenticating connection endpoints

With **mutual TLS**, both endpoints of a TLS connection authenticate via certificates. It fits well when both parties manage certificates, trust anchors, key lifecycles, and transport policies.

Keep in mind:

- mTLS identifies the **authenticated TLS endpoint**, not an end user behind a service.
- If mTLS terminates at a gateway, the backend needs a **protected path and identity context**; client-sent headers never substitute for mTLS verification.
- Expired, revoked, or wrong-CA/wrong-identity certificates must fail per policy.
- **mTLS client authentication** and **mTLS sender-constrained access tokens** are related yet distinct: one authenticates the client at the token endpoint/transport, while the other binds access token usage to that matching certificate/key per profile.

### 7.4. Private-key JWT vs. client secret

With client secrets, the authorization server verifies a shared secret. With `private_key_jwt`, the client signs an assertion proving possession of a private key per profile, and the authorization server validates signature, issuer/audience/timestamps, and anti-replay.

Key differences:

| Criterion | Shared client secret | `private_key_jwt` / asymmetric keys |
| --- | --- | --- |
| Sensitive material | Both sides must protect the secret | Client holds private key; verifier holds public key / trust material |
| Distribution | Simple for small integrations, yet risks leaks in configs/pipelines | Requires key management, public keys, and rotation support |
| Revocation/rotation | Coordinated secret swap | Manage key IDs, key pairs, and trust configs |
| Widely distributed public clients | Unsuitable for shared secrets | Does not fix public-client trust if private key ships in binaries |
| Identity assurance | Depends on protecting secret and client auth | Depends on protecting private key and proper assertion verification |

Never conclude "JWT is safer than a secret" if the private key still gets bundled into public apps or printed in logs.

## 8. API keys: when are they enough, and when are they not?

An **API key** is typically a secret string issued to a client/organization for authentication or quota/identification per contract. It fits simple integrations with constrained privileges where full OAuth is unnecessary.

Example:

```http
GET /v1/catalog/items HTTP/1.1
Host: api.partner.example
X-API-Key: <partner-api-key>
Accept: application/json
```

`X-API-Key` here is an **application header**, not a universal standard HTTP authentication scheme. APIs must document header names, provisioning, and error behavior. Enforce TLS, avoid query strings whenever possible, and bound keys by partner, environment, permission/quota, and lifetime.

### 8.1. Strengths and limitations

**Strengths:** simple for managed server clients, issuable per partner, quickly revocable, and convenient for quota metering.

**Limitations:**

- Anyone stealing a key can reuse it until blocked or expired.
- Static keys do not authenticate **end users** or per-user request intent.
- Sharing one key across devices hinders individual revocation and attribution.
- Keys lack standardized OAuth delegation/scope semantics, though APIs can enforce custom permission models.

### 8.2. Avoid equating API keys with OAuth access tokens

A system might use an API key to identify a partner during token issuance, or accept an API key directly at a resource server. Those designs have **different trust and permission models**—do not swap header names and assume equivalence.

For APIs handling payments, inventory mutations, or personal data, favor strong identities, time/audience-bounded tokens, granular authorization, and anti-replay instead of long-lived, broad-permission API keys.

## 9. Webhooks: authenticating origin and blocking unintended replay

Webhooks invert the call direction: partners send `POST` requests to our endpoint to push events. **Knowing the webhook URL is never authentication.** Relying solely on a secret embedded in the URL risks leaking it in logs or configs.

A widespread profile **signs the raw request body** with a shared secret (HMAC) or asymmetric key; the receiver verifies the signature **before trusting** the event.

### 9.1. Signed webhook contract example

```http
POST /v1/webhooks/order-updates HTTP/1.1
Host: api.sales.example
Content-Type: application/json
X-Webhook-Id: evt_9021
X-Webhook-Timestamp: 1795770000
X-Webhook-Signature: v1=<hex-hmac-placeholder>

{
  "eventId": "evt_9021",
  "eventType": "order.paid",
  "orderId": "order-1042"
}
```

Example convention: sender and receiver share a secret per partner/endpoint. HMAC is computed via an agreed algorithm over an **explicit canonical input**, such as `timestamp + "." + rawBodyBytes`. Never re-serialize parsed JSON before checking signatures if signing used raw body bytes, because whitespace, key order, and encoding can change.

Receiver workflow:

1. Resolve sender configuration and **valid provisioned keys**, never trusting arbitrary key IDs without validation.
2. Validate body size, content type, timestamp, and signature format.
3. Recompute MAC/signature over **exact contracted bytes and format**; use constant-time comparison to avoid timing leaks where applicable.
4. Enforce a **time window** against replay and store/deduplicate `eventId` per partner scope.
5. Only after verifying the signature, trust event data within contract limits; still validate schema, state, and permissions.
6. Support retries/deduplication because webhooks legitimately retry when responses drop.

**Timestamps alone do not stop replay:** a valid message can be replayed repeatedly inside the allowed time window. Deduplicate `eventId` or use equivalent nonce controls per risk model. Conversely, never trust an unverified `eventId` from a forged request—verify origin before updating business state.

### 9.2. IP allowlists and mTLS are supplementary layers

Partners may also support IP allowlists, mTLS, or private links. These reduce exposure yet interact with proxies/NAT, certificate lifecycles, load balancers, failovers, and termination boundaries. **Never rely solely on IP allowlists** for high-value transactions.

Webhook signatures prove origin and integrity within the secret/key scope, yet **do not guarantee business validity**. Consumers still must handle duplicates, out-of-order deliveries, tenant checks, and referenced entities.

## 10. Access tokens: JWT vs. opaque is a separate decision from client type

Once a client obtains a credential/token, the resource API still must validate it. Two common forms:

| Token | Typical verification | Benefits | Trade-offs |
| --- | --- | --- | --- |
| **Signed JWT access token** | Verify signature, issuer, audience, expiry, profile, and claims | Resource server can verify locally, cutting online dependencies when configured properly | Instant revocation is harder while unexpired; JWKS rotation and claim semantics require discipline |
| **Opaque / reference token** | Introspection or lookup in token-issuing infrastructure | Easy centralized control of token state per design | Introspection latency, caching, and availability become operational concerns |

**JWT is a format, not a login method restricted to mobile or backend.** Web, native, and service clients can all use authorization-server access tokens; token format depends on provider architecture and validation requirements, not whether a client is trustworthy.

### 10.1. Never decode a JWT and let it pass unchecked

This is an **illustrative token payload, not a signed or usable token**:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-102",
  "aud": "warehouse-api",
  "exp": 1795773600,
  "scope": "reservations:read reservations:confirm",
  "client_id": "sales-web",
  "tenant_id": "tenant-A"
}
```

The resource server must:

- Accept only **issuers and signing algorithms allowed by trust config**; verify signatures with matching keys.
- Verify `aud` targets **warehouse-api**, rejecting tokens meant for other services.
- Check `exp`, plus `nbf` if present, with bounded clock skew; enforce `iat`/token age if required by policy.
- Interpret scopes/claims per **issuer semantics**. `tenant_id` is trustworthy only within verified issuer, config, and published permission scope.
- Enforce **object-level authorization** on real resources rather than stopping at `reservations:confirm`.
- Reject arbitrary JWKS URLs or algorithms specified by the token outside configuration.

For opaque tokens, confirm the token is **active** and matches appropriate client/subject and audience/scope. Introspection caching boosts performance while delaying revocation; define behavior when the authorization server fails to respond.

### 10.2. Bearer vs. sender-constrained tokens

**Bearer tokens** allow anyone holding the token to present it within scope. Short lifetimes and TLS shrink risk without eliminating stolen-token exposure.

Some systems use **sender-constrained tokens**, binding tokens to mTLS certificates or keys via **DPoP** per supported profiles. The API must then check **per-request proof of key possession**, token binding, and anti-replay rules. **Adding a DPoP header without verifying the proof** gives zero protection.

Sender-constrained tokens fit high-risk threat models while adding complexity to SDKs, cert/key storage, proxies, and key rotation. If an attacker takes over the runtime holding the keys, effective protection still depends on key-storage isolation and usage limits.

## 11. Secrets and authentication keys must have lifecycles

Calling a client "confidential" does not mean it can store secrets forever. Policies must cover:

| Stage | Mandatory questions |
| --- | --- |
| **Provisioning** | Who issues client identities/keys, and how are owners and scopes verified? |
| **Storage** | Which vault/KMS/keystore holds them, who can read them, and are dev/staging/prod isolated? |
| **Distribution** | Do credentials touch pipelines, artifacts, emails, or logs; are delivery channels protected? |
| **Usage** | Restricted to exact issuer/audience/endpoints? Are rate limits and anomaly detection active? |
| **Rotation** | Are overlap windows and zero-downtime transitions supported? |
| **Expiration** | How long do tokens/keys live, and where is expiry checked? |
| **Revocation** | If a device/partner is compromised, can individual clients/keys/devices be disabled? |
| **Auditing** | Are client ID, action, and outcome logged without logging **secret values**? |

### 11.1. Keep credentials out of unsafe locations

Avoid:

```text
https://api.warehouse.example/v1/orders?api_key=<secret>
git repository containing production client_secret
log: Authorization: Bearer eyJ...<full-token>
public webhook URL carrying private signing key
shared root credential used across all tenants
```

URLs land in browser histories, proxy/access logs, referrers, and analytics. `Authorization` headers leak on misconfigured logging; redact before writing. **Environment variables are not automatically secure secret managers** because they still leak via deployment configs, dumps, and process inspection.

### 11.2. Test rotation as an operational workflow

Example rotating a confidential client's public key:

1. Register the new key, public key, and key ID per trust policy.
2. Allow a brief overlap window while services deploy the new key.
3. Switch the service to sign assertions with the new key.
4. Verify token endpoint and API calls succeed.
5. Revoke the old key once confirmed no clients still rely on it.
6. Record the change in audits and watch for abnormal authentication errors.

Never print new secrets **into logs to verify rollout**, and never disable signature checks when rotation fails.

## 12. When a service calls on behalf of a user

This scenario often invites the wrong flow. Employee `user-102` logs into the sales app; the backend must call the warehouse API to confirm a reservation. Three identities must stay separate:

```text
User:        user-102
Frontend:    sales-web
Backend:     sales-service
Target API:  warehouse-api
```

### 12.1. Never use client credentials to "impersonate" a user

Client credentials authenticate the **application/workload**. If the backend sends:

```json
{
  "actingUserId": "user-102",
  "reservationId": "res_8472"
}
```

the body merely **claims** a user without proving valid delegation. When authorization depends on the user, use an authorization-server-backed mechanism like **token exchange / on-behalf-of**, or a verified grant with appropriate scope and audience.

### 12.2. Two legitimate yet distinct designs

| Design | Principal seen by API | When it fits |
| --- | --- | --- |
| **User-delegated access** | User and client/service per verified claims | Action must reflect the employee's personal permissions |
| **Service-authorized command** | Service/workload using its own contracted permissions | Action is delegated to the service under business policy, without needing user tokens downstream |

With service-authorized commands, the backend must **verify the user's request itself** before issuing the command, while downstream enforces service permissions on the resource/tenant. Audits must record the real actor and, if applicable, **verified** `onBehalfOf` context—never blindly trusting user IDs inside event payloads.

### 12.3. Assurance requirements can vary by action

Reading a product catalog and confirming a high-value transaction may require **different assurance levels**. Sensitive actions may demand MFA/step-up authentication; policy must define which signals prove assurance and for how long—never trusting a caller-supplied `X-MFA: true` header.

## 13. Designing HTTP error contracts for authentication

Proper authentication also needs error responses guiding clients to **re-login, fetch a new token, fix permissions, or stop**.

| Scenario | Typically appropriate HTTP status | Consumer behavior |
| --- | --- | --- |
| No credentials sent to protected resource | `401 Unauthorized` | Start authentication flow per contract |
| Expired/invalid bearer token | `401 Unauthorized` | Fetch valid token per flow; do not endlessly retry old token |
| Authenticated, lacks action permission | `403 Forbidden` | Stop or adjust permissions; do not treat token refresh as an automatic fix |
| Object in another tenant hidden by policy | `404 Not Found` may apply | Never infer existence from error details |
| Token endpoint receives `invalid_client` | Status and body per OAuth token endpoint | Fix client auth/secret/registration; do not mechanically apply resource API rules |
| Token endpoint receives `invalid_grant` | Status and body per OAuth | Handle expired/reused grant or bad redirect; never loop infinitely |
| API rate-limited | `429 Too Many Requests` if applicable | Backoff/quota handling; not an identity error |
| Auth dependency temporarily down | `5xx` per failure type | Fail per policy, bounded retries; never fail open |

### 13.1. `401` and WWW-Authenticate

Example invalid token at resource server:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="warehouse", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/authentication-failed",
  "title": "Unable to authenticate request",
  "status": 401,
  "code": "AUTHENTICATION_FAILED"
}
```

`WWW-Authenticate` is central to HTTP authentication; `code` in the body is a **Problem Details extension**, not a replacement for the challenge. When **no credentials are sent**, bearer challenges should avoid claiming `invalid_token` as if a token had been presented.

### 13.2. `403` does not mean log in again

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/insufficient-permission",
  "title": "Not permitted to confirm reservation",
  "status": 403,
  "code": "INSUFFICIENT_PERMISSION"
}
```

If an authenticated caller lacks permission for `res_8472`, refreshing the token usually **grants no extra permissions**. Clients must not resend continuously, nor should errors expose internal tenant structures or complete lists of missing permissions if policy forbids.

### 13.3. Problem Details, retries, and message safety

With `application/problem+json` (RFC 9457), `type`/`title`/`status`/`detail` describe the error while `code` is app-defined. Clients should branch on HTTP status and stable codes/types, **never parsing localized prose**.

Error bodies must never contain raw tokens, private keys, client secrets, sensitive stack traces, or other tenants' info. `requestId` helps correlate logs, yet is not authentication proof.

## 14. Authentication must pair with authorization and auditing

**Authentication** answers "which identity does the sender hold valid proof for?". It never answers "what may they do on which object?".

In the warehouse API:

```text
Authenticated client:
  sales-service, tenant-A

Requested action:
  confirm reservation res_8472

Authorization must verify:
  - Scope/permission for reservation.confirm
  - Tenant and warehouse of res_8472
  - Service permissions or verified delegated user permissions
  - Reservation state and precondition/concurrency

Audit must record:
  - Real authenticated actor
  - Client/service and verified on-behalf-of if applicable
  - Action, resource, tenant, outcome, requestId
```

Even **valid mTLS, DPoP, or JWTs** will not stop **BOLA/IDOR** if the API lets callers swap path IDs to touch another tenant's orders.

### 14.1. Protect per-resource permissions

`GET /v1/reservations/res_8472` must not succeed merely because the token carries `reservations:read`; the server must verify **`res_8472` lies within the principal's authorized scope**. Unpredictable IDs and internal networks do not replace this check.

### 14.2. Audit accurate actors and real outcomes

For M2M client credentials, audits generally record the **service actor**. For delegated user tokens, audits record the **user subject** and acting client/service. For signed webhooks, audits record the **verified partner source** after signature verification, event ID, and processing outcome.

An async job accepted with `202 Accepted` must be distinguished from a job that **succeeded** or **failed**. Retries and deduplication must never appear as two independent successful business commits when only one occurred.

## 15. Operability: timeouts, caching, and identity provider outages

### 15.1. Never fail open when validation cannot run

If introspection endpoints or JWKS refreshes fail, resource APIs must not blindly accept unverified tokens just to keep `200` rates high. Enforce a **fail-closed** policy when authentication cannot be verified, relying only on **trusted, unexpired cached keys/entries** within published limits and predesigned fallbacks.

### 15.2. Bound token and authorization caches

Caching introspection/token validation cuts latency, provided you account for:

- TTL, token expiry, and revocation rules; **never cache permits beyond revocation policy**.
- Cache keys including issuer, audience, token fingerprint, client, subject, and permission scope as designed.
- Changes to roles, tenants, per-resource permissions, and underlying data.
- Environment/tenant separation; never reuse a `permit` decision across objects.

**Authn caching is not authz caching.** A token remaining valid does not guarantee roles or reservation permissions haven't changed.

### 15.3. Prevent token endpoint retry storms

When multiple workers hit `401` simultaneously on token expiry, concurrent refreshes can spike load. On backends, cache tokens by client/audience/scope, coordinate refreshes, add jitter/backoff, and cap attempts. On public clients, follow refresh token rotation rules and never share tokens across users/sessions.

An already-sent business `POST` that timed out **must not be retried blindly** solely because a new token arrived. Authentication retries and transaction retries are separate problems; side-effecting commands require idempotency/reconciliation.

### 15.4. Changing authentication mechanisms can be a breaking change

Migrating an API from API keys to OAuth, static secrets to mTLS, or enforcing PKCE can require:

- Consumer SDK/client upgrades and new deployment configs.
- Registering clients/issuers/audiences, scopes, or certificates.
- New credential provisioning and revocation workflows.
- Updated error handling, refresh, and retry logic.
- Parallel transition periods, contract tests, and deprecation timelines for legacy schemes.

Never enforce a mandatory new header across all consumers overnight without a migration plan, regardless of security intent.

## 16. OpenAPI specification and application example

Suppose Warehouse API serves two groups: **user-delegated clients** and **M2M services**. OpenAPI 3.1 can express protocol-level security schemes:

```yaml
openapi: 3.1.0
info:
  title: Warehouse API
  version: "1.0"
components:
  securitySchemes:
    userOAuth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://auth.example.test/oauth2/authorize
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            reservations:read: Read authorized reservations
            reservations:confirm: Confirm authorized reservations
    serviceOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            inventory:read: Read stock for integrations
    partnerApiKey:
      type: apiKey
      in: header
      name: X-API-Key
paths:
  /v1/reservations/{reservationId}:
    get:
      security:
        - userOAuth: [reservations:read]
      parameters:
        - name: reservationId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200": {description: Authorized reservation}
        "401": {description: Invalid authentication}
        "403": {description: Insufficient permissions on reservation}
        "404": {description: Not found or not disclosed}
  /v1/inventory:
    get:
      security:
        - serviceOAuth: [inventory:read]
      responses:
        "200": {description: Inventory result}
        "401": {description: Invalid authentication}
        "403": {description: Insufficient permissions}
```

This is a **condensed example**: it omits response schemas, request payloads, Problem Details, token endpoint error profiles, pagination, timeouts, idempotency, and auditing. It **does not imply every API must support all three schemes simultaneously**, and `partnerApiKey` is not bound to any operation above.

Important note: OpenAPI declares OAuth flows and scopes, yet **cannot capture every PKCE constraint, BFF session detail, client authentication method, mTLS setup, or object-level authorization rule**. Those require architecture/client-registration docs and contract tests.

### 16.1. Security profile per consumer

| Consumer | How credentials are obtained | API accepts | Permissions and auditing |
| --- | --- | --- | --- |
| `sales-web` SPA | User Authorization Code + PKCE; or via BFF | User access token or BFF session per trust boundary | Tenant, reservation scope, user actor |
| `delivery-mobile` | Native Authorization Code + PKCE | Access token for warehouse-api | Only assigned deliveries |
| `inventory-sync` worker | Client credentials + workload identity | Service access token with `inventory:read` | Workload actor, never spoofing a user |
| `partner-erp` server | OAuth M2M/mTLS per agreement | Sufficiently scoped access token / connection identity | Dedicated tenant and per-partner audit |
| `billing-webhook` sender | Per-partner signature + timestamp + event ID | Verified webhook signature | Partner source, replay check, event outcome |

Treat every row as a **contract profile**: registration details, environments, trust anchors, scopes, failure behavior, TTLs, secret lifecycles, tenant checks, and object permissions.

## 17. Testing mechanism selection and trust boundaries

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| AUTH-01 | SPA bundle contains `client_secret` | Violation detected; shared secret never shipped in JS |
| AUTH-02 | Public client logs in via valid Authorization Code + PKCE | Code exchanges only with matching verifier and registered redirect |
| AUTH-03 | Wrong PKCE verifier or reused authorization code | Token endpoint rejects per profile |
| AUTH-04 | OAuth callback has mismatched `state` | Client refuses callback |
| AUTH-05 | OIDC ID token sent as access token to warehouse-api | API rejects for wrong audience/profile |
| AUTH-06 | Native app attempts using binary-embedded shared secret | Secret not accepted as confidential-client proof |
| AUTH-07 | Native app uses system browser + valid redirect | Completes login for right app/session; PKCE/state protected |
| AUTH-08 | Device flow not yet approved by user | CLI gets no token; polls per defined interval |
| AUTH-09 | Device flow approved for wrong client/context | No permissions granted outside verified context |
| AUTH-10 | Scheduler uses expired employee token | Must not depend on user tokens; use M2M workload identity |
| AUTH-11 | Client credentials token carries another API's audience | Warehouse API rejects |
| AUTH-12 | JWT with bad signature or disallowed algorithm | Resource API rejects without trusting decoded payload |
| AUTH-13 | Revoked opaque token | Introspection/cache rejects per policy within committed window |
| AUTH-14 | Valid token missing action scope | `403` per contract; permissions never auto-granted |
| AUTH-15 | Valid scope, reservation belongs to another tenant | Access blocked; prevents BOLA/IDOR |
| AUTH-16 | API key sent in URL query | Profile violation detected; exposed key protected/rotated |
| AUTH-17 | Same API key shared by two partners | Violates per-identity isolation; detected and split |
| AUTH-18 | mTLS client cert has wrong issuer/identity or is expired | Connection/client auth rejected |
| AUTH-19 | Client self-sends `X-Authenticated-User` | Gateway/service never trusts it as principal |
| AUTH-20 | DPoP proof mismatches request/token or is replayed | API rejects when sender-constrained profile active |
| AUTH-21 | Webhook has valid body but bad signature | Rejected without business updates |
| AUTH-22 | Signed webhook replayed with same event ID | No duplicate side effects; accurate audit count |
| AUTH-23 | Webhook timestamp outside allowed window | Rejected per anti-replay policy |
| AUTH-24 | Webhook sends JSON differing in bytes from signed input | Signature over raw bytes fails |
| AUTH-25 | Backend holds service token yet body self-declares admin user | Unverified delegation rejected |
| AUTH-26 | BFF has HttpOnly cookie lacking CSRF defense | Cookie/CSRF checks block invalid cross-site actions |
| AUTH-27 | Token/JWT/secret appears in logs | Redaction and leak remediation per policy; zero raw secrets stored |
| AUTH-28 | JWKS/introspection endpoint temporarily errors | Never fails open; cache/trust and response follow policy |
| AUTH-29 | Client key rotation mid-rollout | Overlap and revocation execute cleanly as planned |
| AUTH-30 | Valid token, audit actor pulled from request body | Wrong actor source flagged; spoofed identity never logged |
| AUTH-31 | Concurrent workers refresh token before expiry | No token endpoint stampede; proper deadlines/backoff |
| AUTH-32 | Committed POST request times out at client | Retries follow idempotency/reconciliation, not merely fresh token |

### 17.1. Given–When–Then

```text
AC-AUTH-01: Public client holds no shared secret
Given SPA sales-web is distributed to browsers
When  login configuration is inspected
Then  no shared client_secret is embedded in browser code
And   authorization code flow uses PKCE and registered redirects

AC-AUTH-02: Service identity matches audience
Given inventory-sync is a workload granted inventory:read
When  the worker calls warehouse-api with an access token for another API
Then  warehouse-api rejects authenticating that token
And   discloses no inventory data or tenant details

AC-AUTH-03: Webhook verified prior to processing
Given webhooks require a signature and event ID per contract
When  the receiver gets a notification with an invalid signature
Then  no business logic executes
And   the error is logged safely without printing secrets or full tokens

AC-AUTH-04: Scope does not replace object permissions
Given a principal has reservations:confirm and belongs to tenant-A
When  the principal requests confirming a tenant-B reservation
Then  the request is denied per 403/404 policy
And   the reservation stays unchanged with appropriate audit recorded
```

Tests must observe outcomes across **resource server, token endpoint, database, queue, audit, and gateway** in authorized environments. Do not check `401`/`403` statuses alone; verify zero unauthorized side effects and zero leaked credentials.

## 18. Decision-making scenarios

### Scenario 1 — "Obfuscated secret inside mobile app"

A team proposes embedding one `client_secret` across all Android/iOS builds and treating the app as a confidential client.

**Resolution:** Inappropriate. Distributed user installs cannot guard shared secrets. Use a **public client with Authorization Code + PKCE** and OS token storage; protect per-user/per-device access and narrow token scope.

### Scenario 2 — "SPA needs to call APIs directly"

A pure JavaScript web app must authenticate users and call the warehouse API.

**Resolution:** Authorization Code + PKCE for SPAs works when supported by the authorization server, provided token handling, XSS defenses, and redirect checks are solid. If browser token risk is too high and a managed backend is available, evaluate **BFF** while defending sessions and CSRF.

### Scenario 3 — "Cron job uses an admin's token"

A nightly job uses an admin employee's refresh token to read inventory.

**Resolution:** This is a machine task. Use **workload identity / client credentials** with `inventory:read` and dedicated job permissions; audit under workload identity. Avoid coupling background tasks to an individual's login lifecycle.

### Scenario 4 — "Shared API key for all partners"

Three partners share one key to call the reservation-creation API.

**Resolution:** Impossible to revoke or meter partners individually, and key leaks hit everyone. Issue **per-partner, per-environment** identities/credentials bounded by tenant, scope, quota, and rotation; consider OAuth M2M or mTLS where appropriate.

### Scenario 5 — "Secret webhook URL is enough"

A webhook endpoint uses a very long, unguessable URL path without checking signatures.

**Resolution:** URLs leak via configs and logs. Enforce **message signatures** or mTLS per contract, timestamps, and anti-replay/deduplication; authenticate the sender before processing events. Unpredictable URLs are only a secondary layer.

### Scenario 6 — "Valid token may read any order"

`warehouse-api` validates JWT signature and `reservations:read` scope, then returns orders for any requested ID.

**Resolution:** Authentication passed, yet **authorization lacks resource/tenant checks**. Enforce object-level and field-level permissions. This is a classic BOLA/IDOR flaw despite a completely valid token.

### Scenario 7 — "Skip checks if authorization server is unreachable"

When introspection errors out, the API plans to bypass token checks for a few minutes.

**Resolution:** Never fail open. Policy-bounded, **trusted unexpired caches** may apply, yet unverifiable tokens must be rejected or handled via explicitly approved incident procedures. Operational uptime never justifies skipping authentication.

### Scenario 8 — "Mobile sends ID token to call API"

An app signs in with OIDC and sends the ID token to `warehouse-api` because it contains the user's `sub`.

**Resolution:** ID tokens verify login for the client, not API access. Request and send an **access token with appropriate audience/scope**; the resource server validates fully and enforces per-resource permissions.

### Scenario 9 — "Browserless CLI"

A warehouse device cannot open a login page, yet staff carry smartphones.

**Resolution:** When supported by the provider and a user participates, evaluate **Device Authorization Grant** with a trusted activation page, expiring user codes, and spec-compliant polling. If the device runs purely autonomously as a daemon, give it a dedicated device/workload identity instead of forcing human approval every time.

### Scenario 10 — "mTLS authenticates service, yet request names strange userId"

`sales-service` authenticates via mTLS and sends `onBehalfOf: admin-01`.

**Resolution:** mTLS authenticates the service, not a self-declared user. Separate **service-authorized commands** from **verified user delegation**; never escalate privileges via request fields. Audits must record accurate actor/service and verified context.

## 19. Checklist for choosing and operating authentication mechanisms

1. **Client type:** browser, BFF, native, CLI, IoT, service, batch, or webhook? Who controls the runtime?
2. **Authentication target:** user, confidential client, workload, device, or event source? Is delegation needed?
3. **Secret-keeping capability:** are shared secrets embedded in unprotected environments?
4. **Right flow:** Authorization Code + PKCE, BFF session, device flow, client credentials, mTLS, signatures, or API keys chosen appropriately?
5. **OIDC/OAuth:** ID tokens, access tokens, client IDs, client authentication, and scopes kept distinct?
6. **Token validation:** issuer, audience, signature/introspection, lifetime, binding, and claims verified?
7. **Session protection:** redirect URIs, PKCE, state/nonce per profile, CSRF, XSS, and cookies/sessions handled?
8. **Anti-replay:** webhook/event signing, timestamps, nonces, event IDs, and DPoP/mTLS binding genuinely enforced?
9. **Secret lifecycle:** provisioning, storage, TLS, rotation, revocation, log redaction, and incident response ready?
10. **Authorization:** checking action, resource, tenant, fields, and state instead of relying on scope alone?
11. **Auditing:** recording true actor, client, verified on-behalf-of, resource, outcome, and correlation ID?
12. **Reliability:** auth outages, JWKS rotation, introspection caching, token refresh, and retries handled without failing open?
13. **Compatibility:** migration plans exist for retiring old schemes, changing challenges/scopes, or introducing MFA?
14. **Testing:** tested stolen/forged credentials, wrong audiences, replay, cross-tenant access, webhooks, and token leaks?

## Key Takeaways

**Selecting an authentication mechanism starts by identifying where the client runs and what it can credibly prove.** SPAs and native apps are typically **public clients** suited to user flows like **Authorization Code + PKCE** when appropriate; web backends/BFFs can guard credentials and sessions; automated services typically need **workload identity or client credentials**; webhooks require **origin verification and anti-replay**; and API keys fit constrained integrations without substituting for user identity or per-resource authorization.

Whichever mechanism you choose, **authentication establishes only the caller's trusted identity**. Permission to perform an action must still be enforced per resource and tenant; credentials require a full provision–protect–revoke lifecycle; events must be audited; and HTTP errors must follow an explicit contract. Aligning **client type, trust level, and business risk** lets integration systems scale without sacrificing security, reliability, or compatibility.
