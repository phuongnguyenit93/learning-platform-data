# Never Use Consent as a Substitute for Authorization Policy

## 1. Consent Is Agreement, Not Unlimited Authority

Within the **Consent** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, this lesson explains a vital design principle for OAuth 2.0/OpenID Connect (OIDC): **a user clicking "Allow" on a consent screen does not by itself prove the application is authorized to access a resource, perform an action, or bypass organizational security boundaries**.

Consider the **Expense Viewer** application connecting to the **Company Expenses API**. Alice is an employee permitted to **view** her department's expenses, yet **lacks permission to approve** expenses. The application requests:

~~~text
OAuth client: expense-viewer
Requested scopes:
    expenses:read
    expenses:approve

Consent screen:
    Expense Viewer wants to view and approve expenses.
    [Deny]       [Allow]
~~~

Alice clicks **Allow**. Should an access token carrying `expenses:approve` be issued, allowing Expense Viewer to approve all expenses?

**No.** Alice cannot "consent to grant" a business right that Alice herself lacks authority to delegate. The Authorization Server (AS) must enforce **issuance/grant policy** when issuing tokens. The Resource Server (RS) must continue checking **who** is performing **which action** on **which resource** in **which context**.

Example:

~~~text
Alice:
    business permission = expenses:read (department A)

Application:
    may request = expenses:read, expenses:approve

Alice clicks Allow:
    agrees to data-sharing prompt in the consent UX

Authorization Server:
    DOES NOT grant expenses:approve to this grant

Expenses API:
    STILL denies POST /expenses/748/approve if Alice lacks permission.
~~~

**Consent may be a necessary condition in some flows, yet is never a sufficient condition to allow all access.** Even when the AS issues an appropriately scoped access token, the RS still must enforce action-level and resource-level policies.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **user consent**, **client authorization**, **grant policy**, and **resource authorization**.
2. Understand why consent screens, scopes, audiences, and token claims serve different roles.
3. Design access-token issuance flows that never exceed user rights, client rights, or organizational policies.
4. Prevent **Broken Object Level Authorization (BOLA/IDOR)** even after user consent and JWT verification pass.
5. Handle scenarios where users revoke consent, lose roles, switch tenants, or hold unexpired tokens.
6. Design policies for third-party apps, backend jobs, delegated admins, BFFs, and microservices.
7. Implement checks with Java/Spring Security, pseudocode, and ownership/tenant-scoped SQL queries.
8. Test privilege escalation paths, consent phishing, and the distinction between HTTP 401 and 403.

## 2. Four Concepts That Must Never Be Collapsed into One

| Concept | Question It Answers | Primarily Responsible Party |
|---|---|---|
| **Consent** | Does the user approve a presented sharing/delegation action? | User and AS consent UI/flow |
| **Client policy** | Which grant types and scopes/resources may this app request? | AS and client registration governance |
| **Grant/issuance policy** | Is the actual grant for this subject, client, audience, and scope valid at token issuance time? | AS, optionally backed by a policy engine |
| **Resource authorization** | Is the principal allowed to perform this action on this specific resource in the current tenant/context? | RS, business service, PDP/PEP |

Example across the four layers:

~~~text
Consent:
    Alice agrees to let Expense Viewer read her expense data.

Client policy:
    Expense Viewer may request only expenses:read on Expenses API.

Grant policy:
    Alice may delegate viewing data only within department A.

Resource authorization:
    GET /expenses/748 is allowed if 748 belongs to department A
    and Alice holds permission to view that record.
~~~

Passing just one of the four layers is **insufficient** to permit the action. If the user **denies required consent**, issue no grant; if the user **agrees** yet the client lacks authority, still withhold policy-violating grants; if the grant is valid yet the **resource is outside permitted bounds**, still deny at the API.

### 2.1. Consent Does Not Equal Authentication

**Authentication** verifies the interacting identity, e.g., Alice signed in via OP. **Consent** is a decision regarding a prompt presented during or after that process.

A request might hold the state:

~~~text
Alice authenticated:         YES
Consent displayed:           YES
Alice clicked Allow:         YES
Permitted to approve spend:  NO
~~~

An OIDC ID token proves profile-compliant authentication assertions for the client, yet **is not** proof Alice can approve expenses. Similarly, an "Allow" click replaces neither ID token signatures nor Authorization Code flow `state`/PKCE requirements.

### 2.2. Consent Is Not a Role, Permission, or ACL

- **Role**: e.g., `EMPLOYEE`, `FINANCE_APPROVER`.
- **Permission**: e.g., approving invoices within a monetary limit.
- **ACL/ownership**: which user may read or edit a specific record.
- **Attribute-Based Policy (ABAC)**: tenant, department, resource state, amount, time, risk, and actor conditions.
- **Consent**: decision approving an informed contextual request.

A user **lacking** invoice-approval permissions cannot click consent to manufacture a `FINANCE_APPROVER` role. Nor can someone authorized over their own data consent to give an app access to colleagues' data.

### 2.3. Technical Consent Differs from Privacy Consent

In OAuth/OIDC, **consent** usually denotes an **authorization interaction** at the AS: the user agrees to let a client access a described scope. Under privacy/data-protection laws, "consent" can be a **legal basis for data processing** with distinct statutory requirements.

These two are **not automatically equivalent**. An OAuth "Allow" screen does not automatically satisfy legal obligations, data-processing purposes, retention limits, or other lawful bases; conversely, policy-permitted internal operations may run without showing an OAuth consent screen every time.

Design requires security, product, and privacy/legal coordination whenever personal data is involved, rather than treating an OAuth consent receipt as blanket permission to process data for any purpose.

## 3. Trust Model from Permission Request to API Operation

OAuth 2.0 separates the **Authorization Server** (issues tokens) from the **Resource Server** (serves data). Client and user are separate principals, each bound by its own constraints.

~~~mermaid
sequenceDiagram
    actor U as Alice
    participant C as Expense Viewer
    participant AS as Authorization Server
    participant P as Grant Policy
    participant RS as Expenses API
    U->>C: Wants to view expenses
    C->>AS: Authorization request: expenses:read + expenses:approve
    AS->>P: Check client, subject, scopes, audience
    P-->>AS: Permit only expenses:read
    AS-->>U: Display valid request / bounded rights
    U->>AS: Allow or Deny
    AS->>P: Verify decision and grant before issuing token
    P-->>AS: Actual scope = expenses:read
    AS-->>C: Access token with exact rights and audience
    C->>RS: GET /expenses/748, Authorization: Bearer token
    RS->>RS: Validate token, tenant, ownership, action
    RS-->>C: Return only permitted data
    C->>RS: POST /expenses/748/approve
    RS-->>C: 403 if approval right missing
~~~

**Diagram is an illustrative model.** The AS may reject the entire request for asking an invalid scope, or constrain granted scopes per contract. What stays invariant is **never issuing rights outside policy**, and the consent UI must truthfully represent the rights to be granted.

### 3.1. Granted Permission Sets Must Be Bounded

Conceptually, an AS evaluates these sets:

~~~text
requestedScopes    = permissions client requests
clientAllowed      = permissions client type/registration may ask
subjectDelegatable = permissions principal can genuinely delegate
policyAllowed      = permissions satisfying org, tenant, resource, context
consented          = permissions user approved, when consent is required

grantedScopes ⊆ requestedScopes
grantedScopes ⊆ clientAllowed
grantedScopes ⊆ subjectDelegatable
grantedScopes ⊆ policyAllowed
grantedScopes ⊆ consented          (when consent applies)
~~~

This is a **conceptual security model**, not a mandatory algorithmic formula for all OAuth flows. For instance, in Client Credentials without an End-User, `subjectDelegatable` in the user sense and user consent do not exist; policy governs workload/client rights instead.

A system whose API-access scopes stay separate from business permissions might issue `expenses:read` based on client/consent and rely on the RS to check per-expense access. Even then, **scope is not Alice's final permission set**. This preserves the principle: RS permissions **must never increase** just because scopes or consent are valid.

### 3.2. Final Decisions Do Not Live on the Consent Screen

Every resource access may depend on dynamic policy:

~~~text
allow(resource, action, principal, context)
    = tokenValidForThisApi
      AND actionAllowedByScopeOrGrant
      AND subjectOrActorAllowedByPolicy
      AND resourceBelongsToPermittedBoundary
      AND currentContextAllowsAction
~~~

In the Expense API, "current context" might include:

- Is Alice still an employee in department A?
- Does the record belong to the exact tenant/department?
- Is Alice the owner, assignee, or valid share recipient?
- Is the expense already approved/locked against further edits?
- Does the amount exceed the approver's limit?
- Was the role/ACL revoked after the access token was issued?

Consent **answers none** of these dynamic questions. They belong to authorization policies and business data at the enforcement point.

## 4. Scope: Displayed Labels Are Not Absolute Authority

In OAuth 2.0, scopes describe the access range a client asks for and the AS may grant per policy. `scope=expenses:read` is useful metadata, yet **a scope string does not define rights over every record**.

### 4.1. Distinguishing Scopes from Business Decisions

| Scope or Request | Operation Category Evaluated | What Still Must Be Checked? |
|---|---|---|
| `expenses:read` | May call expense read APIs | Tenant, owner, department, sensitivity |
| `expenses:write` | May call create/update APIs | Record state, owner, limits, field-level policy |
| `expenses:approve` | May call approval APIs | Approver role, monetary limit, separation of duties |
| `contacts:read` | May read delegated contacts | Contact owner and specific purpose |
| `orders:read` | May call order read APIs | Buyer/representative and tenant policy |
| `admin` | Very broad scope if designed | Does not automatically make caller admin of all tenants |

Separate two checks:

~~~text
Can call read endpoint?
    -> does access token hold appropriate scope?

Can read resource #748?
    -> do principal/tenant/ownership/policy permit it?
~~~

A **BOLA/IDOR** vulnerability still exists if an endpoint checks only scope and fetches a record by path `id` without checking ownership/tenant.

### 4.2. Distrust Scopes Merely Because They Are in the Authorization Request

A client may send:

~~~http
GET /oauth2/authorize?response_type=code&client_id=expense-viewer&scope=expenses%3Aread%20expenses%3Aapprove&redirect_uri=<REGISTERED_URI>&state=<STATE>&code_challenge=<CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: login.example.com
~~~

This is a **client request**, not a command forcing issuance of all scopes. The AS enforces client registration, subject/consent, and grant policies. If `expenses:approve` is invalid for the client or user, the AS must never issue a token containing it as a "convenience shortcut".

When scopes are **narrowed** instead of rejecting the entire request, responses/UX must show **actually granted permissions**, never letting users or clients think all originally requested scopes passed.

### 4.3. Omitting Scope Proves Neither Universal Access Nor Universal Denial

An AS-issued access token follows profile-specific scope semantics. The Resource Server must validate the exact contract. **Never treat a missing `scope` claim as permitting all actions**; nor assume a successful OAuth login implies the token holds every scope.

For instance, Spring Security maps scopes to authorities like `SCOPE_expenses:read`, yet **that authority is only one condition** in business policy. Context and specific records still must be verified.

## 5. Audience, Token Type, and Issuer: Consent Does Not Widen Recipients

Suppose Alice approved Expense Viewer to read expenses. The AS issues an access token targeting:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "alice-123",
  "aud": ["https://expenses.example.com"],
  "client_id": "expense-viewer",
  "scope": "expenses:read",
  "iat": 1893492000,
  "exp": 1893492900
}
~~~

This is an **illustrative JWT payload**, not a signed JWT. A token with audience `https://expenses.example.com` **must never be accepted by default** at `https://payments.example.com` or `https://admin.example.com`.

Consent saying "allow app to read expenses" is not a license for every API in the organization. Every Resource Server must check:

1. Is the **Issuer** a trusted issuer for this API?
2. Does the token have a valid **signature/algorithm/key** (if JWT) or **active state/introspection** per contract (if opaque)?
3. Does the **Audience** target this API receiving the request?
4. Are token type/profile, `exp`, `nbf`, and required claims valid?
5. Do **scope and client/grant context** permit the requested operation category?
6. Do **principal/action/resource/tenant** satisfy current policy?

### 5.1. Access Tokens, ID Tokens, and Refresh Tokens Are Not Interchangeable

| Token | Intended For | Must Never Be Treated As |
|---|---|---|
| **Access token** | Resource server matching `aud` and token profile | Unlimited authority just because user consented |
| **ID token** (OIDC) | Client verifying login outcome | Access token for Expense API |
| **Refresh token** | AS token endpoint to get new tokens under grant | Direct credential to read API data |
| **Authorization code** | Client exchanges at token endpoint in Auth Code flow | Proof user holds rights on individual records |

An ID token with `sub=alice-123` and `aud=expense-viewer` lets the client identify the subject after OIDC validation, **granting no authority** to call `POST /expenses/748/approve`.

### 5.2. Both JWT and Opaque Access Tokens Require Policy

With **JWTs**, the RS often verifies signatures and claims offline; a validly signed JWT **does not verify** current business policy on individual records. With **opaque access tokens**, the RS typically calls introspection to check state and metadata, yet **`active=true` is also insufficient** to read any resource.

Different token formats, identical authorization requirement:

~~~text
Token accepted by RS
    |
    v
Scope / roles / claims verified
    |
    v
Check tenant + owner + action + resource state
    |
    v
ALLOW or DENY
~~~

### 5.3. Never Arbitrarily Widen Audience via Token Exchange

Microservices may need tokens scoped for downstream services. **RFC 8693 Token Exchange** is one profile-governed mechanism, yet **does not mean** any bearer token can be swapped for a token with another audience and broader rights.

The AS/STS must verify:

- Is the client or workload permitted to request token exchange?
- Are subject, actor, and delegation relationships verified?
- Does the new resource/audience lie within policy?
- Does the new scope stay within the subject's rights and original delegation?
- Are sender-constrained tokens or tighter TTLs needed?

Initial consent for Expense Viewer does not expand into issuing `payments:admin` tokens for a downstream service.

## 6. Object-Level Authorization and Multi-Tenancy: Most Exploited Area

Even with an access token holding `scope=expenses:read`, the app still must know **who owns the specific record** requested and whether the caller may read it.

### 6.1. BOLA/IDOR Example

Alice belongs to tenant A, Bob belongs to tenant B. Expense Viewer calls:

~~~http
GET /api/expenses/748 HTTP/1.1
Host: expenses.example.com
Authorization: Bearer <VALID_ACCESS_TOKEN_FOR_ALICE>
~~~

Suppose record `748` belongs to tenant B. Broken code:

~~~java
// WRONG: token has read scope, fetches record by ID without checking tenant.
@PreAuthorize("hasAuthority('SCOPE_expenses:read')")
@GetMapping("/api/expenses/{id}")
public ExpenseDto read(@PathVariable long id) {
    return expenseRepository.findById(id)
        .map(ExpenseDto::from)
        .orElseThrow();
}
~~~

The scope check passes, yet the endpoint leaks Bob's data. User approval on a consent screen never makes that legitimate.

### 6.2. Enforce Constraints Inside Business Queries

Conceptual SQL example:

~~~sql
SELECT id, amount, status, owner_id, tenant_id
FROM expenses
WHERE id = :expense_id
  AND tenant_id = :authorized_tenant_id
  AND (
      owner_id = :verified_local_user_id
      OR EXISTS (
          SELECT 1
          FROM expense_shares s
          WHERE s.expense_id = expenses.id
            AND s.grantee_user_id = :verified_local_user_id
            AND s.permission = 'READ'
      )
  );
~~~

`authorized_tenant_id` and `verified_local_user_id` must derive from **verified principal/session/token and policy**, never straight from attacker-supplied `X-Tenant-Id` or query strings. Queries are one defensive layer; business services also evaluate record state and policy where needed.

**Never rely on `tenantId` in the URL path instead of tenant membership checks.** Users can change `/tenants/A/expenses/748` to `/tenants/B/expenses/748`.

### 6.3. "Read All" Query Scope Does Not Mean User Can Read Everything

A scope like `expenses:read` may permit **calling the list endpoint**, yet results must be filtered to data the user is permitted to see:

~~~text
GET /api/expenses
    -> only records allowed by policy.

GET /api/expenses/748
    -> verify id=748 falls within permitted bounds.

GET /api/expenses/export
    -> export must enforce identical policy, no data-lake bypass.
~~~

Exports, batch APIs, search, reports, and background jobs often bypass object-level authorization if scope checks sit solely on controllers.

### 6.4. Separate Policy by Action

An expense may have:

~~~text
owner = Alice
tenant = A
status = SUBMITTED
amount = 9_000_000
~~~

Alice can read it and edit while DRAFT, yet cannot necessarily approve her own expense. A separation-of-duties rule might look like:

~~~text
CanApproveExpense(principal, expense):
    principal.role includes FINANCE_APPROVER
    AND expense.tenant == principal.authorizedTenant
    AND expense.status == SUBMITTED
    AND expense.amount <= principal.approvalLimit
    AND expense.owner != principal.userId
~~~

Even when `expenses:approve` is validly granted, **resource state and separation of duties remain mandatory policy**, unbypassable by clicking "Allow".

## 7. Organizations, Administrators, and Delegated Consent

In enterprise environments, multiple principals interact:

- **Users** like Alice, able to consent to sharing data they are permitted to share.
- **Organization administrators**, able to approve apps/scopes based on **actually granted administrative authority**.
- **Security/organizational policies**, setting hard bounds unbypassable by consent buttons.
- **Resource owners**, who may differ from the logged-in user.
- **Resource servers**, enforcing permissions right where data resides.

### 7.1. User Consent Does Not Replace Admin Authorization

A third-party app asks to read all emails or HR records in the organization. Even if Alice clicks allow, Alice may lack authority to share colleagues' data or administrative records.

~~~text
User Alice:
    allowed: read permitted personal data
    not allowed: read company-wide HR records

Client:
    requests organization:hr:read-all

User consent:
    YES

Issuance policy:
    DENY or require authorized admin approval
~~~

With **admin consent**, the AS/identity platform must verify the approver holds **administrative authority for that exact tenant and requested scope**. Never let an admin of tenant A approve access to tenant B.

### 7.2. Admin Approval Does Not Replace Resource Policy Either

Even when an authorized administrator approved a client:

- The app still must authenticate to the AS per registration.
- Access tokens carry only granted scopes/audience and TTL.
- Records restricted by business rules, legal holds, data classification, or segregation of duties can still be blocked.
- Employees do not automatically gain new roles just because an admin approved an app.

**Admin consent can authorize an app or scope within an organization where policy permits, yet does not remove resource server controls.**

### 7.3. Never Conflate Users, Clients, and Service Principals

A delegated access token represents requests **on behalf of a user**, whereas a client credentials token typically represents a **workload/service principal**. Specifically:

~~~text
Authorization Code / delegated access:
    subject = Alice
    client = expense-viewer
    policy = permissions Alice can delegate in context

Client Credentials:
    principal = expense-sync-service
    user consent = no End-User in flow
    policy = workload permissions and governed application permissions
~~~

Never let Expense Sync Service hold a broad scope and fulfill Alice's requests under higher service rights without checking Alice's permissions. That is a **confused deputy** flaw.

### 7.4. Consent Screens Must Show Authentic Publishers

If a client can freely name itself "Finance Security Team", users can be tricked into thinking it is an internal app. The AS should govern verified publisher/client display names, logos, and registration policies, warning on unverified apps where appropriate.

Consent screens **should not use cryptic technical scope names as the sole description**, nor simplify away sensitive rights. For example, `expenses:approve` must clearly state **expense approval** if the grant can include it.

## 8. Consent in OAuth/OIDC Is Not Necessarily a Popup on Every Login

Systems can use **remembered consent**, admin-granted consent within authority, or other policy-approved authorization mechanisms. **RFC 6749 does not require the AS to show a separate consent dialog on every authorization request.**

Key point: **omitting a screen** does not mean **skipping policy checks**.

### 8.1. Consent Decisions and Authorization Policies Are Independent

| Situation | Can Consent UI Be Omitted? | Mandatory Policy |
|---|---|---|
| Trusted first-party client per AS policy | Possibly, per product policy | Client/subject/scope/resource/tenant still verified |
| User already approved matching active grant | May use remembered consent | Never exceed approved scopes/resources; check permission changes |
| Client requests sensitive new scope | Usually needs fresh consent/approval per policy | New scope still must be valid for client/user |
| User switches tenant or account | Never blindly reuse old-context consent | Grant binding to subject/tenant must match |
| App is disallowed from calling this API | No | Policy must reject even if UX displayed consent |
| Server-to-server via client credentials | No End-User interaction | Dedicated workload/client authorization |

A user might have consented to `expenses:read` yesterday yet was removed from department A today. New tokens must never be issued from an **old consent record** ignoring current policy.

### 8.2. `prompt=consent` in OIDC Is Not a Privilege-Escalation Command

OIDC supports `prompt` values per profile, where `prompt=consent` asks the OP to trigger consent interaction. Example:

~~~http
GET /oauth2/authorize?response_type=code&client_id=expense-viewer&scope=openid%20expenses%3Aread&prompt=consent&state=<STATE>&redirect_uri=<REGISTERED_URI>&code_challenge=<S256_CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: login.example.com
~~~

A client sending `prompt=consent` **cannot force the AS** to grant disallowed scopes. It merely requests OP interaction behavior; authentication/authorization rules and client registration still apply.

Similarly, `prompt=none` requests non-interactive processing per profile, **not** skipping necessary consent or login. When unable to proceed without interaction, the OP must return an appropriate OIDC error (e.g., `consent_required`).

### 8.3. `openid`, Profile/Email, and Claims Are Informational Requests

In OIDC:

~~~text
scope=openid profile email
~~~

The client requests OIDC authentication and profile/email claims under the OP contract. This **does not** grant reading every profile attribute, viewing linked accounts, or calling business APIs outside audience.

When using the UserInfo endpoint, the client must match **UserInfo `sub` against the verified ID token `sub`** before using other claims. A consent UI permitting email disclosure does not turn UserInfo responses into an Expense API role source.

### 8.4. Consent Applies Only to Clearly Explained Content

Consent UI must avoid:

- Showing an "Allow" button without stating **which app** and **which data/permissions**.
- Collapsing read and delete rights into "improve experience".
- Hiding that refresh tokens let the app access data after the user leaves the browser.
- Blurring personal user rights with organizational rights.
- Using unverified URLs or logos as trust badges.

Where **offline access** or refresh tokens apply, UX and policy should explain clearly when the app can continue accessing data without re-prompting the user, within grant limits.

## 9. Consent Over Time: Grants May Remain While Business Rights Change

User permissions, org status, roles, records, user consent, and token lifetimes **change on independent timelines**.

~~~text
T0: Alice is FINANCE_APPROVER, approves Expense Viewer.
T1: AS issues access token expires_in=900.
T2: Alice's FINANCE_APPROVER role is removed.
T3: Expense Viewer uses unexpired access token to POST /approve.
~~~

**Secure outcome:** if policy requires current permissions, Expense API must deny at T3 even though the token is unexpired and T0 consent remains stored.

### 9.1. Independent State Categories

| State | Example | Impact of Change |
|---|---|---|
| **Consent record** | Alice approved Expense Viewer to read data | Can be revoked; affects grants/token issuance per implementation |
| **Authorization grant** | AS binds subject + client + scope + resource | Can be revoked, narrowed, or expired |
| **Access token** | JWT/opaque with fixed TTL | May stay valid despite revoked consent without blocking checks |
| **Refresh token** | Authority to request new access tokens at AS | Rotation, revocation, and reuse detection |
| **Business role** | Does Alice still hold approval permission? | Can change independently of consent |
| **Resource ACL/owner** | Which department owns the expense? | Can change post-token issuance |
| **Tenant membership** | Does Alice still belong to tenant A? | Can be removed immediately |

**One `"consent approved"` row cannot replace role tables, ACLs, tenant memberships, and grant statuses.**

### 9.2. Withdrawing Consent and Revoking Tokens

When Alice withdraws approval from a client, the system must define the blast radius:

1. **Consent store:** mark the corresponding approval unusable for future authorizations.
2. **AS grant state:** revoke or update the grant per policy; block refreshes where appropriate.
3. **Refresh tokens:** use revocation/rotation and protect token families when needed.
4. **Access tokens:** decide whether the RS uses introspection, denylists, session versions, or offline JWTs until `exp`.
5. **Resource server:** keep enforcing business policies/ACLs on every request.
6. **UI/user messaging:** truthfully state how revocation takes effect and whether live tokens have a remaining lifetime.

Never advertise "revoking consent invalidates all access tokens immediately" if your architecture validates JWTs offline without pre-expiry revocation checks.

### 9.3. Offline JWTs and When Policy Is Checked

JWT access tokens verify without calling the AS each request. That improves performance at a cost: roles/ACLs inside the JWT can go **stale**.

Mitigate via:

- Access token **TTLs** matched to sensitivity.
- Keeping **dynamic rights** (ownership, tenant membership, approval limits) at an authoritative live source.
- Using introspection/state checks/denylists or short-TTL policy caches when near-real-time enforcement is required.
- Emergency invalidation strategies for urgent privilege removals.
- Never treating signed `roles` claims as eternal copies of policy.

Immediacy requirements belong in SLO/security design; no single configuration fits every app.

### 9.4. Refresh Tokens Are Not an Opportunity to Escalate Scopes

Suppose the initial grant is:

~~~text
Client: expense-viewer
Subject: alice-123
Scope: expenses:read
Resource: https://expenses.example.com
~~~

Upon refresh:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>&scope=expenses%3Aread%20expenses%3Aapprove&client_id=expense-viewer
~~~

The AS **must not** expand scopes beyond the initial grant merely because the refresh token is valid. Under RFC 6749, scopes in refresh requests must not exceed originally granted scope; the AS also checks client, subject, and grant policies.

For public clients receiving refresh tokens, OAuth 2.0 Security BCP (RFC 9700) mandates **refresh token rotation or sender constraints** to detect/mitigate stolen token replay. Consent never replaces replay protection.

### 9.5. Consent History Does Not Alter Business Ownership

If Alice once allowed an app to read `order-721`, and later that record moves to another tenant or sharing is revoked, historical consent does not preserve Alice's access.

The Resource Server must decide based on **current data/state** or a designed consistency model, never treating a past consent record as an access decision source.

## 10. Consent Phishing and Confused Deputy

Consent screens can become **social engineering targets**. Attackers need not hack the token endpoint if they can trick users into approving a dangerous app or permission.

### 10.1. Consent Phishing

Example:

~~~text
Fake prompt:
    "Please grant permissions to complete account verification."

Described client:
    "Expense Security Validator"

Actual scopes:
    expenses:read
    expenses:export
    offline_access
~~~

Users may land on the genuine AS domain and still be lured into approving an attacker-registered client. **A valid OP/AS domain does not prove the app/publisher is trustworthy.**

Defensive layers:

- AS governs **client registration, verified publishers, redirect URIs**, and requestable scopes.
- Consent UI clearly shows client, developer, scopes, and offline access consequences where relevant.
- Policies block/restrict unverified apps or dangerous scopes.
- Admin approval when policy demands, verifying admin authority.
- Monitor unusual grants, sensitive scopes, and surge approvals for new clients.
- Users can inspect and revoke granted connections.

Consent UI **is not the sole defense**. AS and RS need hard policies regardless of where users get tricked into clicking.

### 10.2. Confused Deputy When Backends Use Service Tokens

Suppose Expense Viewer can only read Alice's expenses, yet backend Expense Export Service holds a service token `expenses:read-all`. The backend must not read arbitrary records by Alice's requested `expenseId` without checking Alice's permissions.

~~~text
Alice ----> Expense Viewer ----> Expense Export Service
               (scope read)           (service token read-all)

Wrong:
    Service trusts internal caller and returns all records.

Right:
    Service verifies actor/user, tenant, resource, and delegated scope;
    or uses policy-compliant token exchange/on-behalf-of.
~~~

This is a **confused deputy** flaw: a higher-privileged component executes requests outside the user's rights. Frontend consent cannot fix that bug.

### 10.3. Consent Does Not Replace CSRF Defense, PKCE, or Redirect Validation

In the Authorization Code flow:

- **PKCE S256** binds codes to original request verifiers, defending against code interception/injection.
- **State/request binding** prevents response mix-up/login CSRF per design.
- **Issuer binding** prevents authorization server mix-up.
- **Redirect URI registration** stops forwarding codes to attackers.
- **Client authentication** protects confidential clients at token exchange.
- **Consent** addresses approving a valid-scoped request.

Never drop cryptographic/protocol checks thinking "the user saw and clicked Allow". They defend against completely different threats.

## 11. Authorization Server Design: Never Issue Scopes Solely from Consent Records

At the AS, token issuance requests must clear **client validation, grant policy, and consent policy**. Below is a separation of responsibilities, not a universal standard algorithm across all grant types.

### 11.1. Authorization Requests Draw from Multiple Data Sources

~~~text
Client-submitted request:
    client_id = expense-viewer
    scope = expenses:read expenses:approve
    resource = https://expenses.example.com

Trusted AS registration:
    allowedGrantTypes = authorization_code
    allowedScopes = expenses:read
    allowedResources = https://expenses.example.com

Verified subject/session:
    sub = alice-123
    tenant = A
    delegatableActions = expenses:read

Consent:
    Alice approves only expenses:read

Valid grant:
    client = expense-viewer
    sub = alice-123
    scope = expenses:read
    audience = https://expenses.example.com
~~~

If a client requests `expenses:approve` disallowed by registration, the AS may **reject the whole request** or apply scope-narrowing policies per protocol/UX, yet never issue scopes beyond policy. Every parameter in the **client-submitted request** is untrusted input needing validation, never default rights.

### 11.2. Flawed Pseudocode: Allow Click Grants All Scopes

~~~java
// WRONG: client-requested scopes granted directly upon Allow click.
TokenResponse approve(ConsentForm form) {
    if (form.isApproved()) {
        return tokenIssuer.issue(
            form.clientId(),
            form.subject(),
            form.requestedScopes());
    }
    throw new AccessDeniedException("User denied");
}
~~~

Flawed in many ways:

- `clientId`, `subject`, and `requestedScopes` come from an untrusted form.
- Skips checking registration, grant type, redirect URI, issuer, tenant, and resource.
- Skips checking whether the user can delegate those scopes.
- Fails to bind consent to the **original authorization request and user session**.
- Skips checking whether consent is active, revoked, or stolen from another client.
- Lacks proper token issuance/expiry/refresh policies.

### 11.3. Sounder Pseudocode: Creating Grants After Policy Checks

~~~java
// Pseudocode: all types and helpers are illustrative components,
// NOT built-in Spring Authorization Server APIs.
ApprovedGrant evaluateAuthorizationRequest(
        VerifiedUser user,
        RegisteredOAuthClient client,
        VerifiedAuthorizationRequest request,
        ConsentDecision decision) {

    require(client.allowedGrant("authorization_code"));
    require(client.registeredRedirectUri(request.redirectUri()));
    require(request.issuer().equals(client.trustedIssuer()));
    pkcePolicy.verifyS256RequiredForClient(client, request);

    // Only permissions client may request and AS may grant for resource.
    Set<String> eligibleScopes = clientPolicy.intersectAllowedScopes(
        client, request.requestedScopes());

    Set<String> eligibleResources = resourcePolicy.intersectAllowed(
        client, request.requestedResources());

    // Apply business/delegation policy where meaningful for this grant.
    Set<String> delegatableScopes = delegationPolicy.filter(
        user, client, eligibleScopes, eligibleResources);

    ConsentResult consent = consentPolicy.evaluateFor(
        user, client, request, decision, delegatableScopes);

    require(consent.isApprovedOrValidExistingConsent());

    Set<String> granted = policyFinalizer.finalizeGrantedScopes(
        delegatableScopes, consent.consentedScopes());

    require(granted != null);
    return grantStore.createBoundGrant(
        user.verifiedSubject(),
        client.id(),
        granted,
        eligibleResources,
        request.authorizationRequestId());
}
~~~

Key points:

- `VerifiedUser` is authenticated by the AS, never taken from arbitrary `sub` inputs.
- `RegisteredOAuthClient` comes from the trusted client registration store.
- `VerifiedAuthorizationRequest` is bound to matching state/PKCE/issuer/redirect.
- Consent outcome must never **widen** `eligibleScopes` or exceed policy.
- The AS may reject requests containing invalid scopes rather than silently downscoping.
- `ApprovedGrant` needs TTL, issuer, client binding, subject, resource/audience, and grant state.

**Never use the pseudocode above as a production Authorization Server.** Grant encoding, OAuth error responses, client authentication, single-use codes, PKCE, consent transactions, and token issuance require a battle-tested framework.

### 11.4. Token Endpoint Policies Must Bind to the Grant

When a client exchanges an authorization code at the token endpoint:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<CODE>&redirect_uri=<REGISTERED_URI>&client_id=expense-viewer&code_verifier=<VERIFIER>
~~~

The AS must verify the code belongs to the exact client/redirect, is unexpired and unspent, matches the PKCE verifier and client authentication where required, and issue tokens **strictly within the approved grant**.

A token endpoint request must never assert `scope=expenses:approve` or `sub=admin` to widen an authorization code valid only for `expenses:read`.

### 11.5. Policies Can Change Between Authorization and Token Exchange

Scenario:

~~~text
T0: Alice initiates authorization request.
T1: AS shows consent screen.
T2: Administrator removes Alice's role.
T3: Alice clicks Allow.
T4: Client exchanges authorization code.
~~~

For sensitive grants, the AS should define **when roles/policies are evaluated and recheck mechanisms** before token issuance. Never assume a role stays valid just because the request started at T0. If policy changed, you may need to deny, downscope, or require fresh authorization.

No single recheck strategy fits every data source; choices must satisfy your threat model, freshness needs, and consistency guarantees.

## 12. Spring Security Resource Server: Enforcing Permissions Post-Consent

A Java/Spring API can use Spring Security OAuth2 Resource Server to validate access tokens. This is strictly an **authentication/token validation layer**; business authorization is still required.

### 12.1. Configuring JWT Access Token Validation

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
~~~

This is a minimal starting point. The Resource Server also needs an **expected audience validator** for Expense API, token type/profile checks per contract, time checks, scope mapping, and revocation policies where applicable. If the AS issues **opaque access tokens**, use introspection or equivalent verification instead of JWT validation.

Never assume configuring `issuer-uri` alone guarantees all audience/business constraints are enforced.

### 12.2. `SecurityFilterChain` for Request Authentication

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ExpenseApiSecurity {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public", "/health").permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

**This is not complete production configuration.** Add session/CSRF settings per API, token validators, CORS, error handling, security headers, method security, audits, and audience enforcement per Spring version.

### 12.3. Endpoint Checks Scope, Then Calls Service for Object Checks

~~~java
// Illustrative Spring MVC pseudocode; enable method security
// and configure an appropriate scope-to-authority converter.
@PreAuthorize("hasAuthority('SCOPE_expenses:read')")
@GetMapping("/api/expenses/{id}")
public ExpenseDto getExpense(
        @PathVariable long id,
        Authentication authentication) {

    VerifiedActor actor = actorFactory.fromValidatedAuthentication(
        authentication);
    return expenseService.readForActor(actor, id);
}
~~~

`VerifiedActor`, `actorFactory`, and `expenseService.readForActor` are **application-defined components**, not built-in Spring APIs.

The service must enforce tenant, owner, ACLs, and record state right inside the query or a trusted authorization layer:

~~~java
public ExpenseDto readForActor(VerifiedActor actor, long expenseId) {
    Expense expense = repository.findForAuthorizedViewer(
        expenseId,
        actor.tenantId(),
        actor.localUserId());

    if (expense == null) {
        // May return 404 to avoid disclosing resource existence.
        throw new ResourceNotFoundException();
    }
    return ExpenseDto.from(expense);
}
~~~

This is service pseudocode: real apps may need ACL shares, org memberships, data classifications, and more. **Never** take `actor.localUserId()` from unverified HTTP headers or untrusted `sub` formats. Subject and tenant mappings must resolve safely from verified tokens/sessions.

### 12.4. Approving Expenses: Scope and Role Remain Insufficient

~~~java
// Pseudocode: expresses business policy; does not itself supply
// concurrency control or full transaction boundaries.
public void approveExpense(VerifiedActor actor, long expenseId) {
    authorizationService.requireActionScope(
        actor, "expenses:approve");

    transaction.run(() -> {
        Expense expense = repository.lockAndRead(expenseId);

        businessPolicy.requireApproverRole(actor, expense.tenantId());
        businessPolicy.requireSameTenant(actor, expense);
        businessPolicy.requireWithinApprovalLimit(actor, expense.amount());
        businessPolicy.requireNotOwnExpense(actor, expense.ownerId());
        businessPolicy.requireStatus(expense, "SUBMITTED");

        expense.approve(actor.localUserId());
        repository.save(expense);
    });
}
~~~

**Consent never appears inside business policy as an override button.** Grants/scopes are boundary gates; final decisions rest on principal, action, and resource. Even an approver can be denied for exceeding limits or trying to self-approve.

### 12.5. Preventing TOCTOU and Stale Authorization

If an API checks permissions first yet the record switches tenant/owner before the update commits, a **time-of-check to time-of-use** bug occurs:

~~~text
T0: Check record belongs to tenant A -> ALLOW
T1: Record moves to tenant B
T2: Update record without rechecking -> unauthorized mutation
~~~

For sensitive operations, use **transactions + locking/versioning + checking business policy at update time**. Never solve this with broader consent or scopes.

## 13. Unified Policy Layer Across APIs and Background Jobs

A system architecture may look like:

~~~text
Browser / Mobile / Partner Client
           |
           v
     API Gateway
           |
     Expense Service ------> Report Worker
           |                     |
     Expense Database        Data Warehouse
~~~

If checks sit solely at the gateway:

- Report Worker might read across tenants when receiving jobs from Expense Service.
- A batch export might bypass policies enforced on `GET /expenses/{id}`.
- Direct internal service-to-service calls might skip the outer gate.

**Defense in depth:** the gateway can validate tokens and rate-limit, yet every service accessing sensitive data must enforce matching policies at **its own trust boundary**.

### 13.1. Policy Decision Point and Policy Enforcement Point

Complex architectures can separate:

| Component | Role |
|---|---|
| **Policy Enforcement Point (PEP)** | Intercepts and blocks requests/actions disallowed by policy |
| **Policy Decision Point (PDP)** | Computes ALLOW/DENY from subject/action/resource/context |
| **Policy Information Point (PIP)** | Supplies tenant memberships, roles, ownership data |
| **Authorization Server** | Issues policy-bounded tokens/grants; does not replace full RS authorization |

Authorization can use RBAC, ABAC, ACLs, or hybrids. What matters is **trusted policy data sources and consistent enforcement**, never "a consent record exists so default allow".

### 13.2. Default Deny When Context Is Missing

Example:

~~~text
Token valid: YES
Scope read: YES
Actor identity: YES
Resource tenant: UNKNOWN

Decision: DENY (or controlled error), never auto-ALLOW.
~~~

If the policy service or membership database is unreachable, sensitive actions must **fail closed**. Serving cached read-only data might follow a dedicated availability policy, yet requires explicit bounded approval—never defaulting to allow when authorization checks fail.

### 13.3. Never Trust Client-Supplied Identity Headers

A backend might receive:

~~~http
X-User-Id: alice-123
X-Tenant-Id: finance
X-Role: ADMIN
~~~

Distrust these headers even behind a gateway. If the gateway forwards internal identity context, strip headers from untrusted callers, protect provenance and integrity (mTLS/signing/network boundaries per design), and prevent gateway bypass. **Consent never proves the authenticity of request headers.**

### 13.4. Every Request Needs Fitting Actor Context

For a background job running hours later:

- Who created the job and were they permitted at creation time?
- If the user's rights are revoked, may the job keep running?
- Does the job carry a user token, delegated exchanged token, or separate service credential?
- Could output contain another tenant's data?
- Do export permissions differ from per-record read permissions?

Consent given at job creation **does not resolve** background jobs running after the user leaves the organization or conditions change. Dedicated workflow policies are required.

## 14. Threat Model: When Consent Becomes an Authorization Shortcut

| Threat / Flaw | Manifestation | Primary Defense |
|---|---|---|
| **Scope escalation** | AS grants every scope user clicked "Allow" even if disallowed for client | Client registration and AS grant policies |
| **Audience confusion** | Expense API access token accepted at Billing API | Check `aud` and token profile at every RS |
| **BOLA/IDOR** | Having read scope lets caller fetch any record ID | Object-level, tenant/ownership/ACL checks |
| **Cross-tenant access** | Tenant A consent applied to tenant B resources | Tenant binding/membership and resource policies |
| **Privilege escalation** | User grants themselves admin role via consent | Admin/policy-controlled roles and permissions |
| **Admin consent abuse** | Tenant A admin grants permissions for tenant B | Tenant-scoped admin authority verification |
| **Consent phishing** | User approves attacker-controlled client | Verified clients, publishers, scope restrictions, UX |
| **Overbroad token grant** | AS issues `read-all` when only `read-own` is permitted | Scope/grant policies and resource constraints |
| **Stale authorization** | JWT retains old role after privilege removal | TTLs/state checks and live RS policies |
| **Refresh scope escalation** | Refresh requests new scope outside grant | Never exceed original grant; reauthorize when needed |
| **Revocation gap** | UI says "revoked" while offline JWT keeps working | Explicit revocation/denylist/introspection/TTL design |
| **Confused deputy** | Strong service token serves low-privilege user unvetted | Delegation/actor context, downstream authorization |
| **Consent replay/confusion** | Approval from request A applied to request B | Consent transaction binding and CSRF/state defenses |
| **Spoofed identity header** | Caller injects role/admin/tenant headers | Extract principal from verified credentials and trusted context |
| **Token substitution** | ID token or refresh token sent to call API | Token type/profile validation |
| **Insecure batch/export** | List endpoint filters tenant yet export skips filtering | Enforce policy in data-access layer across all paths |
| **Untrusted client display name** | Attacker client masquerades as official app | Publisher verification, registration review |
| **Privacy overreach** | OAuth approval treated as universal data-processing consent | Separate privacy policies and explicit purposes |

### 14.1. Two Forms of "Approval" That Are Insufficient Alone

**First form: user consents to app reading their data.**

Users may intend to grant access without realizing the client asked too broadly; the AS must enforce policy. Even if a legitimate client receives `expenses:read`, the API still filters objects.

**Second form: admin approved the app.**

An admin may hold authority to approve a client in tenant A, yet that does not give every user or record in tenant A `read-all`, `delete-all`, or `export-all` access. Application permissions, user delegation, tenant isolation, and downstream policies still must be engineered accurately.

### 14.2. Cross-Layer Decision Table

| Consent Needed/Present? | Client Permitted? | Token/Grant Valid? | Resource Policy Allows? | Outcome |
|---|---|---|---|---|
| No | Yes | Not issued | Maybe | No grant issued if policy requires consent |
| Yes | **No** | Cannot validly issue | Any | **DENY** |
| Yes | Yes | **No** | Any | **DENY** |
| Yes | Yes | Yes | **No** | **DENY** at RS |
| Yes | Yes | Yes | Yes | May **ALLOW** if all other conditions pass |
| Consent N/A for this grant | Yes | Yes | Yes | May **ALLOW** per matching policy |

**Table is conceptual**, not dictating one HTTP status for every scenario. Authentication and authorization failures should follow endpoint-appropriate error semantics.

## 15. OAuth and HTTP Errors: Place Errors at the Right Boundary

### 15.1. Consent Denied at Authorization Endpoint

If the user denies the request in Authorization Code flow, the AS can return:

~~~http
HTTP/1.1 302 Found
Location: https://expense-viewer.example.com/callback?error=access_denied&state=<ORIGINAL_STATE>
~~~

That is an OAuth **authorization response error**, neither an access token nor proof a user doesn't exist. The AS must validate the redirect URI before returning errors. When the URI is invalid, never redirect info to untrusted places.

Clients must verify callback state/issuer/context, show an accurate message, and refrain from retrying with broader scopes or dropping PKCE.

### 15.2. Client Requests Invalid Scopes

When the AS receives nonexistent or disallowed scopes:

- Authorization endpoint may return `invalid_scope` per OAuth rules if request and redirect qualify for error redirects.
- Token endpoint likewise has `invalid_scope` for its context.
- For disallowed grant types, `unauthorized_client` applies.
- When client auth fails at the token endpoint, return `invalid_client` per contract.

Avoid returning `access_denied` for every policy failure and losing distinction between user refusal and unauthorized clients; likewise **never leak sensitive user/tenant metadata** in error descriptions.

### 15.3. Resource Server Receives Missing or Bad Token

When calling an API:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="expenses", error="invalid_token"
~~~

Common response when a presented access token is invalid, e.g., wrong issuer/audience or expired per contract.

For valid tokens missing a required scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="expenses", error="insufficient_scope", scope="expenses:approve"
~~~

When scopes suffice yet Alice lacks access to record 748:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "error": "access_denied"
}
~~~

APIs may return **404** if policy hides object existence. The body above is an **illustrative app contract**, not a mandatory RFC 6750 error format. Never include other tenants' info or denied record details in responses.

### 15.4. Distinguishing 401 and 403

| Issue | Typical Appropriate Outcome |
|---|---|
| Missing access token on bearer-protected endpoint | 401 with challenge |
| Bad signature, wrong issuer/audience, expired, opaque inactive | 401 with `invalid_token` where fitting |
| Malformed credential syntax | OAuth bearer `invalid_request`/matching HTTP status per profile |
| Valid token lacking scope | 403 with `insufficient_scope` where fitting |
| Valid scope yet record outside tenant/ACL | 403 or 404 per policy |
| User denies OAuth consent in browser | OAuth authorization error `access_denied` |
| Client blocked from requesting scope at AS | Appropriate AS OAuth error, never issuing over-privileged tokens |

**Never treat 401/403 as a prompt for clients to "try asking for admin rights just in case".** Requesting extra permissions requires a policy-permitted authorization flow with proper UX and approval.

## 16. Test Matrix: Consent Cannot Override Policy

A system can boast a polished consent screen and valid PKCE while still having **broken authorization logic**. Tests must cover AS, consent UI, token issuance, and RS independently.

### 16.1. Authorization Server and Consent

| Scenario | Expectation |
|---|---|
| Client registered for `expenses:read` requests `expenses:approve` | Never grants approve outside registration |
| User has read only yet approves request with approve | Never grants approve if policy forbids |
| Consent screen says read yet token carries write | Test fails; scopes must match grant/policy/UX |
| Client requests audience outside allowed resources | Never issues token for disallowed resource |
| Client self-asserts another subject via query | Never alters authenticated subject |
| Client requests unauthorized cross-tenant access | Rejected or constrained per policy |
| User denies consent | No grant issued; returns appropriate OAuth error |
| User consented to read, client later asks for delete | Never auto-reuses old consent for new rights |
| User switches accounts mid-consent | Never binds old subject/session to new account |
| Non-admin clicks "admin approve" | Grants zero administrative authority |
| Tenant A admin approves for tenant B | Rejected unless authorized in B |
| Consent withdrawn prior to token issuance | Enforces updated grant/consent state |
| Role removed while user views consent screen | AS rechecks per policy, never issuing lost rights |
| Confidential client exchanges code unauthenticated | Issues no token |
| Bad PKCE verifier even after consent approval | Issues no token |
| Authorization response has wrong issuer/state | Client rejects before token exchange |

### 16.2. Token Claims and Token Lifecycle

| Scenario | Expectation |
|---|---|
| Validly signed JWT from untrusted issuer | RS rejects |
| Validly signed JWT targeting another API's audience | RS rejects |
| Expired JWT / inactive opaque token | RS rejects |
| ID token sent in place of access token | RS rejects wrong token purpose |
| Token has `expenses:read`, client calls `expenses:approve` | RS rejects approve |
| Token carries stale admin role after user role revocation | TTL/recheck design enforces current policy per SLA |
| Refresh token requests broader scope than grant | AS refuses escalation |
| Refresh token replayed post-rotation | AS enforces replay/grant-family policy |
| Consent revoked yet offline JWT remains unexpired | Test confirms documented revocation/TTL behavior without claiming instant death |
| Resource/audience switched at token exchange | Never exceeds original policy/grant |
| Client secret leaked or token logged | Redaction/revocation/incident workflows function |
| Admin revokes application registration | AS/RS blocks new tokens and handles live ones per design |

### 16.3. Object- and Tenant-Level Resource Authorization

| Scenario | Expectation |
|---|---|
| Alice has `expenses:read`, reads own record | ALLOW if other policies pass |
| Alice has `expenses:read`, reads Bob's record | DENY unless valid sharing/delegation exists |
| Alice has read, changes path to tenant B record | DENY |
| Alice has approve scope yet lacks approver role | DENY |
| Alice is approver, tries approving own expense | DENY if separation-of-duties policy forbids |
| Alice is approver, tries approving over limit | DENY |
| Alice has edit rights yet record is LOCKED | DENY |
| Alice does not belong to requested tenant | DENY even if token carries stale tenant claim |
| List endpoint filters tenant yet export skips filter | Test fails |
| Background job runs with service token, pulls other tenant's data | DENY if outside delegation/policy |
| API Gateway validates token yet downstream service skips object checks | Test fails |
| Resource switches owner between check and update | Transactions/locking/versioning prevent TOCTOU |
| Policy service unavailable during expense approval | Fail closed per risk policy; never default allow |

### 16.4. User Experience, Consent Records, and Phishing

| Scenario | Expectation |
|---|---|
| Consent shows unverified client name | Cannot spoof publisher/first-party client |
| Client requests `expenses:approve` yet UX says "view" | UX/security test fails |
| User never clicked allow yet app gets consent-required grant | Test fails |
| User clicks deny | No automatic retry jumping to unintended scopes |
| App uses remembered consent from tenant A in tenant B | Context mismatch rejected |
| User clicks revoke app | Grant/token states and UI truthfully reflect effect |
| OIDC `prompt=none` when consent is needed | Returns proper protocol error without skipping consent |
| `prompt=consent` requests disallowed scope | Never grants outside policy |
| Consent phishing on genuine AS domain | UX/publisher checks and policies reduce deception risk |
| Consent record past expiry date | Never reuses stale record per policy |
| User account disabled while consent row remains | Never permits new grants from stale consent |
| Unregistered redirect URI | Never sends codes or sensitive errors to that URI |

### 16.5. Metrics to Monitor

- New grants by **client registration, scope/audience, tenant, and grant type** (per data policy).
- Rejected requests for scopes exceeding registration or policy.
- User approval/denial rates and anomalous new-client activity.
- Divergence between requested scopes and actually granted scopes.
- Role/tenant change events and propagation lag to API enforcement.
- `insufficient_scope` and resource-level DENY counts, categorized without leaking records.
- Consent revocations, refresh token reuse/revocations, and any post-revocation token issuance.
- Cross-tenant access attempts, repeated object enumeration, and unusual bulk exports.

**Never write raw access/refresh/ID tokens, client secrets, authorization codes, or `code_verifier`s** into logs/metrics for investigation. Even `sub`, clientId, IP, and tenantId can be sensitive data requiring clear retention and read access rules.

### 16.6. Separating Unit, Integration, and Authorization Tests

Unit testing `ConsentPolicy` proves only one function handles mocked inputs. Also run:

1. **AS integration tests:** real client registration, issuer, consent state, grant policy, and token responses.
2. **Resource server integration tests:** JWT/opaque validation and policy over DB record/tenant fixtures.
3. **End-to-end tests:** client requests scope, user approves/denies, AS issues properly scoped token, API rejects unauthorized resources.
4. **Negative security tests:** wrong issuer, wrong token type, refresh scope escalation, role revocation, BOLA/IDOR, and phishing/consent confusion.

Never use production tokens when testing query/log leak paths; use test fixtures and keep real secrets out of reports.

## 17. Self-Reasoning Scenarios

### Scenario A — User Approves Permissions They Do Not Hold

Alice can only view expenses, yet Expense Viewer asks for `expenses:approve`. Alice clicks Allow.

**Question:** May the AS issue approve?

**Answer:** No if client/user/organizational policy forbids it. Consent gives Alice no extra business rights. The AS must reject or issue only permitted scopes per contract; the RS also verifies roles/limits/records when handling approvals.

### Scenario B — Valid Token, Record Does Not Belong to Alice

Alice receives a validly signed JWT with `aud=https://expenses.example.com`, `scope=expenses:read`. She changes the URL ID to read Bob's expense.

**Question:** May the API return Bob's record?

**Answer:** No unless Alice has a valid ACL/share/delegation. The RS must enforce object-level authorization and tenant isolation; consent and scopes never replace ownership.

### Scenario C — Admin Consent from the Wrong Tenant

Tenant A's admin approves an app to read all expenses in tenant B.

**Question:** Is holding an admin title enough?

**Answer:** No. Admin authority must bind to the exact **tenant and delegated permissions**. An admin role in tenant A cannot authorize resources in tenant B.

### Scenario D — Old Consent Grants New Permission

Alice approved `expenses:read` three months ago. Today the client asks for `expenses:export` and the AS reuses the old consent.

**Question:** Is this valid?

**Answer:** No if the new scope wasn't approved/authorized under policy. Remembered consent must bind to exact client, subject, scopes/resources, tenant, and lifetime. Sensitive new scopes need appropriate workflows.

### Scenario E — Client Uses `prompt=consent` to Ask for Admin

An OIDC client sends `prompt=consent` and `scope=expenses:admin`, arguing the OP must grant it because consent prompting was requested.

**Question:** Does `prompt=consent` override policy?

**Answer:** No. It only requests consent interaction per OIDC; the AS still enforces client registration, user/tenant authority, and grant policy.

### Scenario F — Role Removed After Token Issuance

Alice holds approver role and consent at 10:00; at 10:05 her role is revoked while the JWT stays valid until 10:15.

**Question:** Should `POST /approve` at 10:07 succeed?

**Answer:** If policy requires current approver rights, no. The RS must enforce live role/business policy at processing time or use state checks/TTLs meeting freshness demands; never trust stale role claims unconditionally.

### Scenario G — Consent Revoked Yet Refresh Token Stays Alive

Alice revokes Expense Viewer in the UI. The backend still lets the old refresh token exchange for new access tokens.

**Question:** Where is the flaw?

**Answer:** Consent revocation wasn't wired properly to grant/refresh-token state as designed. Update AS state, block refreshes where applicable, and handle active access tokens.

### Scenario H — Unexpired Access JWT After Revocation

After Alice revokes consent, the RS keeps accepting previously issued offline JWTs until `exp`.

**Question:** Can the system claim immediate revocation?

**Answer:** No without denylists/session versions/introspection or other stateful checks. Disclose the actual effective policy accurately and consider shorter TTLs for sensitive data.

### Scenario I — Company Approves App, Service Exports Every Tenant

An admin approves Expense Viewer in tenant A. Expense Export Worker uses an `expenses:read-all` service token and returns tenant B data when Alice passes `tenantId=B`.

**Question:** Does admin consent justify this?

**Answer:** No. The worker is a **confused deputy** applying broad service privileges beyond delegated/user/tenant policies. Bind actor, tenant, resource, and permissions at the service/data-access layer.

### Scenario J — Client Has Consent Yet Token Has Wrong Audience

Client uses an Expense API access token to call Billing API.

**Question:** Should Billing API accept it simply because the user consented to the app?

**Answer:** No. Every RS must validate its own audience, issuer, and token profile. Consent never turns an access token into a universal pass across APIs.

### Scenario K — User Consents to Email Read, App Uses ID Token for API

App receives an OIDC ID token with `sub=alice-123` and `aud=expense-viewer`, then sends it as a bearer token to Expense API.

**Question:** What is wrong?

**Answer:** ID tokens prove login to the client, not access tokens targeting Expense API. The RS must reject the wrong token type/audience; the client needs an access token issued for the right resource/scope.

### Scenario L — User Consents to Broad Scopes, App Keys Accounts by Email

An OIDC client gets `email=alice@example.com` from a new OP, links it to an old local user by email, and exposes company data.

**Question:** Does consent fix broken identity mapping?

**Answer:** No. User identities must verify and bind to `(iss, sub)`; linking across OPs requires proof and policy. Consent never proves two different issuers refer to the same person.

### Scenario M — Resource Changes State After Consent

Alice may edit expenses in DRAFT status; once an expense becomes APPROVED, the client still sends PUT to alter the amount using its `expenses:write` token.

**Question:** How must the API respond?

**Answer:** Deny if business policy forbids edits after APPROVED. Scopes govern only operation categories; record state decides at request time.

### Scenario N — Consent Phishing on the Genuine AS Domain

Alice receives a link to the official AS, yet the requesting client has an unfamiliar publisher and asks for `expenses:export offline_access`.

**Question:** Is the genuine domain enough reason to click Allow?

**Answer:** No. Inspect client/publisher, scopes, and genuine need. The AS must restrict client registrations, sensitive scopes, admin approvals, and anti-phishing UX. Mistaken consent hands real grants to attackers.

### Scenario O — Skipping Consent for First-Party App

An OP omits consent screens for a trusted internal app while still checking client, scope, subject, audience, and resource policies.

**Question:** Does this always violate OAuth?

**Answer:** No. OAuth allows the AS to establish authorization via policy-compliant methods without demanding popups every time. What matters is **grant rules and data protections remain enforced**.

### Scenario P — App Requests `read` Scope Yet Wants Bulk Export

Expense API exposes `GET /expenses` and `GET /expenses/export`. The client assumes `expenses:read` consent permits bulk-exporting all tenants.

**Question:** What must be distinguished?

**Answer:** Export rights and data volume can differ from single-record reading. APIs need export-specific policies plus tenant/ACL filtering. If another scope is needed, the AS grants it per policy; never infer from `read` consent.

### Scenario Q — No Consent in Client Credentials

Expense Sync Service uses `client_credentials` to sync data under its own authority, with no Alice interacting.

**Question:** Does lacking user consent invalidate the token?

**Answer:** No. This grant uses a **workload/client** authorization model rather than delegated user consent. The AS checks workload registration, application permissions, and scope/resource; the RS checks service principal/action.

### Scenario R — Access Token Has Right Scope Yet Violates Business Rule

Alice is a FINANCE_APPROVER holding an `expenses:approve` token; an expense she filed herself falls under her approval limit.

**Question:** May she self-approve?

**Answer:** No if separation-of-duties policy forbids it. Valid role, scope, and consent still fail the **not own expense** rule.

## 18. Incident Response When Consent or Issuance Policy Is Abused

If you discover the AS granted scopes beyond policy or an app obtained consent via spoofing, evaluate **grants and accessed data**, not merely fixing consent screen copy.

### 18.1. Handling Sequence

1. **Scope and contain:** issuer, client registration, subjects/tenants, scopes/resources, start time, and grant types.
2. **Stop further issuance:** patch registration/policy, suspend client or sensitive scopes per incident workflow.
3. **Audit consent/grant states:** verify whether user/admin approvals were genuine and authorized.
4. **Revoke where appropriate:** revoke refresh tokens/grants, and block active access tokens where needed/feasible.
5. **Inspect API data:** audit expenses, exports, updates, or approvals that occurred.
6. **Check service accounts:** look for confused deputies or over-privileged workloads.
7. **Remediate UX and config:** verified publishers, clear scope descriptions, consent binding, client allowlists.
8. **Add regression tests:** scope escalation, cross-tenant access, dynamic role revocation, API BOLA.
9. **Notify per process:** if data leaked, coordinate with security, legal, and accountable owners.

### 18.2. Why Fixing Only the Consent Record Is Insufficient

~~~text
Consent record = REVOKED

Yet there may still remain:
    ACTIVE refresh tokens
    unexpired JWT access tokens
    running export jobs
    data already downloaded by third-party app
    sessions created from old logins
~~~

A consent record is only **one piece of the permission lifecycle**. Audits must link **client + subject + grant → token issuance → API access → business actions** via protected metadata, never storing raw tokens as audit keys.

### 18.3. Redaction During Investigation

Never log verbatim:

~~~text
Authorization: Bearer <ACCESS_TOKEN>
refresh_token=<SECRET>
id_token=<SIGNED_JWT>
authorization_code=<CODE>
code_verifier=<SECRET>
client_secret=<SECRET>
~~~

Log per policy:

~~~text
traceId
issuerId
clientId
grantId (opaque internal identifier, not a secret)
subjectReference (protected)
tenantId
requestedScopeCategory
grantedScopeCategory
resourceType / action
authorizationDecision=ALLOW|DENY
denialReasonCategory
policyVersion
timestamp
~~~

Subject identifiers, IPs, tenants, and scopes can still be sensitive data; retention and read permissions must fit operational purpose, never treating unkeyed hashes as fully anonymous.

### 18.4. Rollbacks Must Avoid Reopening Vulnerabilities

When a tightened policy breaks legacy clients, never "quick-fix" by dropping authorization checks or issuing broad scopes. Instead:

- Classify affected clients/tenants/endpoints.
- Configure approved **permission-bounded, time-bounded exceptions** if genuinely necessary.
- Maintain auditing and monitoring.
- Prioritize upgrading clients to request valid scopes.
- Test thoroughly before restoring traffic.

**Product availability must never be solved by turning consent into a wildcard authorization policy.**

## 19. Checklist for Designing Consent in Its Proper Role

Before shipping an OAuth/OIDC integration to production:

1. **Define consent clearly:** what are users/admins approving, which client, and which permissions/resources? Is it an authorization UX or a distinct privacy obligation?
2. **Client registration:** grant types, redirect URIs, client authentication methods, allowed scopes, and allowed resources/audiences configured at the AS.
3. **User/admin authority:** is the person clicking Allow permitted to delegate those rights? Are admins restricted to their authorized tenants/permissions?
4. **Consent binding:** decisions bound to exact subject/session, client, scopes, resources, tenant, authorization request, and validity window.
5. **No silent escalation:** remembered consent never grants new scopes, new tenants, or different clients; clicking Allow never manufactures permissions.
6. **Flow security:** Authorization Code + PKCE S256 where applicable, issuer/state/redirect binding, confidential client auth, and single-use codes.
7. **Token issuance:** AS issues subject/client/scope/audience strictly per granted policy, never copying raw request params directly into tokens.
8. **Token types:** OIDC ID tokens, OAuth access tokens, and refresh tokens used strictly for intended roles; never swapped at APIs.
9. **Resource server:** validates issuer, audience, timestamps, signatures/introspection, token type/profile, scope, and status.
10. **Business authorization:** checks principal, action, resource ID, owner/ACL, tenant, role, limits, and current state.
11. **Operations:** exports, batches, search, background jobs, and downstream services enforce the exact same boundaries as direct APIs.
12. **Dynamic policies:** mechanisms handle role/membership/ACL changes post-token issuance; permission freshness fits threat model.
13. **Revocation:** consent revocation ties to grant/refresh-token lifecycles; live access token behavior is understood and accurately disclosed.
14. **Refresh:** never widens scope, audience, or subject via refresh; public clients receiving refresh tokens enforce rotation or sender constraints per security BCP.
15. **Privacy:** accurate consent UI, never equating OAuth approval with arbitrary data-processing consent; protect claims and logs.
16. **Phishing:** verified publisher/client names, plain scope descriptions, unfamiliar-app warnings, and app registration governance.
17. **Logging:** zero raw codes, verifiers, client secrets, or access/refresh/ID tokens; governed access to decision audit metadata.
18. **Negative tests:** scope escalation, cross-tenant admin, BOLA/IDOR, revoked roles, wrong token audience, consent replay, and token/refresh reuse.
19. **Error handling:** distinguish AS consent denial, token errors, API 401, and API 403; never echo secrets or denied resource details.
20. **Incident response:** ability to scope grants/tokens/API activity and address previously accessed data, not merely editing consent records.

### 19.1. Final Decision Flow Diagram

~~~mermaid
flowchart TD
    A[Client requests permissions] --> B{Client/grant/resource allowed by AS?}
    B -- No --> X[Deny]
    B -- Yes --> C{Subject or workload has policy authority?}
    C -- No --> X
    C -- Yes --> D{Valid consent/approval if required?}
    D -- No --> X
    D -- Yes --> E[AS issues token per bounded grant]
    E --> F[Client calls resource server]
    F --> G{Token valid and intended for this API?}
    G -- No --> Y[401 or appropriate auth error]
    G -- Yes --> H{Scope/grant permits action category?}
    H -- No --> Z[403 or appropriate authz error]
    H -- Yes --> I{Principal/action/resource/tenant/context allowed?}
    I -- No --> Z
    I -- Yes --> J[ALLOW within policy bounds]
~~~

This diagram illustrates a delegated flow. In **client credentials** or non-End-User grants, the consent node is replaced by the appropriate **workload/application authorization policy**. It must never become "no consent needed so no policy needed".

### 19.2. Short Rules to Remember

~~~text
Consent:
    Did the user / admin approve the specific request?

Authorization Server:
    Are the client, grant, subject, scopes, and audience permitted?

Access token:
    Which credential did the AS issue, for which API, for how long?

Resource Server:
    May the caller perform THIS ACTION on THIS RESOURCE in THIS CONTEXT?

Conclusion:
    CONSENT ≠ AUTHORIZATION POLICY
    ACCESS TOKEN VALID ≠ RESOURCE ACCESS ALLOWED
    SCOPE PRESENT ≠ OWNERSHIP VERIFIED
~~~

**Conclusion:** OAuth consent is part of an **informed approval** workflow for appropriate access, **never a license to bypass authorization policy**. The Authorization Server must constrain grants by client, subject, scope, audience, tenant, and organizational policy; the Resource Server must keep verifying tokens and **permissions on each specific action and resource**. When permissions change or consent is withdrawn, tokens/refreshes/grants follow distinct lifecycles needing explicit handling. A secure system treats consent as **one signal inside a trusted decision chain**, never an "Allow everything" button.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Server, authorization grants, scopes, authorization requests/responses, and token issuance.
- [RFC 6749 §3.1 — Authorization Endpoint](https://www.rfc-editor.org/rfc/rfc6749#section-3.1): how the AS determines user rights, obtains approval, or applies other authorization mechanisms per policy.
- [RFC 6749 §3.3 — Access Token Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3): scopes in requests/responses and permission bounds.
- [RFC 6749 §6 — Refreshing an Access Token](https://www.rfc-editor.org/rfc/rfc6749#section-6): refresh tokens must not ask for scopes exceeding the original grant.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): preventing token leakage/replay, protecting grants and authorization flows.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization header and `invalid_token`/`insufficient_scope` errors.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): issuer, audience, claims, and token validation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scope/resource/audience in authorization requests and token issuance.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange, actor/delegation, and downstream resource tokens.
- [RFC 9396 — OAuth 2.0 Rich Authorization Requests](https://www.rfc-editor.org/rfc/rfc9396): finer-grained authorization requests beyond scope strings where profile-supported.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying active status and metadata of opaque access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation protocol.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE S256 protecting authorization codes.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `openid`, ID tokens, UserInfo, `prompt=consent`/`prompt=none`, and `consent_required`.
- [Spring Security Reference — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): JWT/opaque token validation in Java APIs.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): pre/post authorization and method-level enforcement.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): authorization consent, client registration, token endpoint, and custom policies/validation.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): why object IDs need authorization checks even with valid tokens.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): default deny, least privilege, and object-level authorization.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth clients, scopes, redirect/PKCE, and token protection.
