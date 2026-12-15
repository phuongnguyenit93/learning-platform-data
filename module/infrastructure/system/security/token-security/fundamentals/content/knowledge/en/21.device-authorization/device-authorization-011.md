# Scope consent on device

## Learning objectives

In the **Device authorization** chapter of the **Token Security Fundamentals** module, the topic **scope consent on device** explains how a user reviews and approves the access scopes requested by an application on an **input-constrained device** (TV, casting device, printer, IoT device with a simple UI). In the **OAuth 2.0 Device Authorization Grant (RFC 8628)**, the user typically logs in and grants consent on **a second device with a browser**, instead of entering passwords or approving directly on the TV.

The core point is separating three questions: **which device is requesting access?**, **which scopes does the user agree to let that app use?**, and **what do the Authorization Server/Resource Server actually permit?** A short code shown on a TV does not create permissions by itself; an "Allow" button on a phone must not turn into permission to read all data or allow APIs to skip token validation.

After this lesson, you will be able to:

1. Describe the two devices, four OAuth roles, and flow from `device_authorization` to `token` using `device_code`.
2. Distinguish **`device_code`**, **`user_code`**, **`verification_uri`**, **`verification_uri_complete`**, **requested scope**, and **granted scope**.
3. Design a consent page accurately displaying **client, account, resource, scope, sensitive privileges, and offline access** on the verification device.
4. Build policies determining granted scopes based on **client registration, user entitlement, tenant policy, resource, and user approval**.
5. Handle **`authorization_pending`**, **`slow_down`**, **`access_denied`**, **`expired_token`**, lifetime, and polling interval per RFC 8628.
6. Analyze **device-code phishing**, device/user misbinding, QR/code fraud, token theft, and the boundaries of PKCE, DPoP, and mTLS.
7. Connect consent to access/refresh token issuance, audience/scope/tenant validation at the Resource Server, and subsequent revocation.

## 1. Why does consent on a device differ from regular web consent?

With a web application, the user can open the login screen and OAuth consent screen **inside the same browser running the Client**. However, many devices have:

- Remote controls, physical buttons, or small screens.
- No suitable keyboard for typing usernames, passwords, MFA, or reading long descriptions.
- A restricted browser, or no full browser at all.
- A need to pair with a user account already signed in on a phone/laptop.

The **Device Authorization Grant** solves this UX problem using two contexts:

| Context | Example device | Responsibility |
|---|---|---|
| **Primary device (requesting device)** | Smart TV running Orders Viewer. | Requests device authorization, displays instructions/code, polls token endpoint, and holds tokens once issued. |
| **Secondary device (authorization/verification device)** | Phone or laptop with a browser. | Opens AS website, signs in, verifies matching code/device, reads and decides consent. |
| **Authorization Server (AS)** | `https://auth.example.test`. | Binds codes to request, verifies user/client/policy, collects consent, issues tokens to the requesting device. |
| **Resource Server (RS)** | Orders API. | Validates issued tokens and decides actual permitted operations and data. |

**Do not interpret "scope consent on device" as the TV device itself rendering a trustworthy consent page.** The TV may mention expected scopes for user clarity, yet **trusted OAuth consent decisions must be handled by the AS** during the verification session, typically on the second device.

### Running example

~~~text
Device app:              Orders Viewer for TV
OAuth client_id:         orders-tv
Primary device:          Conference room TV
Verification device:     User's phone
Authorization Server:    https://auth.example.test
Resource Server:         Orders API (aud = orders-api)
Initial scope:           orders:read
Logged-in user:          user-123 in tenant-a
Purpose:                 Display viewable orders on TV
~~~

The user approving `orders:read` **does not** grant the TV `orders:write`, access to billing invoices, or access to orders in another tenant.

## 2. How does Device Authorization Grant differ from Authorization Code + PKCE?

| Criterion | Authorization Code + PKCE | Device Authorization Grant (RFC 8628) |
|---|---|---|
| Client initiation | Browser authorization request/redirect. | `POST` to **device authorization endpoint**. |
| Main intermediate artifacts | Authorization code, `state`, and PKCE challenge/verifier. | `device_code`, `user_code`, verification URI. |
| Where user logs in/consents | AS via browser redirect, typically same device. | AS on a **second device**, typically different from Client device. |
| How Client obtains tokens | Exchanges authorization code with verifier and client auth if applicable. | **Polls token endpoint** using `device_code` within lifetime. |
| PKCE | Protects authorization code exchange. | **Not a standard step of the grant**, as there is no authorization code exchanged with PKCE. |
| Notable risks | Code interception/injection, callback/state, mix-up. | User-code exposure/spoofing, tricking users into verifying attacker's flow, polling, and wrong-device binding. |
| Final permissions | Still constrained by AS; RS validates token and data rights. | **Same principle**, never skipped merely because a user code existed. |

Never use the Client Credentials flow instead of Device Authorization when **user-delegated** permissions are needed. Client Credentials grants **application/service** permissions per registration; Device Authorization typically engages a device in a user-confirmed grant under the right model.

Never force users to type their password on the TV and send it straight to the app just because a client ID exists. The device flow keeps user interaction with the **Authorization Server** on a safer input device, avoiding unnecessary password collection by the Client.

## 3. Scope, resource, consent, grant, and token: five distinct concepts

### Decision layers

| Concept | Example | Who controls it? | Key note |
|---|---|---|---|
| **Requested scope** | `orders:read`. | Client submits request. | This is a **proposal**, not yet granted authority. |
| **Resource/audience** | `orders-api`. | Client may indicate target; AS decides who token is for. | Never use Billing tokens to call Orders. |
| **User consent** | User agrees to let Orders Viewer read allowed orders. | AS collects/records decision per user, client, resource, tenant, and transaction. | Cannot exceed user or organizational rights. |
| **Authorization grant** | Grant from user-123 to orders-tv with `orders:read`. | Managed by AS, enforcing policies/expiry/revocation. | May involve prior consent, admin approval, or fresh prompt. |
| **Granted scope on access token** | `scope="orders:read"`. | Issued by AS per grant/policy. | RS must check granted scope **and** object permissions. |

### Scope example

~~~text
Requested by TV:
  orders:read orders:write

Allowed for registered client:
  orders:read

Allowed by tenant:
  orders:read

Actual user approval:
  orders:read

Effective grant:
  orders:read
~~~

The AS **must not** grant `orders:write` just because the TV asked for it. Depending on policy/protocol, the AS may **reject the initial request** or **grant a narrower scope**; if reduced scopes are supported, the token response must reflect the actual granted scope per OAuth.

**Consent is not pure set intersection in every system.** Real policies also weigh tenant, per-resource rules, authentication strength, device type, stored consent, data classification, and lifetime. Presenting it as sets only aids reasoning.

## 4. Overall flow: user approves scopes on the second device

~~~mermaid
sequenceDiagram
    actor U as User
    participant TV as TV / Device Client
    participant AS as Authorization Server
    participant Phone as Phone Browser
    participant API as Orders API
    TV->>AS: POST device_authorization: client_id + scope/resource
    AS->>AS: Validate client registration and preliminary policy
    AS-->>TV: device_code, user_code, verification_uri, expires_in, interval
    TV-->>U: Display URL/QR and user_code
    TV->>AS: POST token: device_code
    AS-->>TV: authorization_pending
    U->>Phone: Open verification_uri and enter/confirm user_code
    Phone->>AS: User login/session + user_code
    AS->>AS: Map code to transaction and evaluate policy
    AS-->>Phone: Page showing Client, resources, scopes, account
    U->>Phone: Select Allow or Deny
    Phone->>AS: Consent decision for verified transaction
    AS->>AS: Record approved/denied state and granted scopes
    TV->>AS: Poll token endpoint per interval
    alt Approved and code still valid
        AS-->>TV: Access token, granted scope; refresh token if policy permits
        TV->>API: Authorization: Bearer access token
        API->>API: Verify issuer/audience/scope/tenant/owner
        API-->>TV: Only permitted data
    else Denied or expired
        AS-->>TV: access_denied or expired_token
        TV-->>U: Notify connection unsuccessful
    end
~~~

Steps happen **asynchronously**: the TV can poll multiple times while the user is still typing the code or considering consent. Reaching "AS approved" **does not mean tokens are pushed through the browser to the TV**; the primary device fetches tokens via the **token endpoint** with `device_code`.

## 5. How does the device request device authorization?

### Device authorization endpoint

Per RFC 8628, the Client starts with an `application/x-www-form-urlencoded` request to the AS's device authorization endpoint:

~~~http
POST /device_authorization HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

client_id=orders-tv&scope=orders%3Aread
~~~

`client_id` identifies the registered Client. Many TVs/input-constrained devices are **public clients**, so **never assume client ID is secret** or embed a shared client secret and treat the device as confidential. If the Client is genuinely confidential and the AS requires it, it must perform proper client authentication; not every TV can protect credentials.

If the AS supports **Resource Indicators (RFC 8707)** for the deployment profile, the request can include:

~~~http
POST /device_authorization HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

client_id=orders-tv&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

`resource` is **an extension when supported by the AS**, not a mandatory parameter of RFC 8628. How `resource` maps into an `aud` claim or introspection metadata depends on the AS/profile.

### Response from AS

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "device_code": "<HIGH_ENTROPY_DEVICE_CODE_FOR_DEVICE_ONLY>",
  "user_code": "ABCD-EFGH",
  "verification_uri": "https://auth.example.test/activate",
  "verification_uri_complete": "https://auth.example.test/activate?user_code=ABCD-EFGH",
  "expires_in": 600,
  "interval": 5
}
~~~

Values are **placeholders** and an illustrative user code. The AS generates codes per policy. `verification_uri_complete` is **optional**, while `verification_uri`, `device_code`, `user_code`, and `expires_in` are primary components of the device authorization response; `interval` may also be absent.

| Field | Who uses it? | Security meaning |
|---|---|---|
| **`device_code`** | **Primary device** sends to token endpoint. | Long unpredictable code, must stay secret from users/external websites; never shown publicly on TV/QR. |
| **`user_code`** | User enters/confirms on second device. | Short easy-to-enter code, requires attempt limits and TTL due to lower entropy. |
| **`verification_uri`** | User opens AS website. | URL must point to the exact trusted AS, using HTTPS in deployment. |
| **`verification_uri_complete`** | User opens/scans QR with pre-filled code. | Cuts typing, **must never skip confirming exact device/code and consent**. |
| **`expires_in`** | TV and AS. | Seconds the codes stay valid from response issuance; never poll endlessly. |
| **`interval`** | TV. | Minimum polling spacing in seconds if provided by AS. |

**Never place `device_code` in QR codes or verification screens.** `device_code` is the credential used to obtain tokens after user authorization completes; `user_code` only links the user's session on the second device to the pending transaction.

## 6. Which code is shown on the TV vs. on the phone?

The TV typically displays:

~~~text
CONNECT ORDERS VIEWER

1. On your phone or computer, open:
   https://auth.example.test/activate

2. Enter code:
   ABCD-EFGH

3. Review the app name, account, and permissions on the verification page.
   Only select Allow if you are connecting this TV yourself.

Code is time-limited. If expired, select Start over.
~~~

### With QR or `verification_uri_complete`

The TV may also display a **QR opening `verification_uri_complete`**, saving the user from typing `user_code`. Even after opening the link, the AS **should display or prompt the user to confirm the code** and ensure the user recognizes the device/app being paired. RFC 8628 highlights mitigating remote phishing when using the complete verification URI: never turn a QR click into **silent consent**.

### Things to verify

1. **Right AS website:** domain, HTTPS, certificate, and organization name per trusted source; never follow strange links from emails/messages.
2. **Right code:** code on the verification page matches the code on the device the user is connecting.
3. **Right app and device:** displayed details must come from AS-verified registration/transaction; a self-asserted device name from the client is **not strong identity proof**.
4. **Right account/tenant:** the phone may be logged into a different account than the one the user intends on the TV.
5. **Right permissions:** read scopes, session retention duration, data, and revocation method carefully before approving.

**Never enter a code sent by a stranger over chat or read over the phone to "verify your account".** Such a code may belong to an attacker-initiated session, causing tokens to be issued **to the attacker's device** once the victim approves.

## 7. What must the scope consent page on the second device display?

**The consent page belongs to the AS**, not merely an in-app modal on the TV. The AS must verify the transaction before letting the user decide.

### Illustrative UI

~~~text
CONFIRM DEVICE CONNECTION

Signed in as:       user-123@tenant-a
Device code:        ABCD-EFGH
Requesting app:     Orders Viewer for TV
App origin:         Registration verified by AS
Resource:           Orders API

The app wants to:
  ✓ View orders your account is permitted to read
    (orders:read)

The app is NOT granted:
  ✗ Edit/cancel orders (orders:write)
  ✗ Refunds (payments:refund)

No long-term offline access
unless separately stated and actually issued by AS.

Only continue if you are connecting the TV showing this code.

   [Deny]          [Allow viewing orders]
~~~

This is a **UI content template**, not an assertion that any arbitrary Client is "verified" in practice. If the AS lacks a basis to verify the developer, it should not render false trust badges.

### Mandatory considerations

| What to display | Question the user must answer | Risk if omitted |
|---|---|---|
| **Client name and origin** | "Which app am I connecting?" | Consent phishing via impersonated apps. |
| **Code or cross-check info** | "Is this the TV I just started?" | Authorizing an attacker's session. |
| **Signed-in account** | "Am I using the right account/tenant?" | Linking wrong account or leaking corporate data. |
| **Resource/API** | "What kind of data will the app access?" | Hiding requests targeting another RS. |
| **Action-oriented scopes** | "Read, write, delete, export, or pay?" | Confusing sensitive privileges with plain read access. |
| **Offline/persistent access** | "Can the device keep accessing after I leave with my phone?" | Approving refresh tokens without understanding duration. |
| **Denial/revocation** | "Can I refuse or disconnect later?" | Consent lacks meaningful choice. |

### Do not show raw scope codes alone

`orders:read`, `reports:export`, or `offline_access` can be opaque to users. Use **action-oriented descriptions**, such as:

- `orders:read` → "View orders you are permitted to view."
- `orders:write` → "Create or modify orders within your permissions."
- `reports:export` → "Export reports containing data your account is authorized to access."
- `offline_access` (if OIDC is used per profile) → "Allow the app to maintain access when you are not actively using the verification device."

Descriptions must be controlled by **AS/RS policy**, never relying wholly on arbitrary Client-supplied text. Identical scope strings across different APIs do not automatically mean identical privileges.

## 8. Granted scopes do not depend solely on clicking "Allow"

The user **cannot mint extra scopes** for the Client via consent. The Authorization Server must evaluate:

~~~text
Requested scopes       = {orders:read, orders:write, reports:export}
Registered client      = {orders:read, orders:write}
User entitlement       = {orders:read, orders:write}
Tenant policy          = {orders:read}
Resource supported     = {orders:read, orders:write}
Approved by user       = {orders:read}

Effective grant:
  {orders:read}, if AS allows issuing this subset.

Not granted:
  orders:write    (restricted by tenant policy/user approval)
  reports:export  (outside registration/resource)
~~~

**Policy can reject the entire transaction** if the Client requests disallowed scopes or the AS does not support partial grants. If reduced scopes are supported, issued tokens must reflect **granted scopes**, never silently copying all requested scopes into the access token.

### Decision separation table

| Control | Question | Responsible party |
|---|---|---|
| Client registration | Is client permitted device grant, that API, and those scopes? | AS. |
| Client type/authentication | Public or confidential device; is client auth required? | AS per registration. |
| User authentication | Who is the account on the phone, is auth strength sufficient? | AS. |
| User/tenant policy | Is subject allowed to grant/delegate this scope in that tenant? | AS and trusted entitlement source. |
| User consent | Did user genuinely approve this client using the described rights? | AS during verification flow. |
| Token issuance | Which audience, scope, TTL, refresh grant, and binding are issued? | AS. |
| Object authorization | May this user/client read this specific order? | RS. |

### Consent ≠ authentication ≠ authorization

- **Login succeeded:** AS knows the subject interacting on the phone.
- **Consent succeeded:** user allows Client to exercise described rights within policy limits.
- **Tokens issued:** AS determines **effective scopes** and protects tokens.
- **API permitted:** RS validates token and record policy at call time.

Never skip any step merely because the TV displayed the right code.

## 9. Stored consent, incremental consent, and admin consent

### Must every connection prompt again?

Not necessarily. The AS may already hold a valid **grant/consent** for the same user, client, resource, tenant, and scopes, or the organization may hold an appropriate approval. Still, **linking a new device** may require device and transaction confirmation per risk policy — do not skip this merely because the user previously consented to the app.

| Case | Possible handling |
|---|---|
| User previously granted `orders:read` to same client/resource/tenant | AS may reuse grant within policy limits; still verify new pairing. |
| TV now requests additional `orders:write` | AS must evaluate new privilege and request incremental decision or deny. |
| Previous consent was revoked | Never reuse old grant; re-evaluate policy fresh. |
| Different tenant or account | Never carry over old user/tenant grants. |
| Tenant admin blocked the app | User cannot bypass by clicking Allow themselves. |
| Admin pre-approved certain scopes | AS can reduce friction, yet still enforce resource/user boundaries and policy. |

### Incremental consent

The Client should ask for **minimal scopes** at pairing time, e.g., `orders:read`. If the user later enables an admin feature needing `orders:write`, the app must initiate a new authorization decision per AS support.

**Never edit an existing token's scopes** by tampering with the JWT payload or adding scopes to API requests. Issued access tokens do not self-expand; new decisions must go through the AS.

### Partial consent

If the AS lets users toggle individual scopes, e.g.:

~~~text
[x] View orders        orders:read
[ ] Edit orders        orders:write
~~~

the AS must bind selections **to the stored transaction**. Never trust a form body sending `approved_scopes=admin` without validating against requested scopes, registration, user/tenant entitlements, and active policy.

If the AS does not support partial consent, the UI should make clear the user can only **allow the entire valid set** or **deny**, rather than rendering fake checkboxes while issuing all scopes anyway.

## 10. Binding consent to the exact user code and exact device

This is the distinctive security aspect of the Device Authorization Grant. The AS must know **which session is awaiting user verification**, rather than accepting a free-floating "Allow" button as proof.

### Transaction stored at the AS

~~~text
device_authorization_transaction:
    transaction_id = internal-id
    device_code_hash_or_verifier = protected, high-entropy
    user_code_hash_or_lookup = protected, rate-limited
    client_id = orders-tv
    requested_resource = orders-api
    requested_scope = {orders:read}
    created_at = timestamp
    expires_at = short TTL
    poll_interval = 5 seconds
    state = pending
    approved_subject = null
    approved_tenant = null
    granted_scope = empty
    consumed = false
~~~

This schema is an **illustrative data model**. How code hashes/lookups are stored depends on the AS; user codes have lower entropy than device codes so they require **strong rate limiting**, never assuming a simple hash alone replaces brute-force defense.

### State machine

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Device authorization request
    Pending --> Pending: Poll authorization_pending
    Pending --> Approved: User authenticates, confirms code, valid consent
    Pending --> Denied: User denies or policy blocks
    Pending --> Expired: TTL elapsed
    Approved --> Consumed: Device fetches tokens once successfully
    Approved --> Expired: Expired before receiving tokens (per policy)
    Denied --> [*]
    Expired --> [*]
    Consumed --> [*]
~~~

The AS must guarantee **consistency between authorization decisions and device-code consumption**, avoiding incompatible outcomes under two concurrent polling requests.

### Checks when the user clicks Allow

1. `user_code` matches an **active pending transaction**, unexpired and unused.
2. User authenticated sufficiently per policy and consented within an **appropriate AS session**.
3. **Client ID and metadata** come from trusted registration, never overridden by caller POST forms.
4. User selected the right **account/tenant** and resource.
5. **Approved scopes** fall within requested scopes and AS/policy-permitted rights.
6. The AS site protects the confirmation action with proper **CSRF defenses**.
7. The decision is recorded **atomically**, binding subject/tenant/granted scopes to the device authorization transaction.
8. Never leak tokens directly into query URLs on the second device or external sites.

### Pseudocode for the consent decision

~~~text
approveDeviceTransaction(verificationSession, userCode, selectedScopes):
    require authenticated AS user session
    require CSRF and transaction integrity checks

    tx = lookupPendingTransactionByUserCode(userCode)
    if tx missing, expired, denied, or alreadyConsumed:
        reject

    client = trustedClientRegistry.find(tx.clientId)
    if client missing or not allowed device_authorization_grant:
        reject

    policy = evaluateCurrentAuthorizationPolicy(
        user=verificationSession.subject,
        tenant=verificationSession.tenant,
        client=client,
        resource=tx.requestedResource,
        scopes=tx.requestedScopes
    )
    if policy denies:
        reject

    approved = validateSelection(selectedScopes)
    if not subset(approved, tx.requestedScopes):
        reject
    if not subset(approved, policy.allowedScopes):
        reject
    if approved empty and policy requires nonempty grant:
        reject

    showOrVerifyClientAndUserCodeConfirmation(tx, client)
    atomicallyMarkApproved(
        tx, subject=verificationSession.subject,
        tenant=verificationSession.tenant,
        grantedScopes=approved
    )
~~~

This is **security pseudocode**, not complete Authorization Server code. Specifically, **never let `selectedScopes` or `client_id` from the browser override the original transaction**, and never treat a Client-asserted device name string as verified device attestation.

## 11. Polling the token endpoint while the user considers consent

TVs typically receive no authorization redirect response. Instead, they **poll the token endpoint** with `device_code`.

### Request

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=<DEVICE_CODE>&client_id=orders-tv
~~~

The URL-decoded `grant_type` value is **`urn:ietf:params:oauth:grant-type:device_code`**. Public clients supply `client_id`; confidential clients must authenticate at the token endpoint per their registered method and active RFC 8628/OAuth rules.

**The device does not send `user_code` to fetch tokens.** `user_code` links the user at the verification endpoint. `device_code` is the credential for **the exact transaction** initiated by the device.

### While undecided

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "authorization_pending"
}
~~~

The device **keeps waiting** and polls again only when allowed; it **never** tries to log in on the user's behalf or self-approve scopes.

### States to handle

| Error from token endpoint | Meaning | Device behavior |
|---|---|---|
| **`authorization_pending`** | User has not completed authorization. | Continue polling per `interval`, with time limit. |
| **`slow_down`** | Client polling too fast or AS requests load reduction. | **Increase interval by at least 5 seconds** for subsequent polls per RFC 8628. |
| **`access_denied`** | User denied grant. | **Stop** polling, no access token; report clearly without pressuring. |
| **`expired_token`** | Device code expired. | **Stop**, let user start a new transaction if desired. |
| **Client authentication/invalid request error** | Invalid client or malformed request. | Stop and diagnose config; never silently drop authentication. |
| **Network/timeout error** | AS may be unreachable. | Reduce polling frequency, typically exponential backoff, no rapid loop. |

### Interval and deadline

- If the AS returns `interval`, the Client **must not poll faster than that interval**.
- If `interval` is omitted, RFC 8628 specifies **a default of 5 seconds**.
- Each time `slow_down` arrives, add **5 seconds** to the polling wait for subsequent polls; never revert to the initial interval immediately.
- On network timeouts, **reduce frequency** with appropriate backoff, e.g., progressive wait increases.
- Stop when `expires_in` elapses or the AS returns a terminal error.
- To protect AS resources, avoid TVs polling in synchronized lockstep; consider jitter **that never violates the minimum interval**.

### Why does polling matter for consent?

The token endpoint must never **issue tokens while status is pending**. A user reading the permission screen on their phone takes time. `authorization_pending` is normal, not an error justifying switching to **a broader-privilege grant** or bypassing policy.

## 12. After consent, how is the access token issued?

Once the AS verifies the user and valid grant, a poll from **the exact Client/unexpired device code** can receive:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN_FOR_ORDERS>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "<OPTIONAL_REFRESH_TOKEN_IF_POLICY_ALLOWS>"
}
~~~

The response is **illustrative**; `refresh_token` may be completely absent. `scope` in the OAuth token response must reflect **any difference from requested scope** if granted scope differs from requested scope, and may be omitted if unchanged. Never treat values from the original request as proof all scopes were granted.

### Illustrative JWT access token

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "client_id": "orders-tv",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456600,
  "tenant_id": "tenant-a"
}
~~~

These are **illustrative claims**. Access tokens can be **signed JWTs** or **opaque strings**. Exact claims depend on the AS/profile; never assume every device token carries `device_id`, `tenant_id`, or JWT format. For opaque tokens, the RS can look up metadata via **token introspection (RFC 7662)**.

### Right resource/audience

~~~http
GET /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_FOR_ORDERS>
~~~

The Orders API must:

1. Verify issuer, signature/JWKS, or trusted opaque introspection.
2. Confirm the token is intended for **`aud=orders-api`**, rejecting OIDC ID tokens or refresh tokens used as access tokens.
3. Verify `exp`, `nbf`, token type, revocation status, and sender proof when present.
4. Confirm `orders:read` is actually in **granted scopes**.
5. Enforce user/client permissions on **each order, tenant, and data attribute**.

**`user_code` must never be presented to the Orders API.** It serves verification/pairing only; the API needs a protocol-issued access token.

## 13. Refresh tokens and `offline_access` on long-lived devices

A TV may stay signed in for days. Still, user agreement to connect **does not mean an unlimited refresh token is issued**.

### Questions the consent screen should make clear

- Does the app use access only while the user is in front of the TV, or also **after the user leaves with their phone**?
- Is the TV a **personal device** or a shared device in a meeting room/hotel?
- Must long-lived tokens be stored; is there a **don't keep session** option?
- Can the user view **connected devices** and disconnect them from their account?
- Is access constrained by tenant, data class, or organizational timeout?

### OIDC and `offline_access`

If AS/Client use **OpenID Connect**, the `offline_access` scope carries specific meaning under OIDC and OP policies. Example request:

~~~text
scope=openid orders:read offline_access
~~~

**Do not assume `offline_access` is supported by default across every OAuth 2.0 AS.** User consent or related admin policies may be required, and the Client requesting this scope **does not guarantee** a refresh token will appear in the response.

### Where must refresh tokens be protected?

For TVs/public clients, refresh tokens are highly sensitive credentials. Principles:

1. Never show refresh tokens in UI, QR, user codes, URLs, or logs.
2. Use platform secure storage/keystores where available; restrict token export and backups.
3. Apply **refresh token rotation** or **sender-constraining** for public clients per BCP/profile and AS capability.
4. Detect reuse and revoke grants/token families on compromise signals per policy.
5. Fresh tokens must never exceed the original grant's scopes, resources, or permissions.
6. Support **logout, unlink device, grant revocation**, and clear behavior when a TV is lost/sold/reassigned.

### Never store user authentication credentials on the TV

Device Authorization exists to avoid typing passwords on TVs. **Never collect passwords/MFA recovery codes inside the TV app** just to keep a "persistent session"; use proper tokens, store securely, and let users revoke access anytime.

## 14. Device-code phishing: when the real AS page can still be abused

This is a signature risk of the Device Authorization Grant.

### Spoofing scenario

1. Attacker starts a **device authorization transaction on an attacker-controlled device/app**, receiving a valid `user_code` and secret `device_code`.
2. Attacker sends the victim a message like: "To verify your account, visit this website and enter code ABCD-EFGH."
3. Victim opens **the genuine AS website**, signs into their account, and enters the attacker-supplied code.
4. If the victim approves the prompted permissions, the AS marks **the attacker's transaction** authorized.
5. **Attacker uses their `device_code`** to poll the token endpoint and can receive access tokens within the grant.

~~~mermaid
sequenceDiagram
    participant Attacker as Attacker device
    participant AS as Real Authorization Server
    participant V as Victim / phone
    Attacker->>AS: Create device flow for attacker's client/session
    AS-->>Attacker: device_code (secret) + user_code
    Attacker-->>V: Trick into entering user_code via message
    V->>AS: Open real AS verification page and enter code
    AS-->>V: Display Client, scope, and context
    V->>AS: If fooled: approve
    AS->>AS: Mark attacker's transaction authorized
    Attacker->>AS: Poll with held device_code
    AS-->>Attacker: Tokens unless blocked by other controls
~~~

**Having the right login domain does not guarantee safety** if the user is approving **an attacker-initiated transaction**. This is **OAuth authorization phishing**, requiring no password theft.

### Prevention for users

- Enter codes only after **you just initiated a connection on a device you recognize**.
- Match the code on the AS screen against the code displayed on the actual TV.
- Check app name, requested data, account/tenant, and necessity of permissions.
- **Never act on device codes arriving via unsolicited email, chat, calls, or notifications**, even if the sender claims to be tech support.
- Use the "Connected devices/apps" page to revoke permissions if approved by mistake.

### Prevention for AS and products

1. State clearly **this connects another device/app**, not a routine security verification check.
2. Verify and display **client identity** from trusted registration; restrict registration of abusable clients.
3. Require user confirmation of code/device even when arriving via `verification_uri_complete`/QR per appropriate UX.
4. Apply **rate limiting** to user-code lookups, token endpoints, and suspicious activity.
5. Restrict sensitive/admin/financial scopes, requiring step-up authentication or admin approval per policy.
6. Bind grants to exact user/tenant/resource, write audits, and support fast revocation.
7. Never let Clients customize scope descriptions or app names arbitrarily on AS screens to impersonate others.
8. Show warnings/guidance when users arrive from unknown links or see transactions they did not start.

**Code confirmation only cuts accidental cross-pairing**; it cannot by itself stop an attacker from sending a real code from their own session. The key signal is **whether the user actively initiated connecting the device currently displaying that code**.

## 15. User-code exposure, brute force, and token polling abuse

### `user_code` is built for human entry

It is shorter than `device_code` so users can enter it on a phone keyboard. Therefore:

- Never treat it as a high-entropy secret.
- The AS must **cap attempts**, keep TTLs short, and lock/delay temporarily under repeated guessing.
- Never let user-code lookups leak account details, sensitive scopes, user identities, or overly detailed state to unauthenticated callers.
- Never accept an expired/completed user code as a new transaction.

### `device_code` serves a different purpose

`device_code` is a long unpredictable code for the Client and AS, used at the token endpoint. It must:

- Be sent only to the initiating **Client device**, never embedded in QR codes or user instructions.
- Never be printed in access logs, crash logs, support tickets, telemetry, or browser history.
- Be bound to client registration, transaction state, TTL, and authentication policy if applicable.
- Allow **fetching tokens only per user/AS-approved outcome**; block improper reuse.

### Polling too fast

A buggy fleet of devices can send huge volumes of requests to the AS even without an attacker. Alongside `interval`/`slow_down`, the AS needs rate limiting, quotas, optimized lookups, and anomaly detection. Clients must stop when transactions finish; never retry infinitely every 100 ms.

## 16. Consent in multi-user, multi-tenant, and shared-device environments

### Right user on the phone, yet who owns the TV?

A TV may sit in a hotel or conference room. The phone signs in as `user-123@tenant-a`, yet the TV sits in a public space. If the app retains a refresh token, clicking "Allow" can inadvertently leave **a long-lived session on a shared device**.

Mitigations to consider:

1. Display account/tenant and describe **which device is receiving access**.
2. Tell the user whether the session persists after they leave; consider short-lived sessions/no refresh on shared devices.
3. Provide a **Disconnect immediately on TV** button and account-management revocation.
4. Never display sensitive data fields on shared screens without extra confirmation.
5. Enforce tenant policies and data classification even when the user consents.

### A valid scope can still over-reach on a specific record

~~~text
Trusted access token:
    sub       = user-123
    client_id = orders-tv
    aud       = orders-api
    scope     = orders:read
    tenant    = tenant-a

Requested order:
    id        = order-999
    tenant    = tenant-b
    owner     = user-999

Result:
    DENY, unless valid cross-tenant/owner override exists.
~~~

You cannot see `orders:read` and conclude the user can read **every order**. The Resource Server must enforce owner/tenant and business rules on actual records.

### A device is not automatically an admin actor

A TV app client may be registered only for read permissions. If it attempts to ask for `payments:refund`, the AS should reject per policy even if the user holds an admin role. **User consent does not let a client wield all of the user's privileges automatically.**

### One Client, many physical devices

Two TVs running the same app may share `client_id=orders-tv`, yet **each device authorization session must have its own codes and state**. If the system needs to distinguish individual devices granted access, manage device identity/registration **through a trusted mechanism**, not a self-declared `device_id=meeting-room-tv` query parameter.

## 17. Java: client polling model ensuring no tokens before consent

The snippet below illustrates **polling control logic**, without implementing a full OAuth client/AS. In real systems, use a trusted client library, endpoint metadata, and verified JSON/TLS handling.

### Data model

~~~java
import java.time.Duration;
import java.time.Instant;

record DeviceGrant(
    String deviceCode,
    String userCode,
    String verificationUri,
    Instant expiresAt,
    Duration interval
) {
    DeviceGrant {
        if (deviceCode == null || deviceCode.isBlank()) {
            throw new IllegalArgumentException("Missing device code");
        }
        if (userCode == null || userCode.isBlank()) {
            throw new IllegalArgumentException("Missing user code");
        }
        if (interval == null || interval.compareTo(Duration.ZERO) <= 0) {
            interval = Duration.ofSeconds(5);
        }
    }
}
~~~

This assumes the earlier step received `device_code`/`user_code`/`verification_uri` and `expires_in` from the AS and computed `expiresAt` against a trusted clock. **Never put full responses or device codes in logs**.

### Handling polling states

~~~java
import java.time.Duration;

enum DevicePollDecision {
    WAIT, RETRY_SLOWER, SUCCESS, DENIED, EXPIRED, FAIL
}

record DevicePollState(Duration minInterval, DevicePollDecision decision) {
    static DevicePollState initial(Duration serverInterval) {
        Duration interval = serverInterval == null
                ? Duration.ofSeconds(5) : serverInterval;
        if (interval.compareTo(Duration.ZERO) <= 0) {
            throw new IllegalArgumentException("Invalid polling interval");
        }
        return new DevicePollState(interval, DevicePollDecision.WAIT);
    }

    DevicePollState onOAuthError(String error) {
        return switch (error) {
            case "authorization_pending" ->
                    new DevicePollState(minInterval, DevicePollDecision.WAIT);
            case "slow_down" ->
                    new DevicePollState(
                            minInterval.plusSeconds(5),
                            DevicePollDecision.RETRY_SLOWER);
            case "access_denied" ->
                    new DevicePollState(minInterval, DevicePollDecision.DENIED);
            case "expired_token" ->
                    new DevicePollState(minInterval, DevicePollDecision.EXPIRED);
            default ->
                    new DevicePollState(minInterval, DevicePollDecision.FAIL);
        };
    }

    DevicePollState onSuccess() {
        return new DevicePollState(minInterval, DevicePollDecision.SUCCESS);
    }
}
~~~

This is **minimal state**, without HTTP calls, scheduler, deadline, retry/jitter, authentication, or token validation. The orchestrator must enforce:

~~~text
deviceGrant = requestDeviceAuthorizationFromTrustedAS()
displayVerificationInstructions(deviceGrant.verificationUri, deviceGrant.userCode)
pollState = initial(deviceGrant.interval)
deadline = deviceGrant.expiresAt

while before(deadline):
    waitAtLeast(pollState.minInterval)
    result = POST_AS_TOKEN_ENDPOINT(
        grant_type = urn:ietf:params:oauth:grant-type:device_code,
        device_code = deviceGrant.deviceCode,
        client_auth_or_client_id = configuredClientIdentity
    )
    if result.networkTimeout:
        pollState = applyNetworkBackoffWithoutViolatingMinimum(pollState)
        continue
    if result.success:
        acceptOnlyValidTokenResponseWithinExpectedGrant(result)
        stop
    pollState = pollState.onOAuthError(result.error)
    if pollState.decision in {DENIED, EXPIRED, FAIL}:
        stopAndReportAppropriateMessage()
~~~

**Important:** logic must detect network errors **before** assuming an OAuth `error` arrived; the pseudocode intentionally omits exception/timeout and detailed scheduler logic. Never use busy-wait loops, never reset `slow_down`, never issue tokens in pending state.

### Java/Spring Security in real systems

**Spring Security Resource Server** validates access tokens using appropriate JWT/opaque configuration; that handles **receiving tokens at the API**, not the device initiating the Device Grant. When building a TV Client or AS, check **which library version supports the Device Authorization Grant**, required endpoints, transaction state storage, CSRF on verification UI, and client authentication; never assume an `oauth2Login()` (Authorization Code) setup handles RFC 8628 device polling automatically.

## 18. How should the Authorization Server test consent on device?

### End-to-end test matrix

Assume `orders-tv` is registered only for `orders:read` against `orders-api`, user `user-123` belongs to tenant A. AS returns `interval=5`, `expires_in=600`.

| Scenario | Expected outcome | Verification |
|---|---|---|
| TV sends valid device authorization request | AS returns device code, user code, verification URI, TTL, and interval. | Compliant RFC 8628 initiation. |
| Client not registered for device grant | AS rejects. | Grant policy. |
| Client asks `orders:write` outside registration | Does not issue that scope; may reject entire request. | Client allowed scopes. |
| User code shown yet no user verified | Token endpoint returns `authorization_pending`. | Never self-issue tokens. |
| Device polls faster than interval | AS may return `slow_down`/rate limit; client increases wait. | Polling compliance. |
| `interval` absent from response | Client defaults to 5 seconds. | RFC default. |
| User enters wrong user code | AS leaks no transaction/identity; limits attempts. | Brute-force/enumeration defense. |
| User code expired | AS rejects verification; TV gets `expired_token` on poll. | TTL. |
| User enters code from another session | Never approves wrong device. | Transaction binding. |
| User opens QR with `verification_uri_complete` | AS still displays/confirms matching code and permissions. | Prevents pairing confusion. |
| User is in different account/tenant | Never reuses initial account/tenant's grant. | Identity/tenant binding. |
| Client spoofs reputable app name | AS relies on real registration/verification without mislabeling. | Consent phishing defense. |
| User clicks Deny | Token endpoint returns `access_denied`; TV stops. | Denial respected. |
| User clicks Allow for valid read permission | AS records exact user/client/resource/approved scope. | Consent grant. |
| Browser tampers form adding `payments:refund` | AS never grants injected permission. | Server-side scope evaluation. |
| Consent form resubmitted | Does not create two grants/tokens outside policy. | Atomic decision. |
| AS page lacks CSRF protection | Test flags failure / blocks forged requests. | Verification UI safety. |
| User previously consented to app | AS still verifies pairing/device transaction per policy. | No silent device linking. |
| Token response grants fewer scopes than requested | Returned scope matches contract and Client uses only granted scopes. | Scope downscoping. |
| Access token `aud=billing-api` sent to Orders | Orders rejects. | Audience validation. |
| `orders:read` token attempts order edit | Orders rejects, typically 403. | Scope authorization. |
| Token reads order from another tenant | Orders rejects. | Object/tenant authorization. |
| TV sends `user_code` to token endpoint instead of `device_code` | AS rejects request. | Code purpose separation. |
| Attacker guesses `device_code` | Success probability negligible; AS rate-limits and enforces bindings. | Device code secrecy. |
| Two TVs share client ID with parallel flows | Each TV receives tokens only for its own transaction. | Multi-device isolation. |
| Device code already used successfully | No re-issuance outside policy on reuse. | One-time/consistency. |
| User revokes grant then TV refreshes | AS denies refresh on revoked grant. | Consent revocation. |
| Old JWT access token remains unexpired after revoke | RS behaves per actual state/TTL, never claiming instant revocation. | Token lifecycle. |
| TV lost/sold, user selects unlink | Device session/grant/tokens invalidated per policy. | Device lifecycle. |
| Attacker emails user code then victim consents | Tabletop/test detects/mitigates phishing flow. | User-initiated consent. |
| Network timeout during polling | Backoff, no request storm or fail-open. | Availability and security. |
| AS returns `slow_down` twice | Wait increases by 5 seconds each time, never resets. | RFC backoff. |
| Client leaks device code to URL/logs | Audit catches and enforces redaction. | Credential protection. |

### Test beyond the TV alone

Verify **three points**:

1. **Device Client:** codes, UI, polling interval, token storage, stop/timeout/unlink.
2. **Authorization Server:** verification UI, account/tenant, consent policy, transaction atomicity, grants/tokens, rate limits.
3. **Resource Server:** issuer, audience, scope, expiry, sender binding, object/tenant authorization.

A UI test showing "the Allow button appeared" **does not prove** tokens were issued with the right scope or that attacker-device codes are thwarted.

## 19. Misconceptions about scope consent on device

| Misconception | Why wrong? | Right understanding |
|---|---|---|
| "Having `user_code` means access was granted." | User code only pairs the verification session. | Requires AS user auth, consent, policy, and token issuance. |
| "User types the code on the TV." | Primary device usually has constrained input. | User enters/confirms on **a second device** via AS website. |
| "`device_code` and `user_code` are interchangeable." | Device code polls tokens; user code verifies user. | Never put device code on UI/QR. |
| "TV has a client ID so it is fully trusted." | Client ID is not a secret. | Registration, auth if applicable, scope, and code binding are still required. |
| "Signing in on the phone equals consenting." | Authentication only identifies the user. | Appropriate grant/consent and policy are still needed. |
| "Scope on the TV is what gets granted." | Client only proposes permissions. | AS decides granted scope. |
| "User is admin so TV gets every scope." | Client and tenant policies still constrain it. | Least privilege and step-up. |
| "Having `orders:read` lets TV view every order." | Scope does not replace owner/tenant checks. | RS checks specific records. |
| "QR is a guaranteed security measure." | QR can lead to a wrong URL or attacker transaction. | AS domain, code confirmation, user-initiated pairing. |
| "`verification_uri_complete` means opening auto-approves." | That creates remote phishing risk. | Display/verify code and explicit consent. |
| "TV must poll fast so the user doesn't wait." | Causes request storms and violates interval. | Respect `interval`/`slow_down`. |
| "Token response always contains a refresh token." | AS/policy may omit it. | Design offline session handling explicitly. |
| "PKCE protects `device_code`." | Device grant does not use PKCE authorization code exchange. | Protect codes, polling, clients, and transactions per RFC 8628. |
| "Revoking consent kills every JWT at RS immediately." | Offline JWTs stay valid until TTL without state checks. | Grant/token revocation and RS enforcement. |
| "Matching issuer alone suffices to accept tokens." | Token may target a different RS. | Audience, scope, type, exp, and object permissions. |

## 20. Practice scenarios

**Scenario A — Logged in yet TV still has no token.** TV is polling and getting `authorization_pending` even though the user signed in on their phone. Is that a bug?

**Explanation:** Not necessarily. User authentication does not mean consent completed; the AS may still be waiting for the decision or processing. The TV must keep polling within interval/TTL limits, never skipping consent.

**Scenario B — Scope narrowed.** TV asks for `orders:read orders:write`, yet Client registration permits only `orders:read`. User clicks Allow. Can the AS issue both?

**Explanation:** No. The AS may issue only permissions valid under registration, user/tenant policy, and consent; it can reject or downscope per design.

**Scenario C — Someone sends a code via chat.** Victim receives "Go to the real AS website and enter ABCD-EFGH to protect your account." They did not open any TV. Should they enter the code?

**Explanation:** No. The code may belong to an attacker's device authorization transaction. Only enter/confirm codes from a device you are actively pairing yourself, verifying Client/scopes before allowing.

**Scenario D — QR skips straight to consent page.** QR holds `verification_uri_complete`; on the phone the consent screen opens immediately without showing the user the code. What should be considered?

**Explanation:** The AS should include an appropriate code/device confirmation step to reduce remote phishing and avoid turning a link click into silent granting. QR does not replace user verification.

**Scenario E — Approved on wrong account.** User has personal and corporate accounts; phone is signed into personal account, TV needs corporate data. Can rights be transferred automatically?

**Explanation:** No. The AS identifies the consenting session's subject/tenant and can let the user switch accounts; never assign another tenant's grant based on the user code alone.

**Scenario F — TV sits in a conference room.** User agrees to `offline_access` for a shared TV app. What is the danger?

**Explanation:** If the AS issues a refresh token, the TV may retain access after the user leaves. Clearly disclose duration, storage, unlinking, and consider limiting/omitting offline tokens on shared devices.

**Scenario G — Polling too fast.** Server sets `interval=5`; Client calls every second and gets `slow_down` twice. What must it do?

**Explanation:** Stop polling every second. Respect the minimum interval, add **5 seconds** after each `slow_down`, and manage deadlines and network backoff.

**Scenario H — Expired.** After 10 minutes the user enters the user code when `expires_in=600` has passed. Should the AS allow the old transaction?

**Explanation:** No. The AS rejects expired codes; the TV stops polling and can initiate a new transaction with fresh codes.

**Scenario I — Right scope, wrong order.** User consented `orders:read`, TV calls `/orders/order-999` owned by another tenant. May the RS return it?

**Explanation:** No, unless explicit cross-tenant/override rights exist. AS consent scopes the grant; the RS decides per-object authorization.

**Scenario J — Revocation.** User unlinks TV, yet a copied JWT access token is still unexpired. RS only verifies signature/`exp`. Can the token still work?

**Explanation:** Possibly. Use appropriate lifetimes and mechanisms for the RS to learn revocation/entitlement state if the business requires early cut-off.

**Scenario K — Device code placed in QR.** A developer puts `device_code` instead of `user_code` in a QR for "easier debugging". Is that okay?

**Explanation:** No. Anyone obtaining `device_code` can attempt to fetch tokens once the user approves. QRs should only open verification URI / optionally carry `user_code`, **never exposing `device_code`**.

**Scenario L — A TV goes missing.** User previously paired it and the TV holds a refresh token. What must be done?

**Explanation:** Let the user unlink it, revoke the grant/refresh token and related session/device credentials, inspect issued tokens, assess TTL/sender-binding, and apply device protections.

## Checklist for implementing Scope consent on device

1. **Choose the right grant:** Device Authorization (RFC 8628) for input-constrained devices needing user authorization; never use Client Credentials to fake user permissions.
2. **Register Client with least privilege:** client type, allowed grants, resource/audience, scopes, tenant policy, and app status.
3. **Request codes at the right endpoint:** device authorization request over HTTPS, receiving `device_code`, `user_code`, verification URI, TTL, and interval.
4. **Protect both code types:** unpredictable device code only for device/AS; typable user code rate-limited, short TTL, never used as an access token.
5. **Clear pairing guidance:** exact AS domain, code on TV, QR/verification URI, warning against strange links.
6. **Design consent at the AS:** show Client, user/account/tenant, resource, plain-language scopes, offline access, and Deny choice.
7. **Enforce transaction binding:** user code → exact device request; block form tampering of client/scopes, CSRF, ensure atomic decisions and expiry.
8. **Issue only permitted permissions:** scopes never exceed Client registration, user entitlement, tenant policy, resource, and approval; manage partial/incremental consent per profile.
9. **Poll per RFC:** `authorization_pending`, `slow_down` (+5s), `access_denied`, `expired_token`, default `interval=5`, network backoff, and deadline.
10. **Issue tokens with right scope/audience:** AS decides token type/TTL/refresh; TV never assumes every requested scope was granted.
11. **RS checks permissions:** issuer, signature/introspection, audience, `exp`/`nbf`, scope, sender proof if present, tenant, and object authorization.
12. **Curb phishing:** approve only user-initiated pairing, confirm code/device even with QR, show app identity, and prevent user-code brute force.
13. **Protect tokens on device:** platform keystore/storage, no logging, refresh rotation/sender binding if needed, never store user passwords.
14. **Support unlink and revoke:** device list, session erasure, grant/refresh token revocation, checking active access tokens, and lost/sold TV handling.
15. **Test negative paths:** wrong/expired codes, multiple TVs, denial, scope over-reach, cross-tenant, phishing, polling abuse, revocation, and bearer replay.

## Key takeaways

**Scope consent on device** is a decision the user makes **on the Authorization Server's website on a second device** for a pending Device Authorization transaction on a TV/IoT device. **`user_code`** helps the user link the right transaction; **`device_code`** is the secret the Client uses to poll the token endpoint and **must never be shown to the user**. The AS must verify Client, user, tenant, resource, consent, and actually allowed scopes; the TV must handle `authorization_pending`, `slow_down`, `access_denied`, and `expired_token` per RFC 8628. Neither QR codes nor the genuine AS login page **prove by themselves the user is approving their own device**: pair only when the user actively initiated and verified the right app/code/permissions. Once issued, access/refresh tokens still require protection, lifetime/revocation limits, and **the Resource Server always validates audience, scope, and permissions on specific resources**.

### References

- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0 — offline_access and ID Token](https://openid.net/specs/openid-connect-core-1_0.html)
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
