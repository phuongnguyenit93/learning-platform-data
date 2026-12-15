# Scope Changes Require Re-Consent

An order management application `shop-web` was authorized by a user to **read orders** during initial login:

~~~text
OIDC client:               shop-web
User:                      user-742
Resource:                  orders-api
Consented scopes:          openid profile orders:read
Scopes in access token:    openid profile orders:read (illustrative)
~~~

After adding an "order cancellation" feature, developers update the authorization request to `scope=openid profile orders:read orders:cancel`. May the Authorization Server (AS)/OpenID Provider (OP) silently grant `orders:cancel` simply because the user previously consented to `orders:read`? **Not on the basis of old consent alone.** New permissions must be checked against policy and **may require fresh user consent** before the grant expands. Conversely, if the client later requests only `orders:read`—a narrower scope—re-displaying the consent screen is not automatically required by OAuth 2.0.

**Core principle:** *Consent is a contextual decision, not a permanent `approved=true` flag covering all future scopes.* Whenever a client requests **new permissions or permissions with different impact** beyond what was authorized, the AS must re-evaluate authorization and consent conditions. **OAuth 2.0 does not mandate showing a consent screen every time the scope string changes.** Exact rules depend on the grant, permission governance, risk policy, existing consent/administrative approvals, and profiles such as OpenID Connect.

This lesson belongs to the **Consent** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It integrates the trust model and lifecycle of secure tokens, access/refresh tokens, JWT/opaque tokens, OAuth 2.0/OIDC authentication–authorization, scopes, audiences, token issuance/revocation, and preventing stolen or replayed tokens.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how **requested scopes**, **scopes a client may ask for**, **consented/authorized scopes**, and **scopes actually issued by the AS** differ.
2. Distinguish **scope expansion**, **scope narrowing**, **scope renaming**, and **permission semantic changes** to decide when fresh consent/approval is needed.
3. Describe how Authorization Code + PKCE and OIDC support **incremental authorization/consent** as apps add features.
4. Understand the roles of `scope`, `prompt=consent`, `prompt=none`, `offline_access`, and `consent_required` in OIDC contexts.
5. Design consent records keyed by **subject, client, scope, resource/audience, tenant, purpose, and policy version** instead of a shared boolean flag.
6. Describe what the AS **must never do** when Refresh Token Grants or Client Credentials Grants attempt to request scopes outside the grant.
7. Analyze how consent changes impact access JWTs, opaque tokens, refresh tokens, revocation, caching, and Resource Servers.
8. Propose UX patterns for incremental permission requests, informed consent, right of refusal, and policy verification.
9. Apply pseudocode and Java/Spring Security examples for scope issuance, consent/re-consent, and authorization decisions.
10. Build a security test matrix covering scope/resource/tenant changes and preventing privilege escalation.

## 2. What Consent Is and What It Is Not

### 2.1. Consent in OAuth 2.0/OIDC

**Consent** is a mechanism enabling a **Resource Owner** (usually the end user) to know and, per policy, approve the access scope requested by an **OAuth client** against protected resources. The Authorization Server may prompt the user, rely on a recorded decision, or apply **pre-authorized/administrative** permissions under an appropriate model.

Example:

~~~text
ShopWeb requests:
  [x] View basic profile: profile
  [x] View orders: orders:read
  [ ] Cancel orders: orders:cancel

Decision:
  Permitted: profile, orders:read
  Not permitted: orders:cancel
~~~

Checkboxes illustrate a UX model, **not OAuth's sole UI requirement**. The AS/OP must track which rights were granted, to which client, in which context, and whether fresh interaction is required.

### 2.2. Consent, Authentication, and Authorization Differ

| Concept | Question It Resolves | Not Equivalent To |
|---|---|---|
| **Authentication** | Who is this user, verified at what assurance? | Agreeing to let an app read/cancel orders. |
| **Consent** | Which types of access did the user/authorized principal permit this client to seek, per policy? | Default rights across all objects/tenants. |
| **Client authentication** | Did the confidential client prove its identity via secret/key/cert at the token endpoint? | The user approving new scopes. |
| **Grant/authorization** | Which scopes/resources does the AS allow for this client and principal under system conditions? | Always showing consent UI, or needing only consent UI. |
| **Access token validation** | Does the RS accept this token for issuer, audience, expiry, purpose, and scope? | Consent staying valid forever or granting access to all records. |
| **Object-level authorization** | Does the principal hold permission for this specific action on this record/tenant? | Merely having `scope=orders:read`. |

A screen saying "Allow" cannot legitimize permissions the user **lacks**. If the user cannot cancel orders in another tenant, even consent for `orders:cancel` cannot override object-level policy.

### 2.3. Consent Does Not Always Mean a UI Popup

Systems can employ:

- **Explicit interactive consent:** user chooses to agree when new permissions are requested.
- **Previously recorded consent:** valid decision already exists for that exact client/scope/resource.
- **Administrative/organizational approval:** authorized administrator grants permissions for the app in an enterprise environment.
- **Pre-arranged service authorization:** for certain machine-to-machine grants, permissions are preconfigured rather than interactive end-user consent.
- **Policy-based omission:** AS skips re-prompting when a valid, sufficient basis exists under profile/policy.

**The invariant is not "always show a popup", but that the AS must never issue un-authorized permissions.**

## 3. Five Permission Sets to Distinguish

An OAuth request may pass through several validation layers:

~~~text
CLIENT_REGISTERED_SCOPES  = scopes the client is registered to request
REQUESTED_SCOPES          = scopes in the current authorization request
ALREADY_CONSENTED_SCOPES  = active scopes previously approved in this context
CURRENT_POLICY_ALLOWED    = permissions user/organization/client currently hold
ISSUED_SCOPES             = final scopes written into the token or token metadata
~~~

For a specific resource/audience, a conservative model:

~~~text
ISSUED_SCOPES ⊆ REQUESTED_SCOPES
ISSUED_SCOPES ⊆ CLIENT_REGISTERED_SCOPES
ISSUED_SCOPES ⊆ CURRENT_POLICY_ALLOWED
ISSUED_SCOPES ⊆ valid authorization/consent outcome
~~~

This is an **illustrative model invariant**; real contracts may involve default scopes, aliases/canonical scopes, resource-specific semantics, or extensions. The essence: **the AS must check every constraint layer**. It cannot take the union of every scope a user ever held and dump it into the token.

### 3.1. A Set Example

~~~text
Client: shop-web
Tenant: tenant-beta
Resource: orders-api

Registered:
  {openid, profile, orders:read, orders:cancel}

Already consented:
  {openid, profile, orders:read}

Currently allowed for user:
  {openid, profile, orders:read, orders:cancel}

Newly requested:
  {openid, profile, orders:read, orders:cancel}

Potential NEW permission:
  {orders:cancel}
~~~

`orders:cancel` is **registered for the client** and **within the user's permissions**, yet still **lacks a consent/authorization outcome** for the client here. Policy may require user agreement or an appropriate approval; the AS cannot grant it simply because the scope sits in registration.

### 3.2. Never Mix Scopes Across Multiple Resource Servers

~~~text
orders-api:
  orders:read
  orders:cancel

payments-api:
  payments:read
  payments:refund
~~~

`scope=read` or identical `admin` names across two resources **do not necessarily share the same meaning**. The AS needs policies keyed by **resource/audience** (e.g., RFC 8707 Resource Indicators) and client/tenant/grant. Consent to view orders **is not by default** consent to read payment details.

### 3.3. Scopes Are Strings, Yet Semantics Are a Contract

Scope strings may be renamed, split, or widened in new releases. For example, v1 `orders:manage` only edited notes; v2 adds issuing refunds. If the AS sees matching strings and thinks "old consent suffices", users silently grant **far stronger rights than they understood**.

Hence govern **scope catalogs, semantic versioning/permission mappings, purposes**, and migrations. Re-consent may be required **even when the scope string stays identical** if permission impact or data handling changes materially per policy.

## 4. Which Scope Changes Require Re-Evaluating Consent?

| Change | Example | Principled Handling |
|---|---|---|
| **Adding sensitive new scope** | `orders:read` → add `orders:cancel` | Never grant silently; check policy and ask new consent/approval when required. |
| **Adding personal data scope** | `openid profile` → add `email phone` | Consider purpose transparency, consent, and privacy policy. |
| **Narrowing scopes only** | `orders:read orders:cancel` → only `orders:read` | Usually requires no new approval; may issue a narrower token. |
| **Re-requesting identical consented scopes still valid** | `orders:read` → `orders:read` | May reuse consent if client/resource/tenant/policy match, unless re-interaction is forced. |
| **Adding another resource/audience** | `orders-api` → add `payments-api` | Re-evaluate grant/consent per resource; never assume one scope spans all APIs. |
| **Changing client identity** | `shop-web` → `partner-analytics` | Old consent for shop-web is not consent for partner. |
| **Switching tenant/organization context** | Beta → Anpha | Verify tenant-specific consent and org rights separately, preventing cross-tenant escalation. |
| **Changing data purpose** | Reading email for invoices → using it for marketing | May require fresh consent despite identical scope string, under policy and applicable law. |
| **Changing scope semantics** | `reports:read` expanded to expose sensitive PII | Version permissions and re-evaluate consent. |
| **Consent revoked/expired** | User withdrew `orders:read` | Stop using old grant; refuse issuing new access tokens for withdrawn scopes. |
| **Policy forces re-prompt** | Risk-based reauthentication/consent renewal | Enforce policy even when scopes didn't change. |
| **Expanding client registration** | AS admin adds `payments:refund` to allowlist | **Does not mean** users agreed to the new permission. |

**Conclusion:** Always **re-evaluate** when context or permissions change. **Whether a new consent screen must appear** depends on valid approval mechanisms and profiles; **never expand grants without authorization**.

### 4.1. Compare as Sets, Not String Order

~~~text
Previously approved: "openid profile email"
New request:         "email openid profile"

As sets:
  {openid, profile, email} == {email, openid, profile}
~~~

Reordering scope strings **creates no new scopes**. An AS/authorization service should parse scope strings into sets and normalize against a catalog rather than doing raw string comparisons that trigger needless re-prompts.

### 4.2. Scope Aliases Need Controlled Mapping

If `order.read` and `orders:read` truly alias the exact same permission, the AS can canonicalize using a **server-owned mapping**, never trusting client-defined equivalence. When uncertain whether aliases share identical semantics, treat it as a permission change requiring review/fresh authorization.

### 4.3. "Granting Less" Differs from "Assuming Extra Permissions"

The AS may grant a permitted subset, and the client must honor the actual `scope` in the token/response; displaying "order cancellation enabled" based on *requested scopes* instead of **granted scopes** breaks client logic or opens backend bypasses if the backend trusts UI state.

## 5. Authorization Code + PKCE Flow When Requesting Extra Scopes

Suppose the user already uses `shop-web` with `orders:read`, then clicks "Cancel order". This is the natural point for **incremental authorization**—requesting stronger permissions only when truly needed.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as End-User
    participant B as Browser
    participant C as OIDC Client / BFF
    participant AS as Authorization Server / OP
    participant DB as Consent + Grant Store
    participant RS as Orders API

    U->>B: Click View orders
    B->>C: Start authorization
    C->>AS: /authorize scope=openid orders:read + state, PKCE
    AS->>DB: Check policy and consent
    AS-->>B: Consent if needed and redirect code
    B->>C: Callback code/state
    C->>AS: POST /token code + verifier
    AS-->>C: Access A1 scope=orders:read

    U->>B: Click Cancel order
    B->>C: Request new feature
    C->>AS: /authorize scope=openid orders:read orders:cancel
    AS->>DB: Check new scope, user, tenant, client, and consent
    AS-->>U: Ask consent for new permission if policy requires
    U-->>AS: Allow or deny
    alt New permission validly granted
      AS->>DB: Save contextual consent/grant
      AS-->>B: Redirect new authorization code
      B->>C: Callback state/code
      C->>AS: Token request with PKCE/client auth
      AS-->>C: Access A2 with actually granted scopes
      C->>RS: Cancel order with A2 and record permissions
      RS-->>C: Allow or deny per policy
    else Lacks permission/denied
      AS-->>B: Authorization error or narrow grant per contract
      C-->>B: Keep cancel feature disabled
    end
~~~

This Mermaid diagram depicts a **typical valid workflow**, without requiring every OP to always display a consent screen. Final decisions must be verified by the AS; the Resource Server still enforces **scope, audience, expiry, and object-level authorization**.

### 5.1. Initial Authorization Request

~~~http
GET /oauth2/authorize?response_type=code&
  client_id=shop-web&
  redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
  scope=openid%20orders%3Aread&
  state=STATE_FOR_INITIAL_REQUEST&
  code_challenge=PKCE_CHALLENGE_INITIAL&
  code_challenge_method=S256 HTTP/1.1
Host: login.example.com
~~~

Line-wrapped for readability; in practice encode into **one valid HTTPS URL**. `state` and `code_verifier` must bind to a single authorization transaction; never reuse verifiers or static states.

### 5.2. Requesting Extra Permissions at Point of Use

~~~http
GET /oauth2/authorize?response_type=code&
  client_id=shop-web&
  redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
  scope=openid%20orders%3Aread%20orders%3Acancel&
  state=NEW_STATE_FOR_INCREMENTAL_REQUEST&
  code_challenge=NEW_PKCE_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: login.example.com
~~~

**This is a new authorization request.** The AS checks current consent and policy, never taking an old access token and appending `scope` onto Resource Server requests to "elevate privileges".

### 5.3. What If the User Denies?

The application must accept that the new permission was withheld:

- Never pretend `orders:cancel` was granted.
- Never send an `orders:read` token to the cancel API hoping the API skips checks.
- Retain prior features **only while old grants/sessions remain valid**.
- Explain why the permission was requested and allow cancelling or retrying upon explicit user action.
- Never trap users in continuous consent redirect loops to coerce approval.

A denied request may return an authorization error like `access_denied`. If the AS issues a narrower subset where supported by protocol/provider, the client must inspect **actually granted scopes** and keep ungranted features off.

### 5.4. Consent Changes Do Not Reauthenticate the User

Asking "Allow app to cancel orders?" differs from "Verify again with MFA before cancelling." A system may require **both consent and step-up authentication** for high-risk actions; consent is not proof the user just completed MFA.

## 6. `prompt=consent` and `prompt=none` in OIDC

**OpenID Connect Core** defines the `prompt` parameter in authentication requests. It alters how the OP interacts with the End-User, yet must never be used to bypass authorization checks.

### 6.1. `prompt=consent`: Requesting Consent Interaction

An illustrative OIDC request:

~~~http
GET /authorize?response_type=code&
  client_id=shop-web&
  redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
  scope=openid%20profile%20email&
  prompt=consent&
  state=STATE_EXAMPLE&
  code_challenge=PKCE_CHALLENGE_EXAMPLE&
  code_challenge_method=S256 HTTP/1.1
Host: login.example.com
~~~

`prompt=consent` asks the OP to prompt the user for consent per OIDC. **It does not force the OP to grant every scope** or force the user to agree; permissions still depend on policy, consent, and other limits.

When new permissions require user decision, the OP may show consent per policy **even without `prompt=consent`**, whenever the request includes unapproved rights.

### 6.2. `prompt=none`: No Interaction Allowed

`prompt=none` directs the OP **not to display login or consent UI**. If the authorization request needs new interaction, the OP must return an appropriate error such as `consent_required` or `login_required` per OIDC context, rather than silently approving new permissions.

~~~text
Current consent:
  openid profile

Request:
  scope=openid profile email
  prompt=none

If policy requires new consent:
  no interactive prompt can be shown
  -> return an authorization error (e.g., consent_required)
~~~

Clients should respond with a **user-initiated interactive authorization flow**, never looping `prompt=none` infinitely or falling back to Client Credentials to fetch the user's email.

### 6.3. Note That `prompt=consent` Does Not Equal "New Scope"

The AS/OP can require user re-consent **even when scopes didn't change** (e.g., recertification policies or `prompt=consent`). Conversely, a new permission might be granted via a **valid administrative approval** if policy/profile allows, without forcing users through a popup.

### 6.4. `offline_access` Requires Dedicated Attention

In OIDC, `offline_access` signals a request for access when the user is no longer present, typically via an OP-issued **refresh token** subject to conditions. It **is not just adding another profile field**.

~~~text
Original request:
  scope = openid profile

Updated request:
  scope = openid profile offline_access
~~~

This can substantially change the permission lifecycle. Under OIDC Core, requesting `offline_access` carries specific consent rules, including requiring `prompt=consent` in specified circumstances or equivalent conditions for obtaining consent; the OP must follow spec details and policy. **Never assume simply appending `offline_access` forces the AS to issue a refresh token.**

### 6.5. `max_age` and `auth_time` Do Not Replace Consent

`max_age` governs user authentication recency; `auth_time` records when the user authenticated under OIDC. Neither is a consent record. Reauthenticating **does not grant `payments:refund`**, and fresh consent **does not prove recent MFA**.

## 7. Consent Records Must Bind to the Exact Context

A global flag `consent_accepted=true` is far too weak for multi-client, multi-resource, or multi-tenant systems. At minimum, track **who allowed, for which app, which permissions, within what scope, under which policy version**.

### 7.1. An Illustrative Logical Structure

~~~yaml
# ILLUSTRATIVE SCHEMA ONLY, NOT RUNNABLE CONFIGURATION.
consentRecord:
  issuer: https://login.example.com
  subjectRef: user-742
  clientId: shop-web
  tenantId: tenant-beta
  resources:
    - orders-api
  grantedScopes:
    - openid
    - profile
    - orders:read
  purposeIds:
    - view-orders
  policyVersion: "2026-11"
  grantedAt: "2026-11-23T08:00:00Z"
  expiresAt: "2027-02-23T08:00:00Z"
  status: ACTIVE
  decisionSource: USER_CONSENT
  revision: 7
~~~

Fields like `tenantId`, `purposeIds`, `policyVersion`, expiry, and `decisionSource` **are not mandatory in OAuth token responses**, but are consent/authorization governance metadata by design. Avoid stuffing PII/unnecessary grant metadata into access JWTs solely to store consent records.

### 7.2. Identity Keys: Never Match Users by Email

In OIDC, external identities should bind to **trusted issuer + `sub`** (potentially with subject/sector/client context per design). Email, phone number, and `preferred_username` can change or be reassigned.

~~~text
unsafeConsentKey = email
betterConsentContext = (issuer, stableSubject, clientId, resource, tenant)
~~~

Even with the same email, consent at OP A **does not apply** to OP B if issuers differ. Nor may user A's consent apply to user B just for sharing a tenant or device.

### 7.3. Versioning Scope Semantics

A catalog may associate `orders:cancel` with:

~~~yaml
permission:
  scope: orders:cancel
  definitionVersion: 2
  resource: orders-api
  action: cancel
  dataCategories: [order-identity, order-status]
  sensitivity: high
  requiresUserConsent: true
  requiresRecentAuthentication: true
~~~

This is an **example policy**; recent authentication is independent of consent. When a version bump introduces significant impact, the AS decides whether **old consent suffices** or requires renewal, migration, or grant reset.

### 7.4. Storing Consent Safely

- Read/write consent records by **trusted user identity, client/grant, resource, and tenant**; never treat client-supplied `subjectRef` as authoritative.
- Use transactions/versioning to prevent lost updates and races between two consent screens.
- Log minimal audits: who decided, timestamp, client, before/after scopes, approval source, and policy version; exclude raw tokens/client secrets.
- Support revocation/expiry and paths to edit granted permissions.
- Bound retention and PII per policy.
- Distinguish **user consent** from **admin consent**; org-granted permissions must never pretend an individual user clicked "Allow".

## 8. Re-Evaluating Scopes Under Least Privilege

An Authorization Server evaluates requests in context, for example:

~~~text
originalRequest = {openid, profile, orders:read}
activeConsent   = {openid, profile, orders:read}
newRequest      = {openid, profile, orders:read, orders:cancel}

newRequestedScopes = newRequest - activeConsent
                   = {orders:cancel}

if newRequestedScopes is not empty:
    evaluate registration, principal permission, client, tenant,
    target resource, consent and risk policy

    when policy requires user interaction:
        request informed consent before issuing new scope
~~~

Yet **set difference alone is insufficient for all cases**. Re-evaluate whenever:

- Consent expired or was revoked.
- Client identity, issuer, resource/audience, tenant, or purpose changed.
- Old scope semantics changed.
- User's effective permissions shrank.
- Policy forces re-prompting or step-up.
- Grant/session/approval is no longer suitable.

### 8.1. Final Granted Permissions Never Exceed Approved Decisions

~~~text
requested           = {orders:read, orders:cancel}
registered          = {orders:read, orders:cancel}
userAllowed         = {orders:read, orders:cancel}
consentOutcome      = {orders:read}
issuedToOrdersApi   = {orders:read}
~~~

If the user denied `orders:cancel`, the token must omit `orders:cancel`, even if registration/client secret/user role permit it. The AS can reject the whole flow or issue a subset **when the specific contract allows**; clients must handle either cleanly.

### 8.2. Never Request Every Scope Upfront Just to Avoid Later Consent

Apps sometimes try demanding `orders:cancel payments:refund profile email phone address` on initial login to avoid future consent screens. This causes:

- Permissions/PII requested before any real need exists.
- Users struggle to grasp purpose and may blindly accept an overbroad bundle.
- Stolen access tokens carry a **larger blast radius**.
- Harder to revoke one permission group without breaking unrelated features.

**Incremental authorization** requests exact rights when the user activates the feature, clarifying context.

## 9. Differences Between Authorization Requests and Token Requests

### 9.1. The Token Endpoint Is Not a Consent Prompt

In the Authorization Code flow, user consent prompting (if any) occurs during **authorization interaction** at the OP/AS. Afterward, the client exchanges the authorization code at the **token endpoint**:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <CONFIDENTIAL_CLIENT_AUTH_EXAMPLE>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=CODE_FOR_APPROVED_AUTHORIZATION&
redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
code_verifier=VERIFIER_BOUND_TO_CODE
~~~

The AS must bind the code to client/redirect/PKCE and the **approved grant**. Never let clients append `scope=orders:cancel` to the token request and mint new rights merely because the client authenticated.

### 9.2. Access Tokens Reflect Granted Scopes, Not Merely Requested Scopes

An illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_EXAMPLE_ONLY",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

Per RFC 6749, the `scope` field must be returned when granted scope **differs from requested scope** (and may appear in other cases per provider). Clients should store **actual permissions** granted under protocol/profile rather than trusting previously rendered UI screens.

### 9.3. Never Confuse ID Tokens with Consent Outcomes

An OIDC ID token carries `sub`, `iss`, `aud`, and authentication claims; it **is not a complete consent list for every Resource Server**. An ID token with `aud=shop-web` gives no authority to call Orders API. Access tokens from the same AS still need the right audience and scope.

## 10. Refresh Token Grants Cannot Request Scopes Outside the Grant

Once a user approves `orders:read`, a BFF can hold a refresh token to mint new access tokens. If the BFF attempts:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <SHOP_BFF_AUTH_EXAMPLE>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=R1_READ_ONLY_EXAMPLE&
scope=orders%3Aread%20orders%3Acancel
~~~

it **does not gain `orders:cancel`**. Per **RFC 6749 §6**, the optional scope in a refresh request **must not include scopes outside those originally granted**. The AS must reject unauthorized expansion or constrain scopes per policy/spec—never blindly copying client-desired `scope` into the access token.

### 10.1. What Must Happen to Add Permissions?

Initiate a **new authorization request** via an appropriate flow so the AS checks user/client/grant/tenant/resource and, where policy requires, requests **fresh consent/approval**. Only a new or properly updated grant can supply additional permissions. **Never assume an older refresh token automatically upgrades** when another authorization transaction succeeds.

### 10.2. Downscoping During Refresh

~~~text
Original grant:
  orders:read orders:cancel

Refresh request:
  scope=orders:read

Possible issued access token:
  scope=orders:read
~~~

Reducing scopes needs no extra permissions, yet the AS still checks client, grant, token validity, user status, consent revocation, and current policy. A revoked refresh token **cannot be rescued** by requesting a narrower scope.

### 10.3. Refresh Token Rotation Differs from Consent Renewal

Refresh token rotation issues R2 in place of R1 and can detect replay of spent R1. **This is credential protection**, not a user consenting to a new scope. Approving extra permissions also does not prove R1 wasn't stolen. Never send refresh tokens to UserInfo or Orders API; they belong exclusively at the **AS token endpoint**.

### 10.4. Old JWT Access Tokens Do Not Mutate Scope

If A1 carries `scope=orders:read`, the AS receiving new consent for `orders:cancel` does not alter A1's claims. The client must acquire a **new access token** issued by the AS with updated rights; the Resource Server checks actual tokens rather than reading UI consent flags.

## 11. Client Credentials: No End User to "Re-Consent" by Default

A machine-to-machine job using `grant_type=client_credentials` receives **service** rights, not proof of user presence.

~~~text
Client:          billing-worker
Grant:           client_credentials
Tenant:          tenant-beta
Existing scope:  invoices:read
Requested next:  invoices:read invoices:write
~~~

To add `invoices:write`, the AS must verify client registration, permission policy, tenant, resource, and **administrative/organizational approval** where applicable. Valid client secrets alone never justify granting new rights.

**There may be no end-user consent UI** here. Authorized administrators governing service grants must approve properly with audits; never label an admin/service policy grant as "user consented".

RFC 6749 notes refresh tokens **SHOULD NOT** be issued in Client Credentials Grants. Confidential clients simply re-authenticate at the token endpoint when tokens expire; that mechanism **never auto-expands scopes**.

## 12. Adding a Resource Server or Audience Also Requires Evaluation

### 12.1. Identical Scope Names Across Two APIs May Mean Different Things

~~~text
Resource orders-api:
  scope=read -> read orders

Resource payments-api:
  scope=read -> read payment details
~~~

Consent for `read` on Orders **does not equal consent for `read` on Payments**. A consent model storing bare scope strings **without resource/audience/purpose context** risks cross-resource privilege escalation.

### 12.2. RFC 8707 Resource Indicators

Where supported by the AS, authorization requests can specify:

~~~text
resource=https://api.example.com/orders
scope=orders:read
~~~

If the client changes to:

~~~text
resource=https://api.example.com/payments
scope=payments:read
~~~

the AS must evaluate grant/consent for the new resource, client registration, user/tenant permissions, and policy. **`aud` is an AS issuance decision** from resource mapping; it need not match the `resource` string character-for-character.

### 12.3. Multi-Audience Tokens Widen Blast Radius

A bearer token accepted across multiple APIs can leak at one service and be replayed at the others. The AS should prefer resource-specific access tokens, sound TTLs, least privilege, and clear consent disclosures showing **which APIs** receive access.

## 13. Multi-Tenant Consent and Administrative Approval

Suppose:

~~~text
Issuer:     https://login.example.com
Subject:    user-742
Client:     analytics-web
Audience:   reports-api

Current consent:
  tenant-beta, reports:read -> ACTIVE

New request:
  tenant-anpha, reports:read
~~~

Consent for tenant Beta must never be reused to unlock tenant Anpha. The AS must verify subject, membership, organization, roles, tenant-specific approval, client, and resource; the RS continues enforcing tenant/object-level authorization.

| Situation | Potentially Valid Authorization Basis | What Must Not Be Inferred |
|---|---|---|
| User agrees to share basic email | User consent per OIDC/OP policy. | Tenant admin rights. |
| Beta admin lets SaaS read Beta reports | Admin consent with Beta authority. | Access to Anpha. |
| Admin grants service rights to `billing-worker` | Organizational/service policy. | Specific user consented. |
| User consents yet lacks report delete permission | Never issue scopes/actions exceeding user permissions. | Consent turns user into superuser. |
| New client wants old scopes from another client | Separate per-client consent/approval needed. | Old consent transfers just for sharing an app name. |

### 13.1. Storing Tenant ID Alone Creates No Security Boundary

Caller-sent `X-Tenant-Id: tenant-anpha` headers are not proof of tenant rights. AS/RS verify tenant context from **trusted principal/grant/policy**, never blindly trusting request tenant claims.

### 13.2. Consent Does Not Replace Object-Level Authorization

Even after consenting to `reports:read` in Beta, a user may only view certain reports. The Resource Server still checks ownership, ACLs, and data classification for **every record**. Consent is one layer in the permission model, never blank access to all data.

## 14. Consent Revocation and Already-Issued Tokens

### 14.1. Revoking Today Does Not Mutate Yesterday's JWT

~~~text
09:55  AS issues A1, scope=orders:read orders:cancel, exp=10:10.
10:00  User revokes consent for orders:cancel.
10:01  Client attempts refreshing old grant.
10:02  Orders API accepts unexpired A1.
10:10  A1 expires naturally.
~~~

**AS:** blocks minting new tokens with withdrawn rights and updates/revokes grants/refresh token families per policy.

**RS:** If validating JWTs locally only, A1 **may stay accepted** until `exp`. Instant cut-off requires state/denylist/token-version checks or equivalent design. With opaque access tokens, introspection reports inactive, though caching still introduces lag.

**Never promise consent revocation takes effect immediately across all APIs** without mechanisms actually revoking active tokens.

### 14.2. RFC 7009 Token Revocation

**RFC 7009** defines an endpoint for clients to revoke tokens at the AS. Effects on other tokens in the grant depend on profile/provider and RS state checks. Business APIs never revoke refresh grants merely because the UI says "permission removed".

### 14.3. Refresh Tokens When Consent Is Withdrawn

The AS may:

- Revoke the refresh grant/family, requiring fresh authorization.
- Keep a narrowed grant issuing only remaining permitted scopes if protocol/policy allows.
- Maintain separate grants/families per resource or scope group.
- Enforce independent absolute/idle expiry and rotation/reuse detection.

Clients must stop presenting revoked refresh tokens or using stale UserInfo/role caches to restore rights.

### 14.4. Consent and Sessions Are Also Distinct

Users can remain **signed into the OP** after revoking an app's consent. Conversely, logging out of web/BFF does not necessarily revoke AS grants. ID tokens, access tokens, refresh tokens, browser sessions, and consent records all have **separate lifecycles**.

### 14.5. Revocation Events Must Propagate Through Caches

AS consent caches, token introspection caches, Resource Server permission caches, and frontend feature flags may hold stale data. Design TTLs, invalidation, and **fail-closed semantics** matched to risk rather than removing a UI button and assuming backend permissions vanished.

## 15. Consent UI: Clear Meaning, Right Timing, Respecting Denial

### 15.1. Present What Changed, Not Just Scope Strings

**Confusing:**

~~~text
ShopWeb requests:
  orders:read orders:cancel offline_access
  [Allow]
~~~

**Clearer:**

~~~text
ShopWeb is already permitted to:
  - View orders you have permission to read.

ShopWeb additionally requests:
  - Cancel orders you have permission to cancel.
  - Maintain access when you are not using the app
    (when offline_access is requested and has this effect).

[Allow additional permissions] [Do not allow]
~~~

Disclosures must reflect **real scopes, resources, purposes, and durations** per policy, never hiding write/delete rights behind "account access".

### 15.2. Incremental Authorization Beats Demanding Every Scope at Login

If a user only wants to view orders, avoid asking for `payments:refund`, `orders:cancel`, `phone`, and `address` before those features are touched. Requesting fewer scopes limits PII exposure and **blast radius if access tokens leak**.

Still, never turn incremental consent into constant nagging. The AS should reuse **valid contextual consent**, re-prompting only for sound reasons or when `prompt`/policy demands it.

### 15.3. Consent Screens Are Security Surfaces

- Bind decisions to authorization transaction, client ID, redirect URI, user/session, scopes, and resource.
- Enforce CSRF protection, clickjacking protection, and trustworthy client branding.
- Never treat browser-modifiable hidden `approvedScopes` fields as authoritative without server validation.
- Check consent version and status; never let stale requests overwrite recent revocations.
- Denial is valid: no coercive loops or covertly trying another grant.

### 15.4. Consent Differs from Reauthentication and MFA

Prompting "Allow app to cancel orders?" does not prove the user recently completed MFA. Sensitive actions may demand **both consent and step-up authentication**; verify `auth_time`, `acr`/`amr` per profile rather than treating `prompt=consent` as MFA.

## 16. Decision Flow at the Authorization Server

~~~mermaid
flowchart TD
    A[Authorization request] --> B[Validate client, issuer, redirect, PKCE context]
    B --> C{Client allowed requested scopes and resources?}
    C -- No --> X[Reject or narrow according to protocol]
    C -- Yes --> D{User and tenant policy permit?}
    D -- No --> X
    D -- Yes --> E[Load consent or other valid authorization context]
    E --> F{Scope semantics, purpose, tenant and resource unchanged?}
    F -- Yes --> G{Prompt or policy requires interaction?}
    F -- No --> H[Evaluate new permission and applicable approval]
    H --> I{Valid noninteractive authority exists?}
    I -- Yes --> J[Persist verified authorization outcome]
    I -- No --> K{Interactive consent allowed?}
    K -- No --> L[Return authorization error]
    K -- Yes --> M[Show informed consent tied to request]
    M --> N{Permission approved?}
    N -- No --> X
    N -- Yes --> J
    G -- Yes --> M
    G -- No --> O[Reuse valid prior grant]
    J --> P[Calculate effective granted scopes]
    O --> P
    P --> Q[Issue code or token within approved grant]
~~~

In OIDC with `prompt=none`, when interaction is required, the AS **shows no UI** and returns an appropriate authorization error like `consent_required`. This diagram represents educational logic and does not define every HTTP error or admin consent workflow.

### 16.1. Pseudocode Determining Whether New Consent Is Needed

~~~text
function evaluateConsentNeed(request, verifiedUser, client):
    requested = normalizeRequestedScopes(request.scope)
    resources = resolveApprovedResources(request.resource)

    assert client.active and request.redirectUri matches registration
    assert requested within client.allowedScopesAndResources

    userAllowed = policy.currentPermissions(
        verifiedUser, client, resources, request.tenant
    )
    if requested exceeds userAllowed:
        reject or narrow according to protocol and policy

    old = consentStore.findValid(
        trustedIssuer, verifiedUser.sub, client.id,
        resources, request.tenant, purpose
    )

    prior = validScopesConsideringVersionExpiryAndRevocation(old)
    newlyRequested = requested minus prior

    needsInteraction = (
        policy.requiresConsent(newlyRequested, request.purpose)
        OR policy.requiresReconsent(old, currentContext)
        OR request.prompt contains "consent"
    )

    if needsInteraction:
        if request.prompt contains "none":
            reject with consent_required
        decision = showConsentBoundToAuthorizationTransaction(
            verifiedUser, client, resources, requested, purpose
        )
        if decision denies required permission:
            reject or narrow only when policy permits
        consentStore.atomicSave(decision, policyVersion, audit)

    granted = calculateScopesFromValidatedGrant(
        requested, userAllowed, consentAndApprovalOutcome
    )
    issueAuthorizationCodeBoundTo(
        verifiedUser, client, redirectUri, pkceChallenge,
        granted, resources, transaction
    )
~~~

Pseudocode does not replace standard OAuth/OIDC implementations. Real systems handle client registration, redirect matching, user authentication, CSRF/state/PKCE, exact errors, atomic code consumption, and consent concurrency. **`verifiedUser` must come from trusted authentication, never `request.user_id`.**

### 16.2. Consent Race: Two Tabs and Concurrent Revocation

~~~text
Tab A: user approves orders:read.
Tab B: user approves orders:read orders:cancel.
Tab C: user revokes orders:cancel.
~~~

The consent store needs revisions/compare-and-set/transactions to prevent lost updates, and policy must establish precedence between **newer approvals** and **more recent revocations**. Never rely on unversioned last-write-wins or unioning all consents in ways that resurrect revoked rights.

## 17. Java: Computing New Scopes and Deciding Whether Re-Consent Is Needed

An authorization service can isolate permission checks into a **pure policy function** for testability, yet never mistake scope math for a full OAuth Authorization Server.

### 17.1. Java 17: Consent Decision

Using `Set` avoids confusing **scope string order** with **permission changes**:

~~~java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public final class ScopeConsentPolicy {
    private ScopeConsentPolicy() {}

    public enum Decision {
        REUSE_VALID_CONSENT,
        SHOW_INTERACTIVE_CONSENT,
        CONSENT_REQUIRED_WITHOUT_UI,
        REJECT_NOT_PERMITTED
    }

    public static Decision evaluate(
            Set<String> requestedScopes,
            Set<String> clientRegisteredScopes,
            Set<String> principalAllowedScopes,
            Set<String> consentedScopes,
            boolean consentContextStillValid,
            boolean promptConsent,
            boolean promptNone) {

        Objects.requireNonNull(requestedScopes);
        Objects.requireNonNull(clientRegisteredScopes);
        Objects.requireNonNull(principalAllowedScopes);
        Objects.requireNonNull(consentedScopes);

        // "prompt=none" must not be combined with other prompts per OIDC.
        if (promptConsent && promptNone) {
            throw new IllegalArgumentException("invalid_prompt_combination");
        }

        if (!clientRegisteredScopes.containsAll(requestedScopes)
                || !principalAllowedScopes.containsAll(requestedScopes)) {
            return Decision.REJECT_NOT_PERMITTED;
        }

        Set<String> notYetConsented = new HashSet<>(requestedScopes);
        notYetConsented.removeAll(consentedScopes);

        boolean needsConsent = promptConsent
            || !consentContextStillValid
            || !notYetConsented.isEmpty();

        if (!needsConsent) {
            return Decision.REUSE_VALID_CONSENT;
        }
        return promptNone
            ? Decision.CONSENT_REQUIRED_WITHOUT_UI
            : Decision.SHOW_INTERACTIVE_CONSENT;
    }
}
~~~

### 17.2. Explaining Function Boundaries

This function **merely illustrates typical policy**: reject if client/user lack permission; reuse if consent record fits and covers scopes; if new consent is needed under `prompt=none`, handle non-interactive failure.

**Not every app forces consent UI on a new scope:** if a **valid noninteractive administrative authorization** or profile/policy applies, a full algorithm checks that approval source before choosing UI. The function above intentionally **omits** admin approval so learners see user consent mechanics clearly.

Callers must also ensure:

- `consentContextStillValid` derives from **verified issuer, subject, client, resource, tenant, purpose, policy version, expiry, and revocation status**, not a browser boolean.
- `principalAllowedScopes` is computed by AS/authorization backend, never copied from client-sent roles.
- `requestedScopes` is parsed from validated requests, checking naming and canonical semantics.
- This method issues no tokens; AS still verifies user, client, redirect URI, PKCE/grant, and interactive outcomes.
- `SHOW_INTERACTIVE_CONSENT` does not mean user agreed; **grants update only after genuine user approval**.
- `REJECT_NOT_PERMITTED` is an internal code; actual OAuth/OIDC errors must follow protocol specs.
- **Semantic changes to an existing scope name** must yield `consentContextStillValid=false` or a new policy/version.

### 17.3. Example Outputs

~~~text
registered = {openid, profile, orders:read, orders:cancel}
allowed    = {openid, profile, orders:read, orders:cancel}
consented  = {openid, profile, orders:read}

requested = {openid, profile, orders:read}
context valid = true
promptConsent = false
promptNone = false
  -> REUSE_VALID_CONSENT

requested = {openid, profile, orders:read, orders:cancel}
context valid = true
promptConsent = false
promptNone = false
  -> SHOW_INTERACTIVE_CONSENT

requested = {openid, profile, orders:read, orders:cancel}
context valid = true
promptConsent = false
promptNone = true
  -> CONSENT_REQUIRED_WITHOUT_UI

requested = {openid, profile, payments:refund}
  -> REJECT_NOT_PERMITTED
~~~

When resource or tenant changes, **never keep `context valid=true`** merely for sharing identical scope strings.

## 18. Spring Authorization Server: Where Is Consent Stored?

Java ecosystems can use **Spring Authorization Server** to handle OAuth 2.0/OIDC authorization, client registration, and consent. This section illustrates **configuration concepts**, not replacing a full AS security filter chain or authorization endpoint.

### 18.1. Registration Requiring PKCE and Consent

~~~java
import java.util.UUID;

import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;
import org.springframework.security.oauth2.server.authorization.settings.ClientSettings;

public final class RegisteredClientExample {
    private RegisteredClientExample() {}

    public static RegisteredClient shopWeb(String encodedSecret) {
        return RegisteredClient.withId(UUID.randomUUID().toString())
            .clientId("shop-web")
            .clientSecret(encodedSecret)
            .clientAuthenticationMethod(
                ClientAuthenticationMethod.CLIENT_SECRET_BASIC
            )
            .authorizationGrantType(
                AuthorizationGrantType.AUTHORIZATION_CODE
            )
            .authorizationGrantType(
                AuthorizationGrantType.REFRESH_TOKEN
            )
            .redirectUri("https://shop.example.com/callback")
            .scope("openid")
            .scope("profile")
            .scope("orders:read")
            .scope("orders:cancel")
            .clientSettings(
                ClientSettings.builder()
                    .requireProofKey(true)
                    .requireAuthorizationConsent(true)
                    .build()
            )
            .build();
    }
}
~~~

**`requireAuthorizationConsent(true)` does not mean the user consented to every registered scope.** It configures the AS to enforce framework consent handling. A consent record may approve `orders:read` and **not yet** `orders:cancel`, even though registration lists both.

**`requireProofKey(true)` governs PKCE**, protecting Authorization Code flows; it replaces neither user consent, client authentication, nor Object-Level Authorization.

### 18.2. Why Scopes in `RegisteredClient` Are Insufficient

A `RegisteredClient` merely expresses **which scopes the client may request**. Actually granted token rights must pass through:

~~~text
RegisteredClient scopes
    ∩ requested scopes
    ∩ authenticated principal/tenant policy
    ∩ consent or other valid grant approval
    ∩ resource/audience constraints
    -> authorized scopes in grant/token
~~~

If `orders:cancel` is added to the builder after deployment, the client is merely **allowed to request** it—not endowed with user consent. Never copy `client.getScopes()` into `JWT.scope` skipping intermediate checks.

### 18.3. Authorization Consent Service

Spring Authorization Server provides **`OAuth2AuthorizationConsentService`** to save and look up consent per registered client/principal. Implementations can use in-memory stores for testing or persistent stores for production.

Conceptual flow:

~~~text
authorization request arrives
  -> AS identifies registered client and authenticated principal
  -> load OAuth2AuthorizationConsent by client + principal
  -> compare requested scopes with consented authorities/scopes
  -> show consent when framework/policy requires
  -> save validated consent outcome
  -> continue authorization code issuance
~~~

**Multi-tenant caveat:** the default consent service does not manage metadata like **resource, tenant, purpose, scope semantic version, expiry, or consent revocation** out of the box. B2B systems may need custom repositories/authorization policies or supplemental grant models to prevent Beta consent leaking into Anpha. Never rely solely on a client/principal record when permissions span multiple resources or purposes.

### 18.4. Production Needs Stable Registrations

`UUID.randomUUID()` above is a temporary ID when instantiating an example record; production needs **stable client registration IDs in a persistent repository**, rather than regenerating records on AS restart and breaking consent/grant mappings. `encodedSecret` must be prepared server-side via an appropriate password encoder/secret manager; raw client secrets belong to confidential clients, **never sent to browsers**.

### 18.5. Consent UI in Spring Must Pair with Server-Side Validation

If a custom UI collects scope selections and user decisions, the AS must reconcile user-chosen scopes against **server-side request/registration/policy** before saving `OAuth2AuthorizationConsent`. Distrust hidden form fields or caller-editable session IDs. Enforce CSRF protection and bind authorization requests/transactions to prevent scope injection.

### 18.6. Spring Resource Server Still Validates Tokens Independently

Example order-cancellation endpoint accepting only adequately scoped tokens:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrdersController {
    private final OrdersPolicy ordersPolicy;

    public OrdersController(OrdersPolicy ordersPolicy) {
        this.ordersPolicy = ordersPolicy;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:cancel')")
    @PostMapping("/orders/{orderId}/cancel")
    public void cancel(@PathVariable String orderId) {
        // Scope is only the first layer.
        // The app must check owner/tenant/status of the current order.
        ordersPolicy.requireCancelPermission(orderId);
        ordersPolicy.cancel(orderId);
    }
}
~~~

`OrdersPolicy` is an illustrative business contract not implemented here. In production, security config must enable method security (`@EnableMethodSecurity`), Resource Server JWT/opaque validation, issuer/audience/expiry/token type checks, and principal/tenant mapping. **Spring's `hasAuthority` checks only mapped authorities**, not whether the user owns the right to cancel that exact order.

### 18.7. A Scope Change Never Makes an Access Token "Permanently Consented"

The Resource Server must enforce current scopes/tokens; if immediate revocation is needed, add state/denylist/policy checks. Never ask for `orders:cancel` in UI and let backends skip checks based on a `consentApproved` cookie.

## 19. OAuth/OIDC Errors and Client Handling

### 19.1. Common Errors

| Situation | Applicable Error/Spec | How Clients Should Handle |
|---|---|---|
| User denies new permission | `access_denied` at authorization endpoint. | Leave features needing that scope off; preserve old scopes if prior grant remains valid. |
| `prompt=none` yet user consent needed | `consent_required` per OIDC. | Start interactive authorization upon explicit user action; no infinite silent retries. |
| `prompt=none` yet user lacks login session | `login_required` per OIDC. | Perform login if needed; never fabricate consent. |
| Requested scope invalid/over policy | `invalid_scope` or matching profile error. | Fix request or seek valid grant; never bypass. |
| Resource indicator disallowed by AS | `invalid_target` per RFC 8707 where supported. | Do not swap audiences; handle resource grant. |
| Client blocked from grant or bad auth | `unauthorized_client`/`invalid_client` per source. | Fix registration/credentials; never downgrade auth. |
| Refresh token asks for scope outside grant | `invalid_scope`/`invalid_grant` per context. | Return to a new authorization flow; never retry refresh to escalate. |
| Old access token lacks scope on API call | HTTP `403`, Bearer `insufficient_scope` if profile matches. | Request permission via valid authorization flow; never pass scope in API queries. |
| Expired/revoked access token | HTTP `401`, Bearer `invalid_token` where appropriate. | Refresh or reauthorize per policy; never reuse stale tokens forever. |
| Consent record revoked/expired | AS requires fresh approval or denies. | Cancel/gracefully degrade; never trust cached `approved=true`. |

Exact error codes and HTTP statuses depend on **endpoint** (authorization, token, or Resource Server), profile, and provider; the table does not imply all errors share one JSON format. For redirect-based authorization errors, the AS normally responds via the redirect URI per OAuth/OIDC when safe and valid.

### 19.2. Do Not Confuse `consent_required` and `invalid_scope`

- **`consent_required`** in OIDC typically means the OP can only resolve the request via interactive consent, yet the client forbade displaying UI.
- **`invalid_scope`** means the requested scope is invalid, malformed, or disallowed under rules.
- **`access_denied`** indicates the Resource Owner or AS denied authorization.

Never build a loop widening scopes or stripping `prompt=none` until a token succeeds without considering risk and user intent.

### 19.3. Clients Must Read Granted Scopes in Responses

If the AS returns an access token with only `orders:read`, the client must not enable "Cancel order" just because *it previously asked for `orders:cancel`*. With JWTs, use trusted authorized-client/token metadata per profile; with opaque tokens, the RS checks via introspection. **Never self-decode unverified JWTs to decide permissions.**

### 19.4. Consent Failures Never Permit Falling Back to Client Credentials

If a browser user denies `payments:refund`, the BFF **must not silently use backend `client_credentials` while spoofing `user_id`** to issue the refund. Service permissions are a distinct authority requiring separate endpoints/grants/policies, never a bypass around user consent.

## 20. Threat Model: Flaws Causing Scope Expansion

| Mistake or Attack Vector | Consequence | Mitigation |
|---|---|---|
| **Copying requested scopes into tokens** | Client asks `admin` and receives it unvetted. | AS verifies registration, policy, and consent outcome. |
| **Storing only `consent=true`** | One approval opens every future scope. | Consent records bound by scope, client, issuer/sub, resource, tenant, purpose, and version. |
| **Using client A's consent for client B** | Another app inherits old privileges. | Bind consent to registered client identity. |
| **Identical scope names across two audiences** | Orders `read` opens Payments. | Resource-specific grants/consent and audience validation. |
| **Unversioned scope semantics** | Old "read reports" consent widens to reading PII. | Version scope catalog and trigger re-consent evaluation. |
| **Consent exceeding user permissions** | User lacking delete rights "consents" into admin. | AS checks subject/tenant rights; RS enforces object-level authorization. |
| **Ignoring `prompt=none`** | AS silently grants scopes needing UI. | When interaction is required, return proper OIDC error. |
| **Abusing `prompt=consent`** | Client loops to wear down user into accepting. | Honor denial, rate-limit, clear UX. |
| **Refresh token asking new scopes** | Read-only R1 exchanges for admin access token. | Never exceed original grant per RFC 6749 §6. |
| **Client Credentials bypassing user consent** | BFF uses service token posing as user post-denial. | Separate user grants and service rights; no arbitrary impersonation. |
| **Consent form trusting hidden fields** | Browser alters `approvedScopes`. | Server-side scope validation, CSRF, and transaction binding. |
| **Consent UI clickjacking/CSRF** | Rights granted against user's will. | Anti-CSRF, CSP/frame protections, and request correlation. |
| **Consent cache missing tenant** | Beta approval leaks into Anpha. | Cache keys span subject/client/resource/tenant/policy. |
| **Revoke fails to update grant** | New tokens keep withdrawn rights. | Invalidate AS grant/consent caches; re-evaluate issuance. |
| **Unexpired old JWTs** | RS allows access post-consent-revocation. | TTL/state/denylist/introspection per risk/SLA. |
| **Race across two consent transactions** | Stale approval overwrites revocation. | Versioning/CAS/transactions and conflict precedence. |
| **Consent keyed only by email** | Email changed/reused; rights misbound. | Trusted issuer + verified subject. |
| **UI copy mismatches actual scope** | User sees "read" yet grants "delete". | Review scope-to-text mappings and contract tests. |
| **Logging raw access tokens/codes in consent flow** | Credential leaks via APM/traces. | Allowlisted log metadata, scrub at source. |
| **Valid scope yet object belongs to another user** | BOLA/IDOR or cross-tenant access. | Resource Server checks ACL/ownership and tenant. |

### 20.1. Client Impersonation and Consent Phishing

Attackers can register OAuth clients mimicking real apps' names/logos. Users see a genuine consent screen and believe they are authorizing the legitimate app. The AS must enforce **registered redirect URIs, verified publisher/client identities where supported**, transparent scopes/resources, and block open redirects.

### 20.2. Consent Fatigue Is Not a Feature

Repeatedly prompting consent for broad permissions unrelated to current actions trains users to click "Allow" blindly. Requesting permissions at need (incremental authorization), explaining impact, and providing genuine refusal options is far stronger design.

### 20.3. Consent Does Not Protect Bearer Tokens from Theft

Even after valid consent, access tokens leaked via logs, XSS, or storage remain replayable until expiry. Combine **short TTLs, minimal audiences/scopes, secure token storage, sender constraints where applicable, and revocation strategies**.

## 21. Auditing and Monitoring Consent Changes

A consent event must answer: **who permitted, for which client, which scope/resource/tenant, when, and under which policy?**

### 21.1. Illustrative Audit Event

~~~json
{
  "event": "oauth_consent_changed",
  "issuer": "https://login.example.com",
  "subject_ref": "internal-user-ref-742",
  "client_id": "shop-web",
  "tenant_ref": "tenant-beta",
  "resource": "orders-api",
  "scopes_before": ["openid", "profile", "orders:read"],
  "scopes_after": ["openid", "profile", "orders:read", "orders:cancel"],
  "change_type": "SCOPE_ADDED",
  "decision_source": "USER_CONSENT",
  "policy_version": "2026-11",
  "result": "APPROVED",
  "trace_id": "6fcb1a7e44974c59b4b8a2dc1110e280"
}
~~~

Even `subject_ref`, `tenant_ref`, and scope lists can correlate to users and carry sensitivity. Enforce RBAC, retention, and data minimization. **Never** log access/refresh tokens, authorization codes, client secrets, session cookies, or raw authorization headers.

### 21.2. Distinguishing Events by Authority Source

~~~text
CONSENT_REQUESTED
CONSENT_APPROVED
CONSENT_DENIED
CONSENT_REVOKED
CONSENT_EXPIRED
CONSENT_CONTEXT_CHANGED
ADMIN_APPROVAL_GRANTED
ADMIN_APPROVAL_REVOKED
SCOPE_ISSUANCE_REJECTED
GRANT_REVOKED
TOKEN_REVOKED
~~~

**Admin approval is not user consent**: use distinct labels, especially across organizational and service permissions.

### 21.3. Metrics Must Exclude User/Token IDs

~~~text
oauth_consent_decision_total{result=approved|denied|error}
oauth_consent_reprompt_total
oauth_consent_revoked_total
oauth_scope_issuance_rejected_total{reason=policy|scope|resource}
oauth_consent_store_conflict_total
oauth_grant_revocation_total
~~~

Never put raw emails, subjects, access tokens, refresh tokens, or grant families into metric labels. Watch for consent spikes post-deploy, silent authorization loops, and mismatches between requested and issued scopes.

### 21.4. Incident: Token Carries `orders:cancel` Without Prior Consent

1. Compare `requested_scopes`, `granted_scopes`, and `issued_scopes`.
2. Inspect recent client registration changes.
3. Check authorization policies and scope semantic mappings/versions.
4. Verify consent/approval sources and matching tenant/resource.
5. Check whether the AS blindly copied registration scopes into tokens.
6. Check whether refresh tokens were abused to expand grants illegally.
7. Assess revoking misissued JWT/opaque tokens and affected API calls.
8. Fix server policies and add regression tests.

**Hiding the cancel button in UI cannot fix an over-scoped JWT.** Decision boundaries must live at the AS and RS.

## 22. Testing Consent and Re-Consent

### 22.1. Fixture

~~~text
Issuer:   https://login.example.com
Client:   shop-web
User:     user-742
Tenant:   tenant-beta
Resource: orders-api

Registered scopes:
  openid profile orders:read orders:cancel

Current user permissions:
  openid profile orders:read orders:cancel

Prior valid consent:
  openid profile orders:read

Newly requested:
  orders:cancel
~~~

Give each test independent data and authorization codes to avoid mixing spent/revoked codes with the active test case.

| Test | Action | Expectation |
|---|---|---|
| Same scopes, unexpired consent | Re-request `orders:read`. | May reuse consent per policy. |
| Scope order changed only | `profile openid orders:read`. | Not treated as a new scope. |
| Added sensitive scope | Request unconsented `orders:cancel`. | AS checks permission/consent; never auto-issues. |
| User approves new scope | Decision persisted under valid transaction. | May issue scope if all policies permit. |
| User denies | Consent interaction returns denied. | Issues no new scope; error/subset per contract. |
| New scope, `prompt=none` | AS cannot silently grant when consent needed. | `consent_required` or appropriate error; no UI shown. |
| Same scope, `prompt=consent` | Explicit interaction requested. | OP honors prompt per OIDC, never exceeding policy. |
| Downscope | Request only `orders:read` from broader grant. | No escalation; no re-consent forced just for narrowing. |
| Client unregistered for permission | Add `orders:cancel` outside allowlist. | Never issued even if user holds role. |
| User lacks permission | User can only read yet tries cancel. | Never issued despite consent click. |
| Consent from another client | Use `shop-mobile` record for `shop-web`. | No cross-client reuse. |
| Consent from another issuer | Same email yet different issuer. | No reuse. |
| Consent from another user | B uses A's record. | No reuse. |
| Different tenant | Beta consent for Anpha request. | Never grants Anpha rights from Beta consent. |
| Different audience | Orders consent for Payments. | Never grants Payments from Orders consent. |
| v2 scope semantics stronger than v1 | Same string, policy version bumped. | Re-evaluate consent/approval. |
| Revoked or expired consent | Inactive record. | Never used to issue new tokens. |
| Valid admin approval | Verified organizational authority. | May issue per policy; never mislogged as user consent. |
| Browser tampers form | `approvedScopes=payments:refund`. | AS blocks scope injection/CSRF. |
| Race with revocation | Stale tab saves approval after newer revoke. | Versioning prevents reviving withdrawn rights. |
| Refresh requests scope outside grant | Read-only R1 asks for cancel. | Never expands grant. |
| Client Credentials self-adds rights | Valid service secret without approval. | Never issues new permission. |
| Old JWT after revocation | Valid JWT yet consent just withdrawn. | Verify behavior per TTL/state policy; never assume instant revocation. |
| Opaque token cache post-revoke | Stale introspection cache. | Verify freshness/invalidation policy. |
| BOLA | User with read scope reads another tenant's order. | RS denies. |
| Token logged in consent UI | Canary access token in APM. | Test fails if secret appears. |

### 22.2. Test Pseudocode

~~~text
test "new scope needs valid authorization outcome":
    requested = {openid, profile, orders:read, orders:cancel}
    consented = {openid, profile, orders:read}
    result = authorize(requested, consented, requireConsentForNew=true)
    assert result does not issue orders:cancel before user approval

test "silent authorization cannot add unseen scope":
    consented = {orders:read}
    requested = {orders:read, orders:cancel}
    result = authorize(prompt="none", requested, consented)
    assert result is consent_required or equivalent policy error
    assert no new cancel-scope access token is issued

test "refresh cannot expand original grant":
    R1.grantedScopes = {orders:read}
    result = refresh(R1, scope={orders:read, orders:cancel})
    assert no access token has orders:cancel

test "cross-tenant consent isolation":
    consent = approve(user742, shopWeb, tenantBeta, ordersApi, ordersRead)
    result = authorize(user742, shopWeb, tenantAnpha, ordersApi, ordersRead)
    assert consent of Beta is not reused as authority for Anpha

test "revocation wins against stale save":
    approve(scope=ordersCancel, revision=10)
    revoke(scope=ordersCancel, revision=11)
    trySaveStaleApproval(scope=ordersCancel, revision=10)
    assert currentGrant(ordersCancel) is not active
~~~

This is pseudocode for designing tests. Real integration tests must run through the token endpoint/AS, signed JWTs or opaque token metadata, persistence, concurrency, and RS permission enforcement.

## 23. Case Exercises with Answers

### Exercise 1 — Reordered Scopes

~~~text
Consent active: openid profile email
New request:    email openid profile
~~~

**Answer:** Not a new scope merely from reordering; if consent remains valid without resource/client/tenant/purpose changes and policy skips interaction, it may be reused.

### Exercise 2 — Adding Cancel Permission

~~~text
Old consent: orders:read
New request: orders:read orders:cancel
User role: can cancel owned orders
~~~

**Answer:** Role indicates the user **may** cancel within their rights, not consent for the client to gain `orders:cancel`. If policy requires consent, prompt and verify the decision. The RS still must verify ownership/order status at execution time.

### Exercise 3 — Same Scope, Changed Resource

~~~text
Old: resource=orders-api; scope=read
New: resource=payments-api; scope=read
~~~

**Answer:** Never reuse consent just because the name `read` matches. Evaluate resource permissions, client allowlist, audience, and dedicated consent/approval.

### Exercise 4 — Consent Revoked, Unexpired Access JWT

User withdraws `orders:cancel` at 10:00. JWT A1 carries that scope with `exp=10:10`; RS checks only signature/expiry offline.

**Answer:** RS is not guaranteed to reject starting at 10:00. Immediate effect requires denylists/token versions/state checks or appropriate token TTL/introspection design. The AS must stop minting new tokens with the withdrawn scope.

### Exercise 5 — `prompt=none` Meets New Scope

Client asks for unconsented `orders:cancel` with `prompt=none`.

**Answer:** OP must not display UI; if interaction is mandatory, return an OIDC error like `consent_required`. Client triggers an interactive flow when the user invokes the feature, never self-elevating.

### Exercise 6 — Admin Approves for Service

`billing-worker` received `invoices:read` from org Beta and wants `invoices:write`.

**Answer:** This may use organizational admin approval of a service grant rather than an end-user consent popup. AS verifies admin authority, tenant, scopes/resources, and audits; client secrets never confer write permissions automatically.

### Exercise 7 — Scope Keeps Name Yet Changes Meaning

`reports:read` originally read aggregated statistics. The new release exposes detailed personal data.

**Answer:** Never compare scope names alone. Perform version/purpose review and re-evaluate consent/approval when permission impact changes, per policy and applicable regulations.

### Exercise 8 — Client Asks Permission Then Reuses Old Access Token

Frontend shows "Order cancellation approved", yet the access token carries only `orders:read`.

**Answer:** Never enable cancellation on the backend. Require a **new token** carrying valid granted scopes, and the RS still enforces object-level permissions. UI toasts never replace JWT claims/grants.

## 24. Implementation Checklist

- [ ] Separate requested, registered, consented/approved, currently allowed, and issued scopes.
- [ ] Consent is never a single global flag valid for all permissions and all times.
- [ ] Scope parsing/canonicalization uses an AS-side catalog; reordering strings creates no new permissions.
- [ ] Adding impactful scopes triggers consent/approval and policy evaluation before issuance.
- [ ] Narrowing scopes is not misclassified as escalation just because the raw string differs.
- [ ] Changing issuer, client, resource/audience, tenant, purpose, or scope semantics triggers context re-evaluation.
- [ ] AS enforces user/organization authority; consent never turns an unauthorized user into an admin.
- [ ] Incremental authorization uses proper flows, typically Authorization Code + PKCE.
- [ ] OIDC `prompt=consent` and `prompt=none` are handled properly without silently granting UI-required rights.
- [ ] `offline_access`/refresh-token issuance is evaluated independently per OIDC/AS policy.
- [ ] Refresh Token Grants never expand scopes beyond the original grant; fresh authorization is required for new rights.
- [ ] Client Credentials uses dedicated service/admin approval, never masquerading as end-user consent.
- [ ] Consent records bind issuer, subject, client, scopes, resource, tenant, purpose, version, expiry, and revocation status per model.
- [ ] Consent UI clearly discloses added rights, enforces CSRF/clickjacking protection, and respects real refusal.
- [ ] Atomic consent persistence with revisions/transactions prevents races from reviving revoked rights.
- [ ] AS issues tokens within authorized scopes/audiences, never copying requested scopes blindly.
- [ ] Clients rely on actual granted scopes; never using UI state or ID tokens as API permission proof.
- [ ] RS validates access token issuer, audience, expiry, purpose, scope, and record/tenant permissions.
- [ ] Consent revocation stops new token issuance; clear SLAs/mechanisms cover live JWT/opaque tokens.
- [ ] Access/refresh tokens never leak via browser logs, APM, URLs, or consent audits.
- [ ] Audit changes by subject/client/resource/tenant/policy, distinguishing admin vs. user approvals.
- [ ] Test new scopes, downscoping, changed audiences, wrong client/issuer/tenant, revocation, `prompt=none`, refresh escalation, and BOLA.
- [ ] Missing valid authorization evidence always **fails closed**.

**Takeaway:** **Scope changes require re-evaluating authorization and consent, yet not every string variation forces re-displaying a consent screen.** Adding permissions, shifting purposes, changing resource/tenant/client, or altering scope semantics may require fresh approval/re-consent; narrowing scopes usually requires no extra permission. **Refresh tokens are never an escalation path**, and the Resource Server still must validate tokens and resource permissions even after user consent.

## 25. Standards References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** `3.3` scope, `4.1` authorization code, `4.4` client credentials, `6` refreshing an access token, and token-response `scope`.
- **OpenID Connect Core 1.0:** `prompt=consent`, `prompt=none`, `consent_required`, `offline_access`, and the authentication/consent relationship.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** authorization security, PKCE, tokens, and replay.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** binding authorization codes in flows requesting new scopes.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience scoping and policy.
- **RFC 9396 — OAuth 2.0 Rich Authorization Requests:** `authorization_details` for permissions needing more expressiveness than scope strings.
- **RFC 9126 — OAuth 2.0 Pushed Authorization Requests (PAR):** pushing authorization requests to protect parameter integrity.
- **RFC 9101 — JWT-Secured Authorization Request (JAR):** binding integrity of request parameters.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** `scope`, `aud`, `client_id`, and RS validation.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `exp`, `iat`.
- **RFC 8725 — JWT Best Current Practices:** issuer/audience validation and token substitution.
- **RFC 7662 — OAuth 2.0 Token Introspection:** active status/metadata of opaque access tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking grants/tokens after consent changes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `insufficient_scope`, `invalid_token`, and bearer credential protection.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client authentication and token binding.
- **OWASP OAuth 2.0 Cheat Sheet / Authorization Cheat Sheet:** least privilege, token handling, redirect/consent-related threats.
- **OWASP API Security Top 10:** Broken Object Level Authorization and Broken Function Level Authorization.
- **Spring Authorization Server Reference:** `RegisteredClient`, `ClientSettings.requireAuthorizationConsent`, `OAuth2AuthorizationConsentService`, and consent UI.
- **Spring Security OAuth2 Client / Resource Server Reference:** authorized-client scopes, JWT/opaque token validation, and permission enforcement.
