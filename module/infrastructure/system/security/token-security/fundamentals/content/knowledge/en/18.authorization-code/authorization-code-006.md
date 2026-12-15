# User consent

## Learning objectives

In the **Authorization Code** chapter of the token security module, **user consent** is a user's decision to approve or deny an **OAuth Client** accessing resources within a specific permission scope. In the **Authorization Code + PKCE** flow, consent usually occurs **at the Authorization Server (AS)** after the AS has identified and authenticated the user as required, yet before issuing an authorization code representing an approved authorization grant.

The hard part is not drawing "Allow" and "Deny" buttons, but ensuring **the user accurately understands who is asking for what permissions**, the AS grants only policy-approved permissions, the consent decision is **bound to the right transaction**, and the resulting access tokens **never exceed** what was granted.

After this lesson, you will be able to:

1. Distinguish **consent**, **authentication**, **authorization grant**, **client policy**, and **Resource Server authorization**.
2. Identify where consent occurs in **Authorization Code + PKCE**, along with the responsibilities of the Client, AS, Resource Owner, and Resource Server.
3. Design a consent screen clearly showing client identity, resource, scope, purpose, lifetime/offline access, and how to decline.
4. Explain how the AS evaluates **requested scopes**, **client permissions**, **tenant policy**, **user entitlements**, and **actually granted scopes**.
5. Handle **user denial**, **incremental consent**, **remembered consent**, OIDC `prompt=consent` / `prompt=none`, and `offline_access`.
6. Recognize **consent phishing**, CSRF, mid-flow transaction tampering, invalid redirect URIs, authorization code injection, and stolen/replayed tokens.
7. Evaluate consent lifecycles, grant revocation, refresh tokens, JWT/opaque access tokens, and write tests for denied or unauthorized cases.

## 1. What is consent in OAuth, and what is it not?

**User consent** is a contextual approval by the user (often the Resource Owner) allowing **a specific client** to exercise certain resource access permissions. For example, the **Spend Insights** application asks to read order history via the **Orders API**.

~~~text
User:                    user-123
Requesting client:       spend-insights-web
Authorization Server:    https://auth.example.test
Resource Server:         orders-api
Requested scope:         orders:read
Purpose:                 Display statistics of purchased orders
~~~

An appropriate prompt might state:

> "Spend Insights wants to view the orders your account is permitted to read. The application cannot modify or cancel orders, nor issue refunds."

The user can approve the **described order-reading permission**, but cannot invent extra privileges:

- If the user can only view their own orders, consent **does not** grant access to another tenant's orders.
- If the client is only registered at the AS for `orders:read`, the user cannot grant `payments:refund` to that client with a single button click.
- If the organization forbids an unapproved client, personal consent **cannot** override tenant policy.

### Four concepts that must stay separate

| Activity | Question to resolve | Responsibility |
|---|---|---|
| **Authentication** | Who is interacting with the AS, and are they sufficiently authenticated? | AS or the AS's trusted identity mechanism. |
| **User consent** | Which permissions does that user approve for this client? | AS captures the decision tied to the transaction. |
| **Authorization Server policy** | Are the grant, client, resource, tenant, and scope allowed by the system? | AS decides the maximum permissions that can actually be granted. |
| **Resource Server authorization** | Is the principal/client allowed to perform this action on the specific record? | RS verifies the token, scope, and data policy. |

**Successful login does not mean agreeing to grant all permissions.** Likewise, **having granted consent does not mean an access token works at every API** or accesses every object.

### OAuth consent vs. legal consent

Consent in OAuth is a **technical authorization mechanism**. It **does not automatically** satisfy legal requirements for personal data processing consent, purpose notices, withdrawal rights, or lawful bases. Product designs must independently evaluate legal and privacy requirements by jurisdiction, data category, and party relationships.

## 2. Who participates and where does consent occur?

In Authorization Code, the roles typically are:

| Role | Example | Role in consent |
|---|---|---|
| **Resource Owner / User** | `user-123` | Reviews the request and chooses to approve or deny within their rights. |
| **OAuth Client** | `spend-insights-web` | Initiates the authorization request, requests scope/resource, receives authorization response. |
| **Authorization Server** | `auth.example.test` | Authenticates user, checks client/redirect, decides if consent is needed, records grant, and issues code/tokens per policy. |
| **Resource Server** | `orders-api` | After receiving the access token, checks audience/scope and permissions on specific orders. |
| **Tenant administrator** (if present) | Admin of tenant A | May approve/block applications or permissions at the organizational level per policy. |

**The client must not build its own permission screen and claim the AS recorded consent.** An introductory screen inside the app cannot replace a grant decision at the AS. To prevent an app from spoofing usernames/app names or altering scopes, the AS must independently verify the authorization request, login state, and submitted choice.

### Where consent sits in the Authorization Code flow

~~~mermaid
sequenceDiagram
    actor U as User / Resource Owner
    participant B as Browser
    participant C as Client (BFF)
    participant AS as Authorization Server
    participant RS as Orders API
    U->>B: Select Connect orders
    B->>C: Initiate authorization
    C->>C: Generate state, PKCE verifier/challenge
    C-->>B: Redirect to AS /authorize
    B->>AS: client_id + redirect_uri + scope + state + challenge
    AS->>AS: Verify client/redirect, login session, and policy
    AS->>U: Display consent when needed
    alt User denies or policy forbids
        U-->>AS: Deny
        AS-->>B: Redirect error to valid callback (if permitted)
        B->>C: Receive error + state
        C-->>B: Show denial notice, do not call Orders
    else User approves within allowed bounds
        U-->>AS: Approve
        AS->>AS: Record grant, issue transaction-bound authorization code
        AS-->>B: Redirect code + state
        B->>C: Callback code + state
        C->>C: Verify state, issuer/response per profile
        C->>AS: POST /token with code + PKCE verifier + client auth if needed
        AS-->>C: Access token for Orders audience, granted scope
        C->>RS: Bearer access token /orders
        RS->>RS: Verify token + owner/tenant policy
        RS-->>C: Return only permitted orders
    end
~~~

In a system with an existing **valid grant/consent** or pre-approved administrative policy, the AS may **skip displaying** a new consent screen. Not seeing a screen does not prove the system bypassed policy; you must check the conditions enforced by the AS.

## 3. Which parameters does the client use to request permissions?

Example client wanting Authorization Code + PKCE to read the Orders API:

~~~http
GET /authorize?response_type=code&client_id=spend-insights-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders&state=<RANDOM_STATE>&code_challenge=<S256_CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

This is an **abbreviated illustrative request** using placeholders. `resource` is an **RFC 8707** parameter and takes effect only when supported by the AS. In OIDC, the request may also include `scope=openid ...`, `nonce`, and flow/profile-specific parameters.

### Key parameters

| Parameter | What does the Client state? | What must the AS do? |
|---|---|---|
| `response_type=code` | Requests an authorization code. | Allow only for clients permitted to use this grant/response type. |
| `client_id` | Which registered client is requesting? | Look up trusted client; never treat client ID as a secret. |
| `redirect_uri` | Destination for the authorization response. | Verify against registration per profile rules, prevent arbitrary redirects. |
| `scope` | Permissions the Client **wants to request**. | Check against registration, user/tenant/resource, and consent. |
| `resource` | Target Resource Server, if AS supports RFC 8707. | Validate target and map to the right audience. |
| `state` | Binds authorization request/response and defends against CSRF per design. | Echo verbatim in corresponding response; Client verifies. |
| `code_challenge` / `code_challenge_method` | PKCE commitment to `code_verifier` held only by Client. | Bind code to PKCE for verification at the token endpoint. |
| `prompt` (OIDC, if used) | Desired user interaction, e.g. `consent`. | Apply per OIDC and policy; never grant permissions unconditionally. |

**Requested scope is not granted scope.** Putting `orders:read payments:refund` in the URL **does not** force the AS to grant both, nor prove the Resource Owner approved them.

### Scope names do not replace audience

The AS may map:

~~~text
resource: https://api.example.test/orders
audience in token: orders-api
granted scope: orders:read
~~~

`resource` and `aud` **do not have to be identical strings**. The RS verifies audience per its contract with the AS; a token with `scope=orders:read` and `aud=billing-api` is rejected by Orders.

## 4. What must the AS check before prompting consent?

Never show a "Do you allow this?" screen for a request where the **client is invalid**, the redirect URI is wrong, or the scopes are entirely prohibited by policy; that can deceive users into thinking the app is trusted by the system.

### Pre-screen boundaries

1. **Client registration:** `client_id` exists, client type matches, response type/grant is permitted, client is not disabled.
2. **Redirect URI:** callback destination is valid, not an arbitrary URL planted by an attacker.
3. **Request consistency:** transaction protections (`state`, PKCE, issuer/transaction binding) and authorization request data are preserved intact until decision time.
4. **Resource and scope:** does the AS recognize the target RS; is the client allowed to request those scopes?
5. **User:** is the user signed in with the required mechanism and assurance level; is the user in the right tenant/organization?
6. **Tenant/admin policy:** does the tenant allow third-party apps, read/write/sensitive permissions, or require admin approval?
7. **Prior consent:** does a valid grant already exist for the exact client, user, resource, tenant, scope, status, and current policy?

The AS may strip disallowed scopes or reject the request per policy/protocol. If it chooses to support **granting fewer permissions than requested**, the screen and subsequent tokens must reflect the **exact set of permissions actually allowed**.

### Example limit evaluation

~~~text
Client requested       = {orders:read, orders:write, payments:refund}
Client allowed         = {orders:read, orders:write}
User entitlement       = {orders:read, orders:write}
Tenant policy          = {orders:read}
Resource supported     = {orders:read, orders:write}
Prior consent          = {orders:read}  (if still valid)

Illustrative conclusion:
  orders:read          = may be granted
  orders:write         = denied due to tenant policy
  payments:refund      = denied due to client/resource/policy
~~~

The set intersection above only helps **visualize the boundaries**; real policies may also depend on time, client type, data, risk scores, and reauthentication requirements. **The AS may reject the entire request** rather than silently narrowing scopes if the system does not support partial grants.

### Consent only operates within permitted bounds

~~~mermaid
flowchart TD
    A["Authorization request"] --> B{"Valid client + redirect + grant?"}
    B -- No --> X["Reject, issue no code/token"]
    B -- Yes --> C{"User/tenant/resource/scope policy permits?"}
    C -- No --> X
    C -- Yes --> D{"Valid existing consent/grant?"}
    D -- Yes --> G["Determine final grant"]
    D -- No --> E["Display consent to the right user"]
    E --> F{"User approves permitted permissions?"}
    F -- No --> X
    F -- Yes --> G
    G --> H["Issue authorization code bound to approved grant"]
    H --> I["Client exchanges code, AS issues tokens within grant"]
~~~

## 5. What must a good consent screen accurately describe?

Users usually **do not know** what `orders:read`, `offline_access`, or `reports:export` mean. The interface should translate scopes into **understandable actions** without hiding the true nature of the permissions.

### Example transparent consent content

~~~text
Spend Insights wants to connect to your account

Application: Spend Insights
Publisher: Application organization verified per actual status
Resource: Orders API

The application wants to:
  ✓ View the orders your account is permitted to read

The application cannot:
  ✗ Modify or cancel orders
  ✗ Issue refunds or access payment information

If you allow, the application may use this permission
according to your account's policies and grant status.
You can review and revoke permissions under Connected Applications.

[Deny]     [Allow reading orders]
~~~

This is a **UI mockup**, not a claim that any specific app has been verified. In a real interface, never display a "verified" badge unless the AS actually has grounds to verify the developer/application.

### UX–security requirements

| Requirement | Security rationale | Practice |
|---|---|---|
| **Clear client identity** | Defends against lookalike apps impersonating reputable publishers. | Name, publisher, verification status from trusted AS sources. |
| **Clear purpose and data** | Helps user understand what the app uses resources for. | "View order history," not just displaying `orders:read`. |
| **Distinguish read/write/admin** | Prevents dangerous rights from hiding under vague labels. | "Delete," "export," "refund," and "read" are distinct permissions. |
| **Easy-to-find Deny button** | Avoids coercive UI/dark patterns. | Prominent Deny button, not hidden in small links. |
| **Avoid abusing long-lived access** | Reduces blast radius if client leaks tokens. | Request offline access only when truly necessary. |
| **Highlight changes** | Helps users tell prior consent from newly requested permissions. | "Application is requesting additional permission to export reports." |
| **Expose revocation path** | Users can cut off unwanted access. | Link to manage connected applications. |
| **Do not let client data dictate sensitive labels** | Malicious clients can craft deceptive descriptions. | AS controls/moderates metadata and permission descriptions. |

### Client metadata is not a source of truth for permissions

App names, logos, or privacy policy links may come from client registration; if the AS renders arbitrary client-supplied metadata verbatim, attackers can **impersonate popular apps**. Which permissions can be requested and how sensitive scopes are described must come from the **AS/RS contract and policy**, not unverified text declared by the client.

### Partial consent: only when actually supported

A system may let the user toggle individual permissions:

~~~text
[x] View orders              (orders:read)
[ ] Modify orders            (orders:write)
[ ] Export scheduled reports (reports:export)
~~~

In that case, the AS must record only **selected and policy-allowed scopes**, and the client must check the final granted scopes. If the product does not support partial consent, the UI should transparently state that the user must approve or deny the **entire proposed group of permissions**; never pretend the user can uncheck items while still granting everything.

## 6. Binding the consent decision to the exact authorization request

The consent screen must not be a form POST such as:

~~~http
POST /approve HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

client_id=trusted-app&scope=orders%3Aread%20payments%3Arefund&approved=true
~~~

where the backend **blindly trusts `client_id`/`scope` from the body** without cross-checking a verified transaction. A caller could tamper with the form, add scopes, or swap users/tenants.

### Safer design

1. The AS creates a server-side **authorization transaction** or an integrity-protected transaction identifier.
2. The transaction holds the verified **client ID, redirect URI, requested resource/scope, PKCE challenge, user/tenant, expiry, and status**.
3. The consent form carries only a **tamper-resistant transaction reference** and allowed choices; the AS page must also enforce CSRF protection.
4. Upon receiving the decision, the AS **loads the original request from trusted state**, matching user session, tenant, client, and current policy.
5. The AS **never expands** scopes from form-submitted parameters; if the user unchecks permissions, the AS narrows scopes or rejects per contract.
6. The AS marks the transaction **used/expired** upon completion, preventing the same form from being resubmitted to mint another grant.

### Pseudocode for handling consent at the AS

~~~text
handleConsentPost(httpRequest):
    requireAuthenticatedSession()
    requireValidCsrfToken()

    tx = trustedAuthorizationTransactionStore.load(
        httpRequest.transactionId
    )
    if tx missing or expired or alreadyCompleted:
        deny

    if tx.authenticatedSubject != currentSession.subject:
        deny
    if tx.tenant != currentSession.tenant:
        deny

    client = trustedClientRegistry.find(tx.clientId)
    policy = evaluateCurrentAuthorizationPolicy(
        client, currentSession.subject, tx.resource, tx.requestedScopes
    )
    if policy.denies:
        deny

    approved = parseSelectedScopes(httpRequest.selectedScopes)
    if not approved subsetOf tx.requestedScopes:
        deny
    if not approved subsetOf policy.allowedScopes:
        deny
    if approved empty and policy.requiresNonEmptyGrant:
        deny

    saveConsentGrant(subject, client, tenant, resource, approved)
    markTransactionCompletedAtomically(tx)
    issueOneTimeAuthorizationCodeBoundTo(
        tx.clientId, tx.redirectUri, tx.codeChallenge,
        subject, tenant, resource, approved
    )
~~~

This is **security pseudocode**, not a complete AS implementation. The code issued after consent must rely on **verified transaction state**, never accepting an arbitrary user ID, tenant, or scope supplied in a browser request.

**CSRF on the consent screen** is distinct from the Client verifying `state` at the callback. The two protect different boundaries: the AS protects the approval action, while the Client protects binding the authorization response to its prior initiation.

## 7. After consent, what does the authorization code represent?

Once the AS has authenticated the user, applied policy, and captured the required decision, it may issue an **authorization code**. A code is not an access token and **is not a permission the Client can present directly to a Resource Server**.

Example redirect response from the AS:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.test/oauth/callback?code=<AUTH_CODE>&state=<ORIGINAL_STATE>
Cache-Control: no-store
~~~

The Client receives the code at the callback and exchanges it at the token endpoint:

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<AUTH_CODE>&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&client_id=spend-insights-web&code_verifier=<ORIGINAL_PKCE_VERIFIER>
~~~

The example illustrates a **public client**. A **confidential client** must also authenticate at the token endpoint using its registered method, never treating `client_id` in the body as a password. The request is sent over **HTTPS**.

### Authorization codes must be bound

The AS must verify that the code:

- Exists, **is unexpired**, and **has not been used**.
- Was issued for the **client ID** exchanging the code.
- Is bound to the **redirect URI** used in the authorization request if grant rules require it.
- Is bound to the **PKCE challenge** and exchanged using a matching `code_verifier`.
- Is tied to the approved **authorization grant**: principal, resource, scope, and other constraints.
- Cannot be used to **obtain new scopes/audiences exceeding the grant** at the token endpoint.

**Approving consent and returning a code is not enough.** If the token endpoint fails to enforce single-use codes and PKCE, an attacker could try to exchange a stolen code or alter token issuance context.

### Token response must reflect actual granted scope

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<OPAQUE_ACCESS_TOKEN_PLACEHOLDER>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

This is an **illustrative response**. Under OAuth 2.0, the `scope` field in the token response is required when it **differs from the requested scope**, and may be omitted when unchanged. The Client must not assume `requested_scope = granted_scope` if the AS restricted permissions. A refresh token is issued **only when policy and profile permit**, not as a guaranteed result of every consent.

## 8. User consent, scope, and data authorization

Suppose an AS-issued token has verified metadata:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "client_id": "spend-insights-web",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456600,
  "tenant_id": "tenant-a"
}
~~~

This payload is illustrative only, **not a real JWT**. If the Client requests:

~~~http
GET /orders/order-42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_FOR_ORDERS>
~~~

yet the database stores:

~~~json
{
  "id": "order-42",
  "tenantId": "tenant-b",
  "ownerId": "user-999"
}
~~~

then the Orders API **must reject it** unless `user-123` has been explicitly granted cross-tenant permission.

### Five checks the RS must perform

1. **Token trustworthiness**: JWT signature/issuer/algorithm/keys or opaque introspection from a trusted AS.
2. **Valid audience, type, status, and timestamps**: token is for the Orders API, not an OIDC client ID token or refresh token.
3. **Action scope**: `orders:read` actually granted; not merely what the Client once requested in the URL.
4. **Object-level permissions**: owner, tenant, role/permission, state, and current data policies at execution time.
5. **Sender proof if applicable**: DPoP or mTLS-bound tokens require the RS to verify proof of possession for the bound key/certificate.

**Consent only gives the Client permission to request action types within the granted scope**; it does not replace checking individual orders, personal data, field-level permissions, or active business policies.

### Three strings that must not be equated

| Component | Example | Meaning |
|---|---|---|
| `client_id` | `spend-insights-web` | Application identified as the Client by the AS. |
| `sub` | `user-123` | Subject per token/profile; typically the user in a delegated grant. |
| `aud` | `orders-api` | Intended recipient of a valid access token. |

Matching Client ID does not mean the client can read every record; matching subject does not prove the caller holding a bearer token is the genuine user; matching audience does not guarantee sufficient scope or data permission.

## 9. When does the AS skip displaying a new consent screen?

**OAuth 2.0 does not require showing a consent dialog on every single authorization request.** The AS may rely on existing governance/authorization conditions, provided the grant decision remains controlled.

Common cases:

| Case | Can skip new screen? | Condition |
|---|---|---|
| **Remembered grant** for same user/client/resource/scope | **Possible.** | Grant is still active and current policy allows reuse. |
| **First-party client** in an internal system | **Possible.** | Trust/approval policy controlled by AS; does not waive permission checks. |
| **Admin consent / org approval** | **Possible.** | Administrator has appropriate authority in the exact tenant and scope. |
| **App requests only previously approved scopes** | **Possible.** | No expansion of permissions or new context. |
| **Client requests new/more sensitive scopes** | **Usually requires a new decision.** | AS must evaluate policy and consent/approval for the new permissions. |
| **Grant was revoked or expired** | **Must not be reused.** | Block or require a fresh authorization grant per workflow. |

### Stored consent must be bound to context

A grant record might have dimensions such as:

~~~json
{
  "subject": "user-123",
  "client_id": "spend-insights-web",
  "tenant_id": "tenant-a",
  "resource": "orders-api",
  "approved_scopes": ["orders:read"],
  "status": "active",
  "granted_at": "2026-11-23T08:30:00Z",
  "policy_version": "v3"
}
~~~

This is an **illustrative schema**, not a mandatory OAuth standard. `granted_at` is just an example timestamp of when the grant was stored. The system must prevent applying **User A's grant to User B**, **Client A's grant to Client B**, or **Tenant A's grant to Tenant B**.

### Policy changes after user consent

Suppose a tenant admin blocks the Spend Insights app after a user previously approved it. The AS must not keep issuing new tokens **merely because** an old consent record exists. When policy changes, the system must determine which grants must be invalidated, which scopes are revoked, and how to notify the user.

## 10. Incremental consent and added permissions

**Incremental consent** is how a Client asks for additional permissions **only when the feature is needed**, instead of requesting excessive permissions at initial sign-in.

### Example

~~~text
Pass 1: User connects app to view order history
  requested: orders:read
  granted:   orders:read

Pass 2: User enables adding notes to orders
  requested: orders:write (or scope set per AS policy)
  new decision: prompt/approve new permissions if needed

Invalid:
  Interpreting old orders:read consent as orders:write.
~~~

The AS may keep the **existing grant** and capture an incremental decision for the new permission. Whether old and new scopes are merged depends on the AS/profile; the Client must read **actual granted scopes** and never assume it holds all permissions simply because the user once agreed to one feature.

### Security and UX benefits

- **Reduces initial privilege:** a read-only token cannot simultaneously edit or delete.
- **Clearer purpose:** the user sees the new permission exactly when enabling the corresponding feature.
- **Limits breach impact:** a leaked bearer token carries only the granted scopes.
- **Easier permission management:** the system can revoke a specific scope/grant depending on AS capabilities.

An app that spams consecutive consent prompts so users repeatedly click "Approve" to get through defeats incremental consent. Limit prompt frequency and clearly explain **what changed** compared to the existing grant.

## 11. OIDC `prompt=consent`, `prompt=none`, and `offline_access`

When Authorization Code is used with **OpenID Connect**, the Client typically also acts as a **Relying Party (RP)**. OIDC adds rules around user authentication and consent interaction; **OIDC parameters must not be assumed to work as defaults on every plain OAuth 2.0 server**.

### `prompt=consent`

OIDC lets the Client ask the OP/AS to **re-prompt consent interaction**:

~~~http
GET /authorize?response_type=code&client_id=spend-insights-web&scope=openid%20orders%3Aread&prompt=consent&state=<STATE>&code_challenge=<CHALLENGE>&code_challenge_method=S256&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback HTTP/1.1
Host: auth.example.test
~~~

`prompt=consent` **does not force the AS to grant scopes**, bypass tenant policy, or authenticate the user in place of login controls. It only advises interaction behavior under OIDC within specification/policy limits.

### `prompt=none`

`prompt=none` asks the OP/AS to **display no interactive UI**. If the user is not authenticated or a required decision cannot be completed silently, the OP may return errors such as `login_required`, `consent_required`, or `interaction_required` per OIDC and context.

Never treat "cannot display consent" by **auto-approving**. `prompt=none` means no interaction allowed, **not** an exemption from policy.

### `offline_access` and refresh tokens

In OIDC, `offline_access` is a scope related to access when the user **is not directly present**. When a client requests refresh-token capability to continue calling APIs, the AS/OP must enforce OIDC and policy conditions; prompting consent plays an important role in approving long-lived access.

~~~text
scope=openid orders:read offline_access
~~~

Key distinctions:

- **Requesting `offline_access` does not guarantee the AS issues a refresh token.**
- If a refresh token is issued, the Client must store and protect it carefully, using it only at the **AS token endpoint**.
- A refresh token must never be presented directly to the Orders API.
- A refresh token requests new access tokens **within the grant boundaries**, never creating scopes exceeding approved consent/policy.
- For public clients, the AS needs suitable refresh token protections such as **rotation** or **sender-constraining** per applicable BCP/profile.
- If the user withdraws consent or an admin revokes the grant, the AS must block new token issuance from that revoked grant.

### ID token and access token are not the same

An OIDC **ID token** is for the Client/RP to evaluate user authentication, typically with `aud` set to the **client ID**. An OAuth **access token** is for the **Resource Server**, typically with an API audience. **Never** present an ID token to the Orders API just because both tokens were issued after the same user consent.

## 12. If the user denies: how are errors handled?

Denying permission is **a valid outcome of the flow**, not an error where the client may harass the user with endless retries.

When the user denies and **Client + redirect URI have been verified as valid**, the AS may send an OAuth authorization error:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.test/oauth/callback?error=access_denied&state=<ORIGINAL_STATE>
Cache-Control: no-store
~~~

The Client must:

1. **Verify `state`** and its match to the initiated transaction.
2. Detect `error=access_denied`, treat it as **permission not granted**, and not assume a valid authorization code exists.
3. Show a neutral, non-coercive message: "You did not grant permission to connect orders. You can still use other parts of the app."
4. Not call the Resource Server as if a token were received, and not silently switch to another client's permissions.
5. If the feature is genuinely needed, let the user initiate a fresh transaction with an accurate scope explanation.

### Never redirect to an unverified URI

If `client_id` is invalid, `redirect_uri` mismatches, or the Client cannot be safely identified, the AS **must not redirect errors/codes to an untrusted address**. An error callback to an unverified URI can leak authorization codes/state or send the user to an attacker's website.

### Other error cases

| Error source | Example | Handling |
|---|---|---|
| **User denies** | OAuth `access_denied`. | Do not issue corresponding grant; let user cancel the feature. |
| **Client not permitted scope** | `invalid_scope` or profile error. | Fix registration/policy; never ask user to bypass restrictions. |
| **Insufficient OIDC interaction** | `login_required`, `consent_required`, `interaction_required` when applicable. | Start interactive flow if policy allows. |
| **Invalid request** | Wrong client/redirect or forged request. | Do not redirect to unverified target; reject safely. |
| **Used code / wrong PKCE** | Token endpoint error. | Do not issue tokens; require a valid new flow. |
| **Valid token but missing scope at RS** | HTTP 403, `insufficient_scope` when applicable. | Do not self-elevate scope; request new permission via new grant. |
| **Missing/expired/wrong issuer/audience token** | HTTP 401 at RS. | Handle token lifecycle properly, never skip validation. |

**Distinguish authorization endpoint errors from HTTP 401/403 from the Resource Server.** User denial at the AS means the Client **never received the grant**; 403 at the RS usually means the Client **holds a token with insufficient permissions** for the action/resource.

## 13. Admin consent and organizational approval authority

Not every permission can be self-granted to a Client by an individual user. An enterprise system may specify:

| Permission / app | Who can approve? | Example |
|---|---|---|
| Viewing personal data the user is permitted to see | User, if tenant policy allows. | `orders:read` for user's own order list. |
| Reading department-wide reports | User with dedicated rights or tenant admin per policy. | `reports:read:department`. |
| Accessing organization-wide data | Authorized admin within the tenant, depending on model. | `directory:read:all`. |
| Unverified app requesting high-risk scopes | May be blocked or require admin review. | `payments:refund`. |

**Admin consent is not an unlimited license.** An admin of Tenant A does not automatically have authority to approve access to Tenant B's data. The AS must verify who the admin is, and that approval applies to **which client**, **which resource**, **which scope**, and **which tenant**.

An organization may proactively allow **first-party apps** or vetted apps to access certain permissions without prompting users every time. Nevertheless, the RS must still check object-level permissions; never equate "admin-approved app" with "user is authorized to view every record."

### Do not confuse client credentials with user consent

In the `client_credentials` grant, the application receives **service permissions** with no user interaction per token request; permissions must be pre-approved under organizational/AS policy. In **Authorization Code**, the Client typically requests **access in the user's context**. Never use a broad service token to "bypass" a user who denied consent.

## 14. Storing grants, revoking consent, and impact on issued tokens

Users can revoke a Client's permissions via a **Connected Applications** list. The AS must link that action to the corresponding grants; however, you must distinguish **revoking consent** from **invalidating already-issued access tokens**.

### Typical revocation flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant AS as Authorization Server
    participant C as Client
    participant RS as Orders API
    AS-->>C: Access token A; possibly refresh token R
    U->>AS: Revoke permissions for Spend Insights
    AS->>AS: Invalidate corresponding grant
    AS->>AS: Revoke R and related tokens/state where possible
    C->>AS: Attempt to use R for new access token
    AS-->>C: Reject because grant/R is revoked
    C->>RS: Attempt to call API with old access token A
    RS->>RS: Check exp and revocation/state mechanisms
    RS-->>C: Outcome depends on A's state and verification policy
~~~

### Why doesn't revoking consent automatically kill every JWT?

A JWT access token with a future `exp` and valid signature **may still be accepted by the RS** if the RS checks only signature/`exp` without **looking up revocation state**. Revoking a grant at the AS can block **new** token issuance, yet does not automatically alter the payload of a JWT validated offline by the RS.

Mitigations depend on requirements:

- **Short access token TTLs** to shrink the window where stale permissions survive.
- **Opaque tokens + introspection (RFC 7662)** or stateful verification when rapid status updates are needed.
- **Revocation (RFC 7009)**, denylists/session versions, and event notifications to RSs per architecture.
- **Checking current entitlements** at the RS for sensitive actions, even if the token has not expired.
- **Introspection/permission cache rules** short enough to match revocation latency targets.

**Never write raw access tokens or refresh tokens into consent records or logs** merely to record who consented. Grant records and credentials have distinct purposes and lifecycles.

### Logout, revoke, and disconnect are not synonymous

| Action | What can it change? | What is NOT automatically guaranteed? |
|---|---|---|
| **Logout from Client** | Ends session at Client/BFF. | Does not automatically revoke all access/refresh tokens. |
| **Logout from AS/OP** | Ends authentication session at AS per supported mechanism. | Does not necessarily invalidate all tokens the Client already holds. |
| **Disconnect / revoke consent** | Revokes the Client's granted permissions inside the AS. | Does not automatically make unexpired offline JWTs fail at the RS immediately. |
| **Revoke refresh token** | Blocks refreshing based on the revoked token/grant. | Does not necessarily invalidate old copies of access tokens. |
| **Revoke access token** | Invalidates the token if AS/RS enforce it. | Depends on whether the RS receives/checks the state change. |

## 15. Consent phishing and other threats

### 15.1. Consent phishing — abusing the real AS page to request wrong permissions

An attacker can register an OAuth Client with a name/icon mimicking a trusted app, send a link asking the user to sign in **at the legitimate AS**, and trick the user into approving overly broad scopes.

~~~mermaid
flowchart LR
    A["Impersonating app"] --> B["OAuth authorize URL with sensitive scopes"]
    B --> C["AS displays real consent screen"]
    C --> D{"User approves and policy permits?"}
    D -- Yes --> E["AS issues valid token to attacker's client"]
    E --> F["Attacker client accesses within granted scope"]
    D -- No --> G["No corresponding grant issued"]
~~~

This attack does not require stealing a password. **Logging in on the genuine AS website does not guarantee the requesting Client is trustworthy**. The AS must verify app identity, registration policies, sensitive scope restrictions, admin approvals, and clear consent presentation.

### 15.2. Tampered consent form

An attacker modifies the `approved_scopes` field in the form from `orders:read` to `orders:read payments:refund`. If the AS trusts the body without looking up the transaction and policy, privileges can escalate. **Block via server-side decisions**, CSRF protection, and binding the form to the authorization transaction.

### 15.3. CSRF at the AS and login CSRF at the Client

A consent action lacking CSRF protection can be triggered by another site inside the user's session. Meanwhile, a Client that fails to verify `state` can be forced to accept an authorization response from another transaction. Protect **both the consent transaction at the AS** and **the callback at the Client**.

### 15.4. Redirect URI / open redirect

If the AS redirects to an attacker's URL or the Client has an open redirect, the authorization code can land in the wrong hands. The AS must verify redirect URIs per configuration, and the Client must never forward codes/tokens to arbitrary URLs.

### 15.5. Code stolen or injected into callback

PKCE `S256` with a per-transaction code verifier stops someone holding only the code from exchanging it for tokens. `state`, issuer binding, and authorization response validation help the Client verify which transaction a callback belongs to. Never put codes/tokens in logs; codes must be **short-lived and single-use**.

### 15.6. Token theft / replay

A bearer access token obtained from legitimate consent can still be **copied** from a browser, server logs, or device. A JWT signature verifies integrity/issuer, **not that the party holding the token is the original Client**. Use TLS, narrow scopes/audiences, short TTLs, secure storage, revocation, and sender-constrained tokens (DPoP/mTLS) when required.

### 15.7. Data permissions exceeding nominal scope

A Client holds `orders:read` yet calls an API lacking object authorization to read another user's `/orders/{id}`. This is an RS flaw: **consent and scope do not replace owner/tenant checks**.

## 16. Consent in SPA, mobile, and BFF

### SPA / public client

If JavaScript in the browser is the OAuth Client, it is a **public client**: it cannot keep a shared client secret confidential long-term. Authorization Code + PKCE, exact redirect URIs, and state/callback protection are essential. User consent must be managed at the AS; **never store a boolean `"userApproved=true"` in `localStorage` and treat it as a trusted grant**.

### Native / mobile app

Native apps are also typically public clients. Per best practice, use the **system browser/external user-agent** for the user to interact with the AS rather than collecting passwords in an unsuitable webview; PKCE and redirect URI/app-link handling must be protected. Consent remains bound to the client registration and authorization transaction at the AS.

### Backend for Frontend (BFF)

For web apps with a trusted backend, the BFF can act as a **confidential OAuth Client**; the BFF receives the code, exchanges it for tokens, and stores access/refresh tokens server-side. The browser holds an **opaque session ID** in an `HttpOnly; Secure; SameSite` cookie.

~~~mermaid
sequenceDiagram
    actor U as User
    participant Browser
    participant BFF
    participant AS as Authorization Server
    participant API as Orders API
    Browser->>BFF: Start OAuth connection
    BFF-->>Browser: Redirect to AS with state + PKCE
    Browser->>AS: Authorization request
    AS->>U: Auth/consent if needed
    AS-->>Browser: Redirect code + state
    Browser->>BFF: Callback
    BFF->>AS: Token exchange (PKCE + client auth)
    AS-->>BFF: Access token (optionally refresh token)
    BFF->>BFF: Keep tokens on backend, create session
    BFF-->>Browser: Set-Cookie session HttpOnly; Secure
    Browser->>BFF: Request + session cookie
    BFF->>API: Bearer access token with matching audience
    API-->>BFF: Data within permitted scope
~~~

**A BFF reduces the ability of JavaScript to read and exfiltrate OAuth tokens**, but **does not eliminate the risk of XSS sending requests within the session** or CSRF when the browser automatically attaches cookies. The BFF must protect sessions, CSRF, refresh tokens, and logout/revocation; the RS must still check authorization.

### User denial in any client model

Whether SPA, native, or BFF, the Client must treat **denial as a normal outcome**. Never switch to Client Credentials with a broad service token, never reuse an old cookie/token from another user, and never ask the user for their password to bypass the AS screen.

## 17. Java: grant control model after consent

The Java snippet below **is not an Authorization Server implementation**. It illustrates a **pure Java policy check** on data already authenticated and normalized by the AS to prevent over-granting scopes.

~~~java
import java.util.Collections;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

record TrustedConsentContext(
    String authenticatedUserId,
    String registeredClientId,
    String resourceAudience,
    Set<String> requestedScopes,
    Set<String> clientAllowedScopes,
    Set<String> userEntitledScopes,
    Set<String> tenantAllowedScopes
) {}

record ConsentSelection(
    String authenticatedUserId,
    String registeredClientId,
    Set<String> approvedScopes
) {}

final class ConsentGrantPolicy {
    static Set<String> grantedScopes(
            TrustedConsentContext context, ConsentSelection selection) {
        if (context == null || selection == null
                || context.authenticatedUserId() == null
                || context.registeredClientId() == null
                || context.resourceAudience() == null
                || !Objects.equals(
                    context.authenticatedUserId(), selection.authenticatedUserId())
                || !Objects.equals(
                    context.registeredClientId(), selection.registeredClientId())
                || context.requestedScopes() == null
                || context.clientAllowedScopes() == null
                || context.userEntitledScopes() == null
                || context.tenantAllowedScopes() == null
                || selection.approvedScopes() == null
                || selection.approvedScopes().isEmpty()) {
            return Collections.emptySet();
        }

        Set<String> approved = selection.approvedScopes();
        // Do not silently narrow permissions: if selections exceed
        // allowed bounds, reject the transaction and enforce policy explicitly.
        if (!context.requestedScopes().containsAll(approved)
                || !context.clientAllowedScopes().containsAll(approved)
                || !context.userEntitledScopes().containsAll(approved)
                || !context.tenantAllowedScopes().containsAll(approved)) {
            return Collections.emptySet();
        }
        return Collections.unmodifiableSet(new HashSet<>(approved));
    }
}
~~~

**Important limitations of this example:**

- `TrustedConsentContext` must come from **the AS-side authorization transaction and policy**, never constructed directly from browser JSON. In production, you must also check client, redirect, tenant, resource, session state, CSRF, transaction expiry, and dynamic permissions.
- `ConsentSelection` must be bound to a **trusted user session and transaction ID**. User/client fields in `selection` here only emphasize cross-checking; never trust self-declared values as proof of identity.
- `Set<String>` illustrates **simple scopes**; a system may need constraints by resource, time, tenant, role, action, or attribute-based policies.
- An empty set in the example means **no grant issued**; a production framework must return an appropriate OAuth/OIDC error instead of issuing a token with empty scope.
- Once scopes are decided, the AS must still issue a **single-use PKCE-bound authorization code**, validate it during exchange, and issue tokens with proper audience, scope, and TTL.

### Resource Server checks scope after token verification

~~~text
GET /orders/{orderId}:
    token = verifyAccessTokenFromTrustedIssuerOrIntrospection()
    require token.aud containsExactly "orders-api"
    require token.scope includesExactly "orders:read"

    order = loadOrderFromDatabase(orderId)
    require order.tenant == authorizedPrincipal.tenant
    require order.owner == authorizedPrincipal.subject
            OR principal has explicit owner-override permission

    return only fields authorized for this principal
~~~

Never replace the checks above with `if consentGranted then allowAllOrders`. The grant decides **the scope the Client may request**; the RS is where **specific resources** are authorized.

## 18. Consent test matrix in Authorization Code

Suppose client `spend-insights-web` is permitted to request `orders:read` at `orders-api`, user `user-123` belongs to `tenant-a`, and the AS requires consent when no matching grant exists.

| Scenario | Expectation | What is verified |
|---|---|---|
| User has not consented, Client requests valid `orders:read` | Prompt consent per policy. | Proper interaction condition. |
| User approves `orders:read` | Code may be issued; after exchange, token issued within grant. | Decision applied properly. |
| User denies | No grant/token issued; returns `access_denied` if redirect is valid. | Denial is respected. |
| Client requests unregistered `payments:refund` | AS rejects or omits that scope. | Consent does not override client policy. |
| User approves scope exceeding their own entitlement | AS does not grant excess permissions. | User consent does not invent entitlements. |
| Tenant admin blocked client | AS denies access even if user previously approved. | Tenant policy enforced. |
| Client requests only old scopes, grant still valid | AS may skip showing a new screen. | Context-valid grant reuse. |
| Client requests additional `orders:write` | Requires new decision or rejects per policy. | Old consent not silently expanded. |
| Client swaps user/tenant between consent and callback | Inconsistent transaction rejected. | Transaction binding. |
| Consent POST injects `payments:refund` beyond request | AS does not grant injected scope. | Browser body not trusted. |
| Resubmitting completed consent form | Duplicate rejected; no second grant created. | Single-use transaction. |
| Consent POST missing/wrong CSRF token per AS policy | Rejected. | AS transaction protection. |
| `redirect_uri` mismatches registration | AS does not send code/error to that URI. | No redirect to untrusted target. |
| Client callback receives wrong `state` | Client rejects response. | Anti-authorization-response-injection. |
| Code exchanged with wrong `code_verifier` | Token endpoint rejects. | PKCE code binding. |
| Same code exchanged a second time | Token endpoint rejects. | Single-use authorization code. |
| OIDC `prompt=none` when consent interaction is required | Returns appropriate OIDC error, does not auto-approve. | No-UI is not a bypass. |
| Client requests `offline_access` while policy forbids refresh tokens | No refresh token issued. | Offline access restricted. |
| Token with `aud=billing-api` and `orders:read` sent to Orders | RS rejects. | Scope does not replace audience. |
| Token has valid scope, order belongs to Tenant B | RS rejects. | Object-level authorization. |
| User revokes consent, Client uses revoked refresh token | AS rejects refresh. | Grant/refresh revocation. |
| Unexpired old JWT access token, RS checks only signature/exp | May still be accepted without revocation check. | Immediate revocation limitation. |
| Attacker copies unexpired bearer token | Risk of reuse within granted scope. | Consent does not prevent replay. |
| Impersonating client mimics reputable app with broad scopes | AS policy must restrict; UI shows clear identity. | Consent phishing defense. |

**Integration scenarios must cover both sides:** Client receiving authorization responses and tokens; AS verifying transactions/consent; RS verifying tokens and permissions. Testing only the UI screen is insufficient to prove tokens are issued and revoked safely.

## 19. Practice scenarios

**Scenario A — Logged in implies consent?** A user logged into the AS earlier. A new Client requests `orders:read`. May the AS automatically issue a code without any authorization decision?

**Explanation:** No. The AS must evaluate client, policy, existing consent/grant, and conditions allowing skipped interaction. A login session only addresses user authentication.

**Scenario B — User agreed to read, Client asks to write.** A user previously approved `orders:read`. Today the Client asks for `orders:write`. Can the AS issue a write token based on old consent?

**Explanation:** No. The new permission must be allowed by policy and receive a corresponding decision/consent if required; never infer write rights from read rights.

**Scenario C — Tampered form.** The browser alters `approvedScopes` to `payments:refund` even though the page only showed `orders:read`. What should the AS do?

**Explanation:** Reject or strip invalid permissions per defined contract; never escalate scopes. Load requested scopes and user/client/resource from the server-side transaction, never trusting form input.

**Scenario D — User clicks Deny.** The Client receives callback `error=access_denied&state=...`. May the Client try calling Orders using an ID token from another login?

**Explanation:** No. An ID token serves the OIDC RP, not as an Orders access token; denial of the new grant must be respected.

**Scenario E — OIDC prompt none.** The Client sends `prompt=none` when fresh user consent is needed. Can the AS auto-grant to avoid an error?

**Explanation:** No. If interaction is required and `prompt` forbids UI, the OP returns an appropriate error such as `consent_required`. Never treat no-UI as a bypass.

**Scenario F — Valid consent, wrong order owner.** A token with `aud=orders-api` and `scope=orders:read` is validly issued. `user-123` requests an order belonging to `user-999`. Should it be returned?

**Explanation:** No, unless an explicit override permission exists. The RS must verify owner/tenant on the actual record.

**Scenario G — Consent revoked while JWT remains unexpired.** The user revokes permissions, yet an attacker holds a bearer JWT access token with 5 minutes remaining; the RS checks only signature/exp. Can the token still work?

**Explanation:** Possibly. Revoking a grant does not automatically expire an offline self-verified JWT. Proper TTLs and RS revocation-awareness mechanisms are needed.

**Scenario H — Impersonating app.** A user logs in on the real AS and approves an impersonating app. Why is this still dangerous?

**Explanation:** The AS may issue **valid tokens to a malicious Client** if client registration/scope policies are weak or the user is deceived. Token signatures and a legitimate login page do not replace verifying Client identity, restricting scopes, and displaying clear consent details.

**Scenario I — Offline access.** The Client requests `offline_access` and the user agrees. Is the AS guaranteed to issue a perpetual refresh token?

**Explanation:** No. The AS must follow OIDC/profile and policy; it may withhold a refresh token or enforce TTLs, rotation, binding, and revocation.

**Scenario J — Consent from another tenant.** The same user uses the Client in Tenant A and Tenant B. May the AS reuse Tenant A's grant in Tenant B?

**Explanation:** Never assume so. Grants must be bound to the exact organizational context, resource, and policy; Tenant B may have different rules. Never reuse an out-of-context consent to open access.

## User consent design checklist

1. **Clear role separation:** User/Resource Owner, Client, AS, RS, and tenant admin each have distinct responsibilities.
2. **Validate request before screen:** Client registration, redirect URI, grant, resource, scope, and user session per policy.
3. **Separate authentication from consent:** successful login does not grant Client permissions; user consent does not override AS/tenant policies.
4. **Bind consent to transaction:** client ID, user/tenant, resource, requested scopes, PKCE challenge, expiry, and AS CSRF.
5. **Transparent UI design:** app identity verified per actual status, scopes described as actions, sensitive rights clear, prominent Deny button.
6. **Cap actually granted scopes:** never broader than request, client allowance, user entitlement, tenant policy, and consent choice.
7. **Support safe denial:** `access_denied` + state to verified redirect; never create grants/tokens for denied permissions.
8. **Protect Authorization Code + PKCE:** state, issuer/mix-up checks when needed, single-use code, redirect binding, S256 verifier at token endpoint.
9. **Conditional consent reuse:** exact user/client/tenant/resource/scope and current policy; re-prompt or reject when requesting new permissions.
10. **Distinguish OIDC:** `prompt=consent`, `prompt=none`, `offline_access`, and ID tokens apply per OIDC/profile, never turned into bypasses.
11. **Manage grant lifecycle:** secure storage, connected-apps view, withdrawal, refresh token revocation, and RS awareness of revoked access tokens.
12. **Enforce at RS:** issuer, audience, token type, exp/nbf, scope, status, and object/tenant authorization; sender proof when mandatory.
13. **Prevent abuse:** consent phishing, scope injection, open redirect, code injection, CSRF, XSS, token logging, and bearer replay.
14. **Test denial and edge paths:** user deny, new scope, admin block, no-UI prompt, invalid callback, old grant, revoked token, and cross-tenant.

## Remember

**User consent in Authorization Code** is a **contextual** approval allowing a Client to access a resource within specific scopes; it is neither proof of user login nor permission to bypass policies. The **Authorization Server** must validate the request, clearly inform the user of the permissions requested, record the decision bound to the exact transaction, and issue an **authorization code** matching the actually approved grant. The Client exchanges the code with **PKCE** (and client authentication if applicable) to obtain an access token with the right audience/scope; the **Resource Server** still verifies the token and per-record permissions. Stored consent may be reused **only while still valid**; new permissions require new decisions; revoking consent blocks refreshing/new tokens yet **does not automatically invalidate all already-issued JWTs immediately**. Proper design coordinates UI protection, client registration, code exchange, token storage, revocation, and defenses against token theft and replay.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0 — Consent, prompt and offline_access](https://openid.net/specs/openid-connect-core-1_0.html)
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
