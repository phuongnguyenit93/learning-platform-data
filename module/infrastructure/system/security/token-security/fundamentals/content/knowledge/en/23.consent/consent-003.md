# Consent Before and After Authentication

In OAuth 2.0 and OpenID Connect (OIDC), **authentication** and **consent** often appear within the same login/authorization journey, yet **they are not the same event**. *Authentication* answers **"Which principal was verified, how, and at what assurance level?"**; *consent* in the OAuth context answers **"Does an authorized principal agree to let the client be granted a specific access scope?"**. A logged-in person has not thereby approved every scope; conversely, clicking "Allow" before knowing for certain who clicked **is insufficient to create an authorization grant bound to that user's identity**.

For example, a third-party calendar app `calendar-helper` wants to read a user's calendar on `calendar-api`. The Authorization Server (AS)/OpenID Provider (OP) may display a **summary of requested permissions before the login screen**, so the user knows what they are about to be asked to share. However, `calendar:read` can only be considered **granted for the right principal** once the AS identifies the proper user/session, checks policies/consent, and persists an authorization decision bound to **user, client, resource, and scope**. If the user logs in to the wrong account or still needs to complete MFA, the AS must not issue an authorization code/access token as if all conditions were met.

```text
Client requests access to calendar-api
              |
              v
AS checks request/client/redirect/scopes
              |
              +--> May DISPLAY before login:
              |    "Application requests to read calendar"
              |    => provisional info/intent, NOT YET a grant
              |
              v
AUTHENTICATE exact subject (SSO/password/passkey/MFA if needed)
              |
              v
Check existing consent or ask consent from verified subject
              |
              v
Check scope/resource/tenant/policy and final state
              |
              +--> Declined/pending/insufficient step-up => DO NOT issue code/token
              |
              v
Grant approved -> issue bound authorization code
              |
              v
Client exchanges code via PKCE/client authentication -> access token
```

**Core point:** the moment of **displaying a consent proposal**, the moment of **the user clicking a button**, and the moment **the AS establishes a valid grant** are three distinct concepts. UI order can vary, yet every security decision must bind to a **verified identity and a specific authorization request**, never relying solely on untrusted browser data.

This lesson belongs to the **Consent** chapter in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Within the module scope, we connect consent to the trust model and lifecycle of JWT/opaque tokens, access/refresh tokens, authentication/authorization in OAuth 2.0/OIDC, claim issuance and verification, scopes, audiences, storage, revocation, and preventing stolen or replayed tokens. The focus is **consent before and after authentication**, covering user interaction, decision persistence, token issuance, and server-side policy enforcement.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **identity authentication**, **consent**, **policy authorization**, and **client authentication**.
2. Explain why **a consent screen/intent may appear before login**, yet user-bound grants must rely on a **verified subject** and validated request.
3. Compare the orderings **authentication → consent**, **consent preview → authentication → final decision**, **existing SSO → consent**, and **consent → step-up**.
4. Understand when the AS can use **pre-existing consent/admin approval** without showing a new approval screen, and why it must not be confused with user clicking.
5. Design consent data around **issuer/subject, client, resource/audience, scope, tenant, policy version, timestamp, and status**.
6. Distinguish **requested** `scope`, **granted** permissions, and permissions **enforced by the RS**; prevent tokens from containing ungranted rights.
7. Understand `prompt=consent`, `prompt=login`, `prompt=none`, `login_required`, `consent_required`, `interaction_required`, and `offline_access` in OIDC.
8. Explain incremental authorization, re-consent, sensitive permissions, refresh tokens, and the effects of revocation.
9. Apply Authorization Code + PKCE, `state`, issuer binding, and CSRF/clickjacking defenses to prevent misbound grants.
10. Sketch Java/Spring logic for authorization transactions, consent decisions, token issuance gates, and tests for fail-closed paths.

## 2. Four Concepts That Must Not Be Equated

| Concept | Question | Primary Trusted Data | Outcome |
| --- | --- | --- | --- |
| **Authentication** | "Who authenticated and at what assurance level?" | OP/AS session, subject, `auth_time`, `acr`/`amr` per profile | Authenticated subject/session |
| **Consent** | "Which client and specific permissions did the authorized principal approve?" | Verified subject, client/resource/scope, protected decision | Consent decision / grant approval |
| **Authorization policy** | "Is the AS/RS **permitted** to issue/enforce those rights?" | Client registration, tenant policy, risk, scopes, resource ownership | Allow/deny/step-up even when consent is YES |
| **Client authentication** | "Which OAuth client is communicating with the token endpoint?" | Secret, private-key JWT, mTLS, workload assertion... | Verified client identity |

**A successful user authentication is not consent.** For example, a user logs in to view photos yet never consented for a third-party client to **delete** photos. The AS must not auto-expand the grant.

**A valid consent does not automatically override policy.** For example, a user wants to grant `payments:refund` to a client not registered for that scope; the AS still must deny permissions outside the allowlist.

**An authenticated client does not represent the user either.** With `grant_type=client_credentials`, the AS may issue tokens per service principal policy **with no interactive end user**. Never fabricate "Alice's consent" simply because the backend holds `client_secret`.

### 2.1. OAuth Consent Differs from Legal "Data Processing Consent"

An application may display cookie notices, service agreements, privacy policies, or data-processing consent forms. Those decisions carry separate legal purposes and requirements depending on jurisdiction. **OAuth consent** is an access permission decision for a **client** against **scopes/resources** through the AS. Both processes may coordinate, yet **they do not replace one another**.

For instance, clicking "Accept analytics cookies" before login **does not** grant `contacts:read` to an OAuth client. Likewise, approving OAuth `contacts:read` **does not prove** every legal data-processing requirement has been met. In real business deployments, organizational legal and privacy policies must be reviewed separately.

### 2.2. The Resource Owner Can Be an Organization, Not Necessarily a User

In OAuth, the *resource owner* can be a user or another authorized principal. In enterprise systems, **admin approval/pre-authorization** can allow a client to use a defined permission set under organizational policy. Clearly distinguish:

- **User consent:** a user approves permissions on data/resources they are authorized over.
- **Admin consent:** an authorized administrator approves permissions within a tenant/organization.
- **Preconfigured authorization:** issuing rights per an administered policy without clicking a prompt each time.
- **Client Credentials:** permissions of a **service principal/client**, not a fresh user consent event.

Use phrasing like "user consented" in audit logs only when a genuine user decision occurred, never applying it to other approval types.

## 3. Three Moments: Request, Display, and Grant Approval

### 3.1. Client Sends an Authorization Request

Example:

```http
GET /authorize?response_type=code
    &client_id=calendar-helper
    &redirect_uri=https%3A%2F%2Fhelper.example.test%2Fcallback
    &scope=openid%20calendar%3Aread
    &state=STATE_TEST_PLACEHOLDER
    &code_challenge=CHALLENGE_S256_TEST_PLACEHOLDER
    &code_challenge_method=S256 HTTP/1.1
Host: id.example.test
```

This request is **line-wrapped for illustration**, not a valid raw HTTP request-line if sent verbatim. State/challenge values are placeholders, never to be used in production.

The AS must verify client registration, redirect URI, grant type, syntax/scope, resource, and initial policy **before displaying the permission request UI**. Never trust descriptions/logos/scopes merely because they arrived in the client's URL.

### 3.2. Permissions Can Be Previewed Before Login

The AS can display a **pre-auth information screen**:

> "Calendar Helper wants to read the calendar of the account you will select. Please sign in to identify your account and review permissions before approving."

This screen aids **transparency**, yet does not mean the AS has granted `calendar:read` for an unauthenticated user. If the UI includes a "Continue" or "Allow" button before login, the system should treat it as **provisional intent** bound to the transaction; at risk boundaries, reconfirm under the real identity after authentication/step-up.

### 3.3. The Grant Must Be Established at a Trusted Point

At the moment the AS marks a grant `APPROVED`, it must have trusted grounds that:

1. The client and request are identified, bound, and unaltered.
2. The authorized subject/resource owner has been verified per policy.
3. If MFA/step-up is required, assurance state has been reached.
4. The consent decision matches the **exact subject, tenant, client, resource, and scopes/authorization details**, not just a vague boolean.
5. Actually granted scopes and audiences **do not exceed** AS policy.
6. The transaction is unexpired, uncancelled, and not improperly approved/consumed.

Only then may the AS issue an authorization code or token per the applicable flow. **Never use a browser-sent `"clicked_accept=true"` cookie as an independent final decision.**

## 4. Model A: Authentication First, Consent Second

This is the common and straightforward sequence:

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant AS as Authorization Server / OP
    participant C as OAuth Client
    C-->>B: Redirect to /authorize + state + S256 challenge
    B->>AS: Authorization request
    AS->>AS: Validate client/redirect/scopes/resource
    AS->>U: Login (SSO/password/passkey/MFA)
    U-->>AS: Complete authentication
    AS->>AS: Bind subject, tenant, auth context to transaction
    AS->>U: Display client + requested scopes/resource
    U-->>AS: Allow or Deny
    AS->>AS: Validate consent and policy, save grant if Allow
    AS-->>B: Redirect code + state or error
    B->>C: Callback
    C->>AS: POST /token + code + PKCE verifier
    AS-->>C: Access/ID/refresh tokens per grant/policy
```

**Advantage:** the AS immediately knows **who** is approving; consent copy can show the verified account/tenant name to reduce mistakes. Account-bound permissions (calendar, contacts, enterprise data) should be presented with subject context.

### 4.1. If the User Already Holds an OP Session

**Authentication may have occurred prior to the authorization request.** The AS can reuse an active SSO session per policy. In that case, the consent screen is the first interactive step the user sees in the new flow, yet **security-wise the subject was already authenticated in the prior session**.

Therefore, observing "consent appeared before login UI" **is insufficient to conclude** consent occurred before authentication. You must inspect the **actual state of the OP session**, not just screen order.

### 4.2. If Re-Prompting Consent Is Unnecessary

The AS may recognize **valid pre-existing consent** or pre-authorization policy for the same client/resource/scope/subject and skip displaying a new consent dialog. This **does not mean consent never existed**, nor does it mean all future API calls are unconditionally permitted:

- Check subject/tenant/client/scope/resource matching.
- Check whether consent was revoked, expired, or affected by policy changes.
- If new scopes, offline access, or higher risk are requested, consider re-consent/step-up.
- Never apply user A's old grant to user B just because both accounts share a browser.

## 5. Model B: Preview or Consent Intent Before Authentication

Some products want users to see upfront which permissions an app seeks before deciding to log in. This can make sense for UX, yet **you must separate "user saw/clicked" from "AS issued grant"**.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant AS as Authorization Server
    participant DB as Auth Transaction Store
    participant C as OAuth Client
    C-->>B: /authorize request
    B->>AS: client + scope/resource + state + PKCE challenge
    AS->>DB: Validate, create PENDING transaction
    AS->>U: Display permission preview before login
    U-->>AS: Continue / express provisional intent
    AS->>DB: Mark PROVISIONAL_INTENT (no grant)
    AS->>U: Login and MFA if required
    U-->>AS: Authenticated subject
    AS->>DB: Bind verified subject/tenant/auth context
    AS->>U: Confirm permissions under current identity when needed
    U-->>AS: Final allow or deny
    AS->>DB: Recheck policy; APPROVED or DENIED
    AS-->>B: Code + state only after APPROVED
    B->>C: Callback
```

**Distinguish states clearly**: `PROVISIONAL_INTENT` is temporary UI/transaction data, **not `GRANT_APPROVED`**.

### 5.1. Why Clicking Before Login Can Be Dangerous

Before knowing the subject, the AS may not be able to determine:

- Whether the user is choosing a **personal or enterprise account**.
- Which tenant the resource belongs to and who has authority to approve.
- Whether high-risk scopes require MFA/step-up or admin approval.
- Whether the logging-in account is locked or falls under a grant-blocking policy.
- Whether prior consent for this client was revoked by that user.

If the AS treats a pre-login "Agree" click as a final grant and blindly binds it to **whichever user subsequently logs in**, attackers can trigger **consent/session swapping** or misbind permissions to the wrong account.

### 5.2. Conditions to Keep Provisional Intent Safe

The AS must:

1. Create a **server-side transaction** bound to request/client/redirect/scope/resource/issuer/state and TTL.
2. Treat the click as **provisional intent**, issuing no code/token and creating no durable grant.
3. After authentication completes, bind subject/tenant from the trusted OP session and verify the request did not change.
4. Apply consent requirements, re-prompting, or final confirmation when account/context/risk requires; never let pre-login UI become a misissued grant.
5. Enforce CSRF/session binding and prevent browser tampering with `transaction_id`, `subject_id`, or approved scopes.
6. Transition to final state **only after** user/auth policy and grant policy pass.

**Conservative, auditable design:** preview before login → authentication → consent screen bound to verified account → grant. If you wish to abbreviate final confirmation via pre-existing consent or another mechanism, there must be **explicit policy and permissible evidence**, never mere UX convenience.

### 5.3. Negative Consent Before Login

If a user **denies** directly at the preview, the AS can terminate the request **without requiring authentication**. This is safer than fabricating an unverified approval. However, you must:

- Return the appropriate OAuth error via the **verified** redirect URI or display a safe contextual error.
- Avoid user enumeration or leaking account status in the response.
- Never alter durable consent grants of an unauthenticated user.

## 6. Model C: Consent Given, Then Step-Up Authentication Required

In some flows, a user is logged into SSO at a basic assurance level while viewing consent. When sensitive scopes are requested, the AS detects a need for **MFA/reauth**:

```text
SSO session: authenticated at basic assurance
    |
    v
Consent UI: requests payments:write
    |
    v
User clicks Allow
    |
    v
Policy: HIGH_RISK -> requires step-up
    |
    v
MFA / WebAuthn / recent reauthentication
    |
    +-- FAIL/CANCEL -> no grant, no code/token
    |
    v
Revalidate subject, consent intent, requested permissions and risk
    |
    v
Final grant approved -> authorization code issued
```

Here, one can say **the allow button was clicked before step-up finished**, yet the final decision and token issuance must still wait until authentication reaches the required level. Check that the post-step-up subject **remains the original subject**, preventing accidental elevation if the user switches accounts mid-flow.

### 6.1. `auth_time` Differs from `iat`

In OIDC, `auth_time` relates to when the end user authenticated; `iat` is when the ID token was issued. If sensitive permissions require recent reauthentication, the AS/RP must not treat an ID token issued at 12:00 as proof of fresh login if `auth_time` was actually 08:00.

### 6.2. Consent Does Not "Perform" MFA

A user clicking "Allow" does not prove possession of a key, passkey, OTP, or other auth factor. If policy requires specific `acr`/`amr`, you must verify the OP's authentication result under the trusted contract. Never set `mfa=true` merely because the user approved sensitive permissions.

### 6.3. Failure/Timeout After Provisional Consent

If MFA is cancelled, wrong, expired, or risk policy changes, the transaction must move to the appropriate terminal state and **issue no code/token**. Never let a late MFA callback "complete" a grant that already expired or was denied.

## 7. State Machine for Authorization + Consent

Explicit state modeling prevents issuing tokens when a transaction only meets partial conditions.

```mermaid
stateDiagram-v2
    [*] --> REQUEST_VALIDATED
    REQUEST_VALIDATED --> AUTH_PENDING: No suitable session yet
    REQUEST_VALIDATED --> CONSENT_PENDING: Session sufficient
    AUTH_PENDING --> CONSENT_PENDING: Authentication complete
    REQUEST_VALIDATED --> PREVIEW_ONLY: Pre-login preview
    PREVIEW_ONLY --> AUTH_PENDING: User continues
    CONSENT_PENDING --> STEP_UP_PENDING: Policy requires stronger auth
    STEP_UP_PENDING --> CONSENT_PENDING: Assurance fulfilled
    CONSENT_PENDING --> APPROVED: Consent + policy valid
    CONSENT_PENDING --> DENIED: User declines / policy denies
    AUTH_PENDING --> DENIED: Authentication fails/cancelled
    STEP_UP_PENDING --> DENIED: Step-up fails/cancelled
    PREVIEW_ONLY --> DENIED: User declines
    REQUEST_VALIDATED --> DENIED: Request invalid
    APPROVED --> CODE_ISSUED: Atomic issue with bindings
    CODE_ISSUED --> CODE_CONSUMED: Token exchange + PKCE valid
    DENIED --> [*]
    CODE_CONSUMED --> [*]
```

This is an **illustrative model**, not a mandatory state machine for every AS. Real implementations should add `EXPIRED`, `CANCELLED`, `REVOKED`, and TTLs; transactions with pre-existing consent may skip the UI yet **never skip checks**. The key goal is **no edge from `PREVIEW_ONLY`/`AUTH_PENDING`/`STEP_UP_PENDING` to `CODE_ISSUED`** unless all conditions are fulfilled.

### 7.1. Invariants to Maintain

**Invariant A:** `authorization_code_issued => authenticated_subject_or_valid_owner_authorization && grant_policy_approved`.

**Invariant B:** `granted_scopes ⊆ requested_scopes ∩ allowed_client_scopes ∩ approved_scopes`.

**Invariant C:** `grant.subject`/tenant/client/resource come from the trusted transaction and final decision; never directly from unverified approval forms.

**Invariant D:** codes are single-use, short-lived, and bound to `client_id`, redirect URI, PKCE challenge/method, and user/grant context.

**Invariant E:** changing subject, client, scope, resource, tenant, or assurance level can invalidate provisional/old consent; must revalidate.

### 7.2. Example Transaction Record

```yaml
authorization_transaction:
  id: opaque_random_reference
  expected_issuer: https://id.example.test
  client_id: calendar-helper
  redirect_uri: https://helper.example.test/callback
  requested_scopes: [openid, calendar:read]
  requested_resource: calendar-api
  pkce_method: S256
  pkce_challenge_ref: stored_in_trusted_transaction
  state_binding_ref: session_bound_reference
  authenticated_subject: null
  tenant_id: null
  assurance: null
  provisional_intent: NONE
  consent_decision: PENDING
  policy_version: consent-policy-v3
  status: AUTH_PENDING
  expires_at: bounded_server_time
```

This is a **mock data model**, not a configuration file automatically loaded by an app. Never store the raw verifier at the AS: the AS usually needs the **challenge** to verify code exchange; `code_verifier` stays with the client. Never use a predictable transaction ID as a bearer credential.

## 8. Order of Checks at the Authorization Server

An authorization request is valid only when the AS resolves both **protocol** and **business** checks.

1. **Client & endpoint:** verify `client_id`, registered redirect URI, response type, PKCE/challenge, state handling, and AS issuer.
2. **Scope/resource syntax:** reject/deny unsupported scopes, malformed parameters, and invalid resource identifiers.
3. **Authentication state:** has the OP verified the subject, is the session active, is reauth/MFA needed?
4. **Authority:** does the subject/admin have authority to approve for the requested data/tenant/resource?
5. **Consent state:** pending, denied, previously granted, or requiring re-consent?
6. **Policy check:** client allowlist, tenant policy, scope ceilings, authorization details, sensitivity, grant duration.
7. **Final binding:** final decision matches client + subject + scope/resource + transaction and anti-CSRF.
8. **Issuance:** issue authorization code **after** all mandatory conditions pass.
9. **Token exchange:** PKCE/client authentication, single-use code, redirect/client match, and grant liveness.
10. **RS authorization:** valid audience/scope on the access token is insufficient if business/resource policy denies.

**There is no global `"consent = true"` flag** granting permanent universal permissions. Every decision must have a **specific scope** and mutable policy.

## 9. Requested Scope, Granted Scope, and Effective Permission

Suppose a client requests:

```text
requested scopes = ["calendar:read", "calendar:write", "contacts:read"]
```

The user approves only:

```text
consented scopes = ["calendar:read"]
```

AS policy only allows the client:

```text
allowed scopes = ["calendar:read", "calendar:write"]
```

If the profile/UX supports **per-scope consent**, the final granted scopes can only lie within the intersection:

\[
G \subseteq R \cap C \cap A
\]

Where `R` is requested scopes, `C` is consented scopes, and `A` is AS-allowed scopes. **Do not assume every AS allows partial approval**: depending on policy, the AS may require approving all requested permissions or deny the entire request; clients must handle the actual token response/granted scopes.

### 9.1. Access Tokens Contain No Ungranted Permissions

If the AS issues an illustrative JWT access token:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-42",
  "aud": "calendar-api",
  "scope": "calendar:read",
  "exp": 1800000600
}
```

The resource server **must not grant `calendar:write`** merely because the client once requested it. Verify actual scopes on the token, audience, and resource authorization. JWT is merely a **token format**, not a replacement for AS/RS policy.

### 9.2. Audience and Resource Must Not Expand Based on Client Requests

`resource=https://api.example.test/payments` (RFC 8707, if supported by AS) helps identify a resource, yet **client self-requesting grants no access** to that API. The consent UI needs to show **actual resources/data types**, and the AS must verify audience alignment with the grant. A token with `aud=calendar-api` must not be accepted at `payments-api` just for sharing an issuer.

### 9.3. Rich Authorization Requests and Fine-Grained Permissions

For complex operations, a scope like `payments:write` may be too coarse to express "transfer up to 500,000 VND to account X". **RFC 9396 Rich Authorization Requests (RAR)** defines `authorization_details` for scenarios needing structured permission detail:

```json
{
  "type": "payment_initiation",
  "actions": ["initiate"],
  "locations": ["https://api.example.test/payments"],
  "instructedAmount": {"currency": "VND", "amount": "500000"}
}
```

This is an **illustrative business profile example**; fields and security semantics depend on the RAR-supporting system. The AS must **validate all parameters**, render a safe summary to the user, and record exact granted authorization details—not merely a boolean `allow_all`. The resource server continues verifying that the actual transaction matches the granted permissions.

## 10. Consent Screen: Showing the Right Person, App, and Permissions

A secure consent screen helps users understand the decision:

| UX Component | What Should Be Shown | Risk If Missing |
| --- | --- | --- |
| **Requesting app** | Trusted client name from registration, publisher, vetted logo | Client impersonates "Google/Admin" to phish consent |
| **Account/tenant** | Authenticated subject/tenant where appropriate | User approves under the wrong account |
| **Permissions** | Specific read/write/delete descriptions, avoiding vague phrasing | User misses consequences |
| **Data objects** | Calendar, contacts, orders, payment details, resources | Abstract scopes obscure breadth |
| **Duration/offline** | Whether used when user is offline, refresh tokens per policy | User assumes one-time access only |
| **Deny** | Clear Deny/Cancel button | Coercive UX, errors when user declines |
| **Switch account** | Way to pick the right subject/tenant with multiple sessions | Consent bound to the wrong person |
| **Manage permissions** | Where to review/revoke grants later | User lacks lifecycle control |

Never render consent text using dynamic unvetted HTML from `client_name` or description; enforce **output escaping** and verified metadata sources. Never allow clients to inject logo URLs/scripts causing XSS/tracking on the consent page.

### 10.1. Granularity and Sensitive Permissions

Consent to "read calendar events" differs from "delete all calendars"; "read contacts" differs from "read email bodies" or "transfer funds". Disclosures must be **meaningful to users**:

- Read differs from write, delete, or admin.
- One-time access differs from long-lived/offline access.
- User-only data differs from tenant-wide access.
- Third-party sharing differs from internal policy-governed storage.

The AS should avoid accepting "Allow" for an overly broad permission when the UI hides the real scope.

### 10.2. Never Trust Client-Reported Permissions or Display Names

An authorization request from a client is an **unapproved request**. Parameters like `scope`, `resource`, and `authorization_details` must be validated; the screen must use **registered client metadata** and AS-normalized data. Never take a raw `scope_description` sent by the client in a query parameter and display it as an OP guarantee.

## 11. Special OIDC Responses: `prompt` and Interaction Requirements

OIDC defines the `prompt` parameter so the RP can request how the OP interacts with the user. It **does not let the RP bypass consent policy**.

### 11.1. `prompt=consent`

```text
scope=openid profile email
prompt=consent
```

Meaning: the RP asks the OP to **prompt for consent**; even with an existing login session or old consent, the OP must process per OIDC/profile rules. If the request also needs authentication, the OP may authenticate and then show consent. This **is not an auto-approval flag**.

### 11.2. `prompt=login`

`prompt=login` asks the OP to prompt the user to reauthenticate. It **does not itself request new consent** for permissions, and a freshly issued ID token does not prove reauth unless the RP inspects `auth_time`/authentication context per policy.

### 11.3. `prompt=none`

`prompt=none` instructs the OP **to display no UI**. If silent authentication/consent cannot complete, the OP returns an appropriate error such as:

- `login_required`: no suitable session/authentication conditions met.
- `consent_required`: consent must be asked yet interaction is disallowed.
- `interaction_required`: other user interaction is needed.
- `account_selection_required`: account selection is required in supporting contexts.

`prompt=none` **must not be combined with other prompt values** per OIDC. When a new screen is needed, the client must run an **interactive flow**; never treat a `consent_required` error as evidence of prior consent or skip grant checks.

### 11.4. `prompt=select_account` and `max_age`

`prompt=select_account` lets users pick an account. `max_age` enforces an authentication age limit; both help prevent subject confusion and satisfy reauthentication policy. However, **neither replaces consent**, and the AS still must bind decisions to the exact verified subject.

### 11.5. Example of Controlled Error Handling

```text
OIDC silent request -> OP returns consent_required
    |
    v
RP marks "interactive consent required"
    |
    v
User explicitly starts normal authorization flow
    |
    v
OP authenticates user if needed and asks consent
    |
    +-- Denied -> RP shows denial, no token-based login/grant
    |
    v
Grant approved -> valid code/token flow -> RP validates result
```

Do not retry silently in a loop causing a redirect loop; nor create a session cookie merely because an error callback carries a valid `state`.

## 12. `offline_access`, Refresh Tokens, and Persistent Consent

The OIDC **`offline_access`** scope is used when an RP wants access/refresh tokens capable of supporting access **when the end user is not online**. It is not an access token and does not guarantee the AS will issue a refresh token.

```text
scope=openid profile calendar:read offline_access
response_type=code
```

Under OIDC Core, requesting `offline_access` carries strict consent/authorization conditions. In OIDC flows, the OP must handle consent appropriately, often requiring `prompt=consent` unless other conditions permitting offline access processing are satisfied; if criteria are unmet, the OP may ignore `offline_access`/withhold refresh tokens per spec and policy.

### 12.1. One-Time Read Consent Differs from Long-Lived Offline Access

UX must help users understand **scope and timing of access**:

- Will the app keep accessing data after the user closes the browser?
- Is there a refresh token, and what are its lifecycle/expiry/rotation rules?
- Does `calendar:read` apply to one account or multiple tenants?
- Where can the user **review and revoke** permissions?

Approving `calendar:read` **does not automatically grant** delete rights or scope escalation to `calendar:write` on subsequent refreshes.

### 12.2. Refresh Tokens Do Not Replace Fresh Consent

When a client sends:

```text
grant_type=refresh_token
refresh_token=REFRESH_PLACEHOLDER
```

The AS must bind the refresh token to client/grant/scope/resource per profile and only issue access tokens compliant with policy; **never allow refresh requests to expand scopes beyond the original grant**. When requesting new permissions, a **corresponding authorization/consent flow** is usually required.

Refresh tokens must be protected, rotated/checked for reuse, or sender-constrained where applicable; revoking consent may require invalidating the grant/token family. Never assume already-issued access JWTs expire immediately if the RS validates offline.

## 13. Incremental Consent and Additional Permission Requests

*Incremental authorization/consent* is when a client asks for **additional permissions only when needed** instead of demanding every sensitive permission on initial login.

Example:

```text
Day 1:
  request: openid profile calendar:read
  grant:   calendar:read

Day 5, user enables event creation:
  request: calendar:write
  user consents to additional permission
  grant after policy: calendar:read + calendar:write (if supported)
```

Depending on the OP, storing granted scopes may be **cumulative**, a new grant version, or a separate token for the new scope. Clients **must never assume**:

- Old consent = automatic approval for new permissions.
- Consent in tenant A = consent in tenant B.
- Client-requested scopes = AS-granted scopes.
- Re-consent UI can be skipped because APIs still accept an old access token.

### 13.1. Granular Consent and Partial Approval

One OP may allow users to approve only a subset of scopes; another enforces all-or-nothing per policy. Where partial approval is supported:

```text
Requested: [calendar:read, calendar:write]
Approved:  [calendar:read]
Denied:    [calendar:write]
```

The client must **inspect the scopes actually granted**, disable write features, and refrain from calling write APIs simply because the initial consent screen listed them.

### 13.2. Scope/Resource Changes Require Checking Against Old Consent

If the OP stored a grant for `calendar-helper` to read `calendar-api`, a new request for `contacts-api` or `calendar:delete` **is fundamentally different**. The AS must evaluate new consent/policy. Having the same client name does not permit widening **audience** or data categories.

### 13.3. Policy Changes Between Authorization and Token Exchange

A grant might be approved at 12:00, yet at 12:01 an admin disables the client or the user revokes the grant. The token endpoint needs **liveness/consistency** policies: verify code/grant validity at token exchange per design. Never treat an issued code as an absolute license regardless of revocation/risk events prior to exchange.

## 14. Consent Records: Binding Right Subject, Rights, and Revocability

To rely on pre-existing consent, the AS must hold a **trusted data source** recording the grant decision. A boolean `user_has_consented=true` is far too weak for multi-app/multi-resource systems.

### 14.1. Reference Data Model

```yaml
consent_grant:
  id: server_generated_opaque_reference
  issuer: https://id.example.test
  subject: stable_subject_from_authenticated_session
  actor_type: USER
  tenant: tenant-A
  oauth_client_id: calendar-helper
  resource: calendar-api
  granted_scopes: [calendar:read]
  approved_authorization_details_ref: null
  consent_policy_version: v3
  auth_context_policy_ref: login-assurance-required
  decision: APPROVED
  granted_at: trusted_server_timestamp
  expires_at: optional_policy_timestamp
  revoked_at: null
  grant_version: 12
```

This is an **academic model**, not a mandatory OAuth standard format or production secret. Systems may hold multiple records per subject/client and normalize scopes/resources into child tables. What matters is **binding and state**.

Fields requiring auditing:

| Field | Purpose | Common Pitfall |
| --- | --- | --- |
| Issuer and subject | Identifies user within OP/AS namespace | Relying only on email or `sub` without issuer |
| Actor/approver | Distinguishes USER, ADMIN, or preconfigured policy | Recording all grants as "user clicked Allow" |
| Client ID/registration | Exact grantee party | Grouping all apps from the same publisher |
| Resource/audience | Exact API/dataset | Read calendar permission used on payments API |
| Scopes/details | Actually granted permissions | Vague `all_scopes=true` flag |
| Tenant/boundary | Permitted organizational scope | Tenant A consent valid in tenant B |
| Policy version | Consent semantics of that era | Unclear if old grants remain valid |
| Timestamp/expiry | Lifecycle and re-confirmation | Infinite grants violating policy |
| Revocation state | User/admin withdrawal | Issuing new tokens despite revocation |
| Grant version | Consistency/cache invalidation | AS nodes serving stale grant state |

### 14.2. When Is Consent Still Valid?

Pseudocode:

```text
reusableConsent(grant, authorizationRequest, authenticatedContext):
    require grant.decision == APPROVED
    require grant.revoked_at == null
    require grant.notExpired

    require grant.issuer == authenticatedContext.issuer
    require grant.subject == authenticatedContext.subject
    require grant.tenant matches requiredTenant
    require grant.client_id == verifiedClientRegistration.id

    require requestedResource is covered by approved grant
    require requestedScopes are within grantedScopes
    require authorizationDetails match the approved policy
    require grant.policyVersion still acceptable
    require authentication context / risk still sufficient

    return TRUE only if every mandatory check passed
```

This is **conceptual logic**, not implying every prior grant must share the same database schema. If a scope widens semantically from "read metadata" to "read full content", **policy version** signals that prior consent is insufficient and re-consent is required per policy.

### 14.3. Never Reuse Consent Belonging to Another Subject

```text
Browser session: user-A previously approved calendar-helper
User switches account: user-B logs in
Same client asks: calendar:read

Incorrect:
  find consent by browserCookie or clientId alone -> APPROVED

Correct:
  grant must match verified issuer + subject=user-B + scope/resource/tenant
  => if no matching approval, request consent again or deny
```

This is a classic illustration of why **UI flow differs from authorization logic**. The browser may be in the same tab, yet the authorization principal changed.

## 15. Never Let Clients or Browsers Alter Consent Decisions

Consent pages usually have Allow/Deny buttons and a form posting back to the AS. Yet **form values are untrusted input**, even when the AS rendered the page.

### 15.1. Rules for Handling POST

The AS should:

- Use **POST** for state-changing decisions with appropriate CSRF tokens/session binding.
- Restrict the form to carrying an AS-generated **transaction reference**, rejecting client-controlled `approved_user_id`/`all_scopes`.
- Read requested scopes/resources/registration from a **server-side request snapshot**, distrusting modified text/hidden fields.
- Verify user/tenant/authentication level **at submission time**, not just at consent screen render time.
- Verify **exact origin/session** per architecture, rate-limit, and handle retries/idempotency.
- Consume the decision transaction once; never issue new codes on policy-violating re-POSTs.

### 15.2. Minimal Form Example

```html
<form method="post" action="/oauth2/consent/decision">
  <input type="hidden" name="tx" value="OPAQUE_SERVER_TX_REFERENCE">
  <input type="hidden" name="_csrf" value="CSRF_TEST_PLACEHOLDER">
  <button name="decision" value="allow" type="submit">
    Approve displayed permissions
  </button>
  <button name="decision" value="deny" type="submit">
    Deny
  </button>
</form>
```

This is **illustrative HTML**, not a complete production page. Hidden field values **can be altered by attackers**, so they must be verified server-side. Never let forms send arbitrary `user_id` or `granted_scopes` for the AS to trust blindly. If the UX supports per-scope selection, the server must **intersect** that selection with stored requested/allowed scopes.

### 15.3. CSRF and Clickjacking

A user already logged into the AS can be tricked by a malicious page into clicking or submitting a consent-changing request:

- **CSRF:** attacker triggers an approval POST inside the victim's session context lacking CSRF/session/origin binding.
- **Clickjacking:** fake page embeds consent UI in an iframe and overlays UI so the user clicks Allow unknowingly.
- **Login CSRF/session confusion:** attacker switches the user to an unintended session/subject before consent binds.

Defense in depth:

- Validated CSRF tokens bound to session/transaction.
- `Content-Security-Policy: frame-ancestors 'none'` or tight allowlist, plus `X-Frame-Options` where legacy support is needed.
- `Secure`, `HttpOnly`, `SameSite` cookies matching flow/callback requirements.
- Display account/tenant and critical permissions; require explicit confirmation for high-risk actions.
- Never allow consent endpoints to operate via GET just for single-click convenience.

Never treat `SameSite` as a **complete replacement for CSRF defense**, and never trust `Referer`/`Origin` alone while skipping transaction binding.

## 16. Risk of OAuth Consent Phishing

An attacker can create a technically legitimate OAuth client yet use a name/logo mimicking a trusted service to lure users into approving `mail.read`, `files.write`, or offline access.

```text
Attacker controls OAuth client registration
         |
         v
Client app name: "Corporate Security Sync"
Requested scopes: email:read, offline_access
         |
         v
User sees plausible consent screen
         |
         v
User grants permission under real OP
         |
         v
Client receives access/refresh token allowed by grant
         |
         v
Client abuses authorized access
```

**This is an approval-deception attack**, requiring neither password theft nor breaking JWT signatures. Users may be authenticating at the genuine OP while still being persuaded to grant access to a **malicious client**.

### 16.1. Defenses from the Authorization Server/OP

1. Client registration with appropriate publisher/redirect domain verification workflows.
2. Prevent clients from freely setting names/logos to third-party brands without controls.
3. Display **publisher verified status**, permission descriptions, and the authorizing account where applicable.
4. Classify sensitive scopes, requiring app review, admin approval, or step-up.
5. Limit duration/audience, and consider restricting offline access.
6. Allow users/admins to **view and revoke app grants**.
7. Audit anomalies: consent surges, sensitive scopes, newly registered apps, affected tenants.

### 16.2. Defenses from Users and Enterprises

An OP may authenticate users accurately yet **cannot guarantee every third-party app is trustworthy in how it uses data**. Train users to inspect client identity and permissions; enterprises can apply app allowlists/admin approval for high-risk scopes.

### 16.3. PKCE Does Not Defend Against Consent Phishing

PKCE protects **authorization code exchange** from interception; it does not evaluate **client benignity**. A malicious client can execute PKCE properly, receive genuine consent, and abuse tokens within granted scope. Defenses here are **client governance, user awareness, scope minimization, and revocation**, not merely S256.

## 17. Multi-Tenant and Admin Consent

In B2B systems, access permissions may span **an organization** rather than just a personal calendar:

```text
User: alice@tenant-A
Client: analytics-partner
Requested resource: tenant-A analytics
Requested scope: reports:read-all
```

Merely because Alice is logged in does not mean she has authority to grant **read-all** for tenant-A. The AS must verify the approver's **administrative roles/permissions** and policies regarding grant scope.

### 17.1. Example Admin Consent Flow

1. Client requests org grant `reports:read-all`.
2. AS authenticates the approver.
3. AS verifies the approver is a **tenant admin authorized to approve this scope**, not merely a group name in a form.
4. May require MFA/step-up for sensitive scopes.
5. AS displays **tenant name, client, publisher, scope, duration, and resource**.
6. Admin approves; AS records `actor_type=ADMIN`, tenant, approved scopes, and policy version.
7. Subsequent token issuance uses the grant under **tenant/client/resource constraints**; RS still enforces policy.

**Never log "Alice (user) self-consented to Bob's data"** when the decision was actually an admin consent for the tenant. The approving actor and scope of authority must be explicit.

### 17.2. Account Switch Between Screen and Final Decision

A browser may hold two logged-in accounts: Alice in tenant-A, Bob in tenant-B. If moving from consent to login/step-up causes the user to switch accounts:

```text
consent displayed for: Alice / tenant-A
after account selection: Bob / tenant-B

=> Old consent UI decision cannot simply bind to Bob/tenant-B.
=> Revalidate request, approver authority, subject and tenant,
   preferably re-display consent context before final grant.
```

### 17.3. Client Credentials Is Neither Admin Nor User Consent

A service principal `nightly-worker` can be admin-registered and allowed `client_credentials` per policy. When it requests tokens, there is no new user consent screen. **Never convert a service grant into delegated user permissions** by appending `user_id` to the token request or treating `client_id` as a user `sub`.

## 18. Authorization Code + PKCE: Consent Is Only One Condition

Once a user consents, the AS **should not deliver access tokens directly through the browser**. In modern OAuth design, the Authorization Code Flow typically works as:

1. The AS issues only a **short-lived, single-use authorization code** once the grant is permitted.
2. Redirects to the **registered redirect URI** with `state` verified by the client.
3. The client sends the code + `code_verifier` via **POST token endpoint**.
4. The AS verifies **PKCE S256**, code binding, client authentication if needed, redirect URI, and grant policy.
5. Only when all conditions pass does the AS issue access/refresh/ID tokens per flow and policy.

```http
HTTP/1.1 302 Found
Location: https://helper.example.test/callback?code=CODE_TEST_ONLY&state=STATE_TEST_ONLY
Cache-Control: no-store
```

**Consent does not replace PKCE.** Even if a user approved `calendar:read`, an attacker intercepting the code must not receive a token with the code alone if the AS enforces verifier binding properly. **Nor does PKCE replace consent**: holding the right verifier does not mean the user approved `calendar:write`.

### 18.1. Never Issue a Code While Awaiting Consent

Anti-pattern:

```java
// PRINCIPALLY WRONG: password success does not imply consent/MFA/policy completion.
if (passwordVerified) {
    issueAuthorizationCode();
}
```

A code issued prior to consent might get exchanged via asynchronous handling bugs. Issue codes only once the **authorization transaction is APPROVED** under the proper subject/context.

### 18.2. Never Let the Token Endpoint Trust a Client-Supplied "Approval Flag"

Wrong:

```text
POST /token
grant_type=authorization_code
code=CODE_TEST
consent=true
```

Client-asserted `consent=true` **does not prove user approval**. The token endpoint must inspect the **server-side authorization code/grant record** and enforce policy. If the OAuth profile does not define this field, never accept it as a shortcut.

### 18.3. OIDC ID Tokens Differ from Authorization Grants

With `scope=openid`, the OP can issue an **ID token** after authentication for the RP to verify `iss`/`sub`/`aud`/`exp`/`nonce` as applicable. This **does not confer API scopes**. Consent may cover profile claims or offline access, yet the RS still relies on **access tokens** and enforces scope/audience. Never use ID tokens as bearer API tokens.

## 19. Java/Spring: Building a Consent Service with Proper Boundaries

In the Spring ecosystem, **Spring Authorization Server** provides abstractions such as `OAuth2AuthorizationService` and `OAuth2AuthorizationConsentService`/`OAuth2AuthorizationConsent`. Use tested protocol frameworks rather than hand-rolling authorization endpoints or token minting. Examples below **describe business layers** around consent decisions; they **are not complete built-in Spring APIs**.

### 19.1. Request Context and Decision Decoupled from UI

```java
// Illustrative application records/services.
record ConsentDecisionCommand(
    String transactionRef,
    boolean allow,
    String csrfToken
) {}

record TrustedAuthContext(
    String issuer,
    String subject,
    String tenant,
    String sessionReference,
    String assuranceLevel
) {}

record ValidatedAuthorizationRequest(
    String transactionRef,
    String registeredClientId,
    String redirectUri,
    String resource,
    java.util.Set<String> requestedScopes,
    String policyVersion
) {}
```

Key remarks:

- `ConsentDecisionCommand` **contains no arbitrary `subject`/`tenant`/`grantedScopes`** from the browser.
- `TrustedAuthContext` comes strictly from the **server-side authenticated security context** and session/assurance checks.
- `ValidatedAuthorizationRequest` is built from the **AS-verified request snapshot**, not re-parsed from a hidden field.
- If the UI allows partial scope selection, the server computes the intersection rather than taking arbitrary browser values verbatim.

### 19.2. Fail-Closed Service Logic

```java
// Java PSEUDOCODE: transactionStore, policies, csrf, consentStore
// are abstractions to implement per real system.
@org.springframework.transaction.annotation.Transactional
public void decideConsent(ConsentDecisionCommand command,
                          TrustedAuthContext authenticated) {
    var tx = transactionStore.lockByReference(command.transactionRef());
    if (tx == null || tx.isExpired() || tx.isConsumed()) {
        throw new InvalidAuthorizationTransaction();
    }

    csrfService.requireValid(
        command.csrfToken(), authenticated.sessionReference());

    // Never read subject/client/redirect/scopes from browser form.
    var request = tx.validatedAuthorizationRequest();
    policy.requireKnownClientAndRedirect(request);
    policy.requireSameIssuerAndSubject(tx, authenticated);
    policy.requireAccountActive(authenticated);
    policy.requireTenantAuthority(authenticated, request);
    policy.requireAssuranceSatisfied(authenticated, request);

    if (!command.allow()) {
        tx.markDenied();
        transactionStore.save(tx);
        return; // Controller/framework returns access_denied via safe callback.
    }

    var scopes = policy.computeApprovableScopes(
        request, authenticated);
    policy.requireNoUnapprovedPermission(request, scopes);

    consentStore.recordApprovedDecision(
        authenticated.issuer(), authenticated.subject(),
        authenticated.tenant(), request.registeredClientId(),
        request.resource(), scopes, request.policyVersion());

    tx.markApproved(scopes, authenticated);
    transactionStore.save(tx);

    // Framework authorization flow issues code ONLY after committed approval.
    // Never mint code/access/refresh/ID tokens in the form controller.
}
```

**This code cannot be run as-is**, because classes/methods like `transactionStore.lockByReference`, `policy`, and `InvalidAuthorizationTransaction` are **architectural concepts**, not official Spring Authorization Server APIs.

Technical notes:

1. Consent and transaction updates must sit inside appropriate **consistency/transaction boundaries**.
2. **Code issuance** must never run before final approval commits safely, and codes/tokens must never return over the network prior to confirmed durable state.
3. If consent persistence and authorization code issuance span two systems, design consistent commit/outbox/idempotency/cancellation; never assume `@Transactional` magically handles distributed transactions.
4. Handling duplicate POSTs: an approved/denied/expired `tx` **must never resurrect** to mint policy-violating codes.
5. If step-up MFA is needed after consent, never mark `APPROVED` before the assurance requirement is met.

### 19.3. Persisting Consent with Spring Authorization Server

In certain versions of Spring Authorization Server, `OAuth2AuthorizationConsentService` can load/save/remove `OAuth2AuthorizationConsent` for a **registered client and principal name**, with authorities representing consented scopes/permissions per configuration. Conceptual example:

```java
// Illustrative skeleton; adapt to Spring Authorization Server version.
OAuth2AuthorizationConsent existing =
    authorizationConsentService.findById(registeredClientId, principalName);

// Never build principalName from hidden forms or raw user input.
// User must be authenticated; client/issuer/tenant/scope/risk policies must pass.
// When saving: persist only policy-permitted authorities/scopes.
```

**Important limitation:** default consent persistence keyed by registered client and principal may **not fully express tenant/resource/authorization details/policy version** needed by your app. Multi-tenant systems may need extra repositories/models, proper principal namespacing, or a custom consent service to prevent **cross-tenant grant reuse**.

Never treat this snippet as a guarantee that the framework **automatically renders safe consent UX**, handles every policy, or auto-revokes all issued tokens.

### 19.4. How Should the Controller Return Errors and Redirect?

When a user clicks Deny after the AS has verified a valid redirect URI:

```http
HTTP/1.1 302 Found
Location: https://helper.example.test/callback?error=access_denied&state=STATE_TEST_ONLY
Cache-Control: no-store
```

The client checks `state` and displays **access was not granted**; it does not attempt to misuse old tokens for ungranted permissions. **If the initial request has an invalid redirect URI or the client is unauthorized to receive responses**, the AS **must not redirect errors to that arbitrary address**—handle the error directly and safely per OAuth.

## 20. Transaction Races and Asynchrony in Consent

Authentication/consent flows are prime targets for race conditions because they span browsers, backend callbacks, MFA providers, and multiple AS nodes.

### 20.1. Double Form Submission

```text
T0: Transaction PENDING_CONSENT
T1: POST allow reaches node-A
T1: POST allow retry reaches node-B
T2: node-A finalizes APPROVED, issues code-1
T2: node-B also issues code-2 if no atomic lock
```

Require **single-use consumption/atomic transitions** backed by shared storage, CAS/locks/unique constraints per architecture; never rely on single-node JVM `synchronized` for multi-node races.

### 20.2. Concurrent Deny and Allow Arrivals

If both `deny` and `allow` arrive from UI/retries, the final decision must follow a **consistent state machine/policy**, preventing a late request from flipping `DENIED` back to `APPROVED` without starting a new transaction.

### 20.3. Late Step-Up Callback

The user cancelled consent or the session expired, then an MFA callback arrives:

```text
transaction.status = CANCELLED
late MFA callback reports SUCCESS

=> Do not transition to APPROVED or issue code.
=> Authentication result may be real but grant request is no longer live.
```

### 20.4. Consent Revoked Mid-Code-Exchange

When a user/admin revokes a grant simultaneously as a client sends `POST /token`, the AS must define a consistency policy for code exchange/revocation. Exact choices depend on token architecture, yet **revocation state must never be ignored** merely because a code/grant was once `APPROVED`.

### 20.5. Client Registration Disabled

If a client is suspended after the user clicks consent yet before token issuance, the AS must verify registration/grant policy at the proper point and **withhold tokens from disabled clients per policy**. User approval never overrides administrative bans.

## 21. Consent Revocation: What Happens After Withdrawing Consent?

A **"Connected Applications"** interface should let authorized users/admins view and revoke granted permissions by scope/tenant/actor.

### 21.1. Distinguishing Four Operations

| Operation | Target | What Must Not Be Assumed |
| --- | --- | --- |
| **Revoke consent/grant** | Stops AS from using that approval for new tokens per policy | Every issued JWT access token vanishes instantly |
| **Revoke refresh token/token family** | Stops client from refreshing access tokens | Old access JWTs always become invalid immediately |
| **Revoke access token** | Blocks specific tokens per AS/RS capability | Offline RS automatically knows of revocation without a mechanism |
| **Logout RP/OP session** | Ends browser session at RP or OP | Equals revoking all grants, apps, and tokens |

These are distinct states/layers; **a "Disconnect app" UX action must precisely define which backend steps execute**.

### 21.2. JWTs vs. Opaque Tokens Affect Revocation Time

With **self-contained JWTs**, an RS verifying only signature/`exp` may continue accepting access tokens until expiration unless using a denylist, grant-version/session validation, or another revocation check. With **opaque tokens**, AS introspection can return `active=false` faster, though introspection caching introduces lag. Never promise "revoking consent = halts all API requests in milliseconds" unless the system genuinely supports it.

### 21.3. Refresh Tokens Must Be Affected Alongside the Grant

If a user revokes `calendar:read` for `calendar-helper`, a **refresh token tied to that grant** must not keep minting `calendar:read` access tokens. The AS must identify affected grants/token families and revocation policies, verify status before refreshing, and apply rotation/reuse detection where appropriate.

### 21.4. Impact on OIDC Sessions

A user revoking consent for one app may **remain logged into the OP** or RP, per policy. You may need the RP to clear authorized client/session state when "Disconnect" is triggered. If **system-wide logout** is desired, design RP-Initiated/Back-Channel Logout and revocation separately; never interchange the two concepts arbitrarily.

## 22. Logging/Audit: Log Decisions, Not Credentials

Consent audits help answer:

- Who is the **authorized actor**: USER, ADMIN, or POLICY?
- Which issuer/subject/tenant/client does the grant involve?
- Which scopes/resources/authorization details were **approved**, not just requested?
- Was the decision approve, deny, revoke, or expire?
- When was it created, under which policy version, with what authentication/step-up?
- Which token/grant references are needed for incident lookup?

### 22.1. Example Audit Event

```json
{
  "event": "oauth_consent_decision",
  "actor_type": "USER",
  "client_registration": "calendar-helper",
  "resource": "calendar-api",
  "decision": "APPROVED",
  "granted_scopes": ["calendar:read"],
  "policy_version": "consent-policy-v3",
  "result": "RECORDED",
  "request_id": "safe-request-74"
}
```

This is mock metadata. You may store **internal subject/tenant references** with proper access control if legitimately needed for auditing; avoid broadcasting sensitive info to arbitrary log consumers.

### 22.2. What Never to Log

- Authorization codes, PKCE `code_verifier`, and raw transaction `state`/nonce.
- Access tokens (JWT/opaque), refresh tokens, ID tokens.
- Raw `Authorization` headers, client secrets/private keys/client assertions.
- Full callback/authorize URLs carrying state/code/transaction identifiers.
- Request forms containing CSRF tokens/session cookies or sensitive user inputs.
- Detailed scope/data values exceeding approved logging needs.

Keep credentials out of APM baggage, trace attributes, error telemetry, and support tickets. Substitute request IDs, non-credential internal grant IDs, and reason codes.

## 23. Common Mistakes and Fixes

| Anti-pattern | Consequence | How to Fix |
| --- | --- | --- |
| Pre-login Allow click saved as durable grant | Subject unknown, may bind permissions to wrong user | Save only provisional intent, final binding post-auth |
| Skipping subject check after account switch | Alice's consent applied to Bob | Match issuer/subject/tenant at final decision |
| Password success = consent success | Issues code without user agreement | Separate authentication and consent state machines |
| MFA pending yet code issued | Bypasses mandatory step-up | Final approve only after assurance is met |
| `consent=true` from client at token endpoint | Forged approval authority | Look up code/grant server-side |
| Grant stored as one boolean for all scopes | Unauthorized permission expansion | Store client/resource/scopes/policy version |
| Using requested scopes to mint tokens | Grants permissions user denied | Compute granted scopes via policy |
| Tenant A consent applied to tenant B | Cross-tenant data exposure | Bind tenant and approver authority |
| Consent UI takes app name from query | Phishing/publisher spoofing | Render from registered/verified metadata |
| Consent page inside iframe | Clickjacking | CSP frame-ancestors and UX protections |
| POST Allow lacks CSRF protection | Silent grant approval | CSRF/session/transaction binding |
| `prompt=none` when consent needs interaction | Silent authorization violating policy | Return `consent_required`/appropriate error |
| Auto-approving upon seeing `prompt=consent` | Confuses UI request with decision | Display/evaluate consent per policy |
| Skipping re-consent because user is logged in | Lacks transparency for new scopes | Re-evaluate grant/scopes/resource |
| Admin consent without checking admin role | Ordinary user grants org-wide access | Verify authority by tenant and scope |
| Concurrent Allow/Deny clicks | Inconsistent grant state | Atomic state transition |
| Late step-up callback still approves | Resurrects cancelled grant | TTL, version/state, fail closed |
| Revoked consent yet refresh still mints | Revoked grant remains usable | Revoke grant/token family, liveness checks |
| Treating logout as revoking all JWTs | API still accepts JWT until `exp` | Design revocation propagation |
| ID token sent as access token | Token-type confusion | RS checks token type/aud; access tokens only for APIs |
| Having PKCE means skipping consent | Attackers or clients self-escalate | Independent authorization/consent policy |

## 24. Test Matrix: Consent Before/After Authentication

Assume client `calendar-helper` requests `calendar:read` for `calendar-api`, AS requires Authorization Code + PKCE `S256`, and displays a consent screen when needed.

| Case | Scenario | Outcome to Prove |
| --- | --- | --- |
| Login → Allow | Verified subject, valid scope/policy | May approve grant and issue code |
| Login → Deny | Verified subject, user declines | `access_denied`, no new code/token |
| Preview before login | User views scopes yet hasn't logged in | Creates no durable grant/code |
| Click Continue before login | No subject yet | Records only provisional intent |
| Preview → login user A → Allow | Exact final subject | Grant applies only to user A per policy |
| Preview → account switch B | Prior screen showed account A | Must revalidate/reconfirm, never bind A's grant to B |
| Preview → login fail | Password/passkey fails | No grant/token |
| Preview → MFA pending | Assurance unmet | No code/token |
| Consent Allow → MFA fail | Step-up fails | No final approve/code/token |
| Consent Allow → MFA complete | Same subject, same tx, valid policy | May final approve |
| Late MFA callback | Transaction expired/cancelled | Never resurrects grant |
| Existing SSO session | User already authenticated | May prompt consent immediately, not an anonymous grant |
| Existing consent same scope | Grant still valid, matching user/client/resource | May skip dialog per policy |
| Existing consent already revoked | User withdrew access | Never reuse, requires fresh flow or deny |
| Different user same browser | User B, A's consent | Never reuse |
| Different client same publisher | Different registration | Never reuse unless grant covers client |
| New scope | Adds `calendar:write` | Never auto-merge into old grant |
| New resource | Requests `contacts-api` | Never vaguely reuse calendar consent |
| Wrong audience | Calendar token sent to payments | RS rejects |
| Partial consent | User approves only read | Token omits write |
| All-or-nothing consent | User denies a mandatory permission | Never grant beyond policy |
| Tenant A → B | Same scope, tenant changed | Revalidate admin/user authority |
| Regular user approves org-wide | Lacks admin permission | Deny |
| Valid admin approval | Verified admin matching tenant/scope | Grant records actor_type ADMIN |
| `prompt=consent` | Client asks to prompt consent | Never auto-approve |
| `prompt=none`, missing session | Cannot auth silently | `login_required`/appropriate error |
| `prompt=none`, needs consent | Cannot show UI | `consent_required`/appropriate error |
| `prompt=none consent` | Invalid prompt combination | Reject per OIDC |
| New `offline_access` request | Offline grant lacks proper consent | Never auto-issue refresh token |
| Refresh expands scope | Requests permission outside original grant | Never expand |
| Token request declares `consent=true` | Client-controlled form | Never bypass |
| Client disabled after consent | Token exchange arrives later | Never issue token violating policy |
| Consent revoked before exchange | Code still pending | Handle revocation/liveness per policy |
| Submit Allow twice | Two AS nodes process concurrently | Single valid final transition/code |
| Racing Deny/Allow submits | Late request arrives | Never overturn terminal decision |
| CSRF POST approval | Lacks CSRF/session binding | Reject |
| Clickjacking iframe | Cross-site frame | CSP blocks framing |
| Invalid redirect URI | Unregistered URL | Never redirect to that URI |
| Consent page XSS | Malicious client display metadata | Escape/sanitize, never execute HTML |
| Revoked access token | Old bearer token used at RS | RS rejects per actual revocation model |
| Unexpired offline JWT | Consent revoked, no denylist | Clarify propagation, never claim instant revocation |
| Logs contain code/token | AS/proxy/APM records credentials | Security test fails |

### 24.1. Negative Tests Must Inspect Side Effects

Example where a user clicks Allow yet hasn't completed MFA:

```text
Given:
  transaction.status = STEP_UP_PENDING
  user.click = ALLOW
  assurance.required = HIGH
  assurance.actual = BASIC

When:
  POST /consent/decision

Then:
  authorization_code_count_delta == 0
  access_token_count_delta == 0
  refresh_token_count_delta == 0
  final_approved_grant_count_delta == 0
  transaction remains pending or moves to denied/step-up according policy
```

Do not just assert HTTP 200 or page redirects. Check DB/issuer side effects, mock token services, and audits to verify **no credentials were issued before the final gate**.

### 24.2. JUnit Pseudocode Checking the Gate

```java
// Test PSEUDOCODE: domain-named fixtures/services, not Spring APIs.
@Test
void beforeAuthenticationConsentCannotMintAuthorizationCode() {
    var tx = pendingConsentTransaction("calendar-helper", "calendar:read");

    assertThrows(AuthenticationRequiredException.class,
        () -> consentService.approve(tx.id(), anonymousContext()));

    verifyNoInteractions(authorizationCodeIssuer);
    verifyNoInteractions(accessTokenIssuer);
    assertFalse(grantRepository.hasFinalGrantFor(tx.id()));
}

@Test
void consentOfUserAIsNotReusableForUserB() {
    var prior = approvedGrant(
        "issuer-test", "user-A", "calendar-helper", "calendar:read");
    var contextB = authenticatedContext("issuer-test", "user-B");

    assertFalse(consentPolicy.canReuse(prior, contextB));
    verifyNoInteractions(accessTokenIssuer);
}

@Test
void scopeEscalationMustNotBeGrantedSilently() {
    var prior = approvedGrant(
        "issuer-test", "user-A", "calendar-helper", "calendar:read");

    assertFalse(consentPolicy.canReuseForScope(
        prior, "calendar:write"));
}
```

Functions `pendingConsentTransaction`, `anonymousContext`, `approvedGrant`, and repositories/issuers are **fixtures/abstractions**, not built-in framework APIs. Integration tests also need real browsers, cookies, CSRF, consent UX, and multiple AS nodes.

### 24.3. E2E with Browser and AS

1. Initiate Authorization Code + PKCE with valid client/redirect/scope.
2. If the AS shows a pre-login preview, verify **no** final grant/code exists yet.
3. Log in as user A, approve read scope; verify code/token match subject/client/resource/scope.
4. Repeat as user B in the same browser; never reuse user A's grant.
5. Repeat with MFA pending/fail/timeout; issue no code/token.
6. Repeat with deny; client receives appropriate error, no new tokens.
7. Request write scope after consenting only to read; no silent escalation.
8. Test `prompt=none` when interaction is required; OP returns OIDC error, RP avoids login loops.
9. Test refresh tokens after grant revocation and old access tokens per revocation design.
10. Scan application/proxy/APM/audit logs using sentinels to verify zero credential leakage.

## 25. Investigating and Responding to Consent Incidents

### 25.1. Detecting a Malicious OAuth App Approved by Many Users

1. **Scope and contain:** client ID, publisher, redirect domains, scopes, resources, tenants, and affected grants.
2. **Halt new token issuance** for the client via registration/policy as far as needed.
3. **Revoke affected grants/refresh token families**, assess active access tokens and how the RS can block early.
4. Identify affected API calls and accessed data using audit/request IDs, never copying tokens into tickets.
5. Remove or restrict spoofed client metadata/phishing paths, review app vetting policy.
6. Notify/remediate per organizational workflow, guide users to review connected apps.
7. Strengthen tests/monitoring for consent surges, high-risk scopes, offline access, and client verification.

### 25.2. Bug Saving Consent Before Authentication

If an AS ever created final grants as soon as users clicked Allow pre-login:

1. Block early grant creation, separating `PROVISIONAL_INTENT` from `APPROVED`.
2. Audit records lacking trusted verified subject/tenant/auth context.
3. Inspect authorization codes/tokens issued from suspect records; revoke/cancel as needed.
4. Check for cross-account/cross-tenant access, session/account switching, and MFA bypasses.
5. Add atomic final gates, CSRF binding, and fail-closed tests.

Never patch the incident by **guessing and backfilling user IDs** onto old grants and treating them as valid; require clear evidence sources and policies.

### 25.3. "Revoked Consent" Yet API Still Accepts JWT

This may reflect the difference between **grant revocation** and **offline JWT validation**. Investigate:

- Does the RS check revocation/grant version/denylist, or only `sig`/`exp`?
- How much lifetime remains, which audience/scope, and is there sender constraint?
- What is the introspection/JWKS/cache propagation delay?
- Has the AS blocked refreshes and new code exchanges?

**Action** depends on risk level and contract; never declare revocation failed or complete from a single test probe.

## 26. Practice Exercises

### Exercise A — Pinpointing the Final Grant Point

An app displays:

```text
Step 1: Preview "Calendar Helper wants calendar:read"
Step 2: User clicks Continue
Step 3: Login (password)
Step 4: MFA
Step 5: Final confirmation as verified user-A
Step 6: AS issues authorization code
```

Mark which step is solely **provisional info/intent**, which is **authentication**, which is **final authorization/consent**, and which can issue the code. If the user cancels at step 4, may a code be issued?

### Exercise B — Same Browser, Account Switch

Alice approved `contacts:read` for `crm-helper`. In the same browser, Bob logs in and the client asks for permissions again.

Write verification logic (`issuer`, `subject`, `client_id`, `scope`, `resource`, `tenant`) to prevent reusing Alice's consent. Why is a browser session cookie insufficient to identify a grant?

### Exercise C — Distinguishing `prompt` Values

Given three requests:

```text
A) prompt=consent
B) prompt=none
C) prompt=login
```

State the purpose of each parameter; if B requires new consent yet the OP cannot display UI, which error applies? Does C automatically grant new permissions to the client?

### Exercise D — Step-Up Triggered After Clicking Allow

A user holds basic SSO, clicks Allow for `payments:refund`; policy requires WebAuthn. The WebAuthn callback arrives late after the user closed the tab.

Design a state machine and test proving **no grant/token** is issued if the transaction is CANCELLED/EXPIRED, even if the WebAuthn callback carries an authentication-valid success outcome.

### Exercise E — Requested Scope Differs from Granted Scope

```text
requested = calendar:read calendar:write
allowed   = calendar:read calendar:write
consented = calendar:read
```

If the AS supports partial approval, what is the maximum grantable scope set? May the client call the write API? If the AS only supports all-or-nothing, what is the right handling?

### Exercise F — Phishing via Client Name

A newly registered client named `Corporate Security Backup` requests `files:read-all offline_access` with an unverified publisher. The user is already logged in at the genuine OP.

Analyze why PKCE, TLS, and valid login **do not guarantee the client is trustworthy**, then propose client review, permission disclosure, scope governance, offline access restrictions, and revocation UI.

### Exercise G — Admin Approval

A regular employee in tenant-A tries to consent to `directory:read-all` for an analytics app. The user passed authentication/MFA.

Why do they still lack approval authority? Propose an AS policy verifying approver role, tenant binding, scope sensitivity, and audit `actor_type`. Compare user consent with admin consent.

### Exercise H — Revoke and Token Propagation

A user revokes `calendar:read` from an app that had received a refresh token. An old access JWT has 8 minutes remaining until `exp`, and the RS validates offline only.

Describe three steps:

1. Block **grants/refreshes/new token issuance**.
2. Handle **unexpired access JWTs** via TTL/denylist/grant version per access-halt goals.
3. Update **RP connected app UI, audits, and sessions** if business requirements demand.

Why is merely deleting the consent row insufficient for all revocation goals?

### Exercise I — Fixing a Java Anti-Pattern

```java
// WRONG code for learners to review.
if (form.get("allow").equals("true")) {
    saveConsent(form.get("userId"), form.get("clientId"), "*");
    issueAuthorizationCode(form.get("redirectUri"));
}
```

Identify at least seven flaws: unverified authentication/authority, reading user/client/scope/redirect from form, missing CSRF, missing tenant, missing transaction/PKCE, skipping MFA check, skipping policy check, and replay/race. Propose a **server-side transaction + verified security context + final gate** design.

### Exercise J — Modeling Consent Data

Design a `ConsentGrant` table containing issuer, subject, actor_type, tenant, client registration, resource, granted_scopes, policy_version, issued_at, revoked_at, and status. Write unique constraints/indexes to prevent cross-tenant grant reuse and support revocation/audits.

### Exercise K — Scenario Without a Consent Dialog

A service `nightly-analytics` requests an access token via Client Credentials where an admin already provisioned policy for the service. No end user is interacting.

Explain why **omitting a dialog** is not automatically a vulnerability if client auth/registration/scope/resource/tenant policies are complete, and why **you must not audit "user Alice consented"** for that grant.

## 27. Implementation Checklist

- [ ] Clearly separate **authentication**, **consent**, **authorization policy**, and **client authentication**.
- [ ] Never create a **durable user grant** from a click before identifying/verifying the subject/authority.
- [ ] If using pre-login preview, store **provisional intent** separately with transaction/TTL, issuing no codes/tokens.
- [ ] After login/step-up, revalidate subject/issuer/tenant/client/scopes/resource; reconfirm consent when account/context/risk requires.
- [ ] With SSO sessions, never confuse "saw no login UI" with "unauthenticated".
- [ ] `AUTH_PENDING`/`CONSENT_PENDING`/`STEP_UP_PENDING` states have no bypass edges to code issuance.
- [ ] Final consent binds to **issuer + verified subject + tenant + registered client + resource/audience + granted scopes/details**.
- [ ] Enforce admin/resource-owner authority; a logged-in user does not automatically hold org consent authority.
- [ ] UI uses trusted client metadata, clearly displays scopes/resources/duration/offline access, and provides a Deny button.
- [ ] AS mitigates OAuth consent phishing via app governance, scope sensitivity, publisher verification, and grant review/revocation.
- [ ] Consent POST forms enforce CSRF/session/transaction binding, anti-clickjacking, and ignore hidden `user_id`/`scope`/`redirect_uri`.
- [ ] `prompt=consent` only requests prompting, not approval; `prompt=none` handles `consent_required`/`login_required` properly.
- [ ] `offline_access` is evaluated under OIDC consent/policy, never auto-issuing refresh tokens upon client request.
- [ ] Incremental consent never expands scopes/resources/tenants outside prior grants; clients check **actually granted** permissions.
- [ ] Authorization Code + PKCE `S256` enforced, codes single-use, matching client/redirect/issuer and active grant.
- [ ] Issue tokens only after auth, consent, client, scope/audience, and policy checks pass; fail closed when state is missing.
- [ ] Enforce atomic decision/issuance defending against double-submit, Allow/Deny races, and late MFA callbacks.
- [ ] JWT/opaque access tokens target exact RS `aud`, with narrow scopes and fitting TTL/sender constraints; ID tokens never sent to APIs.
- [ ] Consent grants stored with policy version, actor_type, expiration, revocation state, and audit metadata.
- [ ] Consent revocation triggers policies stopping minting/refreshing; evaluate propagation for issued access tokens.
- [ ] RP/OP logout, grant revocation, refresh revocation, and access token revocation are never conflated.
- [ ] Never log codes, verifiers, raw state/nonces, access/refresh/ID tokens, secrets, cookies, or raw HTTP bodies.
- [ ] Test pre-auth, post-auth, SSO, account switch, MFA pending/fail, admin consent, partial scopes, consent phishing, revocation, and token theft.
- [ ] Negative path tests assert **no token/code/grant was created**, not merely HTTP status.

## 28. Self-Check Questions

**1. Are authentication and consent the same?** No. Authentication verifies the subject; OAuth consent expresses an authorization decision for a client over specific scopes.

**2. Can consent UI appear before login?** It may appear as a preview/provisional intent; **a user-bound final grant** requires verified subject/authority and complete policy checks.

**3. If a user clicks Allow before authenticating, may a code be issued immediately?** No. An identity-unbound click is insufficient to mint an authorization code for a user.

**4. What if a user already has SSO and sees consent before any login screen?** The user may already be authenticated at the OP via a prior SSO session; do not judge solely by UI page order.

**5. If MFA is required after clicking Allow, can a code be issued before MFA?** No. Until mandatory assurance is achieved, the grant is incomplete.

**6. Can user consent bypass the client scope allowlist?** No. Authorization Server policy remains a hard gate.

**7. Does user A's consent apply to user B in the same browser?** No, unless a distinct explicitly defined delegation mechanism applies; user consent must match the subject/grant.

**8. What minimum fields must be stored to reuse consent?** Subject/issuer, client, scope/resource, policy, and valid state; typically also tenant, actor, expiry, and revocation version.

**9. Does `prompt=consent` mean the AS automatically grants consent?** No, it asks the OP to prompt for consent.

**10. What should happen when `prompt=none` requires asking consent?** Return an appropriate OIDC error such as `consent_required`, without showing UI or skipping checks.

**11. Does `offline_access` guarantee a refresh token will be issued?** No. The OP still must evaluate consent, grant, client, and policy.

**12. Does an access token with `calendar:read` allow deleting calendars?** No. Scopes and resource policies do not grant `calendar:delete`.

**13. Does a validly signed JWT mean consent is still active?** Not automatically. Offline JWT validation does not prove the grant wasn't revoked without revocation checks.

**14. Does PKCE prevent malicious clients from phishing user consent?** No. PKCE protects code exchange, not client reputation or intent.

**15. Is tenant admin consent identical to user consent?** No. Admin approval has distinct authority/scope/tenant and actor; never misrecord it as personal user approval.

**16. If a user denies immediately on a pre-login preview, must we know the user ID?** Usually no to terminate the request, yet never alter durable grants of an unverified user.

**17. Does a client credentials access token require an end-user consent UI?** Not necessarily; it issues per service/client rights and governed policy.

**18. Is a hidden form field `approved_scopes` trustworthy?** No. The server must load the request snapshot and policy, validating the final selection.

**19. Does revoking consent automatically log out the OP/RP?** Not necessarily; sessions and grant/token revocation are distinct layers.

**20. Why must negative tests assert that the token issuer never ran?** To prove no permission-issuance side effects occurred even if HTTP responses or UI show errors.

## 29. Standards References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** resource owner authorization, authorization endpoint, authorization grants, client registration, scopes, and token endpoint.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting OAuth authorization flows, clients/redirects/PKCE/CSRF, and token leakage.
- **OpenID Connect Core 1.0:** authentication requests, `prompt=login`/`prompt=consent`/`prompt=none`, `offline_access`, ID tokens, nonces, and OIDC errors.
- **RFC 7636 — Proof Key for Code Exchange:** `S256` protecting authorization codes at the token endpoint.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** scopes/resources and target audiences.
- **RFC 9396 — OAuth 2.0 Rich Authorization Requests:** `authorization_details` describing granular rights.
- **RFC 9126 — OAuth 2.0 Pushed Authorization Requests:** protecting and passing authorization request parameters in AS-supported profiles.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** issuer binding and preventing AS mix-up.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking access/refresh tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection and opaque token status.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access JWT claims and validation.
- **RFC 8693 — OAuth 2.0 Token Exchange:** policy-governed user delegation/on-behalf-of.
- **RFC 8705 / RFC 9449:** mTLS/DPoP sender-constrained access tokens limiting replay of copied tokens.
- **OWASP OAuth 2.0 Security Cheat Sheet:** CSRF, redirect validation, secure token handling, phishing, and application controls.

**Conclusion:** **Consent may be previewed before authentication in the UI, yet a user-bound authorization grant must be established by the AS based on verified subject/authority, exact client, scope, resource, tenant, and policy.** In login-first, consent-second flows, this boundary is intuitive; with pre-login previews or post-Allow step-up, the AS must keep state **provisional/pending** until every final condition passes. A consenting user cannot create rights beyond the allowlist, a successful login does not prove consent, and a valid token still needs audience/scope/resource authorization. Protecting transactions, CSRF, PKCE, consent records, revocation/refresh, and end-to-end token lifecycles is essential to prevent misbound consent, scope escalation, phishing, and stolen/replayed tokens.
